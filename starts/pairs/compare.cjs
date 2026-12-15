#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0
"use strict";
const fs = require("node:fs");
const P = require("./src/pair.js");
const usage =
  "Usage: node compare.cjs A.json B.json [--by both|seed|slot|state] [--csv | --aggregate] [--require-full]";
function read(file) {
  const fd = fs.openSync(file, "r");
  try {
    const st = fs.fstatSync(fd);
    if (!st.isFile() || st.size > P.MAX || !st.size) throw Error("size");
    const buffer = Buffer.alloc(st.size + 1);
    let pos = 0;
    while (pos < buffer.length) {
      const length = fs.readSync(fd, buffer, pos, buffer.length - pos, null);
      if (length === 0) break;
      pos += length;
    }
    if (pos !== st.size) throw Error("read");
    return P.parse(new TextDecoder("utf-8", { fatal: true }).decode(buffer.subarray(0, pos)));
  } finally {
    fs.closeSync(fd);
  }
}
function main(args) {
  if (args.length === 1 && args[0] === "--help") {
    console.log(usage);
    return;
  }
  const [a, b, ...rest] = args;
  if (!a || !b || a.startsWith("--") || b.startsWith("--")) throw Error("usage");
  let by,
    format,
    requireFull = false;
  for (let i = 0; i < rest.length; i++) {
    const flag = rest[i];
    if (flag === "--by" && !by) {
      by = rest[++i];
      if (!Object.hasOwn(P.RULES, by)) throw Error("usage");
    } else if (["--csv", "--aggregate"].includes(flag) && !format) format = flag;
    else if (flag === "--require-full" && !requireFull) requireFull = true;
    else throw Error("usage");
  }
  const result = P.join(read(a), read(b), by || "both", format === "--csv");
  const v = result.total;
  if (!v.paired) console.error("No unique pairs under this key. Transitions unavailable.");
  else if (v.paired !== v.a || v.paired !== v.b)
    console.error("Partial overlap. Transition counts describe matched trials only.");
  if (v.conflicts) console.error("Other recorded identifiers differ on some matches.");
  if (format === "--aggregate") delete result.table;
  process.stdout.write(format === "--csv" ? P.csv(result) : JSON.stringify(result, null, 2) + "\n");
  if (requireFull && (v.paired !== v.a || v.paired !== v.b || v.conflicts)) process.exitCode = 3;
}
try {
  main(process.argv.slice(2));
} catch (e) {
  const reason =
    e.message === "usage"
      ? usage
      : /^[a-zA-Z]{1,24}$/.test(e.code || e.message)
        ? e.code || e.message
        : "read";
  console.error("Trial Pairs · " + reason);
  process.exitCode = 2;
}
