// SPDX-License-Identifier: Apache-2.0
"use strict";
const { test } = require("node:test");
const a = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");
const H = require("../src/clock.js");

const here = (name) => path.join(__dirname, "..", name);
const read = (name) => fs.readFileSync(here(name), "utf8");
const sample = read("example.csv"),
  comparison = read("comparison.csv");
const groups = H.parse(comparison);
const byName = Object.fromEntries(groups.map((g) => [g.name, g]));
const full = JSON.parse(read("study/sweep.json")).common;
const csv = (lines) => H.parse(H.HEADER + "\n" + lines);
const deltas = (a, b) => H.reversals(a, b).map((t) => [t.from, t.to]);
const get = (g, deadline) => H.totals(g, deadline).events.map((x) => x.yes);

test("matches the independent all-second sweep of all 15 complete pairs", () => {
  a.equal(groups.length, 8);
  a.equal(groups.flatMap((g) => g.rows).filter((r) => r.ok !== null).length, 37);
  a.equal(groups.flatMap((g) => g.rows).filter((r) => r.times.every((x) => x !== null)).length, 30);
  const entries = Object.entries(full.reversals);
  a.equal(entries.length, 15);
  for (const [key, want] of entries) {
    const [x, y] = key.split("-").map((n) => byName[n]);
    a.deepEqual(deltas(x, y), want);
    a.deepEqual(deltas(y, x), want);
  }
  a.deepEqual(deltas(...groups), [[591, 614]]);
  for (const [name, want] of Object.entries(full.cutoff_600s)) a.deepEqual(get(byName[name], 600), want);
  a.deepEqual(get(groups[0], 590), [4, 4, 3]);
  a.deepEqual(get(groups[0], 600), [5, 4, 3]);
  a.deepEqual(get(groups[0], 615), [5, 4, 4]);
  a.deepEqual(get(groups[0], 660), [5, 5, 5]);
  a.deepEqual(get(groups[1], 660), [4, 4, 4]);
  a.deepEqual(H.parse(sample), groups.slice(0, 2));
});

test("bounds inadequate reports and missing slots separately", () => {
  const left = H.totals(byName.C6, 600),
    right = H.totals(byName.C8, 600);
  a.equal(left.n, 5);
  a.deepEqual(left.final, { yes: 3, maybe: 1 });
  a.deepEqual(
    left.events.map((x) => [x.yes, x.maybe]),
    [
      [0, 4],
      [0, 4],
      [0, 1],
    ],
  );
  a.deepEqual(
    right.events.map((x) => [x.yes, x.maybe]),
    [
      [0, 2],
      [0, 2],
      [0, 2],
    ],
  );
  a.deepEqual(H.signs(left, right), [null, null, null]);
  a.deepEqual(H.signs(H.totals(groups[0], 600), left), [1, null, 1]);
  a.deepEqual(right.missing, [5, 5, 2]);
});

test("inclusive microseconds, exact zero, never convert failure into a hit", () => {
  const [g] = csv("G,1,0.000000,2,2.000001\nG,0,,,\nG,?,3,4,5\nG,1,?,?,?\nG,1,604800,604800,604800");
  a.deepEqual(get(g, 0), [1, 0, 0]);
  a.deepEqual(get(g, 2), [1, 1, 0]);
  a.deepEqual(get(g, 3), [1, 1, 1]);
  a.deepEqual(get(g, H.MAX), [2, 2, 2]);
  a.deepEqual(
    H.totals(g, 3).events.map((x) => x.maybe),
    [2, 1, 1],
  );
  a.equal(H.max(g), H.MAX);
  a.equal(H.ranges(g, g).at(-1).to, H.MAX);
  for (const d of [-1, 604801, 0.001, "1", NaN, undefined])
    a.throws(() => H.totals(g, d), { code: "deadline" });
});

