const originalA = cell(10, -10),
  originalB = cell(10, 10);
const names = new Map([
  [originalA, lang("Closer", "靠近")],
  [originalB, lang("Sideways", "横移")],
  [cell(-10, 10), lang("Back", "退后")],
  [cell(-10, -10), lang("Sideways", "横移")],
  [cell(0, 0), lang("Origin", "原位")],
]);
const groupNames = lang(
  ["Neither", "A only", "B only", "Both"],
  ["都没过", "只过 A", "只过 B", "两边都过"],
);
const ticks = [$("a"), $("b")],
  ctx = ticks.map((el) => el.getContext("2d"));
const heat = $("map").getContext("2d"),
  picks = Array.from(document.querySelectorAll("[data-tape]"));
const positions = Array.from(document.querySelectorAll("[data-pos]"));
const alternative = $("lang").getAttribute("href");
const btns = [];
let A = originalA,
  B = originalB,
  cut = 3,
  at = 0,
  speed = 2;
let tape,
  sourceTrack,
  budget = 0,
  scoreBook,
  levels,
  info,
  lastTime = 0,
  raf = 0,
  toastTimer,
  serial = 0,
  loading = false;

function flash(s, ms = 2400) {
  clearTimeout(toastTimer);
  $("toast").hidden = false;
  $("toast").textContent = s;
  toastTimer = setTimeout(() => {
    $("toast").hidden = true;
  }, ms);
}
function text(id, val) {
  const el = $(id);
  const v = String(val);
  if (el.textContent !== v) el.textContent = v;
}
function offset(i) {
  return [dx(i), dy(i)]
    .map((x) => (x > 0 ? "+" + x : String(x).replace("-", "−")))
    .join(", ");
}
function titleAt(i) {
  return names.get(i) || lang("Moved", "自选");
}
function last() {
  return Math.max(tape.n[A], tape.n[B]);
}
function touch() {
  return Math.min(tape.start[A] || Infinity, tape.start[B] || Infinity);
}
function initial() {
  const t = touch();
  return Number.isFinite(t) ? Math.max(0, t - 8) : 0;
}
function updateLang() {
  $("lang").setAttribute("href", alternative + fragment());
}
function draw() {
  const ids = [A, B];
  for (let i = 0; i < 2; i++) {
    const id = ids[i],
      t = i ? "b" : "a";
    const p = drawStage(
      ctx[i],
      ticks[i].width,
      tape,
      id,
      at,
      $("trail").checked,
    );
    const done = p.step === tape.n[id];
    text(t + "-cov", displayOverlap(p.coverage));
    const end = done
      ? info.status[tape.id] & (1 << i)
        ? lang("Pass", "过关")
        : lang("Miss", "未过")
      : "";
    text(t + "-held", end);
    $(t + "-held").setAttribute(
      "title",
      lang("Stop at ", "停在 ") + (tape.n[id] / 10).toFixed(1) + " s",
    );
  }
  const end = last();
  $("seek").value = String(Math.floor(at));
  $("seek").style.setProperty("--pos", (at / end) * 100 + "%");
  const stamp =
    (Math.floor(at) / 10).toFixed(1) + " / " + (end / 10).toFixed(1) + " s";
  text("time", stamp);
  $("seek").setAttribute("aria-valuetext", stamp);
  updateLang();
}
function repaint() {
  if (!tape) return;
  for (const canvas of [...ticks, $("map")]) {
    const n = Math.max(
      170,
      Math.round(
        Math.min(3, window.devicePixelRatio || 1.5) *
          canvas.getBoundingClientRect().width,
      ),
    );
    if (canvas.width !== n) {
      canvas.width = n;
      canvas.height = n;
    }
  }
  drawMap(heat, $("map").width, info, A, B);
  draw();
}
function active(btn, v) {
  btn.setAttribute("aria-pressed", String(v));
}
function nearestHeader(t) {
  const n = tape.n[t];
  return (
    "#" +
    num(tape.id) +
    " " +
    titleAt(t) +
    " (" +
    offset(t) +
    "), " +
    info.counts[t] +
    "/100, " +
    lang("stop ", "停止 ") +
    (n / 10).toFixed(1) +
    " s"
  );
}
function summary() {
  let i = 0;
  for (const k of ["a", "b"]) {
    const id = i++ ? B : A;
    text(k + "-label", titleAt(id));
    text(k + "-xy", offset(id));
    text(k + "-count", info.counts[id]);
    const p = tape.peak[id];
    const best = pose(tape, id, p);
    const val = displayOverlap(best.coverage);
    text(k + "-top", val);
    const lab =
      k.toUpperCase() +
      lang(" · Jump to peak at ", " · 跳到覆盖率最高的一步 ") +
      (p / 10).toFixed(1) +
      " s · " +
      val;
    $(k + "-peak").title = lab;
    $(k + "-peak").setAttribute("aria-label", lab);
    $(k).setAttribute(
      "aria-label",
      nearestHeader(id) +
        (k === "b"
          ? lang(". Use arrow keys to move.", "。用方向键移动。")
          : ""),
    );
  }
  $("keep").disabled = A === B;
  text("announce", "A " + nearestHeader(A) + ". B " + nearestHeader(B));
}
function timeline() {
  $("seek").max = String(last());
  $("touch").disabled = !tape.start[A] && !tape.start[B];
  $("ticks").replaceChildren();
  for (const id of [A, B]) {
    const p = document.createElement("span");
    if (!tape.start[id]) p.hidden = true;
    else p.style.left = (tape.start[id] / last()) * 100 + "%";
    $("ticks").append(p);
  }
  for (const el of document.querySelectorAll(".number"))
    el.textContent = "#" + num(tape.id);
}
function endName() {
  return lang(
    [
      "Stop at last target",
      "Hold last target for 0.1 s",
      "Hold until 15 s total",
    ],
    ["录完即停", "再追末目标 0.1 秒", "追末目标至总时长 15 秒"],
  )[budget];
}
function bindRule(mode) {
  budget = mode;
  levels = scoreBook.all[mode];
  tape = windowed(sourceTrack, mode, scoreBook);
  for (const el of document.querySelectorAll("[data-end]"))
    active(el, +el.dataset.end === budget);
}
function finishAt(mode) {
  if (!tape || mode === budget) return;
  stopPlayback(true);
  const end = at >= last();
  bindRule(mode);
  at = end ? last() : Math.min(at, last());
  tally();
  timeline();
  selector();
  draw();
  playButton(false);
}
function example(i) {
  // Start from the last recorded step. The next click advances one control tick.
  return choose(i, false, {
    k: i,
    left: originalA,
    right: originalB,
    c: 3,
    f: scoreBook.lengths[i],
    path: true,
    rule: 0,
  });
}
let lastList = "";
function extraExamples() {
  const key = A + "," + cut;
  if (key !== lastList) {
    lastList = key;
    const ids = [];
    for (let i = 0; i < 100; i++) {
      if (
        scoreBook.all[0][i * SZ + A] < cut &&
        scoreBook.all[1][i * SZ + A] >= cut
      )
        ids.push(i);
    }
    const bar = $("changed");
    bar.replaceChildren();
    bar.parentElement.hidden = !ids.length;
    for (const id of ids) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = num(id);
      b.dataset.example = id;
      b.addEventListener("click", () => {
        choose(id, true, {
          k: id,
          left: A,
          right: B,
          c: cut,
          f: scoreBook.lengths[id],
          path: $("trail").checked,
          rule: 0,
        });
      });
      bar.appendChild(b);
    }
  }
  for (const btn of $("changed").children)
    active(btn, +btn.dataset.example === tape.id);
}
function resultLine() {
  const arr = info.both;
  if (A === B)
    return lang(
      "Both blocks start in exactly the same place. Choose another cell to compare.",
      "两边起点一样。换一个格子，看哪些动作会变。",
    );
  if (A === originalA && B === originalB && cut === 3 && budget === 0)
    return lang(
      "Eleven runs at A miss by one control step. Select 50, jump to Finish, then press Hold 0.1 s.",
      "在 A，有 11 段只差一步。选 50 号，点「末步」，再点「再追 0.1 秒」。",
    );
  if (A === originalA && B === originalB && cut === 3 && budget === 1)
    return lang(
      "That extra 0.1 s takes A from 87 to 98. Switch back to Stop to check one of the eleven below.",
      "多给 0.1 秒，A 从 87 段增到 98 段。下方列出了这 11 段。",
    );
  if (A === originalA && B === originalB && cut === 3)
    return lang(
      "Only 65 and 86 miss at A. All 100 miss at B. Select 86, jump to Peak on the left, then watch the finish.",
      "在 A 没过的是 65 和 86 号。换到 B，100 段全没过。选 86 号，点左边的「峰值」，再看末步。",
    );
  return lang(
    arr[1] +
      " passed at A and missed at B. " +
      arr[2] +
      " made the opposite switch.",
    "有 " +
      arr[1] +
      " 段在 A 过关，换到 B 没过。另有 " +
      arr[2] +
      " 段反过来，在 B 才过。",
  );
}
function tally() {
  info = matrix(levels, A, B, cut);
  $("cut").value = String(cut);
  for (const p of positions) active(p, p.dataset.pos === address(B));
  for (let i = 0; i < 4; i++) text("stat-" + i, info.both[i]);
  for (let i = 0; i < 100; i++) {
    const el = btns[i],
      v = info.status[i];
    if (el.className !== "out-" + v) {
      el.className = "out-" + v;
      const lab = "#" + num(i) + " · " + groupNames[v];
      el.title = lab;
      el.setAttribute("aria-label", lab);
      $("choose").options[i].textContent = lab;
    }
  }
  text("headline", resultLine());
  extraExamples();
  text(
    "rule",
    lang(
      "Scores above · 100 recordings per start. Below · overlap in this replay. Pass above " +
        threshold[cut] +
        "%.",
      "上方是 100 段里过关的次数。下方是这段动作的实时覆盖。过关线 > " +
        threshold[cut] +
        "%。",
    ),
  );
  drawMap(heat, $("map").width, info, A, B);
  summary();
}
function selector() {
  const v = tape.id;
  for (const el of picks) active(el, +el.dataset.tape === v);
  const more = !picks.some((el) => +el.dataset.tape === v);
  $("pick-label").firstChild.textContent = more
    ? num(v) + " "
    : lang("All ", "全部 ");
  $("pick-label").parentElement.classList.toggle("picked", more);
  $("choose").value = String(v);
  for (const [i, el] of btns.entries()) {
    active(el, i === v);
    el.tabIndex = i === v ? 0 : -1;
  }
}
function arrow(evt) {
  const d = {
    ArrowRight: [2, 0],
    ArrowLeft: [-2, 0],
    ArrowUp: [0, -2],
    ArrowDown: [0, 2],
  };
  if (evt.metaKey || evt.ctrlKey || evt.altKey || !(evt.key in d)) return;
  evt.preventDefault();
  const [x, y] = d[evt.key];
  move(cell(step2(dx(B) + x), step2(dy(B) + y)));
}
function hitMap(el, e) {
  const r = el.getBoundingClientRect();
  return (
    clamp(Math.floor(((e.clientY - r.top) * NN) / r.height), 0, 30) * NN +
    clamp(Math.floor(((e.clientX - r.left) * NN) / r.width), 0, 30)
  );
}
function drag(el, map) {
  let seed = null;
  function update(e) {
    if (!seed || seed.pointer !== e.pointerId) return;
    if (map) {
      move(hitMap(el, e));
      return;
    }
    const f = tape.box[2] / el.getBoundingClientRect().width;
    const px = dx(seed.origin) + (e.clientX - seed.x) * f,
      py = dy(seed.origin) + (e.clientY - seed.y) * f;
    move(cell(step2(px), step2(py)));
  }
  el.addEventListener("pointerdown", (e) => {
    if (seed || e.button !== 0 || !e.isPrimary) return;
    el.setPointerCapture(e.pointerId);
    seed = { x: e.clientX, y: e.clientY, origin: B, pointer: e.pointerId };
    if (!map) {
      stopPlayback();
      at = 0;
      playButton(false);
      draw();
    } else update(e);
  });
  el.addEventListener("pointermove", update);
  el.addEventListener("pointerup", (e) => {
    if (!seed || e.pointerId !== seed.pointer) return;
    update(e);
    seed = null;
  });
  for (const event of ["pointercancel", "lostpointercapture"])
    el.addEventListener(event, () => {
      seed = null;
    });
  el.addEventListener("keydown", arrow);
}
function move(id, before = A) {
  if (before === A && id === B && at === 0 && !raf) return;
  stopPlayback(true);
  A = before;
  B = id;
  at = 0;
  tally();
  timeline();
  playButton(false);
  draw();
}

