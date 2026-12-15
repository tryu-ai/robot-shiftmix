// SPDX-License-Identifier: Apache-2.0
"use strict";
const assert = require("node:assert/strict"),
  fs = require("node:fs"),
  path = require("node:path"),
  os = require("node:os");
const { spawnSync } = require("node:child_process");
const P = require("../src/pair.js");
const simple = (success, seed = 0, episode_ix = 0, id = null) => ({
  success,
  seed,
  episode_ix,
  metrics: { init_state_id: id },
});
const task = (records, id = 0, group = "run") => ({
  task_group: group,
  task_id: id,
  metrics: { per_episode: records },
});
const old = (wins, id = 0) => ({ task_group: "run", task_id: id, metrics: { successes: wins } });
const report = (...tasks) => ({ per_task: tasks });
const parse = (d) => P.parse(typeof d === "string" ? d : JSON.stringify(d));
const from = (...rows) => parse(report(...rows));
const expect = (obj, code) =>
  assert.throws(
    () => parse(obj),
    (e) => e.code === code,
  );
const log = report(task([simple(true)]));
const raw = JSON.stringify(log);
const ep = log.per_task[0].metrics.per_episode[0];
assert.equal(parse("\uFEFF" + raw).hits, 1);
assert.equal(parse(raw.replace('"task_id":0', '"task_id":0.0')).n, 1);
for (const fmt of [null, [], {}, 3, "null"]) {
  expect(fmt, "layout");
}
for (const bad of ["{", "[1,2", '{"bad":NaN}', "\uFEFF\uFEFF{}"]) expect(bad, "json");
for (const bad of [
  '{"a":2,"\\u0061":1}',
  raw.replace('"seed":0', '"seed":0,"seed":13'),
  raw.replace('"success":true', '"success":true,"succe\\u0073s":true'),
])
  expect(bad, "duplicate");
for (const bad of [
  "1.0000000000000000001",
  "-0",
  "-1",
  "2.7",
  "1e2",
  '"123"',
  "true",
  "4294967296",
  "9007199254740992",
])
  expect(raw.replace('"seed":0', '"seed":' + bad), "id");
assert.equal(parse(raw.replace('"seed":0', '"seed":4294967295')).seeded, 1);
const free = { a: '"/"\\:seed', b: { k: '\\u0426["]' } };
assert.equal(parse({ ...free, ...log }).tasks.size, 1);
expect(report(task([])), "empty");
expect(report(old([])), "empty");
expect(report(old([1])), "label");
expect(report(task([{ success: 1 }])), "label");
expect(report(task([{ ...ep, task_id: 2 }])), "task");
expect(report(task([{ ...ep, task_group: "X" }])), "task");
expect(report(task([{ ...ep, episode_index: 1 }])), "id");
expect(report(task([{ ...ep, metrics: [] }])), "layout");
for (const s of ["-1", "@user", "=x", " x", "a,b", "a\t", "foo\n", "a".repeat(97), "#", "__proto__", ""])
  expect(report(task([ep], 0, s)), "task");
expect(report(task([ep], -1)), "id");
expect(report(task([ep], "11")), "task");
expect(report(task([ep]), task([ep])), "sameTask");
expect({ ...log, per_episode: [ep] }, "layout");
expect({ ...log, per_group: { other: {} } }, "totals");
expect({ ...log, overall: { pc_success: 90 } }, "totals");
expect({ ...log, overall: { n_episodes: 0 } }, "totals");
expect({ ...log, overall: { n_success: 0 } }, "totals");
expect(report({ ...task([ep]), n_success: 0 }), "totals");
expect(report({ ...task([ep]), metrics: { per_episode: [ep], successes: [false] } }), "conflict");
expect(
  report({ ...task([ep]), metrics: { per_episode: [ep], aggregated: { n_episodes: 2 } } }),
  "totals",
);
assert.equal(parse({ ...report(old([false, false, true])), overall: { pc_success: 33.33 } }).hits, 1);
expect({ ...report(old([false, false, true])), overall: { pc_success: 33.34 } }, "totals");
expect({ per_task: [] }, "size");
expect(report(...Array.from({ length: 2049 }, (_, i) => old([false], i))), "size");
expect(report(old(Array(50001).fill(true))), "layout");
expect(report(old(Array(26000).fill(true)), old(Array(26000).fill(true), 1)), "size");
expect("[ ".repeat(49) + "0" + "]".repeat(49), "size");
expect("a".repeat(P.MAX + 1), "size");
expect("\u4e2d".repeat(Math.floor(P.MAX / 3) + 1), "size");
expect('{"a":0,"per_task":[],"c":1}', "size");
const misc = {
  task: "foo",
  per_task: { 2: { task_id: 2, per_episode: [{ task_id: 2, ...ep }] } },
  per_episode: [{ task_id: 2, ...ep }],
};
assert.equal(parse(misc).hits, 1);
expect({ ...misc, per_episode: [{ task_id: 2, ...ep, success: false }] }, "conflict");
expect({ ...misc, per_episode: [] }, "conflict");
expect({ ...misc, task_group: "foo", overall: {} }, "layout");
const q = from(task([ep]));
assert.throws(() => P.join(q, q, "__proto__"), { code: "rule" });
assert.throws(() => P.csv(P.join(q, q)), { code: "detail" });
assert.equal(P.join(q, q, "state").total.lost, null);
const a = from(
  task([
    simple(true, 1, 1, 3),
    simple(false, 2, 2),
    simple(true, null, 3),
    simple(true, 4, 4),
    simple(false, 4, 4),
  ]),
  task([ep], 9),
);
const b = from(
  task([
    simple(false, 4, 4),
    simple(false, 1, 1, 7),
    simple(true, 5, 5),
    simple(true, 6, 6),
    simple(true, null, 3),
  ]),
  task([ep], 3),
);
const mixed = P.join(a, b, "both", true),
  v = mixed.total;
