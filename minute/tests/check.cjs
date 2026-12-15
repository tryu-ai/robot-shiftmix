// SPDX-License-Identifier: Apache-2.0
// Node 18+. Exercise the timing parser without the browser video stack.
"use strict";
const F = require("../src/strip.js");
const { strict: assert } = require("node:assert");
const header = "frame_index,capture_s\n";
const one = header + "0,0\n1,0.04";
const irregular = F.read(
  "\uFEFFtimestamp\tobservation.capture_timestamp\tframe_index\r\n0\t77.5\t0\r\n.04\t77.54\t1\r\n.08\t8.054e1\t2\r\n",
  25,
);
assert.equal(irregular.n, 3);
assert.equal(irregular.peakAt, 2);
assert.equal(irregular.peak, 3);
assert.equal(irregular.duration, 0.12);
assert.equal(
  F.subtitle(irregular),
  "1\n00:00:00,000 --> 00:00:00,040\nCapture +00:00:00.000   |   #0\n\n" +
    "2\n00:00:00,040 --> 00:00:00,080\nCapture +00:00:00.040   |   #1\n\n" +
    "3\n00:00:00,080 --> 00:00:00,120\nCapture +00:00:03.040   |   #2\n\n",
);
assert.match(F.subtitle(irregular, "vtt"), /^WEBVTT\n\n1\n00:00:00\.000 --> 00:00:00\.040\n/);
assert.throws(() => F.subtitle(irregular, "html"), { code: "format" });
assert.equal(F.ms(30000, F.rate("30000/1001")), 1001000);
assert.equal(F.ms(24000, F.rate("24000/1001")), 1001000);
assert.equal(F.ms(3, F.rate("29.97")), 100);
assert.equal(F.ms(120000, F.rate("240")), 500000);
assert.equal(F.stamp(86399999), "23:59:59,999");
assert.equal(F.label(F.read(header + "0,0\n1,0.0625", 1), 1), "Capture +00:00:00.063   |   #1");
for (const fps of [
  "",
  "0",
  "0/0",
  "30.00005",
  "015",
  "120/0",
  "1e2",
  "-24",
  "1/2",
  "240.001",
  "Infinity",
  "2997/100e0",
]) {
  assert.throws(() => F.read(one, fps), { code: "rate" });
}
for (const [src, code, line] of [
  ["frame_index,timestamp\n0,0\n1,.04", "header"],
  ["frame_index,capture_s,observation.capture_timestamp\n0,0,0\n1,1,1", "header"],
  ["frame_index,capture_s,serial\n0,1,2\n1,2,3", "header"],
  [header + "0,0", "short"],
  [header + "0,1\n1,1", "order", 3],
  [header + "0,1\n1,0", "order", 3],
  [header + "0,1\n0,2", "index", 3],
  [header + "0,1\n2,2", "index", 3],
  [header + "0,1\n01,2", "index", 3],
  [header + "0,1\n1,2,3", "fields", 3],
  [header + "0,1\n\n1,2", "fields", 3],
  [header + "0,0\n1,86400", "timeSpan"],
  ["frame_index,capture_s,timestamp\n0,1,0\n1,2,.0333", "nominal", 3],
  [one + "\n".repeat(1) + "0,0\n".repeat(F.maxRows), "size"],
  ["x".repeat(F.maxBytes + 1), "size"],
  ...["", "NaN", "true", "0x1", "1,2", "-1", "1e10", "1e+100", "1.", "1/3", "=2*3"].map((x) => [
    header + "0,1\n1," + x,
    x === "1,2" ? "fields" : x === "1." ? "order" : "time",
    3,
  ]),
]) {
  assert.throws(() => F.read(src, 25), { code, line: line ?? null });
}
const maxTable = header + Array.from({ length: F.maxRows }, (_, i) => i + "," + i / 25).join("\n");
assert.equal(F.read(maxTable, 25).n, 120000);
assert.throws(() => F.read(maxTable, 1), { code: "timeSpan" });
console.log("Frame times, limits, formatting and invalid input checks passed.");
