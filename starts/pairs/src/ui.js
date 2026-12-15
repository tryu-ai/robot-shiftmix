// SPDX-License-Identifier: Apache-2.0
"use strict";
(() => {
  const P = TrialPairs,
    $ = (id) => document.getElementById(id);
  const zh = document.documentElement.lang.startsWith("zh");
  const t = (a, b) => (zh ? a : b),
    comma = (n) => n.toLocaleString(zh ? "zh-CN" : "en-US");
  const node = (tag, txt, cls) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (txt !== null && txt !== undefined) el.textContent = txt;
    return el;
  };
  const set = (key, s) => ($(key).textContent = s);
  const pct = (hits, n) => (n ? Number(((hits / n) * 100).toFixed(2)) + "%" : "—");
  const frac = (hits, n) => (n ? comma(hits) + " / " + comma(n) : "—");
  const signed = (n) => (n > 0 ? "+" + n : String(n));
  const bands = ["kept", "gained", "lost", "missed"];
  const names = t(["保住", "新增", "失去", "都没成"], ["Kept", "Gained", "Lost", "Missed both"]);
  const symbols = ["✓", "+", "−", "·"];
  const labels = {
    both: t("种子和序号", "Seed + index"),
    slot: t("仅序号", "Index only"),
    seed: t("仅种子", "Seed only"),
    state: t("种子和初始状态编号", "Seed + state ID"),
  };
  const fmtKey = (g, id) => g + " · " + id;
  function table(head, rows, label) {
    const div = node("div", null, "scroller");
    const tbl = node("table");
    tbl.setAttribute("aria-label", label);
    const th = tbl.createTHead().insertRow();
    for (const key of head) {
      const h = node("th", key);
      h.scope = "col";
      th.append(h);
    }
    const body = tbl.createTBody();
    for (const cols of rows) {
      const row = body.insertRow();
      cols.forEach((v, i) => {
        const td = node(i ? "td" : "th", v ?? "—");
        if (!i) td.scope = "row";
        row.append(td);
      });
    }
    div.tabIndex = 0;
    div.setAttribute("role", "region");
    div.setAttribute("aria-label", label);
    div.append(tbl);
    return div;
  }
  function renderTable(dest, v) {
    const range = v.bounds !== null;
    const header = [
      t("任务", "Task"),
      "A",
      "B",
      ...(range
        ? t(["最少失去", "最多失去"], ["Min lost", "Max lost"])
        : [t("对上", "Pairs"), ...names, t("冲突", "Conflicts")]),
    ];
    const ordered = v.table
      .slice()
      .sort((a, b) => (b.lost ?? -1) - (a.lost ?? -1) || (b.high ?? 0) - (a.high ?? 0));
    const cells = ordered.map((r) => [
      fmtKey(r.group, r.id),
      frac(r.hitA, r.a),
      frac(r.hitB, r.b),
      ...(range ? [r.low, r.high] : [r.paired, ...bands.map((k) => r[k]), r.conflicts]),
    ]);
    $(dest).replaceChildren(
      table(header, cells, t("各任务成功数与对比", "Successes by task and comparison")),
    );
  }
  function legend(v) {
    const list = node("ul", null, "legend");
    bands.forEach((k, i) => {
      const row = node("li");
      row.append(node("b", symbols[i], "mark " + k), node("span", names[i]), node("strong", v[k]));
      list.append(row);
    });
    return list;
  }
  function tiles(v) {
    const box = node("div", null, "matrix");
    const plot = node("div", null, "tiles");
    plot.setAttribute("aria-hidden", "true");
    bands.forEach((k, i) => {
      for (let j = 0; j < v[k]; j++) plot.append(node("i", symbols[i], k));
    });
    box.append(plot, legend(v));
    return box;
  }
  function intervals(v) {
    const plot = node("div", null, "intervals");
    for (const r of v.table) {
      const row = node("div", null, "interval");
      const bar = node("span");
      bar.setAttribute("aria-hidden", "true");
      for (let j = 0; j <= 10; j++)
        bar.append(node("i", "", j >= r.low && j <= r.high ? "possible" : ""));
      row.append(
        node("span", "#" + r.id),
        bar,
        node("strong", r.low === r.high ? r.low : r.low + "–" + r.high),
      );
      plot.append(row);
    }
    return plot;
  }
  let active;
  function renderCase(k) {
    active = k;
    const old = k === "old",
      tie = k === "tie",
      by = tie ? "slot" : "both";
    const e = DATA.cases[k],
      v = e[e[by] && typeof e[by] === "string" ? e[by] : by],
      score = v.total;
    const [a, b] = DATA.sources.cases[k].map((i) => DATA.sources.files[i].source);
    document
      .querySelectorAll("[data-case]")
      .forEach((el) => el.setAttribute("aria-current", el.dataset.case === k ? "true" : "false"));
    $("sourceA").href = a;
    $("sourceB").href = b;
    $("sourceA").ariaLabel = t("公开报告 A", "Source report A");
    $("sourceB").ariaLabel = t("公开报告 B", "Source report B");
    set("info", (old ? "LIBERO-GOAL" : "LIBERO-SPATIAL") + "　/　" + t("公开报告", "PUBLIC REPORTS"));
    const msg = old
      ? t(
          [
            "都是 34 次，",
            "可能丢了",
            "3–15 次。",
            "每份都有 6 个任务，每个任务 10 次。缺了逐次标识。假如两份覆盖了相同的试次，按任务算，至少 3 次、至多 15 次从成功变失败。",
          ],
          [
            "Both 34/60.",
            "Lost ",
            "3 to 15?",
            "Six tasks, ten trials each. No trial keys. If both reports cover the very same trials, the task counts allow anywhere from 3 to 15 earlier successes to become failures.",
          ],
        )
      : tie
        ? t(
            [
              "同得 82 分，",
              "能对上的有",
              "几次？",
              "只按任务和序号，会看到新增 10 次、失去 10 次。加上种子，100 对全部对不上。无法据此确认是哪几次发生了变化。",
            ],
            [
              "Both 82%.",
              "Zero ",
              "shared seeds.",
              "Match task and index alone and you see 10 gains and 10 losses. Add the seed and none of those 100 pairs survives. The switches depend on the rule.",
            ],
          )
        : t(
            [
              "多成功 9 次，",
              "又丢了 ",
              "13 次。",
              "从 73/100 到 82/100。在任务、种子和序号都相符的记录里，有 22 次由失败变成功，另有 13 次由成功变失败。",
            ],
            [
              "Up nine.",
              "Lost ",
              "thirteen.",
              "From 73/100 to 82/100. Matching task, seed and episode index reveals 22 new successes and 13 earlier successes that turned into failures.",
            ],
          );
    $("title").replaceChildren(msg[0], node("br"), msg[1], node("em", msg[2]));
    set("explain", msg[3]);
    set(
      "keymark",
      old
        ? t("各任务可能失去的次数", "Possible losses by task")
        : tie
          ? t("假设只按序号", "Index only · hypothetical")
          : t("种子 + 序号", "Seed + index"),
    );
    set("case-score", score.hitA + " → " + score.hitB + " / " + score.b);
    $("graph").replaceChildren(old ? intervals(v) : tiles(score));
    set(
      "caption",
      old
        ? t("亮点表示可能的整数值，横轴 0–10", "Lit marks show possible values from 0 to 10")
        : t("每格一对，按结果重排", "One pair per tile, grouped by outcome"),
    );
    set(
      "condition",
      old
        ? t(
            "这是带前提的范围，没有观测到逐次变化。",
            "These are conditional bounds. Individual switches are unknown.",
          )
        : tie
          ? t("按序号对齐的 100 对中，100 对种子不同。", "Seeds differ on all 100 index matches.")
          : t(
              "记录相符不保证起始画面相同。",
              "Matching identifiers do not establish identical starting images.",
            ),
    );
    set(
      "case-note",
      old
        ? t(
            "公开记录 025000 和 040000。假定同一任务里两份各有 n 次，成功数为 a 和 b。失去次数的下界是 max(0, a − b)，上界是 min(a, n − b)。先逐任务计算，再分别求和。",
            "Reports 025000 and 040000. With n shared trials and a and b successes, lost trials range from max(0, a − b) to min(a, n − b). Sum the limits over tasks.",
          )
        : tie
          ? t(
              "为展示对齐规则，特意选了两份不同设置的记录。A 的种子为 3000–3009，B 为 1000–1009。下表仅按任务和试次序号对齐，冲突指种子不同。",
              "Two different setups chosen to illustrate the rule. A uses seeds 3000–3009 and B uses 1000–1009. This table matches task and index only. Conflicts are seed differences.",
            )
          : t(
              "两份 L40S 报告分别标作 nas1 和 nas10。每个任务的种子都是 1000–1009。报告没有记录实际加载的初始状态行。每一格只表示同一个键的两次成功标签。",
              "The L40S reports are labeled nas1 and nas10. Each task uses seeds 1000–1009. The loaded row is missing. A tile compares two success labels for a shared key.",
            ),
    );
    renderTable("case-table", v);
    $("case-detail").open = false;
  }
  const defaultLang = $("lang").getAttribute("href");
  function route() {
    const id = location.hash.slice(1);
    const isCase = Object.hasOwn(DATA.cases, id);
    if (!active || isCase) renderCase(isCase ? id : "nine");
    if (isCase) window.scrollTo(0, 0);
    if (id === "details") $("case-detail").open = true;
    const suffix = ["probe", "mine"].includes(id) ? id : active;
    $("lang").href =
      (location.protocol === "file:" ? DATA.site + (zh ? "" : "zh/") : defaultLang) + "#" + suffix;
  }
  window.addEventListener("hashchange", route);
  $("rows").addEventListener("click", () => ($("case-detail").open = true));
  document.querySelectorAll("[data-case]").forEach((a) =>
    a.addEventListener("click", () => {
      if (location.hash === "#" + a.dataset.case) route();
    }),
  );
  route();

  const files = { A: null, B: null },
    versions = { A: 0, B: 0 };
  const pick = { A: "left", B: "right" };
  const examples = { A: DATA.before, B: DATA.after };
  const instructions = t("选择或拖入 JSON", "Choose or drop JSON");
  let result = null;
  const errors = {
    layout: t(
      "需要含 per_task 和逐次结果的报告。请检查下方格式说明。",
      "Expected per_task with outcomes. See Supported fields below.",
    ),
    json: t(
      "文件不是有效的 JSON。请检查是否截断或带有 NaN。",
      "Invalid JSON. Check for truncation or NaN.",
    ),
    size: t(
      "文件为空或超出大小、层数、任务或试次上限。",
      "Empty file or a size, depth, task or trial limit was exceeded.",
    ),
    duplicate: t("JSON 中出现重复字段名。", "Repeated JSON property."),
    empty: t("某个任务没有试次。", "A task has no trials."),
    sameTask: t(
      "任务在同一报告里重复，请先区分运行批次。",
      "Duplicate task in a report. Separate the runs first.",
    ),
    conflict: t("逐次结果与另一份记录不一致。", "Redundant trial lists disagree."),
    totals: t("报告汇总与逐次结果不一致。", "Aggregate counts disagree with individual trials."),
    label: t("每次结果必须是 true 或 false。", "Each outcome must be true or false."),
    task: t(
      "任务名、任务编号无效或记录不一致。",
      "Missing, unsupported or inconsistent task identifiers.",
    ),
    id: t(
      "编号有冲突，或未使用范围内的非负整数。",
      "IDs conflict or are outside the supported integer range.",
    ),
    utf: t("需要 UTF-8 文本。", "UTF-8 text required."),
    read: t("读取失败，请重新选择文件。", "Read failed. Select the file again."),
  };
  function resetResult() {
    result = null;
    $("result").hidden = true;
    for (const k of ["headline", "outcome", "advice", "lost", "task-table", "unresolved"])
      $(k).replaceChildren();
    $("inspect").open = false;
    $("swap").disabled = true;
  }
  function pairsView(v) {
    const { total: x, bounds: b } = v;
    const list = node("div", null, "stats");
    const values = [
      [t("基线 A", "Baseline A"), pct(x.hitA, x.a), frac(x.hitA, x.a)],
      [t("候选 B", "Candidate B"), pct(x.hitB, x.b), frac(x.hitB, x.b)],
      [t("唯一对齐", "Unique matches"), comma(x.paired), t("共有任务 ", "Shared tasks ") + x.shared],
    ];
    if (x.paired)
      values.push([
        t("对齐部分净增", "Net on matches"),
        signed(x.gained - x.lost),
        t("新增减失去", "Gained − lost"),
      ]);
    else values.push([t("逐次变化", "Switches"), "—", t("无法统计", "Unknown")]);
    for (const [label, value, detail] of values) {
      const box = node("div");
      box.append(node("small", label), node("strong", value), node("span", detail));
      list.append(box);
    }
    $("headline").replaceChildren(list);
    const advice = $("advice");
    function note(s, warn = false) {
      advice.append(node("p", s, warn ? "warn" : "note"));
    }
    if (x.paired) {
      const l = legend(x);
      l.classList.add("flat");
      $("outcome").append(l);
      const unpaired = x.a + x.b - 2 * x.paired;
      if (unpaired)
        note(
          t(
            "上方两项成功率覆盖各自的完整报告。保住、新增和失去只对应能匹配的 " +
              x.paired +
              " 对。未配对的 A 有 " +
              (x.a - x.paired) +
              " 次，B 有 " +
              (x.b - x.paired) +
              " 次。",
            "The two rates cover the full reports. Switches cover only " +
              x.paired +
              " matches. Unmatched rows include " +
              (x.a - x.paired) +
              " in A and " +
              (x.b - x.paired) +
              " in B.",
          ),
          true,
        );
      if (x.conflicts)
        note(
          t(
            x.conflicts +
              " 对的其他已知编号不一致。这些变化依赖当前对齐规则。请先核对 CSV 中的 disagree 列。",
            x.conflicts +
              " pairs disagree on other recorded IDs. Switches depend on this rule. Review the disagree column in the CSV.",
          ),
          true,
        );
      if (x.unconfirmedState)
        note(
          t(
            x.unconfirmedState +
              " 对至少一侧没有初始状态编号。复查失败录像前，请先确认实际加载的行和第一帧。",
            x.unconfirmedState +
              " pairs lack an initial state ID on at least one side. Check the loaded rows and first frames before interpreting failures.",
          ),
        );
      else
        note(
          t(
            "即使编号一致，也请确认状态库版本、任务定义和第一帧。",
            "Even with matching IDs, check the state bank revision, task definition and first frame.",
          ),
        );
    } else if (b) {
      const text = t(
        "如果每个任务都覆盖了完全相同的试次，失去次数只能限定在 " +
          b.minLost +
          "–" +
          b.maxLost +
          "，新增在 " +
          b.minGained +
          "–" +
          b.maxGained +
          "。旧版报告缺少逐次键，无法确认实际变化。",
        "If each task covers exactly the same trials, losses are bounded by " +
          b.minLost +
          "–" +
          b.maxLost +
          " and gains by " +
          b.minGained +
          "–" +
          b.maxGained +
          ". The old reports lack trial keys. Actual switches are unknown.",
      );
      note(text, true);
    } else if (!x.shared)
      note(
        t(
          "没有相同的任务组和编号。请核对任务定义和报告版本。",
          "No shared group and task ID. Check task definitions and report versions.",
        ),
        true,
      );
    else if (x.missingA || x.missingB)
      note(
        t(
          "没有可以唯一对齐的记录。缺少必要编号，请核对下方缺项。不可把未观察到的变化记成零。",
          "No unique match. Check the missing identifiers below. Switches cannot be counted.",
        ),
        true,
      );
    else
      note(
        t(
          "当前规则下找不到可唯一匹配的试次。检查编号范围和重复项。",
          "No unique matches under this rule. Check identifier ranges and duplicates.",
        ),
        true,
      );
    if (v.rule === "slot" || v.rule === "seed")
      note(
        t(
          "当前只用了一个编号。切回双键可检查这种对应关系是否仍成立。",
          "You are using one ID. Switch back to both to test whether those matches survive.",
        ),
        true,
      );
    renderTable("task-table", v);
    const selected = [
      ["missing", t("缺对齐字段", "Missing keys")],
      ["duplicate", t("任一侧重复", "Repeated on either side")],
      ["other", t("对侧无此键", "Key absent opposite")],
      ["absent", t("对侧无此任务", "Task absent opposite")],
    ];
    if (x.a !== x.paired || x.b !== x.paired) {
      const rows = selected
        .map(([id, name]) => [name, x[id + "A"], x[id + "B"]])
        .filter((r) => r[1] || r[2]);
      $("unresolved").append(
        table([t("未对齐原因", "Unpaired rows"), "A", "B"], rows, t("未匹配次数", "Unmatched counts")),
      );
    }
    const lost = v.items.filter((r) => r.status === "lost");
    $("inspect").hidden = lost.length === 0;
    if (lost.length) {
      const h = [
        t("任务", "Task"),
        "A · seed",
        "B · seed",
        "A · ix",
        "B · ix",
        "A · state",
        "B · state",
      ];
      $("lost").append(
        table(
          h,
          lost
            .slice(0, 100)
            .map((r) => [
              fmtKey(r.group, r.id),
              r.left.seed,
              r.right.seed,
              r.left.slot,
              r.right.slot,
              r.left.state,
              r.right.state,
            ]),
          t("从成功变失败的试次", "Lost trials"),
        ),
      );
      if (lost.length > 100)
        $("lost").append(
          node("p", t("仅列前 100 对，CSV 包含全部。", "First 100 shown. CSV includes all.")),
        );
    }
  }
  function notify(text, bad = false) {
    $("status").className = bad ? "warn" : "";
    set("status", text);
  }
  function render() {
    resetResult();
    const by = $("by").value;
    set(
      "hint",
      by === "state"
        ? t("需逐次 metrics.init_state_id。", "Requires per-episode metrics.init_state_id.")
        : by === "both"
          ? t("仅匹配两侧各出现一次的组合。", "Each key must occur once on each side.")
          : t("单键仅供交叉核对。", "Use a single key as a cross-check."),
    );
    let failed = [],
      pending = false,
      selected = 0;
    for (const s of ["A", "B"]) {
      const f = files[s];
      const text = !f
        ? instructions
        : f.pending
          ? t("正在读取…", "Reading…")
          : f.error
            ? t("请重新选择", "Select again")
            : f.name + " · " + f.data.n + t(" 次", " trials");
      set("file" + s, text);
      if (f?.pending) pending = true;
      if (f?.error) failed.push(s + " · " + (errors[f.error] || errors.read));
      if (f?.data) selected++;
      $(pick[s]).closest("label").classList.toggle("ready", !!f?.data);
    }
    if (failed.length) return notify(failed.join("　"), true);
    if (pending) return notify(t("正在本机检查…", "Checking locally…"));
    if (!selected) return notify("");
    if (selected < 2) return notify(t("再选择一份报告。", "Select the other report."));
    const x = files.A,
      y = files.B;
    const demo = x.example || y.example;
    try {
      result = P.join(x.data, y.data, by, true);
      pairsView(result);
      $("result").hidden = false;
      $("swap").disabled = false;
      const prefix = demo ? t("包含虚构演练数据。", "Includes synthetic practice data. ") : "";
      notify(
        prefix +
          labels[by] +
          t("，对上 " + result.total.paired + " 对。", " · " + result.total.paired + " unique pairs."),
        demo,
      );
    } catch {
      resetResult();
      notify(errors.read, true);
    }
  }
  async function add(s, file) {
    const ver = ++versions[s];
    files[s] = { pending: true };
    render();
    const fail = (code) => {
      if (ver === versions[s]) {
        files[s] = { error: code };
        render();
      }
    };
    if (!file.size || file.size > P.MAX) return fail("size");
    let b, raw;
    try {
      b = await file.arrayBuffer();
    } catch {
      return fail("read");
    }
    if (ver !== versions[s]) return;
    try {
      raw = new TextDecoder("utf-8", { fatal: true }).decode(b);
    } catch {
      return fail("utf");
    }
    try {
      files[s] = { data: P.parse(raw), name: file.name };
    } catch (e) {
      return fail(e.code);
    }
    render();
  }
  function clear() {
    for (const s of ["A", "B"]) {
      versions[s]++;
      files[s] = null;
      $(pick[s]).value = "";
    }
    $("by").value = "both";
    render();
  }
  function removeDemo() {
    if (files.A?.example || files.B?.example) clear();
  }
  for (const s of ["A", "B"]) {
    const input = $(pick[s]),
      label = input.closest("label");
    input.addEventListener("change", () => {
      const file = input.files[0];
      input.value = "";
      if (file) {
        removeDemo();
        add(s, file);
      }
    });
    label.addEventListener("dragover", (e) => {
      e.preventDefault();
      label.classList.add("over");
    });
    label.addEventListener("dragleave", () => label.classList.remove("over"));
    label.addEventListener("drop", (e) => {
      e.preventDefault();
      label.classList.remove("over");
      const list = Array.from(e.dataTransfer.files);
      if (list.length === 1) {
        removeDemo();
        add(s, list[0]);
      } else if (list.length === 2) {
        clear();
        add("A", list[0]);
        add("B", list[1]);
      } else {
        clear();
        notify(t("一次拖入一份或两份报告。", "Drop one or two reports."), true);
      }
    });
  }
  $("demo").addEventListener("click", () => {
    clear();
    for (const s of ["A", "B"])
      files[s] = { data: P.parse(examples[s]), name: t("演练 ", "Practice ") + s, example: true };
    render();
  });
  $("clear").addEventListener("click", clear);
  $("swap").addEventListener("click", () => {
    if (result) {
      [files.A, files.B] = [files.B, files.A];
      render();
    }
  });
  $("by").addEventListener("change", render);
  function save(file, text, type) {
    const url = URL.createObjectURL(new Blob([text], { type: type + ";charset=utf-8" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = file;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  for (const [id, s] of [
    ["before", "A"],
    ["after", "B"],
  ]) {
    $(id).addEventListener("click", (e) => {
      e.preventDefault();
      save(id + ".json", examples[s], "application/json");
    });
  }
  $("export").addEventListener("click", () => {
    if (result) save("trial-pairs-" + result.rule + ".csv", P.csv(result), "text/csv");
  });
  $("brief").addEventListener("click", () => {
    if (!result) return;
    const { rule, left, right, total, bounds } = result;
    const brief = {
      rule,
      left,
      right,
      total,
      bounds,
      synthetic: !!(files.A.example || files.B.example),
    };
    save("trial-pairs-counts.json", JSON.stringify(brief, null, 2) + "\n", "application/json");
  });
  clear();

  function unpack(code) {
    const raw = atob(code),
      out = new Uint8Array(65536);
    let i = 0;
    for (let j = 0; j < raw.length; j++) {
      const v = raw.charCodeAt(j);
      if (v) out[i++] = v;
      else i += raw.charCodeAt(++j);
    }
    if (i !== 65536) throw Error("map");
    return out;
  }
  function drawMap(arm, threshold) {
    const c = $(arm + "-map"),
      ctx = c.getContext("2d");
    const dif = unpack(DATA.maps[arm]),
      pixels = ctx.createImageData(256, 256);
    let changed = 0;
    for (let i = 0; i < dif.length; i++) {
      const n = dif[i],
        j = i * 4;
      if (n > threshold) {
        changed++;
        const k = Math.sqrt(n / 255);
        pixels.data.set(
          [Math.round(40 + 207 * k), Math.round(161 + 87 * k), Math.round(155 - 92 * k), 255],
          j,
        );
      } else pixels.data.set([8, 34, 34, 255], j);
    }
    ctx.putImageData(pixels, 0, 0);
    const count = DATA.keys[arm];
    set(arm + "-pairs", count[threshold] + " / 100");
    const desc = t(
      "示例改变 " + comma(changed) + " 像素",
      comma(changed) + " changed pixels in example",
    );
    set(arm + "-pixels", desc);
    c.setAttribute("aria-label", desc);
  }
  function compareMaps(threshold) {
    for (const arm of ["repeat", "seed", "row"]) drawMap(arm, threshold);
    $("one").setAttribute("aria-pressed", threshold ? "true" : "false");
    $("exact").setAttribute("aria-pressed", threshold ? "false" : "true");
    const m = DATA.keys.seed[threshold + 2];
    set(
      "reading",
      t(
        "每张图只展示任务 0、序号 0 的差异。只改种子的 100 对中，变化最少的一对也有 " +
          comma(m) +
          " 个主相机像素超过阈值（每帧 65,536 个）。",
        "Maps show only task 0, slot 0. Across 100 seed changes, even the closest pair differed above threshold at " +
          comma(m) +
          " of 65,536 main camera pixels.",
      ),
    );
  }
  $("one").addEventListener("click", () => compareMaps(1));
  $("exact").addEventListener("click", () => compareMaps(0));
  compareMaps(1);
})();
