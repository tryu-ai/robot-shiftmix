// SPDX-License-Identifier: Apache-2.0
// Local-only regeneration. No network or external packages.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { createHash } = require("node:crypto");
const P = require("../src/pair.js");
const source = require("./sources.json");
const get = (id) => path.join(__dirname, id);
function raw(input, blob) {
  assert.match(blob, /^[a-f0-9]{40}$/);
  const fn = path.join(input, blob + ".json");
  assert.ok(fs.statSync(fn).size <= 2500000);
  const b = fs.readFileSync(fn);
  const actual = createHash("sha1")
    .update("blob " + b.length + "\x00")
    .update(b)
    .digest("hex");
  assert.equal(actual, blob);
  return P.parse(new TextDecoder("utf8", { fatal: true }).decode(b));
}
function inspect(folder) {
  const v = Object.fromEntries(Object.entries(source.files).map(([id, e]) => [id, raw(folder, e.blob)]));
  const facts = {};
  for (const [name, [a, b]] of Object.entries(source.cases)) {
    const results = {};
    for (const by of Object.keys(P.RULES)) {
      const { total, bounds, table } = P.join(v[a], v[b], by);
      results[by] = { total, bounds, table };
    }
    facts[name] = results;
  }
  const first = facts.nine.both.total;
  assert.deepEqual(
    [first.hitA, first.hitB, first.paired, first.kept, first.gained, first.lost, first.missed],
    [73, 82, 100, 60, 22, 13, 5],
  );
  const tie = facts.tie.slot.total;
  assert.deepEqual(
    [tie.hitA, tie.hitB, tie.paired, tie.conflicts, tie.gained, tie.lost],
    [82, 82, 100, 100, 10, 10],
  );
  assert.equal(facts.tie.both.total.lost, null);
  assert.deepEqual(facts.old.both.bounds, {
    n: 60,
    tasks: 6,
    minLost: 3,
    maxLost: 15,
    minGained: 3,
    maxGained: 15,
  });
  // Only publish task sums and match counts. A case stores one copy per distinct view.
  const result = {};
  for (const [name, views] of Object.entries(facts)) {
    const options = {},
      seen = new Map();
    for (const [rule, v] of Object.entries(views)) {
      const key = JSON.stringify(v);
      if (seen.has(key)) options[rule] = seen.get(key);
      else {
        seen.set(key, rule);
        options[rule] = v;
      }
    }
    result[name] = options;
  }
  return JSON.stringify(result, null, 2) + "\n";
}
function survey(folder) {
  const lines = fs.readFileSync(get("sample.csv"), "utf8").trim().split(/\r?\n/).slice(1);
  const found = new Set();
  const output = ["id,search,repository,tasks,trials,details,seeds,indices,state_ids,schema"];
  const totals = {};
  for (const line of lines) {
    const [id, query, repo, blob] = line.split(",");
    assert.equal(id, String(output.length));
    if (Object.hasOwn(source.files, id)) assert.equal(blob, source.files[id].blob);
    assert.ok(!found.has(blob));
    found.add(blob);
    assert.ok(["code", "seeds"].includes(query));
    assert.match(repo, /^[0-9]+$/);
    const p = raw(folder, blob);
    const t = (totals[query] ??= {
      n: 0,
      seeds: 0,
      indices: 0,
      details: 0,
      tasks: 0,
      reports: 0,
      groups: new Map(),
    });
    const signature = JSON.stringify(
      [...p.tasks]
        .sort(([a], [b]) => (a < b ? -1 : 1))
        .map(([k, row]) => [k, row.records.map((r) => Number(r.win))]),
    );
    if (!t.groups.has(repo)) t.groups.set(repo, []);
    t.groups.get(repo).push(signature);
    t.n += p.n;
    t.seeds += p.seeded;
    t.indices += p.slots;
    t.details += p.detailed;
    t.tasks += p.tasks.size;
    t.reports++;
    output.push(
      [id, query, repo, p.tasks.size, p.n, p.detailed, p.seeded, p.slots, p.states, p.schema].join(","),
    );
  }
  for (const [k, t] of Object.entries(totals)) {
    const g = [...t.groups.values()];
    const repeats = g.filter((arr) => arr.length > 1).length,
      different = g.filter((arr) => new Set(arr).size > 1).length;
    const stats = [t.reports, g.length, t.tasks, t.n, t.details, t.seeds, t.indices, repeats, different];
    console.log(k, stats.join(","));
    if (k === "code") assert.deepEqual(stats, [78, 27, 378, 2498, 0, 0, 0, 15, 14]);
    else assert.deepEqual(stats.slice(0, 7), [11, 2, 92, 920, 920, 920, 920]);
  }
  assert.equal(found.size, 89);
  return output.join("\n") + "\n";
}
const [folder, ...args] = process.argv.slice(2);
if (!folder || args.some((v) => !["--survey", "--write"].includes(v)))
  throw Error("Use node study/reports.cjs FOLDER [--survey] [--write]");
function check(file, s) {
  if (args.includes("--write")) fs.writeFileSync(get(file), s);
  else
    assert.ok(
      fs.readFileSync(get(file), "utf8").replace(/\r\n/g, "\n") === s,
      "Unexpected change in " + file,
    );
  console.log(file + " · OK");
}
check("facts.json", inspect(folder));
if (args.includes("--survey")) check("survey.csv", survey(folder));
