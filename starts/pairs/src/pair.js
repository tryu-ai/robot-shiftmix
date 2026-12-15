// SPDX-License-Identifier: Apache-2.0
// Compare keys, never inferred row order. This library performs no I/O.
"use strict";
const TrialPairs = (() => {
  const MAX = 16 * 1024 * 1024,
    MAX_TRIALS = 50000,
    MAX_TASKS = 2048;
  const RULES = { both: ["seed", "slot"], seed: ["seed"], slot: ["slot"], state: ["seed", "state"] };
  const STATUS = ["kept", "gained", "lost", "missed"];
  const own = (v, k) => Object.hasOwn(v, k);
  const obj = (v) => v !== null && typeof v === "object" && !Array.isArray(v);
  const ok = (condition, code) => {
    if (!condition) throw Object.assign(new Error(code), { code });
  };
  const uint = (x, max = 2147483647) => Number.isSafeInteger(x) && x >= 0 && x <= max;
  const safeGroup = (g) =>
    typeof g === "string" && g.length <= 96 && /^[a-zA-Z0-9][a-zA-Z0-9_./:-]*$/.test(g);
  const count = (v) => v.reduce((n, x) => n + Number(x), 0);
  function json(raw) {
    ok(typeof raw === "string" && raw.length > 0 && raw.length <= MAX, "size");
    if (raw.length > MAX / 3) ok(new TextEncoder().encode(raw).length <= MAX, "size");
    const s = raw.replace(/^\uFEFF/, "");
    let v;
    try {
      v = JSON.parse(s);
    } catch {
      ok(false, "json");
    }
    // JSON.parse normally drops earlier values under repeated keys. Reject them,
    // including differently escaped spellings, before consuming any field.
    const stack = [];
    let keys = 0;
    for (let i = 0; i < s.length; i++) {
      if (s[i] === '"') {
        const start = i;
        while (++i < s.length && s[i] !== '"') if (s[i] === "\\") i++;
        let after = i + 1;
        while (/\s/.test(s[after])) after++;
        if (s[after] === ":") {
          const key = JSON.parse(s.slice(start, i + 1));
          const context = stack[stack.length - 1];
          ok(context && !context.has(key), "duplicate");
          ok(++keys <= 1200000, "size");
          context.add(key);
          if (
            [
              "episode_ix",
              "episode_index",
              "seed",
              "task_id",
              "init_state_id",
              "n_episodes",
              "n_success",
            ].includes(key)
          ) {
            let at = after + 1;
            while (/\s/.test(s[at])) at++;
            if (/[0-9+-]/.test(s[at])) {
              let end = at;
              while (/[0-9eE+.-]/.test(s[end])) end++;
              ok(/^(?:0|[1-9][0-9]*)(?:\.0+)?$/.test(s.slice(at, end)), "id");
            }
          }
        }
      } else if (s[i] === "{" || s[i] === "[") {
        stack.push(s[i] === "{" ? new Set() : null);
        ok(stack.length <= 48, "size");
      } else if (s[i] === "}" || s[i] === "]") stack.pop();
    }
    ok(obj(v), "layout");
    return v;
  }
  function integer(row, k, max) {
    const x = row[k];
    if (x == null) return null;
    ok(uint(x, max), "id");
    return x;
  }
  function trial(ep, group, id) {
    ok(obj(ep) && typeof ep.success === "boolean", "label");
    if (own(ep, "task_id")) ok(ep.task_id === id, "task");
    if (own(ep, "task_group")) ok(ep.task_group === group, "task");
    const ix = integer(ep, "episode_ix"),
      alt = integer(ep, "episode_index");
    ok(ix === null || alt === null || ix === alt, "id");
    const slot = ix ?? alt;
    const seed = integer(ep, "seed", 4294967295);
    ok(ep.metrics == null || obj(ep.metrics), "layout");
    const state = integer(ep.metrics || {}, "init_state_id");
    return { seed, slot, state, win: ep.success };
  }
  function verify(t, n, hits) {
    ok(obj(t), "layout");
    if (own(t, "n_episodes")) ok(uint(t.n_episodes) && t.n_episodes === n, "totals");
    if (own(t, "n_success")) ok(uint(t.n_success) && t.n_success === hits, "totals");
    if (own(t, "pc_success")) {
      const v = t.pc_success;
      ok(
        Number.isFinite(v) && v >= 0 && v <= 100 && Math.abs(v - (hits * 100) / n) <= 0.00500001,
        "totals",
      );
    }
  }
  function parse(raw) {
    const x = json(raw);
    const tasks = new Map(),
      groups = new Map();
    let n = 0,
      hits = 0,
      seeded = 0,
      slots = 0,
      states = 0,
      detailed = 0;
    function add(group, id, records, summary) {
      ok(safeGroup(group) && uint(id), "task");
      const key = group + "#" + id;
      ok(!tasks.has(key), "sameTask");
      ok(records.length > 0, "empty");
      ok(n + records.length <= MAX_TRIALS && tasks.size < MAX_TASKS, "size");
      const k = records.length,
        s = count(records.map((r) => r.win));
      verify(summary, k, s);
      const totals = groups.get(group) || { n: 0, hits: 0 };
      totals.n += k;
      totals.hits += s;
      groups.set(group, totals);
      tasks.set(key, { group, id, n: k, hits: s, records });
      n += k;
      hits += s;
      for (const r of records) {
        seeded += Number(r.seed !== null);
        slots += Number(r.slot !== null);
        states += Number(r.state !== null);
      }
    }
    let schema;
    if (Array.isArray(x.per_task)) {
      schema = "per_task";
      ok(!own(x, "per_episode"), "layout");
      ok(x.per_task.length > 0 && x.per_task.length <= MAX_TASKS, "size");
      for (const t of x.per_task) {
        ok(obj(t) && obj(t.metrics), "layout");
        const m = t.metrics;
        ok(!own(t, "per_episode") && !own(t, "successes"), "layout");
        const hasList = own(m, "successes"),
          hasDetail = own(m, "per_episode");
        ok(hasList || hasDetail, "layout");
        if (own(m, "task_id")) ok(m.task_id === t.task_id, "task");
        if (own(m, "task_group")) ok(m.task_group === t.task_group, "task");
        if (hasList) {
          ok(Array.isArray(m.successes) && m.successes.length <= MAX_TRIALS, "layout");
          ok(
            m.successes.every((v) => typeof v === "boolean"),
            "label",
          );
        }
        let records;
        if (hasDetail) {
          ok(Array.isArray(m.per_episode) && m.per_episode.length <= MAX_TRIALS, "layout");
          records = m.per_episode.map((ep) => trial(ep, t.task_group, t.task_id));
          detailed += records.length;
          if (hasList)
            ok(
              records.length === m.successes.length && records.every((r, i) => r.win === m.successes[i]),
              "conflict",
            );
        } else records = m.successes.map((win) => ({ win, slot: null, seed: null, state: null }));
        add(t.task_group, t.task_id, records, t);
        verify(m, records.length, count(records.map((r) => r.win)));
        if (own(m, "aggregated")) verify(m.aggregated, records.length, count(records.map((r) => r.win)));
      }
      if (own(x, "overall")) verify(x.overall, n, hits);
      if (own(x, "per_group")) {
        ok(obj(x.per_group), "totals");
        ok(Object.keys(x.per_group).length === groups.size, "totals");
        for (const [group, t] of groups) {
          ok(own(x.per_group, group), "totals");
          verify(x.per_group[group], t.n, t.hits);
        }
      }
    } else if (obj(x.per_task) && Array.isArray(x.per_episode) && safeGroup(x.task)) {
      // An explicitly grouped layout with redundant top-level and task lists.
      schema = "grouped";
      ok(!own(x, "overall") && !own(x, "per_group"), "layout");
      const flattened = [];
      for (const [key, t] of Object.entries(x.per_task)) {
        ok(
          obj(t) && uint(t.task_id) && key === String(t.task_id) && Array.isArray(t.per_episode),
          "task",
        );
        ok(t.per_episode.length <= MAX_TRIALS, "size");
        const records = t.per_episode.map((ep) => {
          ok(obj(ep) && ep.task_id === t.task_id, "task");
          const r = trial(ep, x.task, t.task_id);
          flattened.push([t.task_id, r]);
          return r;
        });
        add(x.task, t.task_id, records, own(t, "aggregated") ? t.aggregated : {});
        verify(t, records.length, count(records.map((r) => r.win)));
      }
      ok(n === x.per_episode.length && n > 0, "conflict");
      const encode = (id, r) => [id, r.slot ?? "", r.seed ?? "", r.state ?? "", Number(r.win)].join("/");
      const redundant = x.per_episode
        .map((ep) => {
          ok(obj(ep) && uint(ep.task_id), "task");
          return encode(ep.task_id, trial(ep, x.task, ep.task_id));
        })
        .sort();
      ok(
        flattened
          .map(([id, r]) => encode(id, r))
          .sort()
          .every((v, i) => v === redundant[i]),
        "conflict",
      );
      if (own(x, "aggregated")) verify(x.aggregated, n, hits);
      detailed = n;
    } else ok(false, "layout");
    ok(n > 0, "empty");
    return { schema, n, hits, seeded, slots, states, detailed, tasks };
  }
  const descriptor = (r) =>
    r ? [r.seed, r.slot, r.state].map((v) => (v === null ? "" : v)) : ["", "", ""];
  function bucket(rows, fields) {
    const map = new Map(),
      missing = [];
    for (const r of rows) {
      if (fields.some((k) => r[k] === null)) {
        missing.push(r);
        continue;
      }
      const key = fields.map((k) => r[k]).join("/");
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(r);
    }
    return { map, missing };
  }
  function join(a, b, rule = "both", keep = false) {
    ok(own(RULES, rule), "rule");
    const fields = RULES[rule];
    const table = [],
      items = [];
    const keys = [...new Set([...a.tasks.keys(), ...b.tasks.keys()])];
    const name = (id) => a.tasks.get(id) || b.tasks.get(id);
    keys.sort((x, y) =>
      name(x).group === name(y).group ? name(x).id - name(y).id : name(x).group < name(y).group ? -1 : 1,
    );
    const total = {
      a: a.n,
      b: b.n,
      hitA: a.hits,
      hitB: b.hits,
      shared: 0,
      sameSize: 0,
      onlyA: 0,
      onlyB: 0,
    };
    const metrics = () => ({
      kept: 0,
      gained: 0,
      lost: 0,
      missed: 0,
      paired: 0,
      conflicts: 0,
      unconfirmedState: 0,
      missingA: 0,
      missingB: 0,
      duplicateA: 0,
      duplicateB: 0,
      otherA: 0,
      otherB: 0,
      absentA: 0,
      absentB: 0,
    });
    Object.assign(total, metrics());
    const bounds = { n: 0, tasks: 0, minLost: 0, maxLost: 0, minGained: 0, maxGained: 0 };
    for (const key of keys) {
      const left = a.tasks.get(key),
        right = b.tasks.get(key);
      const { group, id } = name(key);
      const t = {
        group,
        id,
        a: left?.n || 0,
        b: right?.n || 0,
        hitA: left?.hits || 0,
        hitB: right?.hits || 0,
        ...metrics(),
      };
      const exportRow = (status, r, s, flags = []) => {
        if (keep) items.push({ group, id, status, flags, left: r, right: s });
      };
      function single(reason, side, rows) {
        t[reason + side] += rows.length;
        if (keep)
          for (const r of rows)
            exportRow(reason + "_" + side, side === "A" ? r : null, side === "B" ? r : null);
      }
      if (!left || !right) {
        if (!left) {
          total.onlyB++;
          single("absent", "B", right.records);
        } else {
          total.onlyA++;
          single("absent", "A", left.records);
        }
      } else {
        total.shared++;
        if (t.a === t.b) {
          total.sameSize++;
          const base = t.a;
          t.low = Math.max(0, t.hitA - t.hitB);
          t.high = Math.min(t.hitA, base - t.hitB);
          bounds.tasks++;
          bounds.n += base;
          bounds.minLost += t.low;
          bounds.maxLost += t.high;
          bounds.minGained += Math.max(0, t.hitB - t.hitA);
          bounds.maxGained += Math.min(t.hitB, base - t.hitA);
        }
        const x = bucket(left.records, fields),
          y = bucket(right.records, fields);
        single("missing", "A", x.missing);
        single("missing", "B", y.missing);
        const union = [...new Set([...x.map.keys(), ...y.map.keys()])].sort();
        for (const k of union) {
          const l = x.map.get(k) || [],
            r = y.map.get(k) || [];
          if (l.length > 1 || r.length > 1) {
            single("duplicate", "A", l);
            single("duplicate", "B", r);
            continue;
          }
          if (!l.length || !r.length) {
            single("other", "A", l);
            single("other", "B", r);
            continue;
          }
          const u = l[0],
            v = r[0];
          const state = u.win ? (v.win ? "kept" : "lost") : v.win ? "gained" : "missed";
          const flags = ["seed", "slot", "state"].filter(
            (s) => u[s] !== null && v[s] !== null && u[s] !== v[s],
          );
          t.paired++;
          t[state]++;
          if (flags.length) t.conflicts++;
          if (u.state === null || v.state === null) t.unconfirmedState++;
          exportRow(state, u, v, flags);
        }
      }
      for (const field of Object.keys(metrics())) total[field] += t[field];
      table.push(t);
    }
    for (const r of [total, ...table]) {
      for (const side of ["A", "B"])
        ok(
          r[side.toLowerCase()] ===
            r.paired +
              r["missing" + side] +
              r["duplicate" + side] +
              r["other" + side] +
              r["absent" + side],
          "count",
        );
      ok(r.paired === STATUS.reduce((n, k) => n + r[k], 0), "count");
    }
    const header = (v) => ({
      n: v.n,
      hits: v.hits,
      tasks: v.tasks.size,
      seeded: v.seeded,
      slots: v.slots,
      states: v.states,
      detailed: v.detailed,
      schema: v.schema,
    });
    const eligible = a.detailed === 0 && b.detailed === 0 && total.sameSize === table.length;
    for (const r of [total, ...table]) {
      if (!r.paired) for (const k of [...STATUS, "conflicts", "unconfirmedState"]) r[k] = null;
      if (!eligible) {
        delete r.low;
        delete r.high;
      }
    }
    return {
      rule,
      left: header(a),
      right: header(b),
      total,
      bounds: eligible ? bounds : null,
      table,
      ...(keep ? { items } : {}),
    };
  }
  function csv(result) {
    ok(Array.isArray(result.items), "detail");
    const fields = [
      "task_group",
      "task_id",
      "key",
      "outcome",
      "disagree",
      "A_seed",
      "A_episode",
      "A_state_id",
      "A_success",
      "B_seed",
      "B_episode",
      "B_state_id",
      "B_success",
    ];
    const lines = [fields.join(",")];
    for (const x of result.items) {
      ok(safeGroup(x.group), "task");
      const row = [
        x.group,
        x.id,
        result.rule,
        x.status,
        x.flags.join("|"),
        ...descriptor(x.left),
        x.left ? Number(x.left.win) : "",
        ...descriptor(x.right),
        x.right ? Number(x.right.win) : "",
      ];
      lines.push(row.join(","));
    }
    return lines.join("\n") + "\n";
  }
  return { MAX, MAX_TASKS, MAX_TRIALS, RULES, parse, join, csv };
})();
if (typeof module !== "undefined" && module.exports) module.exports = TrialPairs;