test("rates with different denominators, boundary sharing and a longer reversal", () => {
  const [x, y] = csv("G,1,1,2,3\nG,0,1,2,3\nB,1,0,3,3\nB,0,0,4,6\nB,0,0,4,5");
  a.deepEqual(H.signs(...[x, y].map((g) => H.totals(g, 3))), [1, 1, 1]);
  a.deepEqual(H.signs(...[x, y].map((g) => H.totals(g, 0))), [-1, 0, 0]);
  a.equal(H.compare({ yes: 1, maybe: 0 }, 2, { yes: 3, maybe: 0 }, 6), 0);
  a.equal(H.compare({ yes: 1, maybe: 1 }, 2, { yes: 3, maybe: 0 }, 6), null);
  const [u, v] = csv("G,1,0,1,5\nG,1,0,3,5\nB,1,0,0,0\nB,1,6,6,6");
  a.deepEqual(deltas(u, v), [[0, 4]]);
  a.equal(H.ranges(u, v).filter((r) => r.reversal).length, 3);
});

test("UTF-8 BOM, CRLF, spreadsheet tabs, trailing missing columns and inert names", () => {
  a.deepEqual(
    H.parse("\ufeff" + sample.replaceAll(",", "\t").replaceAll("\n", "\r\n")),
    H.parse(sample),
  );
  a.deepEqual(H.parse(H.HEADER.replaceAll(",", "\t") + "\n试验 1\t1\t0\t\t")[0].rows[0], {
    ok: 1,
    times: [0, null, null],
  });
  a.equal(csv("constructor,0,0,0,0\ntoString,0,0,0,0").length, 2);
  a.deepEqual(csv("组,?, , ,\r\n组,0,0,0,0")[0].rows[0].times, [null, null, null]);
});

test("reject invalid records, preserve line number but never echo supplied data", () => {
  for (const [row, err] of [
    ["G,1,2,?,1", "order"],
    ["G,1,2,1,5", "order"],
    ["G,1,2,3,1", "order"],
    ["G,1,1,1,NaN", "time"],
    ["G,1,1e2,2,3", "time"],
    ["G,1,0.1234567,1,2", "time"],
    ["G,1,0,0,604800.000001", "time"],
    ["G,1,-1,0,0", "time"],
    ["G,1,00,1,2", "time"],
    ["G,,0,0,0", "outcome"],
    ["G,yes,0,0,0", "outcome"],
    ["=ID,1,1,1,1", "name"],
    ["+name,0,1,2,3", "name"],
    ['"G",0,0,0,0', "name"],
    ["X<id>,0,0,0,0", "name"],
    ["G\u202e,1,1,1,1", "name"],
    ["x".repeat(41) + ",1,0,0,0", "name"],
    ["G,1,1,2", "columns"],
    ["G,1,2,3,4,5", "columns"],
    ["\nG,1,2,3,4", "columns"],
  ]) {
    a.throws(() => csv(row), { code: err, line: 2, message: err });
  }
  a.throws(() => H.parse(H.HEADER), { code: "empty" });
  a.throws(() => H.parse(H.HEADER.replace(",", "\t") + "\nG,0,0,0,0"), { code: "header" });
  a.throws(() => csv(Array.from({ length: 33 }, (_, i) => i + ",1,1,1,1").join("\n")), {
    code: "groups",
  });
  a.throws(() => csv("A,1,0,0,0\n".repeat(20001)), { code: "rows" });
  a.throws(() => csv("参".repeat(699051)), { code: "size" });
});

