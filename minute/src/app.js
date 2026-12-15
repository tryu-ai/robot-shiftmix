// SPDX-License-Identifier: Apache-2.0
// Changes to the clip or its settings invalidate the previous download.
(() => {
  "use strict";
  const zh = document.documentElement.lang.startsWith("zh"),
    t = (a, b) => (zh ? a : b);
  const $ = (id) => document.getElementById(id),
    words = (id, v) => {
      $(id).textContent = v;
    };
  const set = (el, x) => el.setAttribute("aria-pressed", String(x));
  const input = $("clip"),
    video = $("preview"),
    msg = $("message"),
    err = $("error"),
    make = $("make");
  const modeButtons = [...document.querySelectorAll("[data-mode]")];
  const blobs = new Set();
  function object(o) {
    const url = URL.createObjectURL(o);
    blobs.add(url);
    return url;
  }
  function forget(url) {
    if (url && blobs.has(url)) {
      URL.revokeObjectURL(url);
      blobs.delete(url);
    }
  }
  function save(blob, name) {
    const link = document.createElement("a");
    link.href = object(blob);
    link.download = name;
    link.hidden = true;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => forget(link.href), 60000);
  }
  function mp4(base64) {
    const decoded = atob(base64),
      bytes = new Uint8Array(decoded.length);
    for (let i = 0; i < bytes.length; i++) bytes[i] = decoded.charCodeAt(i);
    return new Blob([bytes], { type: "video/mp4" });
  }
  const sample = mp4(BUILT.raw),
    example = mp4(BUILT.demo);
  const demoURL = object(sample),
    exampleURL = object(example);
  const exampleCSV =
    "frame_index,capture_s\n" +
    Array.from({ length: 65 }, (_, i) => i + "," + (i / 25).toFixed(3)).join("\n") +
    "\n";
  let mode = "speedup",
    file = null,
    original = demoURL,
    result = exampleURL,
    controller = null,
    serial = 0,
    showingOutput = true,
    clipMeta = null;
  const factors = { speedup: "2", label: "1" };
  const dict = {
    file: t("请选择不超过 256 MB 的 MP4。", "Choose an MP4 up to 256 MB."),
    tracks: t("需要单一视频轨道。请先导出一个独立片段。", "Export just one video track first."),
    codec: t("请用 H.264 编码的 MP4。", "Use an H.264 MP4."),
    dimensions: t(
      "请用宽高为偶数、宽 320 至 1920、高 128 至 1920、总像素不超过 1080p 的视频。",
      "Use even dimensions, 320–1920 wide by 128–1920 tall, up to 1920 × 1080 pixels.",
    ),
    rotation: t(
      "请把旋转或翻转写进画面，使用方形像素。",
      "Apply any rotation or flip to the pixels first. Use square pixels.",
    ),
    hdr: t("请用标准动态范围视频。", "Use a standard dynamic range video."),
    clock: t(
      "帧间隔不均或没有从零起算。请选择恒定帧率的独立片段。",
      "Frame times vary or do not start at zero. Use a single constant-rate clip.",
    ),
    length: t(
      "浏览器版最长 3 分钟，最多 10,800 帧。",
      "Up to 3 minutes and 10,800 frames in this browser tool.",
    ),
    fps: t("请用每秒 1 到 60 帧的恒定帧率视频。", "Use a constant rate from 1 to 60 frames per second."),
    few: t(
      "成片至少需要两帧。请减小倍速或使用长一点的片段。",
      "Output needs at least two frames. Try a smaller multiplier or a longer clip.",
    ),
    budget: t(
      "输出过大。请缩短视频或用本机脚本。",
      "The output would be large. Try a shorter clip or the local script.",
    ),
    check: t("没有通过导出复核。请尝试本机脚本。", "Output check failed. Try the local script."),
    decode: t("无法逐帧读取，请换一段 H.264 视频。", "Cannot read every frame. Try another H.264 clip."),
    encode: t(
      "浏览器无法编码这个尺寸。可用下方 Python 脚本。",
      "This size cannot be encoded here. Try the Python option below.",
    ),
    unsupported: t(
      "这个浏览器不支持本地视频编码。可换新版浏览器或用下方脚本。",
      "Local encoding is unavailable. Try an up-to-date browser or the script below.",
    ),
    canvas: t("本机可用内存不足。请试试短片。", "The video buffer is unavailable. Try a shorter clip."),
    cancelled: t("已停止这次生成。", "Render stopped."),
    speed: t("加速倍数请填 2 至 120 的整数。", "Choose a whole number from 2 to 120."),
    label: t(
      "请填已知倍速，0.001 至 1000 之间，最多三位小数。",
      "Enter the known multiplier from 0.001 to 1000, up to three decimals.",
    ),
    timing: t("请先载入逐帧采集时间。", "Load the frame timestamps first."),
    frames: t(
      "时间表行数与视频帧数不同。请逐帧对齐。",
      "The clip and timing table have different frame counts.",
    ),
    rateMismatch: t("填入的帧率和视频时间不匹配。", "The entered rate does not match this video."),
    rate: t(
      "请填写视频帧率，如 25 或 30000/1001。",
      "Enter the playback rate, such as 25 or 30000/1001.",
    ),
    size: t("请用不超过 10 MiB、12 万帧的时间表。", "Use a table up to 10 MiB and 120,000 frames."),
    header: t(
      "需要 frame_index,capture_s 两列，可另加 timestamp。",
      "Use frame_index,capture_s and optionally timestamp.",
    ),
    fields: t("列数或字段长度有误。", "Check the number or length of the fields."),
    short: t("至少需要两帧。", "Provide at least two frames."),
    index: t("帧号应从 0 开始连续递增。", "Frame numbers must run consecutively from 0."),
    order: t("采集时间必须严格递增。", "Capture times must increase strictly."),
    time: t("请用非负秒数。", "Use nonnegative seconds."),
    nominal: t("timestamp 与所填帧率不符。", "Playback timestamp does not match frame index / fps."),
    timeSpan: t("请用短于一天的独立片段。", "Use one clip shorter than a day."),
    read: t(
      "读取失败，请选纯数字的 UTF-8 表格。",
      "Could not read this file. Use a UTF-8 numeric table.",
    ),
    simulate: t(
      "示例原片仅配套内置时间表。要制作自己的字幕可直接用下方 SRT 或 VTT。",
      "Use the supplied table with the simulation. For your own table, choose a clip or save SRT / VTT directly.",
    ),
  };
  function clearMsg() {
    msg.textContent = "";
    err.hidden = true;
    err.textContent = "";
  }
  function explain(e) {
    const known = e instanceof Movie.ClipError || e instanceof FrameClock.TimingError;
    return (
      (known && e.line ? t("第 " + e.line + " 行，", "Line " + e.line + ". ") : "") +
        ((known ? dict[e.code] : "") || "") ||
      t(
        "请检查视频格式和本机编码支持，或改用下方脚本。",
        "Check the clip format and encoder support, or use the script below.",
      )
    );
  }
  function error(e) {
    clearMsg();
    if (e?.code === "cancelled") msg.textContent = dict.cancelled;
    else {
      err.textContent = explain(e);
      err.hidden = false;
    }
  }
  function clockUI() {
    const playing = !video.paused && !video.ended,
      ok = Number.isFinite(video.duration) && video.duration > 0;
    $("go").hidden = playing;
    $("pause").hidden = !playing;
    $("play").hidden = playing || !$("videoError").hidden;
    $("toggle").setAttribute("aria-label", playing ? t("暂停", "Pause") : t("播放", "Play"));
    $("play").setAttribute("aria-label", t("播放预览", "Play preview"));
    $("scrub").value = ok ? Math.round((1000 * video.currentTime) / video.duration) : 0;
    words("duration", ok ? video.currentTime.toFixed(2) + " / " + video.duration.toFixed(2) + "s" : "—");
  }
  function view(out) {
    showingOutput = !!(out && result);
    set($("before"), !showingOutput);
    set($("after"), showingOutput);
    $("switch").hidden = !result;
    $("videoError").hidden = true;
    video.pause();
    video.src = showingOutput ? result : original;
    video.load();
    const ex = !file;
    const info = showingOutput ? clipMeta : null;
    words("clockTag", info ? info.w + " × " + info.h : ex ? "25 FPS" : "MP4");
    words(
      "screenName",
      ex
        ? t("仿真示例", "Simulation")
        : showingOutput
          ? t("静音成片", "Silent output")
          : t("本机原片", "Local source"),
    );
    words(
      "clipInfo",
      info
        ? info.n + " → " + info.written + t(" 帧", " frames")
        : ex && showingOutput
          ? t("2× · 自制 MuJoCo 仿真", "2× · MuJoCo simulation")
          : ex
            ? t("原速 · 65 帧", "Source · 65 frames")
            : t("仅本机预览", "On-device preview"),
    );
    clockUI();
  }
  function toggle() {
    if (video.error) return;
    if (video.paused || video.ended) {
      if (video.ended) video.currentTime = 0;
      video.play().catch(() => {});
    } else video.pause();
  }
  $("before").onclick = () => view(false);
  $("after").onclick = () => view(true);
  $("toggle").onclick = $("play").onclick = video.onclick = toggle;
  video.addEventListener("error", () => {
    $("videoError").hidden = false;
    clockUI();
  });
  for (const e of ["loadedmetadata", "play", "playing", "timeupdate", "pause", "ended", "seeked"])
    video.addEventListener(e, clockUI);
  $("scrub").oninput = () => {
    if (video.duration > 0) video.currentTime = (Number($("scrub").value) / 1000) * video.duration;
  };
  function busy(on) {
    for (const el of [
      input,
      $("clear"),
      $("table"),
      $("factor"),
      $("fps"),
      $("raw"),
      $("srt"),
      $("vtt"),
      ...modeButtons,
    ])
      el.disabled = on;
    $("sim").disabled = on || !file;
    $("busy").hidden = !on;
    make.hidden = on;
    if (on) $("progress").value = 0;
  }
  function invalidate() {
    if (controller) controller.abort();
    controller = null;
    serial++;
    clearMsg();
    if (result && result !== exampleURL) forget(result);
    result = null;
    clipMeta = null;
    $("download").hidden = true;
    $("download").removeAttribute("href");
    if (showingOutput) view(false);
    busy(false);
  }
  function controls() {
    for (const el of modeButtons) set(el, el.dataset.mode === mode);
    const withTime = mode === "times";
    $("fixed").hidden = withTime;
    $("variable").hidden = !withTime;
    if (!withTime) $("factor").value = factors[mode];
    words(
      "factorLabel",
      mode === "speedup" ? t("原速片加快到", "Speed up by") : t("片中已有倍速", "Existing speed"),
    );
    words(
      "hint",
      mode === "speedup"
        ? t(
            "输入原速视频。取每 N 帧的首帧，标出倍速和原片时间。N 取 2 至 120 的整数。",
            "Start with real-time footage. Keep every Nth frame, showing speed and source time. Use a whole number from 2 to 120.",
          )
        : t(
            "保持当前速度，标注已知的固定倍数和片内时间。倍数由你提供。",
            "Keep the current speed. Label the clip with a known constant multiplier and time in the clip. You supply the speed.",
          ),
    );
    make.firstChild.nodeValue = file
      ? t("生成静音 MP4 ", "Render silent MP4 ")
      : t("生成示例 MP4 ", "Render sample MP4 ");
    words(
      "pick",
      file ? t("更换本机 MP4", "Choose another MP4") : t("拖入或选择 MP4", "Drop or choose an MP4"),
    );
    words(
      "current",
      file
        ? t("已选本机视频 · ", "Local clip · ") + (file.size / 1048576).toFixed(2) + " MiB"
        : t("正在使用 2.60 秒仿真原片", "Using the 2.60 s simulation"),
    );
    $("clear").hidden =
      !file && mode === "speedup" && factors.speedup === "2" && $("raw").value === exampleCSV;
    if (withTime) readout();
  }
  function table() {
    return FrameClock.read($("raw").value, $("fps").value);
  }
  function readout() {
    try {
      const x = table();
      const uniform = x.elapsed.every((s, i) => {
        const expected = (i * x.speed.d) / x.speed.n;
        return Math.abs(s - expected) <= Math.max(0.00001, expected * 1.2e-7);
      });
      const note = uniform
        ? t(
            " 这组间隔与播放时间吻合。请确认采集时间来自设备记录。",
            " Times align with playback. Check that the readings came from the device.",
          )
        : "";
      words(
        "reading",
        t(
          x.n +
            " 帧，播放 " +
            x.duration.toFixed(3) +
            " 秒，采集跨度 " +
            x.span.toFixed(3) +
            " 秒。最长间隔 " +
            x.peak.toFixed(3) +
            " 秒，在第 " +
            x.peakAt +
            " 帧之前（从 0 起）。",
          x.n +
            " frames · " +
            x.duration.toFixed(3) +
            " s playback · " +
            x.span.toFixed(3) +
            " s capture span. Largest gap " +
            x.peak.toFixed(3) +
            " s before frame #" +
            x.peakAt +
            ".",
        ) + note,
      );
    } catch (e) {
      words("reading", $("raw").value ? explain(e) : "");
    }
  }
  function reset() {
    invalidate();
    if (original !== demoURL) forget(original);
    original = demoURL;
    file = null;
    input.value = "";
    $("table").value = "";
    $("sim").checked = true;
    $("sim").disabled = true;
    $("raw").value = exampleCSV;
    $("fps").value = "25";
    factors.speedup = "2";
    factors.label = "1";
    result = exampleURL;
    mode = "speedup";
    controls();
    view(true);
  }
  function selectFile(f) {
    if (!f || controller) return;
    const replacing = !!file;
    const clearTimes = replacing && !!$("raw").value.trim();
    invalidate();
    if (original !== demoURL) forget(original);
    file = null;
    original = demoURL;
    if (!/\.mp4$/i.test(f.name) || !f.size || f.size > 256 * 1024 * 1024) {
      reset();
      error(new Movie.ClipError("file"));
      return;
    }
    file = f;
    original = object(f);
    $("sim").disabled = false;
    $("sim").checked = false;
    if (replacing || $("raw").value === exampleCSV) {
      $("raw").value = "";
      $("fps").value = "";
    }
    if (replacing) factors.label = "1";
    controls();
    view(false);
    if (clearTimes || (replacing && mode === "label"))
      msg.textContent = t(
        "更换视频后已清空原时间表，片中已有倍速重置为 1×。请核对新片。",
        "New clip. Cleared the previous table and reset the existing speed to 1×. Check the new clip.",
      );
  }
  $("clear").onclick = reset;
  input.onchange = () => {
    selectFile(input.files?.[0]);
    input.value = "";
  };
  for (const ev of ["dragenter", "dragover", "dragleave", "drop"])
    window.addEventListener(ev, (e) => {
      e.preventDefault();
      const inside = $("studio").contains(e.target);
      $("drop").classList.toggle("over", inside && (ev === "dragover" || ev === "dragenter"));
      if (inside && ev === "drop" && !controller) {
        const files = e.dataTransfer?.files;
        if (files?.length === 1) selectFile(files[0]);
        else error(new Movie.ClipError("file"));
      }
    });
  for (const btn of modeButtons)
    btn.onclick = () => {
      if (mode === btn.dataset.mode) return;
      invalidate();
      mode = btn.dataset.mode;
      controls();
    };
  $("factor").oninput = () => {
    invalidate();
    factors[mode] = $("factor").value;
    $("clear").hidden = false;
  };
  $("sim").onchange = () => {
    invalidate();
    $("clear").hidden = false;
  };
  for (const el of [$("fps"), $("raw")])
    el.oninput = () => {
      invalidate();
      readout();
      $("clear").hidden = false;
    };
  $("table").onchange = async () => {
    const f = $("table").files?.[0];
    if (!f) return;
    invalidate();
    $("table").value = "";
    $("raw").value = "";
    words("reading", "");
    $("clear").hidden = false;
    const token = serial;
    try {
      if (f.size > FrameClock.maxBytes) throw new FrameClock.TimingError("size");
      const text = new TextDecoder("utf-8", { fatal: true }).decode(await f.arrayBuffer());
      if (token !== serial) return;
      $("raw").value = text;
      if (!file && $("fps").value === "25") $("fps").value = "";
      readout();
    } catch (e) {
      if (token === serial)
        error(e instanceof FrameClock.TimingError ? e : new FrameClock.TimingError("read"));
    }
  };
  $("saveTable").onclick = () =>
    save(new Blob([exampleCSV], { type: "text/csv" }), "frame-clock-example.csv");
  for (const kind of ["srt", "vtt"])
    $(kind).onclick = () => {
      clearMsg();
      try {
        save(
          new Blob([FrameClock.subtitle(table(), kind)], {
            type: kind === "srt" ? "application/x-subrip" : "text/vtt",
          }),
          "capture." + kind,
        );
      } catch (e) {
        error(e);
      }
    };
  $("cancel").onclick = () => controller?.abort();
  make.onclick = async () => {
    if (controller) return;
    invalidate();
    const token = serial;
    controller = new AbortController();
    busy(true);
    video.pause();
    msg.textContent = t("正在读取帧时间…", "Reading video timestamps…");
    try {
      const timing = mode === "times" ? table() : null;
      if (timing && !file && ($("raw").value !== exampleCSV || $("fps").value !== "25"))
        throw new Movie.ClipError("simulate");
      const raw = $("factor").value.trim();
      if (mode !== "times" && !/^\d{1,5}(?:\.\d{1,3})?$/.test(raw))
        throw new Movie.ClipError(mode === "speedup" ? "speed" : "label");
      const value = Number(raw);
      const x = await Movie.run(file || sample, {
        mode,
        value,
        simulation: !file || $("sim").checked,
        timing,
        signal: controller.signal,
        progress: (i, n) => {
          if (token !== serial) return;
          $("progress").value = i / n;
          msg.textContent = t("处理进度 ", "Processing ") + i + " / " + n;
        },
      });
      if (token !== serial) return;
      clipMeta = x;
      result = object(x.blob);
      $("download").href = result;
      $("download").hidden = false;
      msg.textContent =
        t("已检查输出帧数和时长。", "Checked output frame count and duration. ") +
        x.written +
        t(" 帧 · ", " frames · ") +
        x.seconds.toFixed(3) +
        " s · " +
        (x.blob.size / 1048576).toFixed(2) +
        " MiB";
      view(true);
    } catch (e) {
      if (token === serial) error(e);
    } finally {
      if (token === serial) {
        controller = null;
        busy(false);
      }
    }
  };
  reset();

  const pretty = (x) => x.toLocaleString("en-US");
  const names = t(["视频播放", "采集跨度", "记录起止"], ["Playback", "Capture span", "Logged interval"]);
  const C = BUILT.charts.clocks;
  const range = $("seconds");
  function conditions() {
    const key = $("robot").value,
      c = C[key],
      robot = $("robot").selectedOptions[0].textContent,
      value = Number(range.value);
    const path = BUILT.base + (zh ? "zh/" : "") + "#study/" + key + "/" + value;
    return { key, robot, c, value, path, counts: c.series.map((series) => series[value]) };
  }
  function update() {
    const { key, c, value, path, counts } = conditions();
    words(
      "cohort",
      t(
        pretty(c.good) + " 次成功 / " + pretty(c.shared) + " 条记录",
        pretty(c.good) + " successes / " + pretty(c.shared) + " records",
      ),
    );
    words("secondsOut", String(value));
    range.setAttribute("aria-valuetext", value + t(" 秒", " seconds"));
    for (const btn of document.querySelectorAll("[data-s]")) set(btn, Number(btn.dataset.s) === value);
    counts.forEach((n, k) => {
      words("count" + k, pretty(n));
      $("bar" + k).setAttribute("width", (100 * n) / c.good + "%");
    });
    const a = pretty(c.any),
      b = pretty(c.gap),
      n = pretty(c.good);
    words(
      "gapText",
      t(
        "采集跨度是第一帧到最后一帧的时间差。这 " +
          n +
          " 次成功中，" +
          a +
          " 次有相邻采样间隔超过一秒。在其中 " +
          b +
          " 次里，这些间隔合计超过整段采集跨度的一半。",
        "Capture spans the first to last sample. Of " +
          n +
          " successes, " +
          a +
          " had gaps over one second. In " +
          b +
          " of them, those gaps added up to more than half the capture span.",
      ),
    );
    words(
      "subset",
      t(
        "公开赛道" +
          (key === "pooled" ? "" : "该机型") +
          "有 " +
          pretty(c.trials) +
          " 条记录，保留配对完整的 " +
          pretty(c.paired) +
          " 条，其中标为成功 " +
          pretty(c.full) +
          " 条。再要求起止时间完整且递增，留下 " +
          pretty(c.shared) +
          " 条记录、" +
          n +
          " 次成功。",
        "Of " +
          pretty(c.trials) +
          " open-track records in this selection, " +
          pretty(c.paired) +
          " had a partner and " +
          pretty(c.full) +
          " of those succeeded. Requiring a positive interval between logged endpoints leaves " +
          pretty(c.shared) +
          " records, " +
          n +
          " marked successful.",
      ),
    );
    $("share").href = path;
    if (location.hash.startsWith("#study") || document.activeElement?.closest("#study"))
      $("lang").href = BUILT.base + (zh ? "" : "zh/") + "#study/" + key + "/" + value;
    words("savedPic", "");
  }
  function focusStudy() {
    const matched = /^#study\/(pooled|franka|bimanual-yam|so101)\/([1-9]\d{0,2})$/.exec(location.hash);
    if (!matched || Number(matched[2]) > 180) return;
    $("robot").value = matched[1];
    range.value = matched[2];
    update();
    $("study").scrollIntoView({ block: "start" });
  }
  range.oninput = update;
  $("robot").onchange = update;
  for (const btn of document.querySelectorAll("[data-s]"))
    btn.onclick = () => {
      range.value = btn.dataset.s;
      update();
    };
  function chart() {
    const { robot, c, value, path, counts } = conditions();
    const image = document.createElement("canvas");
    image.width = 1200;
    image.height = 1310;
    const ctx = image.getContext("2d");
    function block(x, y, w, h, color) {
      ctx.fillStyle = color;
      ctx.fillRect(x, y, w, h);
    }
    const ink = "#142933",
      teal = "#006556",
      paper = "#f6f7f1",
      muted = "#485b65";
    function text(s, x, y, px, bold = 500, color = ink, width = 1040) {
      ctx.fillStyle = color;
      ctx.font = bold + " " + px + 'px Arial, "PingFang SC", sans-serif';
      ctx.fillText(s, x, y, width);
    }
    block(0, 0, 1200, 1310, paper);
    block(0, 0, 1200, 20, teal);
    text("ShiftMix   /   Frame Clock", 80, 105, 38, 700);
    text(robot, 780, 105, 33, 650, teal, 340);
    text(t(value + " 秒内有多少次？", "Within " + value + " seconds?"), 80, 242, 87, 760);
    text(
      t(
        "同样的 " + pretty(c.good) + " 次成功，三种计时。",
        "Same " + pretty(c.good) + " successes. Three clocks.",
      ),
      80,
      317,
      46,
      570,
    );
    const palette = ["#355daa", teal, "#b9472b"];
    counts.forEach((x, i) => {
      const y = 433 + i * 152;
      text(names[i], 80, y, 40, 650);
      ctx.textAlign = "right";
      text(pretty(x) + " / " + pretty(c.good), 1120, y, 49, 730);
      ctx.textAlign = "left";
      block(80, y + 30, 1040, 34, "#dde4df");
      block(80, y + 30, (1040 * x) / c.good, 34, palette[i]);
    });
    text(
      t(
        "播放 = 帧数 ÷ 标称帧率   ·   采集 = 首帧至末帧",
        "Playback = frames / fps. Capture = first to last sample.",
      ),
      80,
      901,
      32,
      550,
      muted,
    );
    text(
      t(
        "记录起止 = 结束减开始。三者均未给出任务完成时刻。",
        "Logged end minus start. None measures time to task success.",
      ),
      80,
      956,
      32,
      550,
      muted,
    );
    block(80, 1014, 1040, 2, "#c0c9c5");
    text(
      t(
        pretty(c.shared) + " 条配对记录具备三种时长，" + pretty(c.good) + " 次标为成功。",
        pretty(c.shared) + " matched records with all clocks, " + pretty(c.good) + " marked successful.",
      ),
      80,
      1093,
      33,
      590,
    );
    text(
      "RoboColosseum 25K   /   92ce78c   ·   Nguyen et al.   ·   Apache-2.0",
      80,
      1160,
      28,
      500,
      muted,
    );
    text(path, 80, 1236, 29, 590, teal);
    return image;
  }
  $("picture").onclick = () =>
    chart().toBlob((blob) => {
      if (!blob) {
        words(
          "savedPic",
          t("图片导出失败，可以使用条件链接。", "Image export failed. Use the link to this view."),
        );
        return;
      }
      save(blob, "frame-clock.png");
      words(
        "savedPic",
        t("图中仅含所选公开数据。", "The chart contains only the selected public counts."),
      );
    }, "image/png");
  window.addEventListener("hashchange", focusStudy);
  update();
  $("lang").href = BUILT.base + (zh ? "" : "zh/");
  if (location.hash.startsWith("#study/")) requestAnimationFrame(focusStudy);
})();
