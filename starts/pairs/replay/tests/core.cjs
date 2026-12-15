// SPDX-License-Identifier: Apache-2.0
"use strict";
const assert = require("node:assert/strict"),
  R = require("../src/replay.js");
const path = require("node:path"),
  fs = require("node:fs");
const root = path.join(__dirname, "..");
const trial = (slot, seed, win, state) => ({
  episode_ix: slot,
  seed,
  success: win,
  metrics: { init_state_id: state },
});
const task = (group, id, outcomes, extra = {}) => ({
  task_group: group,
  task_id: id,
  metrics: {
    successes: outcomes,
    video_paths: outcomes.map((_, k) => "videos/" + group + "_" + id + "/eval_episode_" + k + ".mp4"),
    ...extra,
  },
});
const scene = () => ({ per_task: [task("abc", 3, [false, true]), task("abc", 1, [true, false])] });
const prep = (o) => R.prepare(JSON.stringify(o));
function file(webkitRelativePath, size = 1) {
  return { webkitRelativePath, size };
}
function fails(f, key) {
  assert.throws(f, (e) => e.code === key, key);
}
const raw = scene(),
  base = file("run/eval_info.json", 24);
let one = prep(raw);
const paths = one.all.map((r) => r.name);
let dir = R.folder([
  base,
  ...paths.map((s) => file("run/" + s)),
  file("run/extra/videos/abc_3/eval_episode_0.mp4"),
  file("run/predictions/pred_episode_0.mp4"),
]);
R.bind(one, dir.files);
assert.deepEqual(R.census(one), { entries: 4, refs: 4, found: 4, repeated: 4, unlisted: 0 });
assert.equal(one.all[0].name, "videos/abc_3/eval_episode_0.mp4");
assert.equal(one.all[2].name, "videos/abc_1/eval_episode_0.mp4");
assert.equal(R.review(one).counts.fail, 2);
const first = R.select(R.review(one).rows, "fail");
assert.deepEqual(
  first.map((x) => x.left.index),
  [0, 1],
);
assert(R.tsv(first).includes("abc_1/eval_episode_1.mp4"));
assert.equal(R.select(R.review(one).rows, "incomplete").length, 0);
const old = R.review(one, one);
assert.equal(old.counts.alone, 8);
assert.equal(old.pairs.lost, null);
assert.equal(old.bounds.maxLost, 2);
fails(() => R.folder([]), "folderSize");
fails(() => R.folder({ length: R.MAX_FILES + 1 }), "folderSize");
fails(() => R.folder([file("eval_info.json")]), "directory");
fails(() => R.folder([base, base]), "duplicateFile");
fails(() => R.folder([base, file("run/" + paths[1]), file("run/" + paths[1])]), "duplicateFile");
fails(() => R.folder([file("run/nested/eval_info.json")]), "rootReport");
fails(() => R.folder([base, file("two/" + paths[1])]), "directory");
let safe = scene();
safe.per_task[0].metrics.video_paths = ["old\\train\\videos\\abc_3\\eval_episode_0.mp4"];
safe.per_task[1].metrics.video_paths = [
  "outputs/group/videos/abc_1/eval_episode_0.mp4",
  "videos/abc_1/pred_episode_1.mp4",
  "bonus.mp4",
];
let b = prep(safe);
R.bind(b, dir.files);
assert.deepEqual(
  b.all.map((r) => r.availability),
  ["found", "absent", "found", "mismatch"],
);
assert.equal(b.overhang, 1);
assert(!R.tsv(R.review(b).rows).includes("old"));
for (const invalid of [
  "eval_episode_0.mp4",
  "videos/abc_1/eval_episode_0.mp4",
  "videos/abc_3/eval_episode_1.mp4",
  "videos/abc_3/../eval_episode_0.mp4",
  "videos/abc_3/eval_episode_0.mp4?a",
  "videos/abc_3/eval_episode_0.mp4\n",
  42,
  ["videos/abc_3/eval_episode_0.mp4"],
]) {
  const obj = scene();
  obj.per_task[0].metrics.video_paths[0] = invalid;
  assert.equal(R.bind(prep(obj), dir.files).all[0].availability, "mismatch");
}
let foreign = scene();
foreign.per_task[0].metrics.video_paths[0] = "https://example.invalid/ignored/" + paths[0];
// Only the new local root can supply a file. The original prefix is discarded.
assert.equal(prep(foreign).all[0].name, paths[0]);
assert(!R.tsv(R.review(prep(foreign)).rows).includes("example.invalid"));
let mess = scene();
mess.per_task[0].metrics.video_paths = 3;
fails(() => prep(mess), "references");
mess = scene();
mess.per_task[0].metrics.successes[0] = "false";
fails(() => prep(mess), "label");
fails(() => R.prepare('{"per_task":[], "per_\\u0074ask":[]}'), "duplicate");
mess = scene();
mess.per_task[0].task_group = "=cmd";
fails(() => prep(mess), "task");
mess = scene();
mess.per_task[0].task_group = "a/b";
assert.equal(prep(mess).all[0].availability, "mismatch");
const empty = R.folder([base, file("run/" + paths[0], 0), file("run/" + paths[1], R.MAX_VIDEO + 1)]);
R.bind(one, empty.files);
assert.deepEqual(
  one.all.map((r) => r.availability),
  ["empty", "large", "missing", "missing"],
);
assert.equal(R.select(R.review(one).rows, "incomplete").length, 4);
function detailed(y, seeds = [5, 6, 7, 8], states = [0, 1, 2, 3]) {
  return {
    per_task: [task("q", 0, y, { per_episode: y.map((ok, i) => trial(i, seeds[i], ok, states[i])) })],
  };
}
const A = detailed([true, false, true, false]),
  B = detailed([false, true, true, false]);
