/* Offline reader. Keep the strict, bounded format in sync with startcheck.py. */
"use strict";
const StartCheck = (() => {
  const key = ["suite", "task", "seed", "repeat"];
  const streams = ["spec", "initial", "state", "rgb", "depth", "wrist", "wrist_depth"];
  const fields = [...key, "row", ...streams, "poses_v1"];
  const HEAD = fields.join(","),
    PLAN = key.join(",");
  const LIMIT = 8 * 1024 * 1024,
    ROWS = 4096,
    TOL = 1e-6;
  function need(ok, code) {
    if (!ok) throw Object.assign(new Error(code), { code });
  }
  function uint(value) {
    need(
      typeof value === "string" && /^(0|[1-9][0-9]{0,9})$/.test(value) && Number(value) <= 2147483647,
      "integer",
    );
    return Number(value);
  }
  function pose(value) {
    if (value === "?") return null;
    const result = new Map();
    if (value === "none") return result;
    const entries = value.split("|");
    need(entries.length <= 64, "fixture");
    for (const record of entries) {
      const [id, ...raw] = record.split("/");
      need(/^[0-9a-f]{32}$/.test(id) && !result.has(id) && raw.length === 7, "fixture");
      const v = raw.map((x) => {
        need(
          /^-?(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,24})?(?:e[+-]?[0-9]{1,3})?$/.test(x) &&
            Math.abs(Number(x)) <= 1e6,
          "fixture",
        );
        return Number(x);
      });
      const n = Math.sqrt(v.slice(3).reduce((s, q) => s + q * q, 0));
      need(Math.abs(n - 1) <= 1e-5, "quaternion");
      result.set(
        id,
        v.map((q, i) => (i < 3 ? q : q / n)),
      );
    }
    return result;
  }
  function parse(raw, plan = false) {
    need(typeof raw === "string" && raw.length + (raw.startsWith("\uFEFF") ? 2 : 0) <= LIMIT, "size");
    const text = raw.replace(/^\uFEFF/, "").replace(/\r\n/g, "\n");
    need(!/[^\x20-\x7e\n]/.test(text), "ascii");
    const lines = (text.endsWith("\n") ? text.slice(0, -1) : text).split("\n", ROWS + 2);
    need(lines[0] === (plan ? PLAN : HEAD), "header");
    need(lines.length >= 2 && lines.length <= ROWS + 1, "rows");
    const rows = new Map();
    for (let i = 1; i < lines.length; i++) {
      try {
        need(lines[i].length <= 20000, "long");
        const vals = lines[i].split(",");
        need(vals.length === (plan ? key.length : fields.length), "columns");
        need(/^[a-z][a-z0-9_]{0,63}$/.test(vals[0]), "suite");
        for (const v of vals.slice(1, 4)) uint(v);
        const id = vals.slice(0, 4).join(",");
        need(!rows.has(id), "duplicate");
        if (plan) {
          rows.set(id, null);
          continue;
        }
        const record = Object.fromEntries(fields.map((name, j) => [name, vals[j]]));
        if (record.row !== "?") uint(record.row);
        for (const k of streams) need(record[k] === "?" || /^[a-f0-9]{64}$/.test(record[k]), "digest");
        record.poses_v1 = pose(record.poses_v1);
        rows.set(id, record);
      } catch (error) {
        error.line = i + 1;
        throw error;
      }
    }
    return rows;
  }
  function diff(x, y) {
    const flags = [];
    let changed = false,
      missing = false,
      mm = null,
      deg = null;
    for (const k of ["row", ...streams]) {
      if (x[k] === "?" || y[k] === "?") {
        if (x[k] !== y[k] || ["row", "spec", "initial", "state", "rgb"].includes(k)) {
          missing = true;
          flags.push(k + "_missing");
        }
      } else if (x[k] !== y[k]) {
        flags.push(k);
        if (k !== "state") changed = true;
      }
    }
    const a = x.poses_v1,
      b = y.poses_v1;
    if (a === null || b === null) {
      missing = true;
      flags.push("poses_missing");
    } else if (a.size !== b.size || Array.from(a.keys()).some((k) => !b.has(k))) {
      changed = true;
      flags.push("bodies");
    } else if (a.size) {
      let d = 0,
        alpha = 0;
      for (const [name, u] of a) {
        const v = b.get(name);
        let pos = 0,
          plus = 0,
          minus = 0;
        for (let j = 0; j < 3; j++) pos += (u[j] - v[j]) ** 2;
        for (let j = 3; j < 7; j++) {
          plus += (u[j] + v[j]) ** 2;
          minus += (u[j] - v[j]) ** 2;
        }
        d = Math.max(d, Math.sqrt(pos));
        alpha = Math.max(alpha, 4 * Math.asin(Math.min(1, Math.sqrt(Math.min(plus, minus)) / 2)));
      }
      if (d > TOL) {
        flags.push("position");
        changed = true;
      }
      if (alpha > TOL) {
        flags.push("rotation");
        changed = true;
      }
      mm = d * 1000;
      deg = (alpha * 180) / Math.PI;
    }
    return {
      status: changed
        ? "changed"
        : missing
          ? "unknown"
          : flags.includes("state")
            ? "state_only"
            : "match",
      flags,
      mm,
      deg,
    };
  }
  function compare(a, b, plan = null) {
    const keys = Array.from(new Set([...a.keys(), ...b.keys(), ...(plan ? plan.keys() : [])]));
    keys.sort((a, b) => {
      const x = a.split(","),
        y = b.split(",");
      return x[0] === y[0]
        ? Number(x[1]) - Number(y[1]) || Number(x[2]) - Number(y[2]) || Number(x[3]) - Number(y[3])
        : x[0] < y[0]
          ? -1
          : 1;
    });
    return keys.map((id) => {
      let rec = { status: "unknown", flags: [], mm: null, deg: null };
      if (!a.has(id)) rec.flags.push("no_left");
      if (!b.has(id)) rec.flags.push("no_right");
      if (!rec.flags.length) rec = diff(a.get(id), b.get(id));
      if (plan && !plan.has(id)) {
        rec.flags.push("extra");
        if (rec.status !== "changed") rec.status = "unknown";
      }
      return { id, ...rec };
    });
  }
  function csv(rows) {
    const f = (x) => (x === null ? "" : String(Number(x.toPrecision(9))));
    return (
      [
        "suite,task,seed,repeat,status,flags,max_mm,max_deg",
        ...rows.map((r) => [r.id, r.status, r.flags.join("|"), f(r.mm), f(r.deg)].join(",")),
      ].join("\n") + "\n"
    );
  }
  function unpack(source, count) {
    const input = atob(source);
    const d = new Uint8Array(count);
    let n = 0;
    for (let i = 0; i < input.length; i++) {
      const v = input.charCodeAt(i);
      if (v) {
        d[n] = v;
        n++;
      } else {
        const z = input.charCodeAt(++i);
        need(z > 0, "rle");
        n += z;
      }
      need(n <= count, "rle");
    }
    need(n === count, "rle");
    return d;
  }
  function pixelGap(a, b) {
    need(a.length === b.length && a.length % 4 === 0 && a.length > 0, "size");
    const d = new Uint8Array(a.length / 4);
    for (let i = 0; i < a.length; i += 4) {
      need(a[i + 3] === 255 && b[i + 3] === 255, "alpha");
      d[i >> 2] = Math.max(
        Math.abs(a[i] - b[i]),
        Math.abs(a[i + 1] - b[i + 1]),
        Math.abs(a[i + 2] - b[i + 2]),
      );
    }
    return d;
  }
  function distribution(pixels) {
    const freq = new Uint32Array(256);
    let peak = 0;
    for (const p of pixels) {
      freq[p]++;
      if (p > peak) peak = p;
    }
    const over = new Uint32Array(256);
    for (let i = 254; i >= 0; i--) over[i] = over[i + 1] + freq[i + 1];
    return { over, peak };
  }
  return { parse, compare, csv, HEAD, PLAN, LIMIT, ROWS, unpack, pixelGap, distribution, uint };
})();
if (typeof module !== "undefined" && module.exports) module.exports = StartCheck;