function playButton(on) {
  const title = on
    ? lang("Pause", "暂停")
    : at >= last()
      ? lang("Replay", "重播")
      : lang("Play", "播放");
  const ico = on ? ICONS.pause : ICONS.play;
  $("play").innerHTML = ico + "<span>" + title + "</span>";
  $("play").setAttribute("aria-label", title);
}
function stopPlayback(snap = false) {
  if (raf) cancelAnimationFrame(raf);
  raf = 0;
  lastTime = 0;
  if (!tape) return;
  if (snap) {
    at = Math.floor(at);
    draw();
  }
  playButton(false);
}
function tick(now) {
  if (!lastTime) lastTime = now;
  at = Math.min(last(), at + (Math.min(now - lastTime, 150) * speed) / 100);
  lastTime = now;
  draw();
  if (at >= last()) {
    stopPlayback();
    return;
  }
  raf = requestAnimationFrame(tick);
}
function toggle() {
  if (raf) {
    stopPlayback(true);
    return;
  }
  if (at >= last()) at = initial();
  raf = requestAnimationFrame(tick);
  playButton(true);
}
function seek(f) {
  stopPlayback();
  at = clamp(f, 0, last());
  draw();
  playButton(false);
}

async function choose(k, autoScroll = false, v = null) {
  const task = ++serial;
  if (raf) stopPlayback(true);
  loading = true;
  const spinner = setTimeout(() => {
    if (serial === task && loading)
      flash(lang("Opening recording ", "正在加载动作 ") + num(k) + "…", 12000);
  }, 240);
  try {
    const data = await getTrack(k);
    if (task !== serial) return;
    if (v) {
      A = v.left;
      B = v.right;
      cut = v.c;
      $("trail").checked = v.path;
    }
    sourceTrack = data;
    bindRule(v ? v.rule : budget);
    at = v ? clamp(v.f, 0, last()) : initial();
    $("toast").hidden = true;
    $("desk").removeAttribute("inert");
    $("desk").setAttribute("aria-busy", "false");
    $("loading").hidden = true;
    $("take-pick").removeAttribute("inert");
    tally();
    timeline();
    selector();
    repaint();
    playButton(false);
    if (autoScroll)
      $("take-pick").scrollIntoView({
        block: "start",
        behavior: window.matchMedia("(prefers-reduced-motion:reduce)").matches
          ? "auto"
          : "smooth",
      });
  } catch (error) {
    if (task !== serial) return;
    if (!tape && k !== 0) {
      await choose(0, false, v);
      flash(
        lang(
          "That recording was unavailable. Showing 00.",
          "未能打开这个编号，先显示 00 号。",
        ),
        6000,
      );
      return;
    }
    if (!tape) {
      bootError(error);
      return;
    }
    selector();
    flash(
      error.message === "local"
        ? lang(
            "This standalone file includes 00, 01, 50, 65 and 86 only.",
            "当前离线文件只含 00、01、50、65、86 号回放。",
          )
        : lang(
            "Could not load that recording. Try again.",
            "没有取到这一段，可重试。",
          ),
      4300,
    );
  } finally {
    clearTimeout(spinner);
    if (task === serial) loading = false;
  }
}

