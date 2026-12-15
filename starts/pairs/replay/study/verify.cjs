// SPDX-License-Identifier: Apache-2.0
// Offline cross-check of aggregates and optional pinned fixtures. No network.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const R = require("../src/replay.js");
const load = (p) => fs.readFileSync(path.join(__dirname, p), "utf8");
const survey = load("../../study/survey.csv")
  .trim()
  .split("\n")
  .slice(1)
  .map((s) => s.split(","));
const matrix = load("slots.csv")
  .trim()
  .split("\n")
  .slice(1)
  .map((s) => s.split(",").map(Number));
const total = (i) => matrix.reduce((s, r) => s + r[i], 0);
assert.equal(matrix.length, 87);
assert.equal(survey.length, 89);
for (const [i, row] of matrix.entries()) {
  const [id, repo, n, refs, dup, groups, mixed, fail, found, hasFail, refFail, dupFail] = row;
  assert.equal(id, i + 1);
  assert.equal(row.length, 12);
  assert(row.every((v) => Number.isInteger(v) && v >= 0));
  assert(dupFail >= fail && dupFail <= dup && dupFail <= refFail && dupFail - fail <= dup - mixed);
  assert.equal(survey[i][9], "per_task");
  assert.equal(+survey[i][2], repo);
  assert.equal(+survey[i][4], n);
  assert(
    n >= refs &&
      refs >= dup &&
      dup >= mixed &&
      mixed >= 2 * groups &&
      fail >= groups &&
      fail <= mixed - groups,
  );
  assert(refs >= found && found >= hasFail && refFail >= hasFail && refFail >= fail && refFail <= refs);
}
assert.deepEqual(
  [2, 3, 4, 5, 6, 7, 8, 9, 10, 11].map(total),
  [3398, 3141, 2963, 306, 2628, 1061, 113, 60, 1291, 1165],
);
assert.equal(
  survey.slice(87).reduce((n, r) => n + Number(r[4]), 0),
  20,
);
for (const [col, reports, repos] of [
  [3, 83, 27],
  [4, 52, 13],
  [6, 44, 9],
  [8, 18, 10],
  [9, 11, 7],
]) {
  const s = matrix.filter((r) => r[col]);
  assert.equal(s.length, reports);
  assert.equal(new Set(s.map((r) => r[1])).size, repos);
}
const concentration = new Map();
for (const r of matrix) concentration.set(r[1], (concentration.get(r[1]) || 0) + r[6]);
assert.deepEqual([...concentration.values()].sort((a, b) => b - a).slice(0, 3), [860, 860, 556]);
const collision = JSON.parse(load("collision.json"));
assert.deepEqual(collision.task_ids, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]);
assert.equal(collision.episode_1.filter(Boolean).length, 4);
const sample = JSON.parse(load("compatibility.json"));
assert.equal(sample.media.length, 10);
assert.equal(
  sample.media.reduce((s, row) => s + Number(row.nb_frames), 0),
  2561,
);
assert.equal(
  sample.media.reduce((s, row) => s + row.size, 0),
  1191261,
);
const hash = (data, alg) => createHash(alg).update(data).digest("hex");
const blob = (data) => hash(Buffer.concat([Buffer.from("blob " + data.length + "\0"), data]), "sha1");
console.log(
  "87 per_task reports. 3,141 references. 306 mixed-result filename groups. 113 standard-path entries.",
);
if (process.argv[2]) {
  const dir = path.resolve(process.argv[2]);
  const file = fs.readFileSync(path.join(dir, "eval_info.json"));
  assert.equal(blob(file), sample.json_blob);
  const run = R.prepare(file.toString("utf8")),
    map = new Map();
  assert.equal(run.all.length, 10);
  for (const r of run.all) {
    const m = sample.media.find((t) => t.task === r.id);
    assert(r.name === "videos/libero_object_" + r.id + "/eval_episode_0.mp4" && m);
    const data = fs.readFileSync(path.join(dir, r.name));
    assert.equal(data.length, m.size);
    assert.equal(blob(data), m.blob);
    assert.equal(hash(data, "sha256"), m.sha256);
    map.set(r.name, { size: data.length });
  }
  const q = R.review(R.bind(run, map));
  assert.equal(q.found.fail, 8);
  const rows = R.select(q.rows, "fail");
  assert.deepEqual(
    rows.map((x) => x.left.id),
    [1, 2, 3, 4, 5, 6, 7, 9],
  );
  assert.equal(
    rows.reduce((s, r) => s + r.left.file.size, 0),
    1034206,
  );
  console.log(
    "Ten verified inputs. Failure queue IDs: 1,2,3,4,5,6,7,9. Selected clips: 1,034,206 bytes.",
  );
}
if (process.argv[3]) {
  const f = fs.readFileSync(path.resolve(process.argv[3]));
  assert.equal(blob(f), collision.blob);
  const r = R.prepare(f.toString("utf8"));
  assert.equal(r.all.length, 20);
  const y = r.all.filter((x) => x.index === 1).sort((a, b) => a.id - b.id);
  assert.deepEqual(
    y.map((v) => v.win),
    collision.episode_1,
  );
  assert.deepEqual(
    y.map((v) => v.name),
    collision.task_ids.map((i) => "videos/libero_spatial_" + i + "/eval_episode_1.mp4"),
  );
  console.log("Public filename example: 10 folders, 4 passes, 6 misses.");
}
