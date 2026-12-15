// SPDX-License-Identifier: Apache-2.0
// A visible sample is assigned its original elapsed acquisition time.
// The video stream and its presentation timestamps stay untouched.
const FrameClock = (() => {
  "use strict";
  const maxRows = 120000,
    maxBytes = 10 * 1024 * 1024;
  class TimingError extends Error {
    constructor(code, line = null) {
      super(code);
      this.name = "TimingError";
      this.code = code;
      this.line = line;
    }
  }
  function fail(code, line) {
    throw new TimingError(code, line);
  }
  function rate(value) {
    const s = String(value).trim();
    if (!/^(?:[1-9]\d{0,5}(?:\/[1-9]\d{0,4}|\.\d{1,4})?)$/.test(s)) fail("rate");
    const [a, b] = s.split(s.includes("/") ? "/" : ".");
    const n = s.includes(".") ? Number(a + b) : Number(a);
    const d = s.includes(".") ? 10 ** b.length : Number(b || 1);
    if (!(n >= d && n <= 240 * d && n <= 9999999)) fail("rate");
    return { n, d, label: s };
  }
  // Accept a narrow, plain, numeric CSV/TSV rather than guessing at locale or quoting.
  function number(s, line) {
    if (!/^(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,2})?$/.test(s) || s.length > 40) fail("time", line);
    const v = Number(s);
    if (!Number.isFinite(v) || v < 0 || v >= 1e10) fail("time", line);
    return v;
  }
  function read(input, fps) {
    if (typeof input !== "string" || input.length > maxBytes) fail("size");
    const speed = rate(fps);
    const lines = input
      .replace(/^\uFEFF/, "")
      .replace(/(?:\r\n?)/g, "\n")
      .replace(/\n+$/, "")
      .split("\n");
    if (lines.length > maxRows + 1) fail("size");
    const delim = lines[0].includes("\t") ? "\t" : ",";
    const split = (s) => s.split(delim).map((v) => v.trim());
    const keys = split(lines[0]).map((s) => (s === "observation.capture_timestamp" ? "capture_s" : s));
    if (
      keys.length < 2 ||
      keys.length > 3 ||
      new Set(keys).size !== keys.length ||
      !keys.includes("frame_index") ||
      !keys.includes("capture_s") ||
      keys.some((k) => !["capture_s", "frame_index", "timestamp"].includes(k))
    )
      fail("header");
    if (lines.length < 3) fail("short");
    const fi = keys.indexOf("frame_index"),
      ci = keys.indexOf("capture_s"),
      nt = keys.indexOf("timestamp");
    const elapsed = new Float64Array(lines.length - 1);
    let zero = 0,
      last = -1,
      peak = 0,
      peakAt = 0;
    for (let i = 0; i < elapsed.length; i++) {
      if (lines[i + 1].length > 140) fail("fields", i + 2);
      const cells = split(lines[i + 1]);
      if (cells.length !== keys.length) fail("fields", i + 2);
      if (cells[fi] !== String(i)) fail("index", i + 2);
      const current = number(cells[ci], i + 2);
      if (i === 0) zero = current;
      if (current <= last) fail("order", i + 2);
      if (nt >= 0) {
        const ideal = (i * speed.d) / speed.n;
        const residual = Math.abs(number(cells[nt], i + 2) - ideal);
        if (residual > Math.max(0.00001, ideal * 1.2e-7)) fail("nominal", i + 2);
      }
      const value = current - zero;
      if (i > 0 && value <= elapsed[i - 1]) fail("order", i + 2);
      if (i > 0 && current - last > peak) {
        peak = current - last;
        peakAt = i;
      }
      elapsed[i] = value;
      last = current;
    }
    const n = elapsed.length,
      span = elapsed[n - 1],
      duration = (n * speed.d) / speed.n;
    if (span >= 86400 || duration >= 86400) fail("timeSpan");
    return { n, speed, elapsed, span, duration, peak, peakAt };
  }
  function ms(k, s) {
    // Left edge rounds down to the preceding millisecond. Consecutive cues meet.
    return Math.floor((k * 1000 * s.d) / s.n);
  }
  function stamp(x, sep = ",") {
    const pad = (n, w = 2) => String(n).padStart(w, "0");
    return (
      pad(Math.floor(x / 3600000)) +
      ":" +
      pad(Math.floor(x / 60000) % 60) +
      ":" +
      pad(Math.floor(x / 1000) % 60) +
      sep +
      pad(x % 1000, 3)
    );
  }
  function label(t, i) {
    return "Capture +" + stamp(Math.round(t.elapsed[i] * 1000), ".") + "   |   #" + i;
  }
  function subtitle(t, kind = "srt") {
    if (kind !== "srt" && kind !== "vtt") fail("format");
    const vtt = kind === "vtt",
      sep = vtt ? "." : ",";
    const lines = vtt ? ["WEBVTT", ""] : [];
    let start = 0;
    for (let i = 0; i < t.n; i++) {
      const end = ms(i + 1, t.speed);
      lines.push(String(i + 1), stamp(start, sep) + " --> " + stamp(end, sep), label(t, i), "");
      start = end;
    }
    return lines.join("\n") + "\n";
  }
  return Object.freeze({ read, ms, rate, stamp, label, subtitle, TimingError, maxRows, maxBytes });
})();
if (typeof module === "object" && module.exports) module.exports = FrameClock;
