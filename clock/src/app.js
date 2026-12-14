// SPDX-License-Identifier: Apache-2.0
"use strict";
(() => {
  const H = TrialClock,
    $ = (s) => document.getElementById(s);
  const make = (tag, txt, cls) => {
    const e = document.createElement(tag);
    if (txt !== undefined) e.textContent = txt;
    if (cls) e.className = cls;
    return e;
  };
  function button(s, fn, cls) {
    const b = make("button", s, cls);
    b.type = "button";
    b.onclick = fn;
    return b;
  }
  const base = CONFIG.groups;
  let groups = base,
    mine = false,
    zh = CONFIG.zh,
    deadline = 600,
    which = [0, 1],
    source = false;
  let table = [],
    cursor = 0,
    filter = 0,
    loadedSample = false,
    epoch = 0,
    loading = false,
    problem = null;
  const urls = new Set();
  const t = (a, b) => (zh ? a : b);
  const label = (i) => "AB"[i];
  const title = (k) =>
    t(["首次报告", "末次报告", "会话结束"][k], ["First report", "Last report", "Session end"][k]);
  const selected = () => which.map((n) => groups[n]);
  const slots = (v, n) => String(v.yes) + (v.maybe ? "–" + (v.yes + v.maybe) : "") + " / " + n;
  const pad = (n) => String(n).padStart(2, "0");
  const clock = (s) => Math.floor(s / 60) + ":" + pad(s % 60);
  const eventTime = (us) => {
    const s = Math.floor(us / H.SECOND);
    const sub = us % H.SECOND;
    return clock(s) + (sub ? "." + String(sub).padStart(6, "0").replace(/0+$/, "") : "");
  };
  const captions = () => t(["首次", "末次", "结束"], ["First", "Last", "End"]);
  function modeUI() {
    $("hero").textContent = mine
      ? t("换个计时点，结果还一样吗？", "When does the result change?")
      : t("五次全成，十分钟内呢？", "Five for five. By when?");
    $("lead").textContent = mine
      ? t(
          "同一起点，三个计时点。试着只改时限，看看组间差距。",
          "One start, three clocks. Change only the deadline to compare your results.",
        )
      : t(
          "两组机械臂装配试验，最终都成功 5 次。只换计时点，看谁在前。",
          "Two robot configurations went 5 for 5 in assembly trials. Change the clock and see which comes out ahead.",
        );
    $("eyebrow").textContent = mine
      ? t("本机计算   /   不上传", "LOCAL FILES   /   NO UPLOAD")
      : t("双对装配   /   真机数据", "TWO-PAIR ASSEMBLY   /   REAL ROBOT DATA");
    for (const id of ["paper", "mine"])
      $(id).setAttribute("aria-pressed", String((id === "mine") === mine));
    $("import").hidden = !mine;
    $("study").hidden = mine;
    $("sourceControl").hidden = mine;
    $("work").hidden = !groups.length;
    $("taskOrigin").checked = source;
    $("apply").disabled = $("choose").disabled = $("fill").disabled = $("paste").disabled = loading;
    $("error").hidden = !problem && !loading;
    $("error").textContent = loading
      ? t("本机读取中…", "Reading locally…")
      : problem
        ? errorText(problem)
        : "";
  }
  function language() {
    const n = zh ? 0 : 1;
    for (const x of document.querySelectorAll("[data-t]")) x.textContent = DICT[x.dataset.t][n];
    for (const x of document.querySelectorAll("[data-aria]"))
      x.setAttribute("aria-label", DICT[x.dataset.aria][n]);
    document.documentElement.lang = zh ? "zh-Hans" : "en";
    document.title = CONFIG.titles[n];
    $("lang").textContent = t("English", "中文");
    $("lang").lang = t("en", "zh-Hans");
    $("back").href = "https://tryu-ai.github.io/robot-shiftmix/#" + t("zh", "en");
    $("offline").hidden = location.protocol === "file:";
    $("offline").href = (CONFIG.zh ? "../" : "") + (zh ? "zh/" : "") + "index.html";
    $("offline").download = "shiftmix-clock-" + t("zh", "en") + ".html";
    modeUI();
    study();
    selectOptions();
  }
  function selectOptions() {
    for (const id of ["left", "right"]) $(id).replaceChildren();
    if (!groups.length) return;
    $("rightLabel").hidden = $("swap").hidden = groups.length === 1;
    $("left").parentElement.parentElement.classList.toggle("one", groups.length === 1);
    for (const [k, id] of ["left", "right"].entries()) {
      if (which[k] === undefined) continue;
      $(id).replaceChildren(...groups.map((g, i) => new Option(g.name, String(i))));
      $(id).value = String(which[k]);
    }
    recalc();
  }
  function recalc() {
    const choices = selected();
    table = choices.length === 2 ? H.reversals(...choices) : [];
    cursor = 0;
    const max = Math.max(...choices.map(H.max));
    const cap = Math.max(max, mine ? 1 : 900, deadline);
    $("range").max = String(Math.min(H.MAX, cap));
    $("shortcuts").replaceChildren();
    const presets = mine
      ? [Math.floor(max * 0.25), Math.floor(max * 0.5), Math.floor(max * 0.75), max]
      : [540, 600, 615, 660, 900];
    for (const s of new Set(presets)) {
      const b = button(clock(s), () => setDeadline(s), "preset");
      b.dataset.seconds = String(s);
      $("shortcuts").append(b);
    }
    render(true);
  }
  function setDeadline(value) {
    if (!Number.isInteger(value) || value < 0 || value > H.MAX) return;
    deadline = value;
    if (+$("range").max < value) $("range").max = String(value);
    render(false);
  }
  function triggerTime(s) {
    setDeadline(s);
    $("timer").focus({ preventScroll: true });
    $("match").scrollIntoView({ block: "start" });
  }
  function resultLabel(v) {
    return v === null
      ? t("无法确定", "Unresolved")
      : v === 0
        ? t("一样", "Tie")
        : v === 1
          ? t("A 在前", "A ahead")
          : t("B 在前", "B ahead");
  }
  function bar(group, n, slot) {
    const line = make("div", undefined, "fraction");
    const track = make("div", undefined, "track");
    track.setAttribute("aria-hidden", "true");
    if (n <= 16) {
      for (let i = 0; i < n; i++)
        track.append(
          make(
            "i",
            undefined,
            i < group.yes ? (slot === 0 ? "aa" : "bb") : i < group.yes + group.maybe ? "maybe" : "",
          ),
        );
    } else {
      track.classList.add("continuous");
      const part = make("i", undefined, slot === 0 ? "aa" : "bb");
      part.style.width = (group.yes / n) * 100 + "%";
      track.append(part);
      const rest = make("i", undefined, "maybe");
      rest.style.width = (group.maybe / n) * 100 + "%";
      track.append(rest);
    }
    const exact = slots(group, n);
    const r = make("div", undefined, "tally" + (exact.length > 10 ? " tight" : ""));
    r.append(make("span", label(slot), "who" + (slot ? " other" : "")), make("strong", exact));
    line.append(r, track);
    return line;
  }
  function card(k, scores, w) {
    const box = make("section", undefined, "metric");
    const h = make("div", undefined, "metricHead");
    h.append(make("span", "0" + (k + 1), "number"), make("h2", title(k)));
    box.append(h);
    for (const [i, score] of scores.entries()) box.append(bar(score.events[k], score.n, i));
    const gap = make("p", w ? resultLabel(w[k]) : t("按时且成功", "On time and successful"), "gap");
    if (w) gap.dataset.state = w[k] === null ? "unknown" : String(w[k]);
    box.append(gap);
    return box;
  }
  function note(scores, w) {
    if (!mine) {
      const initial = which[0] === 0 && which[1] === 1;
      $("hero").textContent = initial
        ? t("五次全成，十分钟内呢？", "Five for five. By when?")
        : t("换个时限，谁更早达标？", "What changes with a deadline?");
      $("lead").textContent = initial
        ? t(
            "两组机械臂装配试验，最终都成功 5 次。只换计时点，看谁在前。",
            "Two robot configurations went 5 for 5 in assembly trials. Change the clock and see which comes out ahead.",
          )
        : t(
            "同一装配任务。按最终成功且在时限内到达所选计时点的比例比较。",
            "The same assembly task. Compare the share with final success and each event by the deadline.",
          );
    }
    const rev = table,
      now = rev.find((v) => v.from <= deadline && v.to >= deadline);
    const words = t(
      "比较最终成功且该事件不晚于时限的比例。",
      "Compare the fraction of trials with final success and this event by the cutoff.",
    );
    const origin = source
      ? t(
          "报告改从任务开始计时，会话结束仍从会话开始计时。",
          "Reports use task start. End uses session start. ",
        )
      : "";
    $("readout").textContent =
      origin +
      words +
      " " +
      t("事后回看，不能判断动作何时完成。", "Retrospective only. Physical completion time is unknown.");
    const sentence = scores
      .map((s, i) => label(i) + " " + s.events.map((x) => slots(x, s.n)).join(", "))
      .join("; ");
    $("verbal").textContent =
      clock(deadline) + " · " + sentence + (w ? " · " + w.map(resultLabel).join(", ") : "");
    const jump = $("jump");
    jump.replaceChildren();
    $("rangeQuestion").textContent =
      scores.length === 1
        ? t("一个组，三种计数", "One group, three counts")
        : t("哪个时限会改变先后？", "Which cutoffs change the order?");
    const partial = scores.some((x) => x.final.maybe || x.missing.some((v) => v > 0));
    if (scores.length === 1) {
      $("guide").textContent = t("再导入另一组即可比较比例。", "Add a second group to compare rates.");
    } else if (!rev.length) {
      $("guide").textContent = partial
        ? t(
            "没有找到能确定双方次序互换的整秒时限。缺失信息可能掩盖变化。",
            "No whole-second cutoff proves a reversal. Missing data can obscure changes.",
          )
        : t(
            "在这两组记录里，没有整秒时限能让 A 和 B 在不同计时点分别领先。",
            "No whole-second cutoff puts A ahead on one clock and B ahead on another in these records.",
          );
    } else {
      const next = now || rev.find((v) => v.from >= deadline) || rev[0];
      const span = clock(next.from) + " – " + clock(next.to);
      const count = next.to - next.from + 1;
      $("rangeQuestion").textContent = now
        ? t("同一时限，两组各有领先", "Different clocks, different leaders")
        : t("有一段时限能改变先后", "A cutoff can reverse the order");
      const prefix =
        rev.length > 1 ? t("共 " + rev.length + " 段。", "One of " + rev.length + " intervals. ") : "";
      $("guide").textContent =
        prefix +
        span +
        t(
          " 之间含两端，" + count + " 个整秒选项都能让两组在不同计时点分别领先。",
          " inclusive. At " +
            (count === 1 ? "this setting" : "all " + count + " whole-second settings") +
            ", each group leads on at least one clock.",
        );
      if (now) {
        for (const [s, txt] of [
          [next.from - 1, t("区间前", "Just before")],
          [next.to + 1, t("区间后", "Just after")],
        ])
          if (s >= 0 && s <= H.MAX)
            jump.append(button(txt + " " + clock(s), () => triggerTime(s), "ghost"));
      } else {
        const go = next.from + Math.floor((next.to - next.from) / 2);
        jump.append(button(t("试试 ", "Try ") + clock(go), () => triggerTime(go), "primary"));
      }
    }
    let memo = scores
      .map((s, i) => label(i) + " " + t("最终成功 ", "final ") + slots(s.final, s.n))
      .join(" · ");
    if (partial)
      memo += t(
        "。范围来自缺失记录或时刻，各列单独计算。",
        " · Ranges reflect missing outcomes or times, evaluated separately.",
      );
    if (loadedSample) memo = t("公开样例 C1、C2。", "Public sample C1 and C2. ") + memo;
    if (!mine || loadedSample)
      memo += t(
        " 小样本，配置与左右臂分配可能不同。",
        " Small samples. Settings and arm assignments may differ.",
      );
    $("fine").textContent = memo;
  }
  function stratumName(x) {
    return !mine || loadedSample ? (x === "left" ? t("左臂", "Left arm") : t("右臂", "Right arm")) : x;
  }
  function pct(bounds) {
    const asText = (v) => Number((100 * v).toFixed(1)) + "%";
    return bounds[0] === bounds[1] ? asText(bounds[0]) : asText(bounds[0]) + "–" + asText(bounds[1]);
  }
  const mixText = [
    "mixTable",
    "shareLabel",
    "mixLimit",
    "beforeAfter",
    "mixContext",
    "mixTitle",
    "mixClock",
  ];
  function resetMix() {
    for (const id of mixText) $(id).replaceChildren();
    $("mix").hidden = true;
    $("share").value = "50";
    $("share").removeAttribute("aria-valuetext");
  }
  function mix(scores) {
    const pair = selected();
    const mix = H.standardize(pair, deadline, +$("share").value);
    if (!mix) {
      resetMix();
      return;
    }
    const { names, report } = mix;
    const { parts, supported } = report;
    const own = mine && !loadedSample;
    $("mix").hidden = false;
    $("mixClock").textContent =
      clock(deadline) +
      t("   /   会话按时结束且最终成功", "   /   SUCCESS WITH SESSION END BY DEADLINE");
    $("mixTitle").textContent = own
      ? t("两组按同一构成算呢？", "What if both groups had the same mix?")
      : t("让两组用同样的左右臂比例呢？", "What if both groups used the same arm mix?");
    $("mixContext").textContent =
      label(0) + " · " + pair[0].name + "     /     " + label(1) + " · " + pair[1].name;
    const display = names.map(stratumName);
    const rows = display.map((name, i) => [
      name,
      ...parts.map((g) => (g[i].n ? slots(g[i], g[i].n) : t("缺测", "No data"))),
    ]);
    rows.push([t("原始合计", "Observed"), ...scores.map((x) => slots(x.events[2], x.n))]);
    const view = eventTable([own ? t("类别", "Category") : t("用臂", "Arm"), "A", "B"], rows);
    view.setAttribute("aria-label", $("mixClock").textContent);
    $("mixTable").replaceChildren(view);
    $("reweight").hidden = !supported;
    $("extension").hidden = own || !(mine || (which.includes(0) && which.includes(1)));
    if (!supported) {
      $("mixLimit").textContent = t(
        "至少有一个类别只在一组里出现。没有足够记录做同构成比较，缺测不算零分。",
        "At least one category appears in just one group. A common mix needs observations on both sides. Missing cells stay empty.",
      );
      $("beforeAfter").replaceChildren();
      $("shareLabel").replaceChildren();
      $("share").removeAttribute("aria-valuetext");
      return;
    }
    const two = names.length === 2;
    $("weightSlider").hidden = !two;
    const desc = two
      ? display[0] + " " + report.weights[0] + "%   ·   " + display[1] + " " + report.weights[1] + "%"
      : t("所有类别等权", "Equal category weights");
    $("shareLabel").textContent = desc;
    $("share").setAttribute("aria-valuetext", desc);
    const pooled = H.signs(...scores)[2];
    const standardized = report.comparison;
    const observed = scores.map((x) => [
      x.events[2].yes / x.n,
      (x.events[2].yes + x.events[2].maybe) / x.n,
    ]);
    function pill(text, r, sign) {
      const box = make("div", undefined, "mixResult");
      box.append(
        make("small", text),
        make("b", "A  " + pct(r[0]) + "    ·    B  " + pct(r[1])),
        make("strong", resultLabel(sign)),
      );
      return box;
    }
    $("beforeAfter").replaceChildren(
      pill(t("逐条合计", "As observed"), observed, pooled),
      pill(two ? t("同一构成", "Common mix") : desc, report.rate_bounds, standardized),
    );
    const min = Math.min(...parts.flatMap((g) => g.map((x) => x.n)));
    const flipped = pooled !== null && standardized !== null && pooled * standardized < 0;
    $("mixLimit").textContent =
      (flipped ? t("顺序变了。", "The order changed. ") : "") +
      t(
        "每组内先按类别算比例，再套用同一组权重。最小一格只有 " +
          min +
          " 次。显示值四舍五入，先后按未取整的比例判断。仅作情景比较，不能证明因果。",
        "Apply the same weights to the category rates within each group. The smallest cell has " +
          min +
          (min === 1 ? " trial. " : " trials. ") +
          "Displayed rates are rounded. Ordering uses exact fractions. This scenario cannot establish cause.",
      );
  }

  function render(rebuild) {
    $("timer").textContent = clock(deadline);
    $("timer").tabIndex = -1;
    $("seconds").value = String(deadline);
    $("range").value = String(deadline);
    $("range").setAttribute("aria-valuetext", deadline + t(" 秒", " seconds"));
    $("range").style.setProperty("--pct", (100 * deadline) / Number($("range").max) + "%");
    $("minus").disabled = deadline === 0;
    $("plus").disabled = deadline === H.MAX;
    for (const b of $("shortcuts").children)
      b.setAttribute("aria-pressed", String(+b.dataset.seconds === deadline));
    const data = selected(),
      scores = data.map((g) => H.totals(g, deadline)),
      w = data.length === 2 ? H.signs(...scores) : null;
    $("cards").replaceChildren(...H.KEYS.map((_, i) => card(i, scores, w)));
    note(scores, w);
    mix(scores);
    const counts = [0, 0, 0];
    for (const s of scores) {
      counts[0] += s.n;
      counts[1] += s.split;
      counts[2] += s.open;
    }
    const titles = t(["全部", "跨过时限", "有未定项"], ["All trials", "Cross cutoff", "Unresolved"]);
    for (const [i, id] of rowButtons.entries()) {
      $(id).textContent = titles[i] + " · " + counts[i];
      $(id).setAttribute("aria-pressed", String(i === filter));
    }
    let why = t(
      "浅绿行里，记录到的事件分居时限两侧，换个计时点就会改变这次的计数。",
      "In highlighted trials the recorded events fall on different sides of the cutoff. The clock changes whether a trial counts.",
    );
    if (counts[2])
      why += t(
        " 未定项表示至少一列无法确定。两种筛选可重叠。",
        " Unresolved means at least one unknown count. The two filters can overlap.",
      );
    $("why").textContent = why;
    if (!rebuild && filter) cursor = 0;
    if (rebuild || filter) updateRows();
    else recolor();
  }

  function eventTable(head, rows) {
    const root = make("table"),
      thead = make("thead"),
      h = make("tr");
    for (const key of head) {
      const k = make("th", key);
      k.scope = "col";
      h.append(k);
    }
    thead.append(h);
    root.append(thead);
    const body = make("tbody");
    for (const cols of rows) {
      const tr = make("tr");
      for (let i = 0; i < cols.length; i++) {
        const x = cols[i],
          cell = make(i ? "td" : "th");
        if (!i) cell.scope = "row";
        if (typeof x === "string") cell.textContent = x;
        else cell.append(x);
        tr.append(cell);
      }
      body.append(tr);
    }
    root.append(body);
    return root;
  }
  let cells = [],
    visible = [];
  const rowButtons = ["allRows", "splitRows", "openRows"];
  const sizes = 12;
  function updateRows() {
    const data = selected();
    cells = [];
    visible = [];
    const sizesByGroup = [];
    $("sourceLine").textContent = mine
      ? t(
          "按输入顺序。标记表示最终结果和该计时点是否同时满足要求。",
          "In input order. Marks combine the final outcome with the recorded time.",
        )
      : source
        ? t(
            "首次和末次报告从原表任务起点算，结束从会话起点算。",
            "Reports start at the source task origin. End uses the session origin.",
          )
        : t(
            "三个计时点都从记录的会话起点算。组内按原试验号排序，组间没有逐行配对。",
            "All clocks use the recorded session origin. Rows follow trial numbers within a group. Rows are not paired across groups.",
          );
    const target = $("events");
    target.replaceChildren();
    for (const [i, g] of data.entries()) {
      const div = make("div", undefined, "team");
      const cap = make("h3");
      cap.append(make("b", label(i), "who" + (i ? " other" : "")), make("span", g.name));
      const picks = [];
      for (let j = 0; j < g.rows.length; j++)
        if (!filter || H.flags(g.rows[j], deadline) & filter) picks.push(j);
      sizesByGroup.push(picks.length);
      const shown = picks.slice(cursor * sizes, (cursor + 1) * sizes);
      const details = shown.map((index) => {
        const r = g.rows[index];
        const stamp =
          r.ok === 0 ? t("失败", "Fail") : r.ok === null ? t("未知", "?") : t("成功", "Pass");
        const name = make("div", undefined, "rowname");
        const id = label(i) + pad(index + 1);
        name.append(make("b", id), make("small", stamp));
        if (r.stratum) name.append(make("small", stratumName(r.stratum), "armCode"));
        const line = [name];
        for (let k = 0; k < 3; k++) {
          const tick = r.times[k];
          const node = make("div", undefined, "stamp");
          const icon = make("span", undefined, "flag");
          const sr = make("span", undefined, "sr");
          const value = tick === null ? "—" : eventTime(tick);
          const exact = tick === null ? t("未给出", "Unavailable") : value;
          const titleText = id + " · " + title(k) + " · " + exact;
          icon.setAttribute("aria-hidden", "true");
          if (tick === null) node.append(icon, make("span", value), sr);
          else {
            const seconds = Math.ceil(tick / H.SECOND);
            const b = button(clock(seconds), () => triggerTime(seconds), "point");
            b.title = titleText;
            b.setAttribute(
              "aria-label",
              clock(seconds) + t(" 调到此时，原始用时 ", " Set cutoff, recorded time ") + exact,
            );
            node.append(icon, b, sr);
          }
          line.push(node);
          cells.push({ r, k, node, icon, sr });
        }
        return line;
      });
      const view = eventTable([t("最终", "Final"), ...captions()], details);
      div.append(cap, view);
      for (const [k, row] of Array.from(view.tBodies[0].rows).entries())
        visible.push({ row, r: g.rows[shown[k]] });
      if (!details.length)
        div.append(
          make(
            "p",
            filter && !cursor
              ? t("此组没有符合筛选的记录。", "No matching trials in this group.")
              : t("此组没有更多记录。", "No more trials in this group."),
            "muted",
          ),
        );
      else if (picks.length > sizes)
        div.append(
          make(
            "p",
            cursor * sizes + 1 + "–" + (cursor * sizes + details.length) + " / " + picks.length,
            "muted",
          ),
        );
      target.append(div);
    }
    $("flip").hidden = sizesByGroup.every((n) => n <= sizes);
    $("more").disabled = sizesByGroup.every((n) => n <= (cursor + 1) * sizes);
    $("prior").disabled = cursor === 0;
    $("small").textContent = t(
      "✓ 满足，× 不满足，? 未定。表内用时向上取整到秒，用分钟和秒显示。点击时间调整截止点。",
      "✓ Counts, × does not count, ? uncertain. Times are rounded up to the next whole second, in min:sec. Select a time to move the deadline.",
    );
    recolor();
  }
  function recolor() {
    for (const { row, r } of visible) row.toggleAttribute("data-split", !!(H.flags(r, deadline) & 1));
    for (const { r, k, node, icon, sr } of cells) {
      const n = H.score(r, k, deadline);
      const key = n === 1 ? "yes" : n === 0 ? "no" : "maybe";
      if (node.dataset.score === key) continue;
      node.dataset.score = key;
      icon.textContent = n === 1 ? "✓" : n === 0 ? "×" : "?";
      sr.textContent =
        n === 1 ? t("满足", "Counts") : n === 0 ? t("不满足", "Does not count") : t("未定", "Unknown");
    }
  }
  function study() {
    const times = [540, 600, 660, 900, 1200];
    const keys = base.filter((g) => g.rows.every((r) => r.ok === 1));
    const rows = keys.map((g) => [g.name, ...times.map((s) => String(H.totals(g, s).events[2].yes))]);
    const matrix = eventTable(
      [t("配置", "System"), ...times.map((s) => String(s / 60) + t("分", "m"))],
      rows,
    );
    matrix.setAttribute(
      "aria-label",
      t(
        "各时限内结束且最终成功的次数，满分五次",
        "Sessions ending by each cutoff with final success, out of five",
      ),
    );
    $("benchmarks").replaceChildren(matrix);
    $("contrast").textContent = t(
      "再看 6 个报告时间完整的配置。15 对比较里，2 对能找到让不同计时点给出相反先后的整秒时限。其余 13 对没有出现。",
      "Among six configurations with complete report times, 2 of the 15 pairs have a whole-second cutoff at which different clocks reverse their order. The other 13 do not.",
    );
  }
  function errorText(e) {
    const msg = {
      header: t(
        "首行必须是示例中的五个列名，末尾可加 stratum。",
        "Use the five required column names. Append stratum optionally.",
      ),
      columns: t(
        "列数须与表头一致，不含空行或引号。",
        "Match the header length without blank lines or quotes.",
      ),
      rows: t("最多 20,000 行。", "Limit of 20,000 rows."),
      strata: t("整份表最多 8 类。", "Use up to 8 categories across the file."),
      stratum: t("请为每行填写类别代号。", "Add a simple category code to each row."),
      groups: t("最多 32 组。", "Limit of 32 groups."),
      size: t("大小上限 2 MiB。", "Use at most 2 MiB."),
      empty: t("请至少添加一条试验。", "Add at least one trial."),
      name: t("请用简单的组名代号。", "Use a short group code."),
      outcome: t("最终结果只能是 0、1 或 ?。", "Use 0, 1 or ? for the final outcome."),
      time: t(
        "时间填 0 至 604800 秒，最多六位小数，未知填 ?。",
        "Use 0–604800 seconds, up to six decimals, or ? for unknown.",
      ),
      order: t(
        "请按时间顺序填写首次、末次和结束。",
        "Check the order of the first, last and end times.",
      ),
    };
    return (
      (e.line ? t("第 " + e.line + " 行。", "Line " + e.line + ". ") : "") +
      (msg[e.code] ||
        t(
          "无法读取，请检查 UTF-8 格式与文件大小。",
          "Cannot read this file. Check size and UTF-8 encoding.",
        ))
    );
  }
  function clearResult() {
    resetMix();
    $("dialog").close();
    $("dump").replaceChildren();
    groups = [];
    table = [];
    cells = [];
    visible = [];
    cursor = filter = 0;
    which = [];
    for (const id of [...rowButtons, "why"]) $(id).replaceChildren();
    for (const id of [
      "left",
      "right",
      "events",
      "cards",
      "guide",
      "jump",
      "fine",
      "verbal",
      "shortcuts",
      "readout",
      "sourceLine",
      "timer",
      "rangeQuestion",
    ])
      $(id).replaceChildren();
    $("range").max = "1000";
    $("range").value = $("seconds").value = "600";
    $("range").removeAttribute("aria-valuetext");
    $("range").style.removeProperty("--pct");
    $("work").hidden = true;
    for (const url of urls) URL.revokeObjectURL(url);
    urls.clear();
    problem = null;
    loading = false;
    loadedSample = false;
  }
  function change(next) {
    epoch++;
    mine = next;
    source = false;
    deadline = 600;
    $("paste").value = $("file").value = "";
    clearResult();
    if (!mine) {
      groups = base;
      which = [0, 1];
    }
    language();
  }
  function install(raw, sample = false) {
    clearResult();
    try {
      groups = H.parse(raw);
      which = groups.length === 1 ? [0] : [0, 1];
      loadedSample = sample;
      const longest = Math.max(...selected().map(H.max));
      deadline = longest === 0 ? 600 : Math.min(600, longest);
    } catch (e) {
      problem = e;
    }
    modeUI();
    selectOptions();
    if (groups.length) {
      $("timer").focus({ preventScroll: true });
      $("match").scrollIntoView({ block: "start" });
    } else $("error").scrollIntoView({ block: "nearest" });
  }
  function syncClock() {
    const s = $("seconds");
    if (!/^(?:0|[1-9]\d{0,5})$/.test(s.value) || Number(s.value) > H.MAX) {
      s.value = String(deadline);
      return;
    }
    setDeadline(Number(s.value));
  }
  for (const [i, id] of ["left", "right"].entries())
    $(id).onchange = () => {
      const v = Number($(id).value);
      if (v === which[1 - i]) which.reverse();
      else {
        which[i] = v;
        $("share").value = "50";
      }
      selectOptions();
    };
  $("share").oninput = () => mix(selected().map((g) => H.totals(g, deadline)));
  $("even").onclick = () => {
    $("share").value = "50";
    $("share").oninput();
  };
  $("swap").onclick = () => {
    which.reverse();
    selectOptions();
  };
  $("range").oninput = () => setDeadline(Number($("range").value));
  $("seconds").onchange = syncClock;
  $("seconds").onkeydown = (e) => {
    if (e.key === "Enter") syncClock();
  };
  $("minus").onclick = () => setDeadline(deadline - 1);
  $("plus").onclick = () => setDeadline(deadline + 1);
  $("more").onclick = () => {
    cursor++;
    updateRows();
  };
  $("prior").onclick = () => {
    cursor--;
    updateRows();
  };
  for (const [i, id] of rowButtons.entries())
    $(id).onclick = () => {
      filter = i;
      cursor = 0;
      for (const [k, key] of rowButtons.entries())
        $(key).setAttribute("aria-pressed", String(k === filter));
      updateRows();
    };
  $("lang").onclick = () => {
    zh = !zh;
    language();
  };
  $("paper").onclick = () => {
    if (mine) change(false);
  };
  $("mine").onclick = () => {
    if (!mine) change(true);
  };
  $("clear").onclick = () => change(true);
  $("paste").oninput = () => {
    epoch++;
    clearResult();
    modeUI();
  };
  $("apply").onclick = () => {
    epoch++;
    install($("paste").value, $("paste").value === CONFIG.example);
  };
  $("fill").onclick = () => {
    epoch++;
    $("paste").value = CONFIG.example;
    install(CONFIG.example, true);
  };
  $("choose").onclick = () => $("file").click();
  $("file").onchange = async () => {
    const f = $("file").files[0];
    $("file").value = "";
    if (!f || !mine) return;
    const token = ++epoch;
    clearResult();
    $("paste").value = "";
    loading = true;
    modeUI();
    try {
      if (f.size > H.SIZE) throw { code: "size" };
      const buf = await f.arrayBuffer();
      if (token !== epoch || !mine) return;
      if (buf.byteLength !== f.size) throw Error();
      const text = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(buf);
      $("paste").value = text;
      install(text, text === CONFIG.example);
    } catch (e) {
      if (token !== epoch || !mine) return;
      problem = e;
      loading = false;
      modeUI();
    }
  };
  $("taskOrigin").onchange = () => {
    if (mine) return;
    source = $("taskOrigin").checked;
    groups = source
      ? base.map((g) => ({
          ...g,
          rows: g.rows.map((r) => ({
            ...r,
            times: r.times.map((v, k) => (k < 2 && v !== null ? v - r.offset : v)),
          })),
        }))
      : base;
    selectOptions();
    $("match").scrollIntoView({ block: "start" });
    $("timer").focus({ preventScroll: true });
  };
  function save(name, value, type) {
    const url = URL.createObjectURL(new Blob([value], { type }));
    urls.add(url);
    const a = make("a");
    a.download = name;
    a.href = url;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => {
      URL.revokeObjectURL(url);
      urls.delete(url);
    }, 12000);
  }
  $("example").onclick = () => save("clock-example.csv", CONFIG.example, "text/csv;charset=utf-8");
  $("export").onclick = () => {
    const out = H.summary(selected(), deadline, +$("share").value);
    out.origin = mine ? "provided" : source ? "task for reports, session for end" : "session";
    out.source = mine && !loadedSample ? "local" : CONFIG.citation;
    out.notes =
      "Positions 1 and 2 mean A and B. Rate comparisons are 1 for A, -1 for B, 0 for a tie and null if unknown.";
    $("dump").textContent = JSON.stringify(out, null, 2) + "\n";
    $("dialog").showModal();
  };
  $("close").onclick = () => $("dialog").close();
  $("dialog").addEventListener("close", () => {
    $("dump").textContent = "";
  });
  $("save").onclick = () => {
    if ($("dialog").open && $("dump").textContent)
      save("deadline-summary.json", $("dump").textContent, "application/json");
  };
  window.addEventListener("pagehide", () => change(false));
  if (location.hash === "#eleven") deadline = 660;
  if (location.hash === "#own") change(true);
  else language();
})();
