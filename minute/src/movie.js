// SPDX-License-Identifier: Apache-2.0
// All files are Blob inputs. No source URL or filename is passed to the muxer.
const Movie = (() => {
  "use strict";
  const mb = MinuteMedia;
  class ClipError extends Error {
    constructor(code) {
      super(code);
      this.code = code;
    }
  }
  function verify(ok, code) {
    if (!ok) throw new ClipError(code);
  }
  function tick(signal) {
    verify(!signal?.aborted, "cancelled");
  }
  const num = (n) =>
    new Intl.NumberFormat("en-US", { maximumFractionDigits: 3, useGrouping: false }).format(n);
  function factor(x) {
    if (x < 0.001) return "<0.001x";
    if (x > 99999) return ">99999x";
    if (Math.abs(x - 1) <= 0.0005 && Math.abs(x - 1) > 1e-9) return x > 1 ? ">1x" : "<1x";
    if (Math.abs(x - 1) <= 1e-9) return "1x";
    return num(x) + "x";
  }
  function stripHeight(w) {
    return 2 * Math.max(24, Math.round(w * 0.049));
  }
  const clock = (seconds) => FrameClock.stamp(Math.round(1000 * seconds), ".");
  function caption(mode, value, timing, i, fps, simulation) {
    let speed, kind, label;
    if (mode === "times") {
      const end = i + 1 === timing.n;
      speed = end ? "END" : factor((timing.elapsed[i + 1] - timing.elapsed[i]) * fps);
      kind = end ? "LAST SAMPLE" : "TO NEXT SAMPLE";
      label = "CAPTURE +" + clock(timing.elapsed[i]);
    } else {
      const fast = mode === "speedup";
      speed = factor(value);
      kind = fast ? "SPEED-UP" : "PLAYBACK";
      label = (fast ? "SOURCE +" : "CLIP +") + clock(i / fps);
    }
    return [speed, (simulation ? "SIM  /  " : "") + kind, label];
  }
  function strip(ctx, w, y, [speed, desc, label]) {
    const h = stripHeight(w),
      m = Math.round(w * 0.025),
      split = Math.round(w * 0.282);
    ctx.save();
    ctx.translate(0, y);
    ctx.fillStyle = "#111c2b";
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = "#bbf36c";
    ctx.fillRect(0, 0, split, h);
    ctx.textBaseline = "middle";
    ctx.textAlign = "center";
    ctx.fillStyle = "#102427";
    ctx.font = "bold " + Math.round(h * 0.52) + "px Arial, sans-serif";
    ctx.fillText(speed, split / 2, h * 0.54, split - 2 * m);
    ctx.textAlign = "left";
    ctx.fillStyle = "#b5c4d7";
    ctx.font = "bold " + Math.max(10, Math.round(h * 0.22)) + "px Arial, sans-serif";
    ctx.fillText(desc, split + m, h * 0.28, w - split - 2 * m);
    ctx.fillStyle = "#f7f7f3";
    ctx.font = "bold " + Math.max(12, Math.round(0.34 * h)) + "px monospace";
    ctx.fillText(label, split + m, h * 0.69, w - split - 2 * m);
    ctx.restore();
  }
  async function inspect(file, signal, generated = false) {
    verify(file.size > 0 && file.size <= 256 * 1024 * 1024, "file");
    const input = new mb.Input({ source: new mb.BlobSource(file), formats: [mb.MP4] });
    try {
      const tracks = await input.getVideoTracks();
      verify(tracks.length === 1, "tracks");
      if (generated) verify((await input.getTracks()).length === 1, "check");
      const track = tracks[0];
      verify((await track.getCodec()) === "avc", "codec");
      const w = await track.getCodedWidth(),
        h = await track.getCodedHeight();
      const wide = generated ? 2360 : 1920;
      verify(
        w >= 320 &&
          w <= 1920 &&
          h >= 128 &&
          h <= wide &&
          w % 2 === 0 &&
          h % 2 === 0 &&
          w * h <= (generated ? 2600000 : 2073600),
        "dimensions",
      );
      verify(
        (await track.getRotation()) === 0 &&
          !(await track.getFlip()) &&
          (await track.getDisplayWidth()) === w &&
          (await track.getDisplayHeight()) === h,
        "rotation",
      );
      const color = await track.getColorSpace();
      verify(!["pq", "hlg"].includes(color?.transfer), "hdr");
      const res = await track.getTimeResolution();
      verify(Number.isFinite(res) && res > 0, "clock");
      const periods = [];
      const sink = new mb.EncodedPacketSink(track);
      for await (const pkt of sink.packets(undefined, undefined, { metadataOnly: true })) {
        tick(signal);
        verify(periods.length < 10800, "length");
        const t = pkt.timestamp,
          d = pkt.duration;
        verify(Number.isFinite(t) && Number.isFinite(d) && d > 0, "clock");
        periods.push([t, d]);
      }
      const n = periods.length;
      verify(n >= 2, "few");
      periods.sort((a, b) => a[0] - b[0]);
      const seconds = periods[n - 1][0] + periods[n - 1][1];
      verify(seconds <= 180.001 && seconds > 0, "length");
      const raw = n / seconds;
      const usual = [24000 / 1001, 30000 / 1001, 60000 / 1001, Math.round(raw)];
      const fps = usual.find((x) => Math.abs(x - raw) < 1e-5) || raw;
      verify(fps >= 1 && fps <= 60.0001, "fps");
      const tol = Math.min(0.1 / fps, 1.01 / res + 1.1e-6);
      verify(Math.abs(periods[0][0]) < 1.1e-6, "clock");
      for (let i = 0; i < n; i++) {
        const [t, d] = periods[i];
        verify(Math.abs(t - i / fps) <= tol && Math.abs(d - 1 / fps) <= tol, "clock");
      }
      return { input, track, w, h, fps, n, seconds, periods };
    } catch (e) {
      input.dispose();
      throw e;
    }
  }
  async function run(file, { mode, value, timing, simulation, signal, progress }) {
    tick(signal);
    verify(typeof VideoDecoder === "function" && typeof VideoEncoder === "function", "unsupported");
    verify(["speedup", "label", "times"].includes(mode), "mode");
    if (mode === "speedup") verify(Number.isInteger(value) && value >= 2 && value <= 120, "speed");
    if (mode === "label") verify(Number.isFinite(value) && value >= 0.001 && value <= 1000, "label");
    if (mode === "times") verify(timing && timing.n > 1, "timing");
    const before = await inspect(file, signal);
    const { input, track, w, h, n, fps } = before;
    let output,
      done = false;
    try {
      tick(signal);
      const step = mode === "speedup" ? value : 1;
      const count = Math.ceil(n / step);
      verify(count >= 2, "few");
      if (mode === "times") {
        verify(n === timing.n, "frames");
        verify((Math.abs(fps - timing.speed.n / timing.speed.d) * n) / fps < 0.01, "rateMismatch");
      }
      const ch = h + stripHeight(w);
      const bitrate = Math.min(16000000, Math.max(1100000, Math.round(w * ch * fps * 0.18)));
      verify((bitrate * count) / fps <= 8 * 132 * 1024 * 1024, "budget");
      verify(await track.canDecode(), "decode");
      verify(
        await mb.canEncodeVideo("avc", { width: w, height: ch, bitrate, frameRate: fps }),
        "encode",
      );
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = ch;
      const ctx = canvas.getContext("2d", { alpha: false });
      verify(ctx, "canvas");
      const source = new mb.CanvasSource(canvas, { codec: "avc", bitrate, keyFrameInterval: 2 });
      output = new mb.Output({
        format: new mb.Mp4OutputFormat({ fastStart: "in-memory" }),
        target: new mb.BufferTarget(),
      });
      output.addVideoTrack(source, { frameRate: fps });
      await output.start();
      const reader = new mb.VideoSampleSink(track);
      let seen = 0,
        written = 0;
      let last = 0;
      for await (const sample of reader.samples()) {
        try {
          tick(signal);
          verify(seen < n && Math.abs(sample.timestamp - before.periods[seen][0]) <= 2e-6, "decode");
          verify(sample.displayWidth === w && sample.displayHeight === h, "dimensions");
          if (seen % step === 0) {
            sample.draw(ctx, 0, 0, w, h);
            strip(ctx, w, h, caption(mode, value, timing, seen, fps, simulation));
            await source.add(written / fps, 1 / fps);
            written++;
          }
          seen++;
          if (performance.now() - last > 150 || seen === n) {
            progress?.(seen, n);
            last = performance.now();
            await new Promise((resolve) => setTimeout(resolve, 0));
          }
        } finally {
          sample.close();
        }
      }
      verify(seen === n && written === count, "decode");
      tick(signal);
      source.close();
      await output.finalize();
      done = true;
      const blob = new Blob([output.target.buffer], { type: "video/mp4" });
      const after = await inspect(blob, signal, true);
      try {
        verify(
          after.w === w &&
            after.h === ch &&
            after.n === count &&
            Math.abs(after.seconds - count / fps) < 0.002,
          "check",
        );
        tick(signal);
        return { blob, n, written, fps, seconds: after.seconds, w, h: ch };
      } finally {
        after.input.dispose();
      }
    } finally {
      input.dispose();
      if (output && !done && output.state === "started") {
        try {
          await output.cancel();
        } catch {}
      }
    }
  }
  return { run, inspect, ClipError, caption, strip, factor, stripHeight };
})();
