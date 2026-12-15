/* DOM and browser adapters. No cookies, network calls or local persistence. */
(() => {
  const $ = (id) => document.getElementById(id),
    select = (sel) => [...document.querySelectorAll(sel)];
  const zh = document.documentElement.lang.startsWith("zh"),
    tr = (a, b) => (zh ? a : b);
  const group = (q, f) => select(q).forEach(f);
  const put = (id, msg) => {
    $(id).textContent = msg;
  };
  const fmt = (n) => n.toLocaleString("en-US");
  const on = (id, event, handler) => $(id).addEventListener(event, handler);
  const btn = (text, fn) => {
    const b = document.createElement("button");
    b.textContent = text;
    b.addEventListener("click", fn);
    return b;
  };
  const valid = (test, code) => {
    if (!test) throw Object.assign(new Error(code), { code });
  };
  function percentage(n, d) {
    if (n === 0 || n === d) return n === 0 ? "0" : "100";
    if (n / d < 0.0001) return "<0.01";
    if (n / d > 0.9999) return ">99.99";
    return ((100 * n) / d).toFixed(2);
  }
  function download(filename, body) {
    const url = URL.createObjectURL(new Blob([body], { type: "text/csv;charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 20000);
  }
  const palette = (() => {
    const stops = [
      [0, 5, 24, 24],
      [1, 18, 119, 123],
      [49, 48, 198, 191],
      [97, 161, 246, 191],
      [158, 246, 245, 114],
      [209, 252, 149, 89],
      [255, 255, 109, 73],
    ];
    const colors = new Uint8ClampedArray(256 * 4);
    let k = 1;
    for (let v = 0; v < 256; v++) {
      if (v > stops[k][0]) k++;
      const a = stops[k - 1],
        b = stops[k],
        s = (v - a[0]) / (b[0] - a[0]);
      for (let c = 0; c < 3; c++) colors[4 * v + c] = a[1 + c] * (1 - s) + b[1 + c] * s;
      colors[4 * v + 3] = 255;
    }
    return colors;
  })();
  function display(canvas, profile, level, mark = false) {
    const { pixels, width, height, over } = profile;
    if (canvas.width !== width) canvas.width = width;
    if (canvas.height !== height) canvas.height = height;
    const ctx = canvas.getContext("2d", { alpha: false });
    const data = ctx.createImageData(width, height);
    const out = data.data,
      marked = [];
    const circles = mark && over[level] > 0 && over[level] <= 15;
    for (let i = 0; i < pixels.length; i++) {
      const v = pixels[i] > level ? pixels[i] * 4 : 0;
      if (circles && v) marked.push(i);
      const k = i * 4;
      out[k] = palette[v];
      out[k + 1] = palette[v + 1];
      out[k + 2] = palette[v + 2];
      out[k + 3] = 255;
    }
    ctx.putImageData(data, 0, 0);
    if (circles) {
      ctx.strokeStyle = "#ddfa78";
      ctx.lineWidth = 0.9;
      for (const i of marked) {
        ctx.beginPath();
        ctx.arc((i % width) + 0.5, Math.floor(i / width) + 0.5, 4, 0, 2 * Math.PI);
        ctx.stroke();
      }
    }
    return circles;
  }
  function profile(pixels, width, height) {
    return { pixels, width, height, ...StartCheck.distribution(pixels) };
  }
  const stories = tr(
    {
      first: [
        "向量一样，",
        "场景变了。",
        "两次重启，任务、种子和稳定后的状态向量都相同。再查台面，灶台的位置相差 15.62 毫米。",
      ],
      tiny: [
        "只差一级，",
        "九个像素。",
        "在 RPent 本地接口返回的画面里，九个像素的最大通道差都只有 1。把阈值从 0 调到 1 试试。",
      ],
      quiet: [
        "向量变了，",
        "画面没变。",
        "状态向量中最大的绝对差约为 1.65 × 10⁻¹⁴。两张主画面逐像素一致。这项任务未列出静物。",
      ],
      control: [
        "再多固定",
        "一个种子。",
        "在隔离进程里，重置前额外固定 NumPy 旧版随机流。回到第一个任务，这一对的静物、状态和画面都一致。",
      ],
      far: [
        "同一个向量，",
        "相差三厘米。",
        "常规设置下能比较静物的 50 对里，这一对位移最大。任务、种子和稳定后的状态向量都一样。",
      ],
      pixels: [
        "一张图里，",
        "变了四分之一。",
        "常规设置下的 80 对里，这一对的主画面有差异的像素最多。静物位置和状态向量也都有变化。",
      ],
    },
    {
      first: [
        "Same vector.",
        "Different scene.",
        "Two fresh starts. The task, seed and settled state vector match exactly. The stove sits 15.62 mm away from its first position.",
      ],
      tiny: [
        "Nine pixels.",
        "One level.",
        "In these frames returned by the local RPent factory, the largest channel change is just one. Try moving the threshold from 0 to 1.",
      ],
      quiet: [
        "New bytes.",
        "Same image.",
        "The largest absolute state change is about 1.65 × 10⁻¹⁴. All main camera pixels agree. No fixtures were listed for this task.",
      ],
      control: [
        "One extra seed.",
        "A match.",
        "Return to case 01 and seed NumPy’s legacy stream before reset in isolated processes. Here the poses, state and views agree.",
      ],
      far: [
        "Same vector.",
        "33 mm apart.",
        "The largest fixture shift among 50 comparable pairs in the ordinary setup. Both starts share the task, seed and exact settled state vector.",
      ],
      pixels: [
        "Over a quarter",
        "of pixels differ.",
        "This pair has the most changed main camera pixels among the 80 ordinary pairs. Both the fixture positions and the state vector changed.",
      ],
    },
  );
  const ids = select("[data-demo]").map((x) => x.dataset.demo);
  let active = "first",
    demo;
  function galleryMeter() {
    const v = Number($("level").value),
      n = demo.over[v];
    const rings = display($("map"), demo, v, true);
    put("levelN", v);
    put("meter", fmt(n) + " / 65,536");
    const label = rings
      ? tr(
          "圆圈标出每个超出阈值的像素。圆圈本身不计入数量。",
          "Rings mark individual pixels above the threshold. The rings do not count as pixels.",
        )
      : !n
        ? demo.peak === 0
          ? tr(
              "两个画面完全相同，所以图中没有亮点。",
              "No bright marks. The two main camera images agree pixel for pixel.",
            )
          : tr(
              "没有像素超过这个阈值。最大通道差为 ",
              "Nothing above this threshold. The largest change is ",
            ) +
            demo.peak +
            tr("。", ".")
        : tr(
            "亮点表示同一位置的 RGB 值变了。拖动阈值，滤掉细小变化。",
            "Light marks show where RGB values changed. Raise the threshold to hide small changes.",
          );
    put("caption", label);
    $("map").setAttribute("aria-label", tr("超过阈值的像素数为 ", "Pixels above threshold ") + fmt(n));
  }
  function gallery(id) {
    const d = DATA.maps[id];
    active = id;
    const e = d.suite
      .slice(7)
      .split("_")
      .map((s) => s[0].toUpperCase() + s.slice(1))
      .join(" ");
    put(
      "caseLabel",
      [
        d.mode === "factory" ? "RPent" : "LIBERO-PRO",
        e + " " + String(d.task).padStart(2, "0"),
        tr("种子 ", "Seed ") + d.seed,
      ].join("　/　"),
    );
    const [line1, line2, copy] = stories[id];
    const accent = document.createElement("em");
    accent.textContent = line2;
    $("headline").replaceChildren(line1, document.createElement("br"), accent);
    put("deck", copy);
    const mm = document.createElement("small");
    mm.textContent = " mm";
    if (d.metres === null) put("poseFact", d.bodies === 0 ? tr("无静物", "None") : tr("未记录", "N/A"));
    else $("poseFact").replaceChildren((d.metres * 1000).toFixed(2), mm);
    const pct = document.createElement("small");
    pct.textContent = "%";
    $("rgbFact").replaceChildren(percentage(d.pixels, 65536), pct);
    group("[data-demo]", (el) => {
      if (el.dataset.demo === id) el.setAttribute("aria-current", "true");
      else el.removeAttribute("aria-current");
    });
    demo = profile(StartCheck.unpack(d.data, 65536), 256, 256);
    $("level").value = "0";
    galleryMeter();
  }
  on("level", "input", galleryMeter);
  for (const [id, step] of [
    ["back", -1],
    ["forth", 1],
  ])
    on(id, "click", () => go(ids[(ids.indexOf(active) + step + ids.length) % ids.length]));
  function renderMatrix(key) {
    const { cells, matched, poses, n } = DATA.panels[key];
    ["eqsame", "eqdiff", "diffsame", "diffdiff"].forEach((id, i) => put(id, cells[i]));
    put(
      "sentence",
      tr(
        "向量完全相同的 " + (cells[0] + cells[1]) + " 对里，有 " + cells[1] + " 对的主画面变了。",
        "The state matched in " +
          (cells[0] + cells[1]) +
          " pairs. The main view differed in " +
          cells[1] +
          " of those.",
      ),
    );
    put(
      "extraResult",
      tr(
        "常规设置下，" +
          n +
          " 对中有 " +
          poses +
          " 对可比较静物，位姿均有变化。对照设置中，" +
          matched +
          "/" +
          n +
          " 对的稳定向量和两路 RGB 都逐字节一致。",
        "All " +
          poses +
          " pairs with recorded fixtures out of " +
          n +
          " ordinary pairs show pose changes. With extra seeding, " +
          matched +
          " of " +
          n +
          " pairs match on settled state and both RGB views.",
      ),
    );
    group("[data-panelset]", (b) => b.setAttribute("aria-pressed", String(key === b.dataset.panelset)));
  }
  group("[data-panelset]", (b) => b.addEventListener("click", () => renderMatrix(b.dataset.panelset)));

  const errors = tr(
    {
      picSize: "PNG 上限为 24 MiB、4,096 像素每边、8,388,608 像素总计。",
      shape: "两张图的尺寸不同。请从同一相机导出原始尺寸的两张图。",
      format: "请选择 8 位 RGB 或灰度的静态 PNG，不支持索引色或动画。",
      alpha: "有透明或半透明像素。请重新导出不透明图片。",
      size: "每份清单不能超过 8 MiB。",
      ascii: "只支持 ASCII 文本，可带单个 UTF-8 BOM。",
      rows: "需要 1 到 4,096 条记录。",
      header: "表头不符。请使用工具包生成的 CSV。",
      long: "单行不能超过 20,000 个字符。",
      suite: "任务组名无效。",
      columns: "字段数量不正确。",
      integer: "需要非负整数，不能有多余的前导零，最大 2147483647。",
      digest: "需要 64 位小写十六进制摘要或问号。",
      quaternion: "需要单位四元数。",
      fixture: "静物编号、位置或旋转字段有误。",
      duplicate: "任务组、任务、种子和重复号组合重复。",
    },
    {
      picSize: "Limit of 24 MiB per PNG, 4,096 pixels per side and 8,388,608 pixels in total.",
      shape: "Dimensions differ. Export both views at the same native resolution.",
      format: "Use static 8-bit RGB or grayscale PNGs. Indexed color and animation are unsupported.",
      alpha: "At least one pixel has transparency. Use opaque images.",
      size: "Maximum 8 MiB per manifest.",
      ascii: "Use ASCII with at most one UTF-8 BOM.",
      rows: "Expected 1 to 4,096 records.",
      header: "Header mismatch. Use a CSV generated by the kit.",
      long: "Maximum 20,000 characters per row.",
      suite: "Invalid suite identifier.",
      columns: "Unexpected number of fields.",
      integer: "Expected an integer from 0 to 2147483647 with no extra leading zeros.",
      digest: "Expected 64 lowercase hexadecimal digits or a question mark.",
      quaternion: "Expected a unit quaternion.",
      fixture: "Invalid fixture ID, position or rotation.",
      duplicate: "Duplicate suite, task, seed and repeat.",
    },
  );
  function status(id, s = "", bad = false) {
    put(id, s);
    $(id).classList.toggle("bad", bad);
  }
  function failure(id, e, side = "") {
    const line = e.line ? tr("第 " + e.line + " 行", "Line " + e.line) : "";
    const message =
      errors[e.code] || tr("无法读取，请检查文件。", "Could not read this input. Check the file.");
    status(id, [side, line, message].filter(Boolean).join(" · "), true);
  }
  function pngSize(buffer) {
    const v = new DataView(buffer);
    valid(
      v.byteLength >= 45 &&
        v.getUint32(0) === 0x89504e47 &&
        v.getUint32(4) === 0x0d0a1a0a &&
        v.getUint32(8) === 13 &&
        v.getUint32(12) === 0x49484452,
      "format",
    );
    const w = v.getUint32(16),
      h = v.getUint32(20);
    valid(w > 0 && h > 0 && w <= 4096 && h <= 4096 && w * h <= 8388608, "picSize");
    valid(v.getUint8(24) === 8 && [0, 2, 4, 6].includes(v.getUint8(25)), "format");
    let pos = 33,
      ends = false,
      data = false,
      count = 0;
    while (pos < buffer.byteLength) {
      valid(!ends && pos + 12 <= v.byteLength && ++count <= 32768, "format");
      const n = v.getUint32(pos),
        type = v.getUint32(pos + 4);
      valid(
        pos + 12 + n <= v.byteLength && ![0x6163544c, 0x6663544c, 0x66644154, 0x49484452].includes(type),
        "format",
      );
      if (type === 0x49444154) data = true;
      if (type === 0x49454e44) {
        valid(n === 0, "format");
        ends = true;
      }
      pos += n + 12;
    }
    valid(ends && data, "format");
    return [w, h];
  }
  async function readPng(file, expected) {
    valid(file.size <= 24 * 1024 * 1024, "picSize");
    const buf = await file.arrayBuffer();
    const [width, height] = pngSize(buf);
    if (expected) valid(width === expected.width && height === expected.height, "shape");
    const url = URL.createObjectURL(new Blob([buf], { type: "image/png" }));
    const canvas = document.createElement("canvas");
    try {
      const image = new Image();
      await new Promise((ok, bad) => {
        image.onload = ok;
        image.onerror = () => bad({ code: "format" });
        image.src = url;
      });
      valid(image.naturalWidth === width && image.naturalHeight === height, "format");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d", { willReadFrequently: true, colorSpace: "srgb" });
      ctx.drawImage(image, 0, 0);
      const rgba = ctx.getImageData(0, 0, width, height).data;
      return { width, height, rgba };
    } finally {
      URL.revokeObjectURL(url);
      canvas.width = canvas.height = 1;
    }
  }
  const pictures = [$("picA"), $("picB")];
  let current = null,
    readNumber = 0,
    frame = 0;
  function picReset(clear) {
    readNumber++;
    current = null;
    cancelAnimationFrame(frame);
    if (clear) pictures.forEach((p) => (p.value = ""));
    $("comparePane").hidden = true;
    $("localMap").width = 1;
    $("localMap").height = 1;
    put("fileHeading", "");
    put("pixelTotal", "");
    put("pixelDetails", "");
    status("picMessage");
    $("cut").value = "0";
  }
  function renderPixels() {
    if (!current) return;
    const limit = Number($("cut").value);
    const n = current.over[limit],
      total = current.pixels.length;
    put("cutN", limit);
    put("pixelTotal", fmt(n) + " / " + fmt(total));
    put(
      "pixelDetails",
      percentage(n, total) +
        tr("% 的像素超过阈值。最大通道差为 ", "% above the threshold. Largest channel change ") +
        current.peak +
        tr("。", "."),
    );
    group("[data-cut]", (b) => b.setAttribute("aria-pressed", String(Number(b.dataset.cut) === limit)));
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      if (current) display($("localMap"), current, limit);
    });
  }
  function showPixels(p, example) {
    current = p;
    status(
      "picMessage",
      example
        ? tr(
            "演示使用上方所选的实测差异，不含原始图像。",
            "Demo from the selected case above, using measured differences only.",
          )
        : tr("比较完成。只在本页处理。", "Compared locally in this page."),
    );
    put(
      "fileHeading",
      (example
        ? tr("实测案例 ", "Case ") + String(ids.indexOf(active) + 1).padStart(2, "0")
        : tr("本地图片", "Local images")) +
        " · " +
        p.width +
        " × " +
        p.height,
    );
    $("comparePane").hidden = false;
    renderPixels();
  }
  async function handlePics() {
    picReset(false);
    const ticket = readNumber;
    const [x, y] = pictures.map((p) => p.files[0]);
    if (!x || !y) {
      if (x || y) status("picMessage", tr("还需要另一张图片。", "Select the other image."));
      return;
    }
    status("picMessage", tr("正在本地解码…", "Decoding locally…"));
    let side = "A";
    try {
      const a = await readPng(x);
      if (ticket !== readNumber) return;
      side = "B";
      const b = await readPng(y, a);
      if (ticket !== readNumber) return;
      side = "";
      showPixels(profile(StartCheck.pixelGap(a.rgba, b.rgba), a.width, a.height), false);
    } catch (e) {
      if (ticket === readNumber) failure("picMessage", e, side);
    }
  }
  pictures.forEach((p) => p.addEventListener("change", handlePics));
  on("samplePics", "click", () => {
    picReset(true);
    showPixels(demo, true);
  });
  on("clearPics", "click", () => picReset(true));
  on("cut", "input", renderPixels);
  group("[data-cut]", (b) =>
    b.addEventListener("click", () => {
      $("cut").value = b.dataset.cut;
      renderPixels();
    }),
  );
  on("saveCounts", "click", () => {
    if (!current) return;
    const table = ["width,height,threshold_exclusive,pixels_above,pixels_total,peak_delta"];
    current.over.forEach((n, i) =>
      table.push([current.width, current.height, i, n, current.pixels.length, current.peak].join(",")),
    );
    download("pixel-counts.csv", table.join("\n") + "\n");
  });

  const logs = [$("left"), $("right"), $("plan")];
  let rows = [],
    logTicket = 0;
  const classes = tr(
    { all: "全部", changed: "有差异", state_only: "仅状态不同", unknown: "待核对", match: "已比项一致" },
    { all: "All", changed: "Changed", state_only: "State only", unknown: "Unknown", match: "Match" },
  );
  const flags = tr(
    {
      row: "行号",
      spec: "任务定义",
      initial: "初始向量",
      state: "状态",
      rgb: "主画面",
      depth: "主深度",
      wrist: "腕部画面",
      wrist_depth: "腕部深度",
      poses: "静物位姿",
      bodies: "静物列表",
      position: "位置",
      rotation: "旋转",
      extra: "计划外",
      no_left: "缺 A",
      no_right: "缺 B",
    },
    {
      row: "Row",
      spec: "Task spec",
      initial: "Initial vector",
      state: "State",
      rgb: "Main RGB",
      depth: "Main depth",
      wrist: "Wrist RGB",
      wrist_depth: "Wrist depth",
      poses: "Poses",
      bodies: "Fixtures",
      position: "Position",
      rotation: "Rotation",
      extra: "Not planned",
      no_left: "Missing A",
      no_right: "Missing B",
    },
  );
  function reason(f) {
    return f.endsWith("_missing") ? tr("缺", "Missing ") + flags[f.slice(0, -8)] : flags[f];
  }
  function filtered(key) {
    const subset = key === "all" ? rows : rows.filter((r) => r.status === key);
    const body = document.createDocumentFragment();
    const columns = select("#pairs th").map((th) => th.textContent);
    for (const r of subset.slice(0, 80)) {
      const row = document.createElement("tr");
      row.dataset.result = r.status;
      for (const value of [
        ...r.id.split(","),
        classes[r.status],
        r.mm === null ? "—" : String(Number(r.mm.toPrecision(6))),
        r.flags.map(reason).join(" · ") || "—",
      ]) {
        const td = document.createElement("td");
        td.dataset.label = columns[row.children.length];
        td.textContent = value;
        row.append(td);
      }
      body.append(row);
    }
    $("tdata").replaceChildren(body);
    $("tdata").closest(".tablewrap").scrollTop = 0;
    put(
      "limit",
      tr(
        "当前筛选显示 " +
          Math.min(80, subset.length) +
          " / " +
          subset.length +
          " 条，导出包括全部 " +
          rows.length +
          " 条。",
        "Showing " +
          Math.min(80, subset.length) +
          " of " +
          subset.length +
          " in this filter. Export includes all " +
          rows.length +
          " entries.",
      ),
    );
    group("#summary button", (b) => b.setAttribute("aria-pressed", String(key === b.dataset.filter)));
  }
  function showPairs(records, example) {
    rows = records;
    status(
      "logMessage",
      example
        ? tr("示例使用常规设置的 80 对，包含计划。", "Example with all 80 ordinary pairs and a plan.")
        : tr("核对完成。", "Compared locally.") +
            (!logs[2].files[0]
              ? tr(
                  " 未载入计划，双方都缺的记录无法识别。",
                  " No plan. Runs absent on both sides will not appear.",
                )
              : ""),
    );
    const frag = document.createDocumentFragment();
    for (const [key, label] of Object.entries(classes)) {
      const n = key === "all" ? rows.length : rows.filter((r) => r.status === key).length;
      const b = btn(label + " " + fmt(n), () => filtered(key));
      b.dataset.filter = key;
      frag.append(b);
    }
    $("summary").replaceChildren(frag);
    $("pairs").hidden = false;
    filtered("all");
  }
  function resetLogs(clear) {
    logTicket++;
    if (clear) logs.forEach((p) => (p.value = ""));
    rows = [];
    $("pairs").hidden = true;
    $("summary").replaceChildren();
    $("tdata").replaceChildren();
    put("limit", "");
    status("logMessage");
  }
  async function handleLogs() {
    resetLogs(false);
    const ticket = logTicket,
      files = logs.map((p) => p.files[0]);
    if (!files[0] || !files[1]) {
      if (files.some(Boolean))
        status("logMessage", tr("需要 A 和 B 两份清单。", "Select both A and B manifests."));
      return;
    }
    let i = 0;
    status("logMessage", tr("正在核对…", "Checking…"));
    try {
      const maps = [];
      for (; i < 3; i++) {
        if (!files[i]) break;
        valid(files[i].size <= StartCheck.LIMIT, "size");
        const buf = await files[i].arrayBuffer();
        if (ticket !== logTicket) return;
        let raw;
        try {
          raw = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(buf);
        } catch (_) {
          throw { code: "ascii" };
        }
        maps.push(StartCheck.parse(raw, i === 2));
      }
      showPairs(StartCheck.compare(...maps), false);
    } catch (e) {
      if (ticket === logTicket) failure("logMessage", e, ["A", "B", tr("计划", "Plan")][i]);
    }
  }
  logs.forEach((p) => p.addEventListener("change", handleLogs));
  on("load80", "click", () => {
    resetLogs(true);
    showPairs(StartCheck.compare(...DATA.examples.map((s, i) => StartCheck.parse(s, i === 2))), true);
  });
  on("clearLogs", "click", () => resetLogs(true));
  on("saveRows", "click", () => {
    if (rows.length) download("paired-starts.csv", StartCheck.csv(rows));
  });
  on("savePlan", "click", () => download("plan.csv", DATA.examples[2]));

  const suites = [...new Set(DATA.banks.map((r) => r[0]))];
  const suite = $("suite"),
    task = $("task");
  for (const value of suites) suite.add(new Option(value, value));
  for (let n = 0; n < 10; n++) task.add(new Option(n, n));
  function bank() {
    const r = DATA.banks.find(([s, t]) => s === suite.value && t === Number(task.value));
    const [s, t, count, file] = r;
    put("filename", file);
    $("inventory").classList.toggle("bad", !count);
    put("bankTitle", s + " · " + tr("任务 ", "Task ") + t);
    if (count === 0) {
      put(
        "bankStatus",
        tr(
          "文件存在，但数组为空，没有可选的初始向量。先核对版本和文件，再启动。",
          "The file exists but contains zero starting states. Verify the revision and file before launching.",
        ),
      );
      return;
    }
    let seed;
    try {
      seed = StartCheck.uint($("seed").value);
    } catch (_) {
      $("inventory").classList.add("bad");
      put("bankStatus", errors.integer);
      return;
    }
    put(
      "bankStatus",
      tr(
        "此文件有 " + count + " 行。种子 " + seed + " 选中第 " + (seed % count) + " 号向量。",
        count + " starts. Seed " + seed + " selects row " + (seed % count) + ".",
      ),
    );
  }
  for (const [s, t, count] of DATA.banks)
    if (count === 0) {
      const b = btn(s.slice(7) + " · " + t, () => {
        suite.value = s;
        task.value = t;
        bank();
      });
      $("zeros").append(b);
    }
  on("suite", "change", bank);
  on("task", "change", bank);
  on("seed", "input", bank);
  suite.value = "libero_spatial_swap";
  task.value = "1";
  bank();

  let langHref = $("switch").getAttribute("href");
  const toolNames = select("[data-tool]").map((a) => a.dataset.tool);
  const allowed = new Set([...ids, ...toolNames, "tools", "examples", "evidence"]);
  function route(move) {
    const id = location.hash.slice(1);
    $("switch").href = langHref + (allowed.has(id) ? "#" + id : "");
    let target = null;
    if (ids.includes(id)) {
      gallery(id);
      target = "examples";
    } else if (toolNames.includes(id)) {
      group("[data-tool]", (a) => {
        if (a.dataset.tool === id) a.setAttribute("aria-current", "true");
        else a.removeAttribute("aria-current");
      });
      group("[data-panel]", (s) => (s.hidden = s.dataset.panel !== id));
      target = "tools";
    } else if (allowed.has(id)) target = id;
    if (move && target) {
      if (target === "examples") {
        const box = $("examples").getBoundingClientRect();
        if (box.top < -1 || box.top > innerHeight / 2) window.scrollTo(0, 0);
      } else $(target).scrollIntoView({ block: "start" });
    }
  }
  function go(id) {
    if (location.hash === "#" + id) route(true);
    else location.hash = id;
  }
  group("a[href^='#']", (a) => {
    a.addEventListener("click", (event) => {
      if (
        !event.ctrlKey &&
        !event.metaKey &&
        !event.shiftKey &&
        !event.altKey &&
        a.hash === location.hash &&
        allowed.has(a.hash.slice(1))
      ) {
        event.preventDefault();
        route(true);
      }
    });
  });
  if (location.protocol === "file:" || location.protocol === "blob:") {
    $("save").hidden = true;
    $("zip").href = DATA.site + "startcheck.zip";
    $("zip").removeAttribute("download");
    $("switch").setAttribute("title", tr("在线版", "Online edition"));
    $("switch").dataset.offline = "1";
    langHref = DATA.site + (zh ? "" : "zh/");
    $("parent").href = DATA.site + "../" + (zh ? "#zh" : "#en");
  }
  window.addEventListener("hashchange", () => route(true));
  picReset(true);
  resetLogs(true);
  gallery("first");
  renderMatrix("all");
  route(true);
})();
