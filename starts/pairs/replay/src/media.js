// SPDX-License-Identifier: Apache-2.0
// Only use local blobs. Seeking by elapsed seconds is deliberately approximate.
"use strict";
function makeViewer({ $, l, node, button, show, resolveClip, onRead, onTime }) {
  let streams = [],
    span = 0,
    t = 0,
    active = false,
    raf = 0,
    runId = 0,
    token = 0,
    firstPlay = false,
    zoom = null;
  const play = $("play"),
    speed = $("speed"),
    seek = $("seek"),
    panes = $("panes");
  const clipTime = (v, x) => Math.min(Math.max(0, v.duration - 0.001), Math.max(0, x));
  const working = () => streams.filter((item) => item.ready);
  const busy = () => streams.some((item) => item.pending);
  function paint() {
    $("time").textContent = t.toFixed(2);
    $("duration").textContent = span.toFixed(2);
    seek.max = String(Math.max(0.001, span));
    seek.value = String(t);
    for (const id of ["play", "prevStep", "nextStep", "seek", "speed"])
      $(id).disabled = !(span > 0) || busy();
    play.textContent = active ? l("暂停", "Pause") : l("播放", "Play");
    for (const s of working()) {
      const end = t >= s.el.duration - 0.002;
      s.stamp.textContent = end ? l("已结束", "End") : s.el.duration.toFixed(2) + " s";
    }
    onTime(t, span);
  }
  function stop() {
    runId++;
    active = false;
    cancelAnimationFrame(raf);
    for (const s of streams) if (s.el) s.el.pause();
    paint();
  }
  function setTime(x, fromUser = true) {
    if (active) stop();
    if (fromUser) firstPlay = false;
    t = Math.min(span, Math.max(0, x));
    for (const { el } of working()) el.currentTime = clipTime(el, t);
    paint();
  }
  function tick(n) {
    if (!active || n !== runId) return;
    const main = working().sort((a, b) => b.el.duration - a.el.duration)[0];
    if (!main) return stop();
    t = Math.min(span, main.el.currentTime);
    // Let the longest stream emit its native end. Pausing within the
    // last millisecond can prevent the browser from reporting completion.
    if (main.el.ended) {
      t = span;
      stop();
      return;
    }
    if (main.el.paused && !main.el.seeking) {
      stop();
      return;
    }
    for (const s of working()) {
      const v = s.el;
      if (s === main || v.ended || v.seeking || t >= v.duration) continue;
      if (Math.abs(v.currentTime - t) > 0.09) v.currentTime = clipTime(v, t);
    }
    paint();
    raf = requestAnimationFrame(() => tick(n));
  }
  async function toggle() {
    if (active) {
      stop();
      return;
    }
    const clips = working();
    if (!clips.length || busy()) return;
    if (firstPlay || t >= span - 0.005) setTime(0);
    const n = ++runId;
    active = true;
    paint();
    try {
      const start = t;
      await Promise.all(
        clips.map(({ el }) => {
          if (start >= el.duration - 0.001) return null;
          el.playbackRate = Number(speed.value);
          if (Math.abs(el.currentTime - start) > 0.04) el.currentTime = clipTime(el, start);
          return el.play();
        }),
      );
      tick(n);
    } catch {
      if (n !== runId) return;
      stop();
      show(
        l(
          "浏览器没有开始播放。请拖动时间条或换支持该编码的浏览器。",
          "Playback did not start. Try seeking, or use a browser with a compatible codec.",
        ),
        true,
      );
    }
  }
  function release() {
    ++token;
    stop();
    zoom = null;
    for (const s of streams) {
      clearTimeout(s.timer);
      if (s.el) {
        s.el.onloadeddata = null;
        s.el.onerror = null;
        s.el.removeAttribute("src");
        s.el.load();
      }
      if (s.url) URL.revokeObjectURL(s.url);
    }
    streams = [];
    panes.replaceChildren();
    t = span = 0;
    paint();
  }
  function size() {
    panes.classList.toggle("solo", streams.length === 1 || !!zoom);
    panes.classList.toggle("singleVideo", !!zoom);
    for (const s of streams) {
      s.card.classList.toggle("chosen", s === zoom);
      s.focus.hidden = streams.length === 1;
      s.focus.textContent = s === zoom ? l("并排", "Both") : l("放大", "Expand");
      s.focus.setAttribute("aria-pressed", String(s === zoom));
    }
  }
  function start(row, desc, initial) {
    release();
    const now = token;
    firstPlay = initial;
    for (const side of ["A", "B"]) {
      const r = side === "A" ? row.left : row.right;
      if (!r) continue;
      const card = node("article", "pane"),
        top = node("div", "panelTitle"),
        id = node("div", "ident");
      const label = r.win ? l("✓ 成功", "✓ Pass") : l("× 失败", "× Miss");
      id.append(node("b", "", side), node("span", "read" + (r.win ? "" : " miss"), label));
      top.append(id, node("span", "tiny", r.seed == null ? l("种子未知", "No seed") : "seed " + r.seed));
      const frame = node("div", "frame"),
        msg = node("span", "frameMsg");
      const tail = node("div", "panelTail"),
        stamp = node("span", "tiny");
      const s = { r, side, card, stamp, pending: !!r.file, ready: false };
      streams.push(s);
      s.focus = button("", () => {
        zoom = zoom === s ? null : s;
        size();
      });
      tail.append(stamp, s.focus);
      frame.append(msg);
      card.append(top, frame, tail);
      panes.append(card);
      if (!r.file) {
        msg.textContent = desc(r.availability);
        stamp.textContent = l("无画面", "No clip");
        continue;
      }
      const v = document.createElement("video");
      s.el = v;
      v.muted = true;
      v.playsInline = true;
      v.preload = "auto";
      v.disablePictureInPicture = true;
      v.setAttribute("aria-label", side + " · " + r.group + " " + r.id + " · " + label);
      frame.prepend(v);
      stamp.textContent = l("读取中", "Loading");
      function finish(good) {
        if (token !== now || (!s.pending && !s.ready) || (s.ready === good && !s.pending)) return;
        if (s.ready && !good) stop();
        clearTimeout(s.timer);
        s.pending = false;
        s.ready = good;
        if (!good) {
          msg.textContent = l(
            "没有读到画面。检查文件和编码。",
            "Could not read the clip. Check file and codec.",
          );
          stamp.textContent = l("无法解码", "Unreadable");
        } else msg.textContent = "";
        onRead(r, good);
        span = Math.max(0, ...working().map((a) => a.el.duration));
        if (!busy()) {
          if (firstPlay) setTime(Math.min(span, 1.6), false);
          else setTime(t, false);
        } else paint();
      }
      v.onloadeddata = () =>
        finish(v.videoWidth > 0 && v.videoHeight > 0 && v.duration > 0 && Number.isFinite(v.duration));
      v.onerror = () => finish(false);
      s.timer = setTimeout(() => finish(false), 11000);
      try {
        s.url = URL.createObjectURL(resolveClip(r));
        v.src = s.url;
        v.load();
      } catch {
        finish(false);
      }
    }
    size();
    paint();
  }
  play.onclick = toggle;
  seek.oninput = () => setTime(Number(seek.value));
  $("prevStep").onclick = () => setTime(t - 0.1);
  $("nextStep").onclick = () => setTime(t + 0.1);
  speed.onchange = () => {
    for (const s of working()) s.el.playbackRate = Number(speed.value);
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) stop();
  });
  return {
    start,
    stop,
    setTime,
    release,
    toggle,
    position(r) {
      const s = working().find((x) => x.r === r);
      return s ? Math.round(1000 * s.el.currentTime) : null;
    },
    loaded(r) {
      return working().some((x) => x.r === r);
    },
    canPlay() {
      return span > 0 && !busy();
    },
  };
}
// A background check reads one first frame at a time. It never claims to validate
// the remaining frames or their contents.
function readFirst(file, signal) {
  return new Promise((resolve) => {
    if (signal.aborted) {
      resolve(null);
      return;
    }
    const v = document.createElement("video"),
      url = URL.createObjectURL(file);
    let done = false;
    const cancel = () => end(null);
    function end(status) {
      if (done) return;
      done = true;
      clearTimeout(timer);
      signal.removeEventListener("abort", cancel);
      v.onerror = v.onloadeddata = null;
      v.removeAttribute("src");
      v.load();
      URL.revokeObjectURL(url);
      resolve(status);
    }
    const timer = setTimeout(() => end(false), 8000);
    signal.addEventListener("abort", cancel, { once: true });
    v.preload = "auto";
    v.muted = true;
    v.playsInline = true;
    v.onloadeddata = () =>
      end(!!(v.videoWidth && v.videoHeight && Number.isFinite(v.duration) && v.duration > 0));
    v.onerror = () => end(false);
    v.src = url;
    v.load();
  });
}