assert.deepEqual(
  [v.a, v.b, v.paired, v.lost, v.gained, v.conflicts, v.unconfirmedState],
  [6, 6, 1, 1, 0, 1, 0],
);
assert.deepEqual(
  [v.missingA, v.duplicateA, v.otherA, v.absentA, v.missingB, v.duplicateB, v.otherB, v.absentB],
  [1, 2, 1, 1, 1, 1, 2, 1],
);
assert.equal(mixed.table.find((r) => r.id === 9).lost, null);
assert.equal(mixed.items.length, 11);
assert.equal(P.csv(mixed).trim().split("\n").length, 12);
assert.ok(P.csv(mixed).includes(",lost,state,1,1,3,1,1,1,7,0"));
assert.equal(P.join(a, b, "slot").total.paired, 2);
assert.equal(P.join(a, b, "state").total.paired, 0);
assert.equal(P.join(a, b).bounds, null);
assert.equal(P.join(from(old([true])), from(old([true, true]))).bounds, null);
assert.equal(P.join(from(old([false])), from(old([false], 7))).bounds, null);
assert.equal(P.join(q, from(old([false]))).bounds, null);
const masks = (n) =>
  Array.from({ length: 1 << n }, (_, v) => Array.from({ length: n }, (_, i) => Boolean(v & (1 << i))));
let tests = 0;
for (let n = 1; n <= 8; n++) {
  const arrays = masks(n),
    all = Array.from({ length: n + 1 }, (_, h) =>
      arrays.filter((arr) => arr.filter(Boolean).length === h),
    );
  for (let h1 = 0; h1 <= n; h1++)
    for (let h2 = 0; h2 <= n; h2++) {
      const x = all[h1][0],
        y = all[h2][0];
      const { bounds: c, total: d } = P.join(from(old(x)), from(old(y)));
      const losses = all[h2].map((rows) => x.filter((k, i) => k && !rows[i]).length),
        gains = all[h2].map((rows) => x.filter((k, i) => !k && rows[i]).length);
      assert.equal(c.minLost, Math.min(...losses));
      assert.equal(c.maxLost, Math.max(...losses));
      assert.equal(c.minGained, Math.min(...gains));
      assert.equal(c.maxGained, Math.max(...gains));
      assert.equal(d.lost, null);
      assert.equal(d.paired, 0);
      tests++;
    }
}
// Independent brute-force matcher. No join code shared, no commitment to record order.
let rng = 781028;
const random = (n) => (rng = (Math.imul(1664525, rng) + 1013904223) >>> 0) % n;
const id = () => (random(8) ? random(6) : null);
function generate() {
  return Array.from({ length: 1 + random(21) }, () => simple(random(7) > 2, id(), id(), id()));
}
const ids = (r) => ({ seed: r.seed, slot: r.episode_ix, state: r.metrics.init_state_id });
for (let run = 0; run < 500; run++) {
  const left = generate(),
    right = generate();
  const l = from(task(left)),
    r = from(task(right));
  for (const [k, names] of Object.entries(P.RULES)) {
    const same = (x, y) => names.every((n) => ids(x)[n] !== null && ids(x)[n] === ids(y)[n]);
    const matched = [];
    for (const x of left) {
      const s = right.filter((y) => same(x, y));
      if (s.length === 1 && left.filter((y) => same(x, y)).length === 1) matched.push([x, s[0]]);
    }
    const result = P.join(l, r, k, true),
      t = result.total;
    const inv = P.join(r, l, k);
    assert.equal(t.paired, matched.length);
    assert.equal(t.paired, inv.total.paired);
    assert.equal(t.gained, inv.total.lost);
    assert.equal(t.lost, inv.total.gained);
    assert.equal(t.conflicts, inv.total.conflicts);
    assert.equal(result.items.length, l.n + r.n - t.paired);
    for (const [key, one, two] of [
      ["kept", true, true],
      ["lost", true, false],
      ["gained", false, true],
      ["missed", false, false],
    ]) {
      assert.equal(
        t[key],
        matched.length
          ? matched.filter(([x, y]) => x.success === one && y.success === two).length
          : null,
      );
    }
  }
}
const folder = fs.mkdtempSync(path.join(os.tmpdir(), "trial-pairs-"));
try {
  const one = path.join(folder, "input.json"),
    two = path.join(folder, "trial.json");
  const run = (...args) =>
    spawnSync(process.execPath, [path.join(__dirname, "../compare.cjs"), ...args], { encoding: "utf8" });
  fs.writeFileSync(one, raw);
  fs.writeFileSync(two, raw);
  assert.equal(run(one, two, "--require-full").status, 0);
  assert.equal(run(one, two, "--require-full", "--by", "state").status, 3);
  assert.equal(run(one, two, "--by", "invalid").status, 2);
  assert.equal(run(one, two, "--csv", "--aggregate").status, 2);
  assert.ok(!run(one, two, "--aggregate").stdout.includes('"run"'));
  assert.equal(run(one, two, "--csv").stdout.split("\n").length, 3);
  fs.writeFileSync(one, '{"name":"PRIVATE"');
  const bad = run(one, two);
  assert.equal(bad.status, 2);
  assert.ok(!bad.stderr.includes("PRIVATE"));
  assert.equal(bad.stdout, "");
} finally {
  fs.rmSync(folder, { recursive: true });
}
console.log(
  "OK · " + tests + " exhaustive bound cases, 2,000 random matches and reversals, parser, CSV and CLI.",
);