test("deterministic random cells against independent per-second bounds", () => {
  let seed = 9;
  function n(mod) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return (seed >>> 8) % mod;
  }
  const make = () => ({
    rows: Array.from({ length: n(9) + 1 }, () => ({
      ok: [0, 1, 1, null][n(4)],
      times: Array.from({ length: 3 }, () => n(20) * 1e6 + n(2))
        .sort((a, b) => a - b)
        .map((t) => (n(5) ? t : null)),
    })),
  });
  function bound(g, k, d) {
    let hi = 0,
      lo = 0;
    for (const { times, ok } of g.rows) {
      if (ok === 0) continue;
      const t = times[k];
      if (t !== null && t > 1e6 * d) continue;
      hi++;
      if (t !== null && ok === 1) lo++;
    }
    return [lo / g.rows.length, hi / g.rows.length];
  }
  for (let i = 0; i < 250; i++) {
    const x = make(),
      y = make();
    const stages = H.ranges(x, y);
    const reverse = H.reversals(x, y);
    a.equal(stages[0].from, 0);
    a.equal(stages.at(-1).to, H.MAX);
    for (let j = 1; j < stages.length; j++) a.equal(stages[j - 1].to + 1, stages[j].from);
    for (const d of [...Array(22).keys(), H.MAX]) {
      const want = [0, 1, 2].map((k) => {
        const [xl, xh] = bound(x, k, d),
          [yl, yh] = bound(y, k, d);
        return xl > yh ? 1 : xh < yl ? -1 : xl === xh && yl === yh ? 0 : null;
      });
      const at = (r) => r.from <= d && d <= r.to;
      a.deepEqual(stages.find(at).signs, want);
      a.deepEqual(H.signs(H.totals(x, d), H.totals(y, d)), want);
      a.equal(reverse.some(at), want.includes(1) && want.includes(-1));
    }
  }
});

test("20,000 rows, 60,000 event transitions and all seconds after the last one", () => {
  const [g, h] = csv(
    Array.from({ length: 20000 }, (_, i) =>
      [i % 2 ? "B" : "A", 1, i * 3, i * 3 + 1, i * 3 + 2].join(","),
    ).join("\n"),
  );
  const states = H.ranges(g, h);
  a.deepEqual(states.at(-1), { from: 59999, to: H.MAX, signs: [0, 0, 0], reversal: false });
  a.equal(H.totals(g, H.MAX).final.yes, 10000);
});

