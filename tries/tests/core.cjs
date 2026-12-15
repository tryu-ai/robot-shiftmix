"use strict";
const t = require("../src/core.js"),
  assert = require("node:assert/strict");
const fs = require("node:fs"),
  path = require("node:path");
const read = (f) => fs.readFileSync(path.join(__dirname, "..", f), "utf8");
const repeat = "case_id,record,result\n",
  flow = "job_id,step,route,result\n";
function catches(input, mode, code, line, other) {
  assert.throws(
    () => t.read(input, mode),
    (e) =>
      e instanceof t.ParseIssue &&
      e.code === code &&
      (line === undefined || e.line === line) &&
      (other === undefined || e.other === other),
  );
}
for (const [file, hist] of [
  ["repeat", [1, 3, 2]],
  ["flow", [5, 1, 1, 1, 1, 1]],
]) {
  const raw = read(file + ".csv"),
    gs = t.read(raw, file);
  const result = t.evaluate(gs, file);
  assert.deepEqual(Object.values(result.totals), hist);
  assert.equal(t.report(result).trim().split("\r\n").length, gs.length + 1);
  for (const sep of [",", ";", "\t"]) {
    const v = raw
      .trim()
      .split("\n")
      .map((s) =>
        s
          .split(",")
          .map((x) => '"' + x + '"')
          .join(sep),
      )
      .join("\r\n");
    assert.deepEqual(t.read("\uFEFF" + v, file), gs);
  }
  catches(raw, file === "flow" ? "repeat" : "flow", "header");
}
const a = t.evaluate(t.read(read("repeat.csv"), "repeat"), "repeat");
assert.deepEqual([a.records, a.wins, a.losses, a.unknown, a.missing, a.needed], [15, 9, 5, 1, 3, 3]);
assert.deepEqual(
  t
    .read("记录号\t结果\t设计编号\n2\t通过\tC_1\n0\t未知\tC_1\n1\t失败\tC_1", "repeat")[0]
    .records.map((x) => x.mark),
  ["U", "F", "P"],
);
assert.deepEqual(
  t.read("执行方,结果,步骤,工单\n人工,1,2,A5\n主方案,0,1,A5", "flow")[0].records.map((x) => x.mark),
  ["F", "P"],
);
const m = t.read("case,trial,outcome\nconstructor,00,true\nA2,0,F\nC3,0,?\n", "repeat");
assert.equal(t.rate(m[0], 1).state, "met");
assert.equal(t.rate(m[2], 2).state, "open");
const bad = [
  ["", "empty"],
  ["\ufeff" + repeat, "empty"],
  ["wrong,columns\n", "header", 1],
  ["result,trial,result\n", "header", 1],
  [repeat + "name,0,pass,extra", "columns", 2],
  [repeat + "=CMD,1,F", "id", 2],
  [repeat + "+1,1,F", "id", 2],
  [repeat + "@f,1,F", "id", 2],
  [repeat + "-1,1,F", "id", 2],
  [repeat + "<a>,1,P", "id", 2],
  [repeat + "a\u0000b,0,1", "line", 2],
  [repeat + 'x,"0,F', "quote", 2],
  [repeat + 'x,"0"bad,1', "quote", 2],
  [repeat + 'x,1,Pass"', "quote", 2],
  [repeat + "x,0,hello", "result", 2],
  [repeat + "X,0,F\nx,2,P", "case", 3, 2],
  [repeat + "x,01,1\nx,1,P", "duplicate", 3, 2],
  [repeat + "a,1,1\n\nb,1,P\na,1,F", "duplicate", 5, 2],
  [repeat + "a,1,1\na,2,1\na,3,1\na,4,1", "many", 5],
  [repeat + "x,0,", "result", 2],
  [repeat + "x,,1", "number", 2],
  [repeat + "x,+1,1", "number", 2],
  [repeat + "x,1e3,F", "number", 2],
  [repeat + "x,1.5,P", "number", 2],
  [repeat + "x,-1,1", "number", 2],
  [repeat + "x,1000000,1", "number", 2],
  [repeat + "x".repeat(520) + ",0,P", "line", 2],
  [repeat + 'B,0,P\nx,"a\nb",P', "quote", 3],
  ["a".repeat(1000001), "size"],
  ["测".repeat(340000), "size"],
  ["\n".repeat(12003), "rows"],
];
for (const [s, e, l, o] of bad) catches(s, "repeat", e, l, o);
for (const [s, e, l, o] of [
  ["J,1,backup,P", "entry", 2],
  ["J,0,primary,F", "step", 2],
  ["J,2,primary,F", "gap", 2],
  ["J,1,primary,P\nJ,2,primary,F", "end", 3, 2],
  ["J,1,primary,F\nJ,3,human,P", "gap", 3],
  ["J,2,primary,P\nJ,1,primary,?", "end", 2, 3],
  ["J,1,primary,F\nJ,1,human,P", "duplicate", 3, 2],
  ["J,1,robot,F", "route", 2],
  ["J,25,primary,F", "step", 2],
])
  catches(flow + s, "flow", e, l, o);
