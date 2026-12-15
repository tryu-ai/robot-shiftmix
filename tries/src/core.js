"use strict";
const Tries = (() => {
  const MAX_BYTES = 1_000_000,
    MAX_ROWS = 12000,
    MAX_STEPS = 24;
  const headers = {
    repeat: ["case_id", "record", "result"],
    flow: ["job_id", "step", "route", "result"],
  };
  const aliases = new Map(
    Object.entries({
      样本: "case_id",
      样本编号: "case_id",
      设计编号: "case_id",
      记录号: "record",
      记录编号: "record",
      工单: "job_id",
      工单编号: "job_id",
      步骤: "step",
      顺序: "step",
      方式: "route",
      执行方: "route",
      结果: "result",
      case: "case_id",
      trial: "record",
      outcome: "result",
      job: "job_id",
      handler: "route",
    }),
  );
  const states = new Map();
  for (const [k, vals] of Object.entries({
    P: ["p", "pass", "1", "true", "success", "通过", "成功"],
    F: ["f", "fail", "0", "false", "failure", "未通过", "失败"],
    U: ["?", "unknown", "pending", "待定", "未知"],
  }))
    for (const x of vals) states.set(x, k);
  const routes = new Map(
    Object.entries({
      primary: "primary",
      backup: "backup",
      human: "human",
      主方案: "primary",
      备用: "backup",
      人工: "human",
    }),
  );
  class ParseIssue extends Error {
    constructor(kind, line = 0, other = 0) {
      super(kind);
      this.code = kind;
      this.line = line;
      this.other = other;
    }
  }
  function issue(kind, line, other) {
    throw new ParseIssue(kind, line, other);
  }
  function tokens(s, sep, line) {
    if (s.length > 512 || /[\u0000-\u0008\u000b-\u001f\u007f\u2028\u2029]/u.test(s)) issue("line", line);
    const a = [];
    let i = 0;
    while (i <= s.length) {
      let x = "";
      if (s[i] === '"') {
        let end = false;
        i++;
        while (i < s.length) {
          const c = s[i++];
          if (c !== '"') {
            x += c;
            continue;
          }
          if (s[i] === '"') {
            x += '"';
            i++;
            continue;
          }
          end = true;
          break;
        }
        if (!end || (i < s.length && s[i] !== sep)) issue("quote", line);
      } else {
        while (i < s.length && s[i] !== sep) {
          if (s[i] === '"') issue("quote", line);
          x += s[i++];
        }
      }
      a.push(x.trim());
      if (i === s.length) break;
      i++;
    }
    return a;
  }
  function read(input, mode) {
    if (!Object.hasOwn(headers, mode)) issue("header");
    if (
      typeof input !== "string" ||
      input.length > MAX_BYTES ||
      new TextEncoder().encode(input).length > MAX_BYTES
    )
      issue("size");
    const text = input
      .replace(/^\uFEFF/, "")
      .replaceAll("\r\n", "\n")
      .replaceAll("\r", "\n");
    const lines = text.split("\n");
    if (lines.length > MAX_ROWS + 2) issue("rows");
    let map = null,
      head,
      sep,
      count = 0;
    const grouped = new Map(),
      seenCases = new Map();
    for (let i = 0; i < lines.length; i++) {
      const line = i + 1,
        raw = lines[i];
      if (!raw.trim()) continue;
      if (!map) {
        sep = raw.includes("\t") ? "\t" : raw.includes(";") ? ";" : ",";
        head = tokens(raw, sep, line)
          .map((h) => h.toLowerCase())
          .map((h) => aliases.get(h) || h);
        if (head.length !== headers[mode].length || !headers[mode].every((h) => head.includes(h)))
          issue("header", line);
        map = headers[mode].map((h) => head.indexOf(h));
        continue;
      }
      if (++count > MAX_ROWS) issue("rows", line);
      const cols = tokens(raw, sep, line);
      if (cols.length !== head.length) issue("columns", line);
      const values = map.map((j) => cols[j]),
        [id, rawIndex] = values;
      if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/u.test(id)) issue("id", line);
      const key = id.toLowerCase();
      if (seenCases.has(key) && seenCases.get(key).id !== id)
        issue("case", line, seenCases.get(key).line);
      if (!seenCases.has(key)) seenCases.set(key, { line, id });
      const index = Number(rawIndex);
      if (!/^[0-9]{1,6}$/u.test(rawIndex)) issue("number", line);
      if (mode === "flow" && (index < 1 || index > MAX_STEPS)) issue("step", line);
      const mark = states.get(values.at(-1).toLowerCase());
      if (!mark) issue("result", line);
      const route = mode === "flow" ? routes.get(values[2].toLowerCase()) : undefined;
      if (mode === "flow" && !route) issue("route", line);
      if (!grouped.has(id)) grouped.set(id, new Map());
      const byIndex = grouped.get(id);
      if (byIndex.has(index)) issue("duplicate", line, byIndex.get(index).line);
      byIndex.set(index, { index, mark, route, line });
      if (mode === "repeat" && byIndex.size > 3) issue("many", line);
    }
    if (!count) issue("empty");
    const groups = [];
    for (const [id, byIndex] of grouped) {
      const records = Array.from(byIndex.values()).sort((a, b) => a.index - b.index);
      if (mode === "flow") {
        for (const [i, r] of records.entries()) {
          if (r.index !== i + 1) issue("gap", r.line);
          if (!i && r.route !== "primary") issue("entry", r.line);
          if (i > 0 && records[i - 1].mark !== "F") issue("end", r.line, records[i - 1].line);
        }
      }
      groups.push({ id, records });
    }
    return groups;
  }
  function rate(g, k) {
    if (![1, 2, 3].includes(k) || g.records.length > 3) throw new RangeError("policy");
    let wins = 0,
      losses = 0;
    for (const v of g.records) {
      if (v.route !== undefined) throw new TypeError("mixed protocols");
      if (v.mark === "P") wins++;
      else if (v.mark === "F") losses++;
      else if (v.mark !== "U") throw new TypeError("bad result");
    }
    const unknown = g.records.length - wins - losses,
      missing = 3 - g.records.length;
    const state = wins >= k ? "met" : losses > 3 - k ? "ruled_out" : "open";
    return {
      ...g,
      k,
      state,
      wins,
      losses,
      unknown,
      missing,
      needed: state === "open" ? k - wins : null,
      trace: g.records.map((r) => r.index + r.mark).join(" "),
    };
  }
  function route(g) {
    const rec = g.records,
      last = rec.at(-1);
    if (!rec.length || !rec.every((r) => r.route)) throw new TypeError("bad path");
    const human = rec.some((r) => r.route === "human");
    const backup = rec.some((r) => r.route === "backup");
    const state =
      last.mark === "U"
        ? "pending"
        : last.mark === "F"
          ? "no_pass"
          : human
            ? "human"
            : backup
              ? "backup"
              : rec.length > 1
                ? "retry"
                : "first";
    return {
      ...g,
      state,
      human,
      backup,
      steps: rec.length,
      trace: rec.map((r) => r.index + " " + r.route + " " + r.mark).join(" / "),
    };
  }
  function evaluate(groups, mode, k = 3) {
    if (!Object.hasOwn(headers, mode)) issue("header");
    const rows = mode === "flow" ? groups.map(route) : groups.map((g) => rate(g, k));
    const totals = Object.create(null);
    for (const state of mode === "flow"
      ? ["first", "retry", "backup", "human", "no_pass", "pending"]
      : ["met", "ruled_out", "open"])
      totals[state] = 0;
    let records = 0,
      wins = 0,
      losses = 0,
      unknown = 0,
      missing = 0,
      human = 0,
      backup = 0,
      needed = 0;
    for (const r of rows) {
      totals[r.state]++;
      records += r.records.length;
      if (mode === "repeat") {
        wins += r.wins;
        losses += r.losses;
        unknown += r.unknown;
        missing += r.missing;
        needed += r.needed || 0;
      } else {
        human += Number(r.human);
        backup += Number(r.backup);
      }
    }
    return { rows, totals, records, wins, losses, unknown, missing, human, backup, needed, mode, k };
  }
  function report(view, items = view.rows) {
    const a =
      view.mode === "flow"
        ? [
            ["job_id", "outcome_class", "steps", "any_backup", "any_human", "path"],
            ...items.map((v) => [v.id, v.state, v.steps, +v.backup, +v.human, v.trace]),
          ]
        : [
            [
              "case_id",
              "required_of_3",
              "status",
              "passes",
              "fails",
              "unknown_results",
              "empty_slots",
              "passes_still_needed_if_open",
              "recorded",
            ],
            ...items.map((v) => [
              v.id,
              v.k,
              v.state,
              v.wins,
              v.losses,
              v.unknown,
              v.missing,
              v.needed ?? "",
              v.trace,
            ]),
          ];
    return (
      a
        .map((row) =>
          row
            .map((x) => {
              const s = String(x);
              if (/^[\s=+\-@]/u.test(s) || /[\r\n\t]/u.test(s)) throw new TypeError("unsafe cell");
              return '"' + s.replaceAll('"', '""') + '"';
            })
            .join(","),
        )
        .join("\r\n") + "\r\n"
    );
  }
  return { MAX_BYTES, MAX_ROWS, MAX_STEPS, ParseIssue, read, rate, route, evaluate, report };
})();
if (typeof module === "object" && module.exports) module.exports = Tries;