const x = R.review(prep(A), prep(B));
assert.deepEqual(x.counts, { lost: 1, gained: 1, kept: 1, missed: 1 });
assert.equal(R.select(x.rows, "change").length, 2);
assert.equal(R.select(x.rows, "issues").length, 3);
assert.equal(R.select(x.rows, "single").length, 0);
assert.equal(R.select(x.rows, "lost")[0].left.slot, 0);
assert.equal(R.tsv(x.rows).trimEnd().split("\n").length, 9);
const S = detailed([false, true, true, false], [5, 6, 7, 8], [1, 1, 2, 3]);
const bad = R.review(prep(A), prep(S));
assert.equal(bad.conflicts, 1);
assert.equal(bad.counts.conflict, 2);
assert.equal(bad.counts.lost, undefined);
const mismatch = R.review(prep(A), prep(detailed([false, true, true, false], [0, 1, 2, 3])));
assert.equal(mismatch.rows.length, 8);
assert(mismatch.rows.every((r) => r.status === "alone"));
const d = detailed([true, false, true, false]);
const ep = d.per_task[0].metrics.per_episode;
ep[0].seed = 6;
ep[0].episode_ix = 1;
const over = prep(d);
assert.equal(over.all[0].availability, "mismatch");
const mix = R.review(over, prep(B));
assert.equal(mix.counts.alone, 4);
assert.equal(mix.rows.filter((r) => r.why === "duplicate").length, 3);
for (const row of mix.rows)
  if (row.left && row.right)
    assert.deepEqual([row.left.seed, row.left.slot], [row.right.seed, row.right.slot]);
const record = { report: "a".repeat(64), entry: 1, video: "b".repeat(64), label: "check", time: 220 };
const restore = (marks) => R.readMarks(JSON.stringify({ schema: "trial-pairs/replay/1", marks }));
assert.equal(restore([record]).size, 1);
assert.equal(restore([record, { ...record, video: "c".repeat(64) }]).size, 2);
for (const items of [
  [record, record],
  [{ ...record, time: -1 }],
  [{ ...record, time: 1.25 }],
  [{ ...record, entry: 50000 }],
  [{ ...record, label: "other" }],
  [{ ...record, video: "." }],
  [null],
])
  fails(() => restore(items), "markFormat");
const fixture = JSON.parse(fs.readFileSync(path.join(root, "study/collision.json")));
assert.equal(fixture.episode_1.length, 10);
assert.equal(fixture.episode_1.filter(Boolean).length, 4);
console.log(
  "Replay matching, path isolation, repeated names, metadata, statuses, conflicts, TSV and mark keys passed.",
);
