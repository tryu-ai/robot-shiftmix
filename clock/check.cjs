// SPDX-License-Identifier: Apache-2.0
// Node 20+. No external dependencies or network calls.
"use strict";
const fs = require("node:fs");
const H = require("./src/clock.js");
function check(argv) {
  if (argv.length !== 2 || !/^(?:0|[1-9]\d{0,5})$/.test(argv[0]) || Number(argv[0]) > H.MAX)
    throw Error();
  const [seconds, path] = argv;
  const stat = fs.lstatSync(path);
  if (!stat.isFile() || stat.size > H.SIZE) throw Error();
  const b = fs.readFileSync(path);
  if (b.length !== stat.size) throw Error();
  const data = H.parse(new TextDecoder("utf8", { fatal: true, ignoreBOM: true }).decode(b));
  process.stdout.write(JSON.stringify(H.summary(data, +seconds), null, 2) + "\n");
}
try {
  check(process.argv.slice(2));
} catch (err) {
  const detail = err?.line > 0 ? " Line " + err.line + " (" + err.code + ")." : "";
  process.stderr.write("Usage: node check.cjs deadline_seconds trials.csv" + detail + "\n");
  process.exitCode = 2;
}