function bootError(e) {
  $("loading").hidden = false;
  text(
    "loading",
    e.message === "old"
      ? lang(
          "Use a current browser with gzip decompression.",
          "请使用支持 gzip 解压的新版浏览器。",
        )
      : lang(
          "Could not open the original recordings. Reload or check the source files below.",
          "读取记录失败。请重新加载，或在下方查看源文件。",
        ),
  );
}
function controls() {
  for (let i = 0; i < 100; i++) {
    const el = document.createElement("button");
    el.textContent = num(i);
    el.type = "button";
    el.addEventListener("click", () => choose(i, true));
    el.addEventListener("keydown", (e) => {
      const d = window.matchMedia("(max-width:900px)").matches ? 10 : 20;
      const delta = {
        ArrowLeft: -1,
        ArrowRight: 1,
        ArrowUp: -d,
        ArrowDown: d,
        Home: -i,
        End: 99 - i,
      }[e.key];
      if (delta === undefined) return;
      e.preventDefault();
      btns[clamp(i + delta, 0, 99)].focus();
    });
    btns.push(el);
    $("clips").append(el);
    $("choose").add(new Option(num(i), String(i)));
  }
  $("files").hidden = isWeb || embedded(2);
  for (const el of picks)
    el.addEventListener("click", () => choose(+el.dataset.tape));
  $("choose").addEventListener("change", (e) => choose(+e.target.value));
  for (const el of positions) {
    el.addEventListener("click", () =>
      move(cell(...el.dataset.pos.split(",").map(Number))),
    );
  }
  for (const b of document.querySelectorAll("[data-end]"))
    b.onclick = () => finishAt(+b.dataset.end);
  $("example").onclick = () => example(50);
  $("keep").onclick = () => move(B, B);
  $("reset").onclick = () => {
    speed = 2;
    text("rate", "2×");
    choose(0, false, {
      left: originalA,
      right: originalB,
      c: 3,
      f: 50,
      rule: 0,
      path: true,
    });
  };
  drag($("map"), true);
  drag($("b"), false);
  $("trail").onchange = draw;
  $("cut").onchange = (e) => {
    cut = +e.target.value;
    tally();
    draw();
  };
  $("play").onclick = toggle;
  $("seek").oninput = (e) => seek(+e.target.value);
  $("begin").onclick = () => seek(0);
  $("touch").onclick = () => seek(touch());
  $("last").onclick = () => seek(last());
  $("rate").onclick = () => {
    speed = { 0.5: 1, 1: 2, 2: 4, 4: 0.5 }[speed];
    text("rate", speed + "×");
  };
  $("share").onclick = copyView;
  $("save").onclick = report;
  $("dismiss").onclick = () => $("manual").close();
  $("csv").onclick = () =>
    downloadRows(
      comparison(),
      "paired-" + A + "-" + B + "-" + threshold[cut] + "-" + ruleId(),
    );
  $("data").onclick = () => downloadRows(mapData(), "961-starts-" + ruleId());
  $("a-peak").onclick = () => seek(tape.peak[A]);
  $("b-peak").onclick = () => seek(tape.peak[B]);
  document.querySelector('a[href="#method"]').addEventListener("click", () => {
    $("method").open = true;
  });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && raf) stopPlayback(true);
  });
  window.addEventListener("resize", repaint, { passive: true });
  window.addEventListener("hashchange", () => {
    const v = parseView(location.hash);
    if (v) choose(v.k, false, v);
  });
}
async function main() {
  $("take-pick").setAttribute("inert", "");
  $("share").disabled = true;
  try {
    scoreBook = await loadLevels();
    controls();
    const v = parseView(location.hash);
    if (location.hash === "#method") $("method").open = true;
    await choose(v ? v.k : 0, false, v);
    $("share").disabled = !tape;
  } catch (e) {
    bootError(e);
  }
}
main();