let decisions = 0;
function expand(prefix, alphabet, n) {
  if (!n) return [prefix];
  return alphabet.flatMap((code) => expand(prefix.concat(code), alphabet, n - 1));
}
// Enumerate every possible way to fill missing or unknown slots with pass or fail.
for (let count = 1; count <= 3; count++) {
  for (const history of expand([], ["P", "F", "U"], count)) {
    const [g] = t.read(
      repeat +
        history
          .map((s, i) => "Q," + (3 * i + 1) + "," + (s === "U" ? "?" : s))
          .reverse()
          .join("\n"),
      "repeat",
    );
    for (const k of [1, 2, 3]) {
      const fills = expand([], ["P", "F"], 3).filter((xs) =>
        history.every((m, i) => m === "U" || xs[i] === m),
      );
      const hits = fills.map((xs) => xs.filter((z) => z === "P").length >= k);
      const d = t.rate(g, k);
      assert.equal(d.state, hits.every(Boolean) ? "met" : hits.some(Boolean) ? "open" : "ruled_out");
      if (d.state === "open") {
        assert.ok(d.needed > 0 && d.needed <= d.unknown + d.missing);
        assert.equal(d.needed, k - d.wins);
      } else assert.equal(d.needed, null);
      decisions++;
    }
  }
}
let paths = 0;
for (let n = 1; n <= 6; n++) {
  for (const tail of expand([], ["primary", "backup", "human"], n - 1)) {
    const stages = ["primary", ...tail];
    for (const end of ["P", "F", "?"]) {
      const input = stages
        .map((r, i) => ["J", i + 1, r, i === n - 1 ? end : "F"].join(","))
        .reverse()
        .join("\n");
      const stats = t.evaluate(t.read(flow + input, "flow"), "flow");
      let state = n === 1 ? "first" : "retry";
      if (tail.includes("backup")) state = "backup";
      if (tail.includes("human")) state = "human";
      if (end === "?") state = "pending";
      if (end === "F") state = "no_pass";
      assert.equal(stats.totals[state], 1);
      assert.equal(
        Object.values(stats.totals).reduce((x, y) => x + y),
        1,
      );
      assert.equal(stats.human, Number(tail.includes("human")));
      assert.equal(stats.backup, Number(tail.includes("backup")));
      paths++;
    }
  }
}
const large = Array.from({ length: 12000 }, (_, i) => "T" + i + ",0,P").join("\n");
assert.equal(t.read(repeat + large, "repeat").length, 12000);
catches(repeat + large + "\nA,1,F", "repeat", "rows");
assert.throws(() => t.report(a, [{ ...a.rows[0], id: "=1" }]), /unsafe/);
assert.throws(() => t.rate(m[0], 0));
console.log(
  decisions,
  "repeat rules,",
  paths,
  "ordered paths,",
  bad.length + 9,
  "malformed inputs and 12,000 rows OK",
);
