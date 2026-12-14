// SPDX-License-Identifier: Apache-2.0
// All comparisons use integer microseconds. Deadlines are inclusive whole seconds.
"use strict";
const TrialClock = (() => {
  const SECOND = 1_000_000,
    MAX = 604800,
    LIMIT = 20000,
    SIZE = 2 * 1024 * 1024;
  const HEADER = "group,success,first_s,last_s,end_s";
  const STRATIFIED = HEADER + ",stratum";
  const KEYS = ["first", "last", "end"];
  function stop(code, line = 0) {
    const error = new Error(code);
    error.code = code;
    error.line = line;
    throw error;
  }
  function time(s, line) {
    if (s === "?" || s === "") return null;
    if (!/^(?:0|[1-9]\d{0,5})(?:\.\d{1,6})?$/.test(s)) stop("time", line);
    const [sec, frac = ""] = s.split(".");
    const us = Number(sec) * SECOND + Number(frac.padEnd(6, "0"));
    if (us > MAX * SECOND) stop("time", line);
    return us;
  }
  function parse(raw) {
    if (typeof raw !== "string") stop("csv");
    if (raw.length > SIZE || new TextEncoder().encode(raw).length > SIZE) stop("size");
    if (raw.startsWith("\ufeff")) raw = raw.slice(1);
    let end = raw.length;
    while (end && (raw[end - 1] === "\r" || raw[end - 1] === "\n")) end--;
    const lines = raw.slice(0, end).split(/\r\n|\n|\r/, LIMIT + 2);
    if (lines.length > LIMIT + 1) stop("rows");
    const delimiter = lines[0].includes("\t") ? "\t" : ",";
    const fields = lines[0].split(delimiter, 7).map((v) => v.trim());
    const stratified = fields.length === 6 && fields.join(",") === STRATIFIED;
    if (!stratified && (fields.length !== 5 || fields.join(",") !== HEADER)) stop("header", 1);
    const labels = new Set();
    const simple = /^[\p{L}\p{N}][\p{L}\p{M}\p{N} ._()-]{0,39}$/u;
    if (lines.length === 1) stop("empty");
    const groups = new Map();
    for (let i = 1; i < lines.length; i++) {
      const line = i + 1;
      const fields = lines[i].split(delimiter, 7).map((t) => t.trim());
      if (fields.length !== (stratified ? 6 : 5)) stop("columns", line);
      let stratum;
      if (stratified) {
        stratum = fields.pop();
        if (!simple.test(stratum)) stop("stratum", line);
        labels.add(stratum);
        if (labels.size > 8) stop("strata", line);
      }
      const [name, flag, ...elapsed] = fields;
      if (!simple.test(name)) stop("name", line);
      if (!["?", "0", "1"].includes(flag)) stop("outcome", line);
      const times = elapsed.map((t) => time(t, line));
      let prev = 0;
      for (const t of times) {
        if (t === null) continue;
        if (t < prev) stop("order", line);
        prev = t;
      }
      if (!groups.has(name)) {
        if (groups.size === 32) stop("groups", line);
        groups.set(name, { name, rows: [] });
      }
      const g = groups.get(name);
      const r = { ok: flag === "?" ? null : Number(flag), times };
      if (stratified) r.stratum = stratum;
      g.rows.push(r);
    }
    return Array.from(groups.values());
  }
  const blank = () => ({ yes: 0, maybe: 0 });
  function score(row, k, seconds) {
    if (row.ok === 0) return 0;
    const t = row.times[k];
    if (t === null) return null;
    if (t > seconds * SECOND) return 0;
    return row.ok === 1 ? 1 : null;
  }
  // One row can have both flags if two known times straddle the deadline
  // and the third time is not recorded.
  function flags(row, seconds) {
    const first = score(row, 0, seconds),
      last = score(row, 1, seconds),
      end = score(row, 2, seconds);
    const split = (first === 1 || last === 1 || end === 1) && (first === 0 || last === 0 || end === 0);
    const open = first === null || last === null || end === null;
    return (split ? 1 : 0) + (open ? 2 : 0);
  }
  function totals(g, seconds) {
    if (!Number.isSafeInteger(seconds) || seconds < 0 || seconds > MAX) stop("deadline");
    const out = [blank(), blank(), blank()];
    const final = blank();
    const missing = [0, 0, 0];
    let split = 0,
      open = 0;
    for (const r of g.rows) {
      const f = flags(r, seconds);
      if (f & 1) split++;
      if (f & 2) open++;
      if (r.ok === 1) final.yes++;
      if (r.ok === null) final.maybe++;
      for (let j = 0; j < 3; j++) {
        if (r.times[j] === null) missing[j]++;
        const v = score(r, j, seconds);
        if (v === null) out[j].maybe++;
        if (v === 1) out[j].yes++;
      }
    }
    return { n: g.rows.length, final, events: out, missing, split, open };
  }
  function compare(a, n, b, m) {
    if (a.yes * m > (b.yes + b.maybe) * n) return 1;
    if ((a.yes + a.maybe) * m < b.yes * n) return -1;
    if (!a.maybe && !b.maybe) return 0;
    return null;
  }
  function signs(a, b) {
    return a.events.map((x, i) => compare(x, a.n, b.events[i], b.n));
  }
  // Use transitions, not a per-second scan. Each unknown time is left unknown.
  // No completion, timeliness or successful outcome is imputed from another clock.
  function ranges(a, b) {
    const steps = new Map([[0, []]]);
    const groups = [a, b];
    const state = groups.map((g) => ({ n: g.rows.length, events: KEYS.map(blank) }));
    for (let s = 0; s < 2; s++) {
      for (const row of groups[s].rows) {
        if (row.ok === 0) continue;
        for (let k = 0; k < 3; k++) {
          const t = row.times[k];
          const cell = state[s].events[k];
          if (t === null) {
            cell.maybe++;
            continue;
          }
          const at = Math.ceil(t / SECOND);
          if (!steps.has(at)) steps.set(at, []);
          steps.get(at).push([s, k, row.ok === 1 ? "yes" : "maybe"]);
        }
      }
    }
    const order = Array.from(steps.keys()).sort((x, y) => x - y);
    const out = [];
    for (let i = 0; i < order.length; i++) {
      const t = order[i];
      for (const [s, k, f] of steps.get(t)) state[s].events[k][f]++;
      const q = signs(...state),
        last = out[out.length - 1];
      const hi = i + 1 === order.length ? MAX : order[i + 1] - 1;
      if (last && q.every((v, k) => v === last.signs[k])) last.to = hi;
      else out.push({ from: t, to: hi, signs: q, reversal: q.includes(1) && q.includes(-1) });
    }
    return out;
  }
  // Adjacent states may disagree on a third clock while retaining a reversal.
  // Treat the entire contiguous block as one interval for the reader.
  function reversals(a, b) {
    const intervals = [];
    for (const { from, to, reversal } of ranges(a, b)) {
      if (!reversal) continue;
      const last = intervals.at(-1);
      if (last && last.to + 1 === from) last.to = to;
      else intervals.push({ from, to });
    }
    return intervals;
  }
  function max(g) {
    let n = 0;
    for (const row of g.rows) for (const t of row.times) if (t !== null) n = Math.max(n, t);
    return Math.ceil(n / SECOND);
  }
  // Compare final success by session end under a common stratum mix. A
  // snapshot is small enough to recalculate on a slider. Accumulate rational
  // bounds with BigInt, so displayed rounding never decides the ordering.
  function standardize(groups, seconds, share = 50) {
    if (!Number.isInteger(share) || share < 0 || share > 100) stop("share");
    if (!Number.isInteger(seconds) || seconds < 0 || seconds > MAX) stop("deadline");
    if (groups.length !== 2) return null;
    const labels = new Set();
    const cells = groups.map((g) => {
      const parts = new Map();
      for (const row of g.rows) {
        const s = row.stratum;
        labels.add(s);
        if (!parts.has(s)) parts.set(s, { n: 0, ...blank() });
        const cell = parts.get(s);
        cell.n++;
        const v = score(row, 2, seconds);
        if (v === 1) cell.yes++;
        if (v === null) cell.maybe++;
      }
      return parts;
    });
    if (labels.has(undefined) || labels.size < 2) return null;
    if (labels.size > 8) stop("strata");
    const names = Array.from(labels).sort();
    const parts = cells.map((c) => names.map((name) => c.get(name) || { n: 0, ...blank() }));
    const supported = parts.every((g) => g.every((v) => v.n > 0));
    const report = { event: "end", order: "stratum codes in UTF-16 sort order", parts, supported };
    if (supported) {
      const weights = names.length === 2 ? [share, 100 - share] : names.map(() => 1);
      const sum = weights.reduce((a, b) => a + b, 0);
      const exact = parts.map((g) => {
        let den = 1n,
          lo = 0n,
          hi = 0n;
        for (const [i, c] of g.entries()) {
          const n = BigInt(c.n),
            scale = BigInt(weights[i]) * den;
          lo = lo * n + BigInt(c.yes) * scale;
          hi = hi * n + BigInt(c.yes + c.maybe) * scale;
          den *= n;
        }
        return { lo, hi, den: den * BigInt(sum) };
      });
      const [a, b] = exact;
      report.weights = weights;
      report.rate_bounds = exact.map(({ lo, hi, den }) => [
        Number(lo) / Number(den),
        Number(hi) / Number(den),
      ]);
      report.comparison =
        a.lo * b.den > b.hi * a.den
          ? 1
          : a.hi * b.den < b.lo * a.den
            ? -1
            : a.lo === a.hi && b.lo === b.hi
              ? 0
              : null;
    }
    return { names, report };
  }
  function summary(groups, seconds, share = 50) {
    const entries = groups.map((g, i) => ({ position: i + 1, ...totals(g, seconds) }));
    const answer = {
      format: "shiftmix/clock-1",
      deadline_seconds: seconds,
      inclusive: true,
      meaning: "Final label and recorded event at or before deadline. Unknowns are left open.",
      event_order: KEYS,
      groups: entries,
    };
    if (entries.length === 2) {
      answer.rate_comparison = signs(...entries);
      const mix = standardize(groups, seconds, share);
      if (mix) answer.common_mix = mix.report;
    }
    return answer;
  }
  return {
    HEADER,
    STRATIFIED,
    SIZE,
    LIMIT,
    MAX,
    SECOND,
    KEYS,
    parse,
    score,
    flags,
    totals,
    compare,
    signs,
    ranges,
    reversals,
    max,
    standardize,
    summary,
  };
})();
if (typeof module !== "undefined" && module.exports) module.exports = TrialClock;
