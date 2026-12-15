// SPDX-License-Identifier: Apache-2.0
// Run with public.py. No rows are retained here.
"use strict";
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const lines = require("node:readline").createInterface({ input: process.stdin });
const f = require("../src/strip.js");
let count = 0,
  total = 0;
lines.on("line", (row) => {
  const [fps, raw, n, digest, seconds] = JSON.parse(row);
  const clip = f.read(raw, fps);
  assert.equal(clip.n, n);
  assert(Math.abs(clip.span - seconds) < 1e-8);
  const checksum = createHash("sha256").update(f.subtitle(clip, "srt")).digest("hex");
  assert.equal(checksum, digest);
  count++;
  total += clip.n;
});
lines.on("close", () => process.stdout.write(JSON.stringify([count, total])));