test("command-line report includes only positions and aggregate fields", () => {
  const run = (...args) =>
    spawnSync(process.execPath, [here("check.cjs"), ...args], { encoding: "utf8" });
  const good = run("600", here("example.csv"));
  a.equal(good.status, 0);
  a.deepEqual(JSON.parse(good.stdout), H.summary(groups.slice(0, 2), 600));
  a.doesNotMatch(good.stdout, /C[12]|example\.csv|535\.31/);
  const all = run("600", here("comparison.csv"));
  a.equal(JSON.parse(all.stdout).groups.length, 8);
  a.equal(JSON.parse(all.stdout).rate_comparison, undefined);
  for (const args of [
    [],
    ["1.9", here("example.csv")],
    ["600", here("private-example")],
    ["999999", here("example.csv")],
    ["30", here("src")],
    ["30", here("check.cjs")],
  ]) {
    const bad = run(...args);
    a.equal(bad.status, 2);
    a.equal(bad.stdout, "");
    a.doesNotMatch(bad.stderr, /private-example|example\.csv|Users|home\//);
  }
});

test("late or missing trials can be isolated without changing the totals", () => {
  const s = H.totals(groups[0], 600);
  a.equal(s.split, 2);
  a.equal(s.open, 0);
  a.deepEqual(
    groups[0].rows.map((x) => H.flags(x, 600)),
    [0, 1, 0, 1, 0],
  );
  const rows = csv("G,1,1,?,3\nG,?,3,3,3\nG,1,1,1,?\nG,0,?,?,?")[0];
  a.deepEqual(
    rows.rows.map((x) => H.flags(x, 2)),
    [3, 0, 2, 0],
  );
  a.equal(H.totals(rows, 2).open, 2);
  a.throws(() => csv("\n".repeat(1000000) + "A,1,1,1,1"), { code: "rows" });
  a.throws(() => csv(",".repeat(1500000)), { code: "columns" });
});

test("a common mix changes one of six observed pair orders to the opposite direction", () => {
  const armSample = H.parse(read("arm-example.csv"));
  const a600 = H.summary(armSample, 600);
  a.deepEqual(a600.rate_comparison, [1, 0, -1]);
  a.equal(a600.common_mix.comparison, 1);
  a.deepEqual(a600.common_mix.rate_bounds, [
    [2 / 3, 2 / 3],
    [0.5, 0.5],
  ]);
  a.equal(H.summary(armSample, 600, 100).common_mix.comparison, 0);
  for (let i = 0; i < 100; i++) a.equal(H.summary(armSample, 600, i).common_mix.comparison, 1);
  const rows = read("study/reports.csv").trim().split("\n").slice(1);
  const copy = structuredClone(byName);
  for (const line of rows) {
    const [cell, trial, arm] = line.split(",");
    copy[cell].rows[Number(trial) - 1].stratum = arm;
  }
  const refs = JSON.parse(read("study/arms.json")).observed_then_equally_weighted;
  a.equal(Object.keys(refs).length, 6);
  for (const [pair, orders] of Object.entries(refs)) {
    const summary = H.summary(
      pair.split("-").map((n) => copy[n]),
      600,
    );
    a.deepEqual([summary.rate_comparison[2], summary.common_mix.comparison], orders);
  }
  a.equal(H.summary([copy.C4, copy.C7], 600).common_mix, undefined);
  a.equal(H.summary([copy.C1, copy.C6], 600).common_mix, undefined);
  const missing = H.summary([copy.C1, copy.C4], 600).common_mix;
  a.equal(missing.supported, false);
  a.equal(missing.comparison, undefined);
  a.deepEqual(missing.parts[1][1], { yes: 0, n: 0, maybe: 0 });
  a.throws(() => H.standardize(armSample, 600, 101), { code: "share" });
});

test("anonymous categories, disjoint support, partial labels and unequal denominators", () => {
  const parse = (v) => H.parse(H.STRATIFIED + "\n" + v);
  const s = parse(
    "Red,1,0,0,1,ZoneX\nRed,?,0,0,1,ZoneY\nBlue,1,0,0,1,ZoneX\nBlue,0,?,?,?,ZoneY\nBlue,0,?,?,?,ZoneY",
  );
  const report = H.summary(s, 1);
  a.equal(report.common_mix.comparison, null);
  a.deepEqual(report.common_mix.rate_bounds, [
    [0.5, 1],
    [0.5, 0.5],
  ]);
  a.equal(H.summary(s, 1, 100).common_mix.comparison, 0);
  a.doesNotMatch(JSON.stringify(report), /Zone|Red|Blue/);
  const three = parse(
    "x,1,,,3,west\nx,1,,,3,east\nx,0,,,3,north\ny,1,,,3,west\ny,1,,,3,east\ny,0,,,3,north",
  );
  a.deepEqual(H.summary(three, 3, 100).common_mix.weights, [1, 1, 1]);
  a.equal(H.summary(three, 3).common_mix.comparison, 0);
  a.throws(() => parse("A,1,1,2,3,"), { code: "stratum" });
  a.throws(() => parse("A,1,1,2,3,=X"), { code: "stratum" });
  a.throws(() => parse(Array.from({ length: 9 }, (_, i) => "A,1,1,1,1," + i).join("\n")), {
    code: "strata",
  });
  const big = parse(
    ["A", "B"]
      .flatMap((k) =>
        Array.from({ length: 8 }, (_, i) =>
          Array.from({ length: 1250 }, (_, j) => [k, (j + i) % 2, 0, 0, 1, i].join(",")).join("\n"),
        ),
      )
      .join("\n"),
  );
  a.equal(H.summary(big, 1).common_mix.comparison, 0);
  big[0].rows[0].ok = 1;
  a.equal(H.summary(big, 1).common_mix.comparison, 1);
});
