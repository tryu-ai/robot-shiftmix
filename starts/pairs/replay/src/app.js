// SPDX-License-Identifier: Apache-2.0
"use strict";
(() => {
  const $ = (id) => document.getElementById(id),
    zh = document.documentElement.lang.startsWith("zh"),
    l = (cn, en) => (zh ? cn : en),
    R = Replay;
  const n = (x) => x.toLocaleString(zh ? "zh" : "en-US");
  const template = {};
  for (const k of ["kicker", "headline", "subtitle"]) template[k] = $(k).textContent;
  const labels = {
    lost: l("成功 → 失败", "Lost"),
    gained: l("失败 → 成功", "Gained"),
    kept: l("两次成功", "Kept"),
    missed: l("两次失败", "Missed twice"),
    pass: l("成功", "Passed"),
    fail: l("失败", "Failed"),
    conflict: l("状态冲突", "State conflict"),
    alone: l("未配对", "Unpaired"),
    all: l("全部", "All trials"),
    change: l("成败变化", "Switched"),
    issues: l("有失败记录", "Includes a miss"),
    incomplete: l("缺录像", "Missing clips"),
    single: l("单独回看", "Unpaired or conflict"),
    unread: l("无法读取", "Unreadable"),
    marked: l("已标记", "Marked"),
    remaining: l("待标记", "Unmarked clips"),
  };
  const reasons = {
    absent: l("另一轮没有该任务", "Task absent from the other report"),
    missing: l("缺种子或试次编号", "Missing seed or episode ID"),
    duplicate: l("配对编号重复", "Duplicate key"),
    other: l("另一侧没有相同编号", "No matching key"),
    state: l("初态编号不同，分开显示", "Different starting state IDs. Shown separately."),
  };
  const clipText = {
    ref: l("只有报告。打开原文件夹看录像。", "Report only. Open its folder to play."),
    missing: l("未找到对应的录像", "No file at the expected location"),
    absent: l("此行没有录像引用", "No video reference on this row"),
    mismatch: l("录像路径或编号与该行不符", "Reference or episode ID conflicts with this row"),
    empty: l("空文件", "Empty file"),
    large: l("单段超过 512 MiB", "Clip exceeds 512 MiB"),
    unavailable: l("缺少录像", "Missing clip"),
  };
  const markText = {
    matches: l("与标签相符", "Matches"),
    dispute: l("标签可疑", "Question label"),
    check: l("再看一次", "Revisit"),
  };
  const errors = {
    folderSize: l(
      "请选择文件数不超过 110,000 的运行目录。",
      "Select one run with at most 110,000 files.",
    ),
    rootReport: l(
      "所选目录顶层未找到 eval_info.json。请选择包含该文件和 videos 的那一层。",
      "No eval_info.json at the top level. Choose the folder containing that file and videos.",
    ),
    directory: l(
      "浏览器未提供目录。请改用桌面浏览器或单独选 JSON。",
      "Folder paths unavailable. Use a desktop browser or open a JSON report.",
    ),
    duplicateFile: l(
      "发现多份同路径文件，无法确定该读哪一份。",
      "Duplicate relative paths. Select one intact run.",
    ),
    references: l(
      "录像列表格式异常。请检查 metrics.video_paths。",
      "Check the metrics.video_paths list.",
    ),
    size: l(
      "报告过大或为空。每份最多 16 MiB、50,000 条。",
      "Empty or oversized report. Limit 16 MiB and 50,000 trials.",
    ),
    perTask: l(
      "这里只读取 per_task 数组。其他受支持的记录请在 Trial Pairs 对比。",
      "This player expects per_task arrays. Try Trial Pairs for other layouts.",
    ),
    label: l("成功标签需为 true 或 false。", "Success labels must be booleans."),
    duplicate: l("报告里有重复的 JSON 字段。", "The report repeats a JSON key."),
    conflict: l("成败数组和逐条记录不一致。", "Per-episode outcomes conflict with the success list."),
    totals: l("汇总数字与逐条记录不符。", "Totals conflict with recorded trials."),
    markFormat: l("请使用本页保存的标记 JSON。", "Open a marks JSON saved by this viewer."),
    id: l("编号存在冲突或超出范围。", "Invalid or inconsistent identifier."),
    sameTask: l("报告内同一任务出现多次。", "The same task appears more than once."),
    json: l(
      "无法读取 JSON。请使用 UTF-8 的原始报告。",
      "Cannot parse JSON. Choose the original UTF-8 report.",
    ),
  };
  function node(tag, cls = "", text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(title, action, cls = "") {
    const b = node("button", cls, title);
    b.type = "button";
    b.onclick = action;
    return b;
  }
  function show(message = "", error = false) {
    $("status").textContent = message;
    $("status").dataset.error = String(error);
  }
  function bad(code) {
    throw Object.assign(new Error(code), { code });
  }
  function text(buf) {
    return new TextDecoder("utf-8", { fatal: true }).decode(buf);
  }
  async function digest(bytes) {
    const h = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(h), (b) => b.toString(16).padStart(2, "0")).join("");
  }
  function unbase(str) {
    const buffer = atob(str);
    const a = new Uint8Array(buffer.length);
    for (let i = 0; i < buffer.length; i++) a[i] = buffer.charCodeAt(i);
    return a;
  }
  function createFile(raw) {
    return new Blob([raw], { type: "video/mp4" });
  }
  function resolveClip(r) {
    return r.file.type === "video/mp4" ? r.file : r.file.slice(0, r.file.size, "video/mp4");
  }
  function saveFile(bytes, type, name) {
    const a = document.createElement("a"),
      url = URL.createObjectURL(new Blob([bytes], { type }));
    a.href = url;
    a.download = name;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 12000);
  }
  let a = null,
    b = null,
    queue = null,
    current = null,
    demo = false,
    visible = [],
    which = 0,
    selected = "all",
    keyword = "";
  let ticket = 0,
    scan = null,
    writing = false,
    dirty = false;
  let marks = new Map(),
    checked = new Map(),
    buckets = new Map(),
    loadedCount = 0,
    readErrors = 0,
    clipList = [];
  const viewer = makeViewer({
    $,
    l,
    node,
    button,
    show,
    resolveClip,
    onRead: (r, ok) => {
      account(r, ok);
      if (!ok) shapeFilters();
      updateChecks();
      coverage();
      drawList();
    },
    onTime: () => {},
  });
  const lists = () => [a, b].filter(Boolean);
  const name = (r) => r.group + "_" + r.id;
  const first = (r) => r.left || r.right;
  function warn() {
    return (
      !dirty ||
      confirm(
        l(
          "有未保存的标记。离开会丢失这些标记，继续吗？",
          "You have unsaved marks. Continue and discard them?",
        ),
      )
    );
  }
  function panel(on) {
    $("sources").hidden = !on;
    $("open").setAttribute("aria-expanded", String(on));
  }
  function checkBudget(f, max, reason) {
    if (!f || f.size <= 0 || f.size > max) bad(reason);
  }
  async function parseRun(bytes, files) {
    const run = R.bind(R.prepare(text(bytes)), files);
    run.isFolder = !!files;
    run.summary = R.census(run);
    run.digest = globalThis.crypto?.subtle ? await digest(bytes) : "";
    return run;
  }
  function getSide(r) {
    return a?.all[r.serial] === r ? a : b;
  }
  function readKey(r) {
    const side = getSide(r);
    return side?.digest ? R.markId(side.digest, r) : "";
  }
  function example(side) {
    const media = new Map();
    for (const [path, value] of Object.entries(SAMPLE[side].media))
      media.set(path, createFile(unbase(value)));
    return parseRun(unbase(SAMPLE[side].report), media);
  }
  function account(r, val) {
    const old = checked.get(r);
    if (old === val) return;
    if (old === true) loadedCount--;
    else if (old === false) readErrors--;
    if (val === true) loadedCount++;
    else readErrors++;
    checked.set(r, val);
  }
  function resetScan() {
    const saved = scan;
    scan = null;
    saved?.abort();
    $("checkAll").textContent = l("检查录像首帧", "Check first frames");
  }
  function commit(left, right, isDemo, reset = true) {
    viewer.release();
    resetScan();
    a = left;
    b = right;
    demo = isDemo;
    keyword = "";
    $("search").value = "";
    $("linked").checked = false;
    if (reset) {
      checked = new Map();
      loadedCount = readErrors = 0;
      marks = new Map();
      dirty = false;
    } else {
      const keep = new Set(lists().flatMap((s) => s.all));
      marks = new Map([...marks].filter(([r]) => keep.has(r)));
      checked = new Map([...checked].filter(([r]) => keep.has(r)));
      loadedCount = [...checked.values()].filter(Boolean).length;
      readErrors = checked.size - loadedCount;
    }
    clipList = lists()
      .flatMap((s) => s.all)
      .filter((r) => r.file);
    queue = a ? R.review(a, b) : null;
    $("swap").disabled = $("dropB").disabled = !b || writing || demo;
    $("clear").disabled = !a;
    for (const k of ["A", "B"]) {
      const side = k === "A" ? a : b;
      $("summary" + k).textContent = side
        ? summary(k, side)
        : k === "A"
          ? l("打开一轮，优先看失败。", "Start with the failures in one run.")
          : l("可选。对比同编号的试次。", "Optional. Compare matching trials.");
    }
    $("folderB").disabled = $("reportB").disabled = !a || demo;
    $("search").hidden = !queue || queue.rows.length < 6;
    $("desk").hidden = $("review").hidden = !a;
    if (isDemo) {
      for (const key of Object.keys(template)) $(key).textContent = template[key];
      panel(false);
    } else if (!a) {
      $("kicker").textContent = l("文件已清空", "WORKSPACE CLEARED");
      $("headline").textContent = l("从一次失败开始。", "Start with a miss.");
      $("subtitle").textContent = l(
        "打开一轮，或加载仿真重试。",
        "Choose a run or load the simulation.",
      );
      panel(true);
      current = null;
      visible = [];
      $("rows").replaceChildren();
      $("checks").replaceChildren();
      return;
    } else {
      const changes = queue.counts.lost || 0,
        misses = a.parsed.n - a.parsed.hits;
      const shared = queue.rows.filter((row) => row.left && row.right).length;
      $("kicker").textContent = b
        ? l("本机文件　/　两轮复核", "LOCAL　/　TWO RUNS")
        : l("本机文件　/　单轮复核", "LOCAL　/　ONE RUN");
      $("headline").textContent = b
        ? shared
          ? l(
              "对齐 " + n(shared) + " 对，其中 " + n(changes) + " 次从成功变为失败。",
              n(changes) +
                (changes === 1 ? " loss" : " losses") +
                " across " +
                n(shared) +
                (shared === 1 ? " matched pair." : " matched pairs."),
            )
          : l("两轮没有可对齐的试次。", "No usable pairs across these runs.")
        : l(
            "共 " + n(a.all.length) + " 次，" + n(misses) + " 次失败。",
            n(misses) +
              (misses === 1 ? " failure" : " failures") +
              " in " +
              n(a.all.length) +
              " trials.",
          );
      const note = b
        ? shared
          ? l(
              "按任务、种子和编号配对，排除已知初态冲突。",
              "Unique task, seed and episode keys. State conflicts excluded.",
            )
          : l(
              "已将两轮分开列出。不从顺序推断对应关系。",
              "Showing runs separately. Row order alone cannot establish a match.",
            )
        : l(
            "按本任务内的顺序查找录像。也可加入第二轮。",
            "Look up videos within each task, or add a second run.",
          );
      const full =
        b && shared
          ? l(
              "其中 " + n(queue.found.lost || 0) + " 对有双侧录像。",
              n(queue.found.lost || 0) + " lost pairs have both files.",
            )
          : "";
      $("subtitle").textContent = note + " " + full;
      panel(true);
    }
    selected =
      !demo && b && queue.counts.lost ? "lost" : !demo && !b && queue.counts.fail ? "fail" : "all";
    shapeFilters();
    rebuild();
    coverage();
  }
  function summary(k, s) {
    const c = s.summary;
    let line =
      (demo ? l("仿真 · ", "Demo · ") : "") +
      l(
        n(c.entries) + " 条，" + n(c.refs) + " 条路径",
        n(c.entries) + " trials · " + n(c.refs) + " references",
      );
    line += s.isFolder
      ? l("，匹配 " + n(c.found || 0) + " 个文件", " · " + n(c.found || 0) + " files found")
      : l("，仅报告", " · report only");
    if (c.mismatch) line += l("，路径冲突 " + c.mismatch, " · " + c.mismatch + " conflicts");
    if (c.unlisted)
      line += l("，忽略多余引用 " + c.unlisted, " · " + c.unlisted + " extra references ignored");
    return line;
  }
  async function loadInput(side, kind, list) {
    if (!list.length || writing) return;
    const id = ++ticket;
    const previous = $("status").textContent;
    try {
      const group = kind === "folder" ? R.folder(list) : { report: list[0], files: null };
      checkBudget(group.report, R.MAX_REPORT, "size");
      show(l("正在核对报告…", "Checking report…"));
      const run = await parseRun(await group.report.arrayBuffer(), group.files);
      if (ticket !== id) return;
      if ((side === "A" || b) && !warn()) {
        show(previous);
        return;
      }
      if (side === "A") commit(run, null, false);
      else {
        if (!a || demo) bad("rootReport");
        commit(a, run, false, false);
      }
      show(
        side === "A"
          ? l(
              "已打开 A。加入 B 可比较两轮，重新打开 A 会开始新的复核。",
              "A is open. Add B to compare. Replacing A starts a new review.",
            )
          : l("已对照 A 和 B。", "A and B compared."),
      );
    } catch (e) {
      if (ticket === id)
        show(
          (errors[e.code] ||
            l(
              "请检查文件权限，以及 per_task 数组和成败记录。",
              "Check file access, the per_task array and success labels.",
            )) + l(" 当前内容保持不变。", " Current selection kept."),
          true,
        );
    }
  }
  function coverage() {
    if (!a) return;
    const c = lists().map((s) => s.summary);
    const refs = c.reduce((x, y) => x + y.refs, 0);
    const rows = c.reduce((x, y) => x + y.entries, 0);
    const repeated = c.reduce((x, y) => x + y.repeated, 0);
    const counts = l(
      n(rows) +
        " 次 · " +
        n(refs) +
        " 条路径 · 匹配 " +
        n(clipList.length) +
        " 个文件 · 已读首帧 " +
        n(loadedCount) +
        " 个",
      n(rows) +
        " trials · " +
        n(refs) +
        " references · " +
        n(clipList.length) +
        " files found · " +
        n(loadedCount) +
        " first frames read",
    );
    const rest = readErrors
      ? l(" · " + n(readErrors) + " 个无法读取", " · " + n(readErrors) + " unreadable")
      : "";
    const shared = repeated
      ? l(
          "。其中 " + n(repeated) + " 条路径有同名文件，按任务目录区分。",
          ". " +
            n(repeated) +
            " references share filenames within a run. Task folders distinguish them.",
        )
      : "";
    $("coverage").textContent = counts + rest + shared;
    $("checkAll").disabled = !clipList.length || writing;
    $("load").disabled = !clipList.length || writing || !a.digest;
    $("save").disabled = !marks.size || writing;
    $("marked").textContent =
      l(n(marks.size) + " 个标记", n(marks.size) + (marks.size === 1 ? " mark" : " marks")) +
      (dirty ? " •" : "");
  }

  const PAGE = 5;
  function filterRows(key) {
    if (!queue) return [];
    if (key === "marked") return queue.rows.filter((row) => R.sides(row).some((r) => marks.has(r)));
    if (key === "remaining")
      return queue.rows.filter((row) => R.sides(row).some((r) => r.file && !marks.has(r)));
    if (key === "unread")
      return queue.rows.filter((row) => R.sides(row).some((r) => checked.get(r) === false));
    return R.select(queue.rows, key);
  }
  function shapeFilters() {
    const keys = [
      "all",
      ...(b ? ["lost", "gained", "kept", "missed", "single"] : ["fail", "pass"]),
      "incomplete",
      "unread",
      "marked",
      "remaining",
    ];
    buckets = new Map();
    for (const key of keys) {
      const q = filterRows(key);
      if (q.length || key === selected || key === "all") buckets.set(key, q.length);
    }
    const sel = $("filter");
    sel.replaceChildren();
    for (const [key, size] of buckets) {
      const opt = node("option", "", labels[key] + " · " + n(size));
      opt.value = key;
      sel.append(opt);
    }
    sel.value = selected;
  }
  function rowTerm(row) {
    const r = first(row);
    return [
      r.group,
      name(r),
      r.id,
      r.index,
      r.seed,
      r.slot,
      r.state,
      r.name,
      row.status,
      labels[row.status],
      row.key,
    ]
      .filter((t) => t != null)
      .join(" ")
      .toLowerCase();
  }
  const hasPath = (row) => R.sides(row).every((r) => !!r.name);
  function rebuild(last = null) {
    visible = filterRows(selected);
    if (keyword) visible = visible.filter((r) => rowTerm(r).includes(keyword));
    const withPaths = visible.filter(hasPath);
    $("pathFilter").hidden = !$("linked").checked && withPaths.length === visible.length;
    $("linkedTotal").textContent = "(" + n(withPaths.length) + "/" + n(visible.length) + ")";
    if ($("linked").checked) visible = withPaths;
    const focus = last ? visible.indexOf(last) : 0;
    choose(Math.max(0, focus));
  }
  function drawList() {
    if (!queue) return;
    $("rows").replaceChildren();
    $("queueCount").textContent = n(visible.length) + " / " + n(queue.rows.length);
    $("table").disabled = !visible.length;
    const pg = Math.floor(which / PAGE),
      pages = Math.ceil(visible.length / PAGE);
    $("first").disabled = pg <= 0;
    $("last").disabled = pg >= pages - 1;
    $("page").hidden = pages <= 1;
    $("pages").textContent = pg + 1 + " / " + pages;
    $("counter").textContent = visible.length ? n(which + 1) + " / " + n(visible.length) : "0 / 0";
    for (const el of document.querySelectorAll("button[data-pick]")) el.disabled = visible.length < 2;
    if (!visible.length) {
      $("rows").append(node("p", "note", l("换个筛选条件。", "Try a different filter.")));
      return;
    }
    const end = Math.min(visible.length, (pg + 1) * PAGE);
    for (let i = pg * PAGE; i < end; i++) {
      const row = visible[i],
        r = first(row),
        sides = R.sides(row);
      const btn = button("", () => {
        choose(i);
        $("rows").querySelector('[aria-current="true"]')?.focus({ preventScroll: true });
        if (matchMedia("(max-width: 900px)").matches) $("desk").scrollIntoView({ block: "start" });
      });
      btn.setAttribute("aria-current", String(row === current));
      const signals = node("span", "signal");
      let statuses = [];
      for (const [letter, x] of b
        ? [
            ["A", row.left],
            ["B", row.right],
          ]
        : [["A", row.left]]) {
        const sym = node("span", "sig", !x ? "–" : x.win ? "✓" : "×");
        sym.dataset.hit = x ? String(x.win) : "none";
        signals.append(sym);
        statuses.push(letter + " " + (!x ? l("空", "absent") : x.win ? labels.pass : labels.fail));
      }
      signals.setAttribute("aria-hidden", "true");
      const identity = demo ? l("摆放 ", "Start ") + (r.id + 1) : name(r) + " · #" + r.index;
      btn.append(node("b", "", identity), signals);
      let msg = labels[row.status],
        more = [];
      if (!R.ready(row)) more.push(l("缺片", "Missing"));
      if (sides.some((s) => checked.get(s) === false)) more.push(l("不可读", "Unreadable"));
      const marked = sides.filter((s) => marks.has(s)).length;
      if (marked) more.push(l("已标 ", "Marked ") + marked + "/" + sides.length);
      if (more.length) msg += " · " + more.join(" · ");
      btn.append(node("small", "", msg));
      btn.setAttribute("aria-label", identity + " · " + statuses.join(", ") + " · " + msg);
      $("rows").append(btn);
    }
  }
  function choose(index) {
    which = Math.max(0, Math.min(index, visible.length - 1));
    current = visible[which] || null;
    drawList();
    for (const id of ["panes", "transport", "stateTag", "alignment", "checks"]) $(id).hidden = !current;
    $("empty").hidden = !!current;
    if (!current) {
      viewer.release();
      $("meta").textContent = "";
      $("task").textContent = l("暂无记录", "No rows");
      $("empty").textContent = l(
        "没有符合条件的试次。修改筛选框或清空搜索。",
        "No trial matches this view. Change the filter or clear the search.",
      );
      $("checks").replaceChildren();
      return;
    }
    const row = current,
      r = first(row);
    const event = labels[row.status];
    $("stateTag").textContent = event;
    $("stateTag").dataset.state = row.status;
    $("task").textContent = demo ? l("摆放 ", "Start ") + (r.id + 1) : name(r);
    const where = r.name || l("本任务第 " + (r.index + 1) + " 行", "Task row " + (r.index + 1));
    let state = r.state == null ? l("初态未知", "State unreported") : l("初态 ", "State ") + r.state;
    if (row.left && row.right && (row.left.state == null || row.right.state == null))
      state = l("初态未核对", "State unconfirmed");
    const id = [where];
    if (!demo && r.slot != null) id.push(l("试次 ", "Episode ") + r.slot);
    if (r.seed != null) id.push(l("种子 ", "Seed ") + r.seed);
    if (!demo && row.left && row.right) id.push(state);
    $("meta").textContent = id.join(" · ");
    let note = row.why
      ? reasons[row.why]
      : row.left && row.right
        ? l(
            "按经过秒数联动。较短的一段在片尾停下。",
            "Linked by elapsed seconds. The shorter clip stops at its end.",
          )
        : l(
            "单轮回看。只使用当前任务目录里的对应录像。",
            "Single-run replay. Only the corresponding task folder is used.",
          );
    if (demo) {
      const aa = SAMPLE.A.trace[r.id],
        bb = SAMPLE.B.trace[r.id];
      note =
        l("末帧距目标", "Final distance") +
        "　A " +
        aa.toFixed(1) +
        " mm　/　B " +
        bb.toFixed(1) +
        " mm　·　" +
        l("≤ 26 mm 算成功", "Pass at ≤ 26 mm");
    }
    $("alignment").textContent = note;
    viewer.start(row, (k) => clipText[k] || clipText.unavailable, demo);
    updateChecks();
  }
  function next(dir) {
    if (!visible.length) return;
    choose((which + dir + visible.length) % visible.length);
  }
  function updateChecks() {
    const box = $("checks");
    box.replaceChildren();
    if (!current) return;
    box.classList.toggle("one", R.sides(current).length === 1);
    for (const r of R.sides(current)) {
      const k = r === current.left ? "A" : "B";
      const cell = node("article"),
        header = node("div", "checkHeader"),
        bar = node("div", "controls");
      const mark = marks.get(r),
        ready = viewer.loaded(r);
      const title =
        k + " · " + (r.win ? l("报告记为成功", "Reported pass") : l("报告记为失败", "Reported miss"));
      header.append(node("b", "", title));
      cell.append(header);
      if (mark) {
        const recall = button(
          "↶ " + (mark.time / 1000).toFixed(3) + " s",
          () => viewer.setTime(mark.time / 1000),
          "at",
        );
        recall.title = l("跳回标记时刻", "Jump to marked time");
        recall.disabled = !ready;
        header.append(recall);
      }
      let problem = !r.file
        ? clipText[r.availability]
        : r.file.size > R.MARK_BYTES
          ? l("超过标记上限 128 MiB", "Above 128 MiB mark limit")
          : !readKey(r)
            ? l("使用本机文件或 HTTPS 启用标记", "Use a local file or HTTPS for marks")
            : !ready
              ? checked.get(r) === false
                ? l("无法读取首帧", "Unable to load")
                : l("正在读取…", "Loading…")
              : "";
      if (problem) cell.append(node("span", "note", problem));
      for (const key of R.marks) {
        const el = button(markText[key], () => writeMark(r, key));
        el.dataset.verdict = key;
        el.disabled = writing || !!problem;
        el.setAttribute("aria-pressed", String(key === mark?.label));
        bar.append(el);
      }
      if (mark) {
        const undo = button(
          l("移除", "Remove"),
          () => {
            marks.delete(r);
            dirty = true;
            afterMark();
          },
          "plain undo",
        );
        undo.disabled = writing;
        bar.append(undo);
      }
      cell.append(bar);
      box.append(cell);
    }
  }
  function afterMark() {
    shapeFilters();
    coverage();
    if (["marked", "remaining"].includes(selected)) rebuild(current);
    else {
      updateChecks();
      drawList();
    }
  }
  async function videoHash(r) {
    if (!r.file || r.file.size > R.MARK_BYTES) return "";
    return digest(await r.file.arrayBuffer());
  }
  function setWriting(val) {
    writing = val;
    for (const id of [
      "folderA",
      "reportA",
      "folderB",
      "reportB",
      "swap",
      "clear",
      "dropB",
      "demo",
      "load",
      "save",
      "checkAll",
    ])
      $(id).disabled = val;
    if (!val) {
      $("folderB").disabled = $("reportB").disabled = !a || demo;
      $("swap").disabled = $("dropB").disabled = !b || demo;
      $("clear").disabled = !a;
    }
    updateChecks();
    coverage();
  }
  async function writeMark(r, label) {
    if (writing) return;
    viewer.stop();
    const time = viewer.position(r);
    if (time == null || !readKey(r) || !R.marks.includes(label)) return;
    ++ticket;
    setWriting(true);
    try {
      const video = await videoHash(r);
      if (!video) throw Error();
      marks.set(r, { report: getSide(r).digest, entry: r.serial, video, time, label });
      dirty = true;
      show();
    } catch {
      show(
        l(
          "无法读取此文件的指纹。请确认文件仍在原处。",
          "Could not read a fingerprint. Check that the clip is still available.",
        ),
        true,
      );
    } finally {
      setWriting(false);
      afterMark();
    }
  }
  function serialize() {
    const unique = new Map();
    for (const m of marks.values()) {
      const id = [m.report, m.entry, m.video].join("-");
      const x = unique.get(id);
      if (x && (x.label !== m.label || x.time !== m.time)) {
        show(
          l(
            "同一个报告与录像在 A、B 有不同标记。请统一或移除其中一个。",
            "Identical report and clip bytes have conflicting marks in A and B. Keep one mark.",
          ),
          true,
        );
        return;
      }
      unique.set(id, m);
    }
    if (!unique.size) return;
    const raw = JSON.stringify({ schema: "trial-pairs/replay/1", marks: [...unique.values()] }) + "\n";
    R.readMarks(raw);
    saveFile(raw, "application/json", "replay-marks.json");
    dirty = false;
    coverage();
    show(
      l(
        "已生成标记文件。下次打开原文件夹后，选择“恢复标记”。",
        "Marks file prepared. Reopen the same run and choose Restore marks.",
      ),
    );
  }
  async function restore(file) {
    if (!file || writing || !a) return;
    const id = ++ticket;
    setWriting(true);
    viewer.stop();
    try {
      checkBudget(file, 32 * 1024 ** 2, "markFormat");
      const saved = R.readMarks(text(await file.arrayBuffer())),
        refs = new Set(),
        restored = new Set(),
        pending = [];
      for (const data of saved.values()) refs.add(data.report + "-" + data.entry);
      let amount = 0;
      for (const r of clipList) {
        if (r.file.size > R.MARK_BYTES || !refs.has(readKey(r))) continue;
        if ((amount += r.file.size) > 4 * 1024 ** 3) bad("budget");
        pending.push(r);
      }
      const back = new Map();
      for (const [index, r] of pending.entries()) {
        if (id !== ticket) return;
        if (index % 10 === 0)
          show(l("正在比对录像指纹 ", "Checking clip hashes ") + (index + 1) + " / " + pending.length);
        const k = readKey(r) + "-" + (await videoHash(r));
        if (saved.has(k)) {
          restored.add(k);
          // Existing in-memory decisions take priority.
          if (!marks.has(r)) back.set(r, saved.get(k));
        }
      }
      if (id !== ticket) return;
      for (const [r, value] of back) marks.set(r, value);
      const unmatched = saved.size - restored.size;
      show(
        l(
          "新增 " + n(back.size) + " 条标记。" + n(unmatched) + " 条没有匹配报告和录像。已有标记保留。",
          n(back.size) + " marks added. " + n(unmatched) + " unmatched. Existing marks kept.",
        ),
        !!unmatched,
      );
    } catch (e) {
      show(
        e.code === "budget"
          ? l(
              "本次需读取超过 4 GiB 录像。请按单轮文件夹恢复。",
              "Restore needs more than 4 GiB of clips. Try one run at a time.",
            )
          : l(
              "未能恢复。请使用原文件夹和从本页保存的 JSON。",
              "Could not restore. Check the original files and saved JSON.",
            ),
        true,
      );
    } finally {
      setWriting(false);
      afterMark();
    }
  }

  async function checkAll() {
    if (scan) {
      resetScan();
      show(l("已停止检查。", "Check stopped."));
      shapeFilters();
      return;
    }
    if (!clipList.length) return;
    viewer.stop();
    const controller = new AbortController();
    scan = controller;
    $("checkAll").textContent = l("停止检查", "Stop checking");
    const install = clipList.filter((x) => checked.get(x) !== true);
    try {
      for (const [i, r] of install.entries()) {
        if (scan !== controller) return;
        show(l("检查录像首帧 ", "Reading first frames ") + (i + 1) + " / " + install.length);
        const good = await readFirst(resolveClip(r), controller.signal);
        if (scan !== controller || good === null) return;
        account(r, good);
        coverage();
        if (i % 10 === 0) drawList();
      }
      if (scan !== controller) return;
      show(
        l(
          "读到 " + n(loadedCount) + " / " + n(clipList.length) + " 个文件的首帧。完整内容需回放确认。",
          n(loadedCount) +
            " / " +
            n(clipList.length) +
            " first frames read. Play the clips to check the rest.",
        ),
        readErrors > 0,
      );
    } catch {
      show(
        l(
          "检查中断。请确认原文件仍可读取。",
          "Check interrupted. Verify the files are still available.",
        ),
        true,
      );
    } finally {
      if (scan === controller) {
        resetScan();
        shapeFilters();
        if (selected === "unread") rebuild(current);
        else drawList();
      }
    }
  }
  async function startDemo() {
    if (writing || !warn()) return;
    const v = ++ticket;
    try {
      const [left, right] = await Promise.all([example("A"), example("B")]);
      if (v !== ticket) return;
      commit(left, right, true);
      show();
      if (location.hash === "#mine") panel(true);
    } catch (e) {
      show(
        l("示例读取失败。仍可使用本地报告。", "Demo unavailable. You can still load local reports."),
        true,
      );
      panel(true);
    }
  }
  function useFilters() {
    keyword = $("search").value.toLowerCase().trim();
    selected = $("filter").value;
    rebuild();
  }
  $("filter").onchange = useFilters;
  $("linked").onchange = useFilters;
  if (location.protocol === "https:") {
    $("raw").href = "./index.html";
    $("raw").download = "trial-pairs-replay" + (zh ? "-zh" : "") + ".html";
  }
  $("search").oninput = useFilters;
  $("first").onclick = () => choose((Math.floor(which / PAGE) - 1) * PAGE);
  $("last").onclick = () => choose((Math.floor(which / PAGE) + 1) * PAGE);
  for (const b of document.querySelectorAll("[data-pick]"))
    b.onclick = () => next(Number(b.dataset.pick));
  $("open").onclick = () => {
    panel(true);
    $("sources").scrollIntoView({ block: "nearest" });
    $("folderA").focus({ preventScroll: true });
  };
  $("closeSources").onclick = () => {
    panel(false);
    $("open").focus({ preventScroll: true });
  };
  $("swap").onclick = () => {
    if (writing || !b) return;
    ticket++;
    commit(b, a, demo, false);
    show(l("已交换左右两轮。标记仍跟随原录像。", "Swapped runs. Reviews stay with their clips."));
  };
  $("clear").onclick = () => {
    if (writing || !warn()) return;
    ticket++;
    commit(null, null, false);
    show(l("报告、录像和标记已从本页清空。", "Reports, clips and marks cleared from this page."));
  };
  $("dropB").onclick = () => {
    if (!b || writing || !warn()) return;
    ticket++;
    commit(a, null, false, false);
    show(l("现在只看 A。", "Showing A only."));
  };
  $("demo").onclick = startDemo;
  $("save").onclick = serialize;
  $("checkAll").onclick = checkAll;
  $("load").onclick = () => $("restore").click();
  $("restore").onchange = () => {
    const f = $("restore").files[0];
    $("restore").value = "";
    restore(f);
  };
  $("table").onclick = () => {
    if (!visible.length) return;
    saveFile(
      R.tsv(visible, marks, { A: a?.digest, B: b?.digest }),
      "text/tab-separated-values;charset=utf-8",
      "replay-" + selected + ".tsv",
    );
    if (!a.digest)
      return show(
        l(
          "已导出清单。在本机文件或 HTTPS 下打开可加入取片所需的指纹。",
          "List exported. Use HTTPS or a local file for the report hashes needed by collect.py.",
        ),
      );
    if (!visible.every(hasPath))
      return show(
        l(
          "已导出清单。部分试次缺少路径。用 collect.py 取片前，勾选“仅保留路径齐全的试次”并重新导出。",
          "List exported with missing paths. Select “Require paths for every clip” and export again before using collect.py.",
        ),
      );
    show(
      l(
        "已导出清单。录像在远端时，可用 collect.py 只打包这些文件。",
        "List prepared. On a remote machine, collect.py can pack just these clips.",
      ),
    );
  };
  for (const side of ["A", "B"])
    for (const kind of ["folder", "report"]) {
      const trigger = $(kind + side),
        el = $("input" + kind + side);
      trigger.onclick = () => el.click();
      el.onchange = () => {
        const paths = Array.from(el.files);
        el.value = "";
        loadInput(side, kind, paths);
      };
    }
  $("jumpRemote").onclick = () => {
    $("remote").open = true;
  };
  $("lang").addEventListener("click", (e) => {
    if (!warn()) e.preventDefault();
  });
  window.addEventListener("hashchange", () => {
    if (location.hash === "#mine") panel(true);
  });
  document.addEventListener("keydown", (e) => {
    if (
      !current ||
      e.defaultPrevented ||
      e.metaKey ||
      e.ctrlKey ||
      e.altKey ||
      e.shiftKey ||
      !["BODY", "MAIN"].includes(e.target.tagName)
    )
      return;
    if ((e.code === "Space" || e.key === "k") && viewer.canPlay()) {
      e.preventDefault();
      viewer.toggle();
    }
    if (e.key === "j" || e.key === "l") {
      e.preventDefault();
      next(e.key === "j" ? -1 : 1);
    }
  });
  const dots = $("dots");
  for (const [id, win] of COLLISION.entries()) {
    const name = "libero_spatial_" + id + "/eval_episode_1.mp4";
    const label = win ? labels.pass : labels.fail;
    const select = () => {
      for (const x of dots.children) x.setAttribute("aria-pressed", String(x === b));
      $("pathHint").textContent = name + "　" + label;
    };
    const b = button("", select);
    b.dataset.hit = String(win);
    b.setAttribute("aria-label", name + " · " + label);
    b.setAttribute("aria-pressed", "false");
    b.append(node("span", "", id), node("b", "", win ? "✓" : "×"));
    dots.append(b);
    if (id === 0) select();
  }
  startDemo();
})();
