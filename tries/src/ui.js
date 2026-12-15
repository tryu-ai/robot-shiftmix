"use strict";
(() => {
  const $ = (id) => document.getElementById(id),
    L = (en, cn) => (data.zh ? cn : en);
  const node = (tag, txt = "", cls = "") => {
    const d = document.createElement(tag);
    if (txt !== "") d.textContent = txt;
    if (cls) d.className = cls;
    return d;
  };
  const box = (cls) => node("div", "", cls);
  const btn = (label, fn, cls = "") => {
    const b = node("button", label, cls);
    b.type = "button";
    b.addEventListener("click", fn);
    return b;
  };
  const flag = (el, on) => el.setAttribute("aria-pressed", String(!!on));
  const tell = (el, txt) => el.setAttribute("aria-label", txt);
  const write = (id, txt) => {
    $(id).textContent = txt;
  };
  const marks = { P: "✓", F: "×", U: "?", M: "·" };
  const routeName = {
    primary: L("Primary", "主方案"),
    backup: L("Backup", "备用"),
    human: L("Human", "人工"),
  };
  const word = {
    P: L("Crossed", "成功"),
    F: L("Missed", "失败"),
    U: L("Unknown result", "结果未知"),
    M: L("Unfilled", "空位"),
  };
  const grades = {
    met: L("Meets rule", "达标"),
    ruled_out: L("Ruled out", "已无法达标"),
    open: L("Need evidence", "待核"),
    first: L("First pass", "首过"),
    retry: L("Primary retry", "原方案重试"),
    backup: L("With backup", "备用参与"),
    human: L("With human", "人工参与"),
    no_pass: L("No pass seen", "未见成功"),
    pending: L("Pending", "待定"),
  };
  const stateText = (v) => grades[v.state];
  const targets = Object.keys(data.agents),
    source = data.rows;
  const courses = Array.from(new Set(source.map((r) => r.course)));
  const where = new Map(source.map((r) => [r.agent + "/" + r.course, r]));
  const courseLists = { shared: [], complete: [], consecutive_ids: [] };
  for (const name of courses) {
    const group = targets.map((a) => where.get(a + "/" + name));
    if (group.some((r) => !r)) continue;
    courseLists.shared.push(name);
    if (!group.every((r) => r.records.length === 3)) continue;
    courseLists.complete.push(name);
    if (group.every((r) => r.records.every((v, i) => v.index === i)))
      courseLists.consecutive_ids.push(name);
  }
  const obstacleNames = {
    bridge: L("Bridge", "窄桥"),
    bumps: L("Bumps", "颠簸路"),
    gap: L("Gap", "缺口"),
    gap_drop: L("Drop", "落差"),
    ramp: L("Ramp", "斜坡"),
    rope: L("Rope", "绳索"),
    seesaw: L("Seesaw", "跷跷板"),
    steps: L("Steps", "台阶"),
    u_turn: L("U-turn", "掉头"),
    wall: L("Wall", "高墙"),
  };
  const obstacle = (course) => course.slice(0, -3),
    level = (course) => course.slice(-2);
  function label(course) {
    return obstacleNames[obstacle(course)] + " " + level(course);
  }
  function compactLabel(course) {
    return (
      L("Col. ", "第 ") + (marksByCourse().indexOf(course) + 1) + L(" · ", " 列 · ") + label(course)
    );
  }
  function heading(k) {
    return [
      null,
      L("At least one", "至少一次"),
      L("At least two", "至少两次"),
      L("All three", "三次全过"),
    ][k];
  }
  function save(name, contents) {
    const url = URL.createObjectURL(
      new Blob(["\uFEFF", contents], {
        type: name.endsWith(".md") ? "text/markdown;charset=utf-8" : "text/csv;charset=utf-8",
      }),
    );
    const link = node("a");
    link.href = url;
    link.download = name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  function toggleRule(id, fn) {
    for (const b of $(id).querySelectorAll("button")) {
      b.onclick = () => {
        for (const x of b.parentElement.children) flag(x, x === b);
        fn(Number(b.dataset.k));
      };
    }
  }
  function seals(g, extraClass = "") {
    const set = node("span", "", "seals " + extraClass);
    const codes = g.records.map((r) => r.mark);
    while (codes.length < 3) codes.push("M");
    tell(set, codes.map((c) => word[c]).join(", "));
    set.setAttribute("role", "img");
    for (const code of codes) set.append(node("i", marks[code], "mark " + code));
    return set;
  }
  function explain(v) {
    const a = v.wins,
      b = v.losses,
      u = v.unknown,
      m = v.missing;
    return L(
      a +
        " passed · " +
        b +
        " failed" +
        (u ? " · " + u + " unknown" : "") +
        (m ? " · " + m + " unfilled" : ""),
      a + " 成功 · " + b + " 失败" + (u ? " · " + u + " 未知" : "") + (m ? " · " + m + " 空位" : ""),
    );
  }
  function evidence(v) {
    const body = box("evidence");
    const name = node("strong", data.agents[v.agent] + " · " + label(v.course));
    const top = box("evidence-title");
    top.append(name, node("span", stateText(v), "state " + v.state));
    body.append(top, node("p", explain(v) + " · " + v.task));
    const chips = box("chips");
    for (const rec of v.records) {
      const href =
        "https://huggingface.co/datasets/DeCoDELab/RoboBuilder/blob/" +
        data.revision +
        "/real/benchmark/" +
        level(v.course) +
        "/" +
        obstacle(v.course) +
        "/" +
        v.agent +
        "/try_" +
        rec.index +
        ".mp4";
      const a = node("a", "#" + rec.index + " " + word[rec.mark] + " ↗", rec.mark);
      a.href = href;
      a.target = "_blank";
      a.rel = "noreferrer noopener";
      tell(a, name.textContent + " " + a.textContent + L(" source video", " 原始文件"));
      chips.append(a);
    }
    body.append(
      chips,
      node(
        "p",
        L(
          "File IDs, not a timeline. Opens the original on Hugging Face.",
          "数字是文件编号，不确定拍摄先后。链接指向 Hugging Face。",
        ),
        "caption",
      ),
    );
    return body;
  }
  let k = 1,
    version = "complete",
    peekName = "",
    lastPeek;
  const marksByCourse = () => courseLists[version];
  function get(a, c) {
    return Tries.rate(where.get(a + "/" + c), k);
  }
  function showFocus(card) {
    if (card.getBoundingClientRect().bottom > innerHeight - 20 || card.getBoundingClientRect().top < 0)
      card.scrollIntoView({ block: "nearest" });
  }
  function showPeek(name = "", button = null) {
    peekName = name;
    const panel = $("peek");
    if (button) lastPeek = button;
    for (const tile of $("duel").querySelectorAll(".tile")) flag(tile, tile.dataset.course === name);
    panel.hidden = !name;
    if (!name) {
      panel.replaceChildren();
      return;
    }
    const close = btn(
      L("Close ×", "收起 ×"),
      () => {
        showPeek();
        if (lastPeek && lastPeek.isConnected) lastPeek.focus();
      },
      "plain",
    );
    const contain = box("pair-detail");
    for (const a of targets.slice(0, 2)) contain.append(evidence(get(a, name)));
    panel.replaceChildren(close, contain);
    if (button) showFocus(panel);
  }
  function pair() {
    const names = marksByCourse();
    const n = names.length;
    const baseline = names.filter((c) => get(targets[0], c).wins > 0).length;
    const hero = $("headline");
    hero.replaceChildren(
      document.createTextNode(
        L("Both cleared " + baseline + " of " + n + ". ", "同样过了 " + baseline + " 关，"),
      ),
      node("em", L("Is once enough?", "一次就够吗？")),
    );
    document.querySelector(".intro p").textContent = L(
      "Two coding agents designed robots for the same courses. Change how many crossings you require in three records.",
      "两种编程智能体为相同关卡设计机器人。改一改三条记录里需要成功几次，看看哪几关会变。",
    );
    write(
      "scope",
      version === "complete"
        ? L(
            "11 courses with three records for each of four agents.",
            "11 个共同关卡，四种方案每关均有三条真机记录。",
          )
        : version === "shared"
          ? L(
              "13 shared courses. Missing results stay open if they could change the decision.",
              "13 个共同关卡。缺记录会影响结论时，标为待核。",
            )
          : L(
              "9 courses with IDs 0, 1 and 2 for all four agents.",
              "9 个共同关卡，四种方案均有编号 0、1、2 的三条记录。",
            ),
    );
    const board = $("duel");
    board.replaceChildren();
    board.className = "n" + n;
    const summary = [],
      edges = new Set();
    for (const [index, a] of targets.entries()) {
      const cases = names.map((c) => get(a, c));
      const wins = cases.filter((v) => v.state === "met").length;
      const open = cases.filter((v) => v.state === "open").length;
      const item = box("agent-row");
      const who = box("who");
      const score = box("score");
      score.append(node("b", wins), node("span", " / " + n));
      who.append(
        node("div", data.agents[a], "agent-name"),
        score,
        node("small", open ? L(open + " unresolved", open + " 待核") : L("meet the rule", "达标关卡")),
      );
      item.append(who);
      if (index < 2) {
        const tiles = box("mini");
        for (const [j, v] of cases.entries()) {
          const b = btn("", () => showPeek(peekName === v.course ? "" : v.course, b), "tile " + v.state);
          b.dataset.course = v.course;
          const lab =
            data.agents[a] + " · " + label(v.course) + " · " + stateText(v) + " · " + explain(v);
          b.setAttribute("aria-controls", "peek");
          tell(b, lab);
          b.title = lab;
          const marker = node("span", stateText(v), "sr");
          const number = node("span", String(j + 1), "number");
          b.append(seals(v), marker, number);
          tiles.append(b);
          if (v.wins > 0 && v.losses > 0 && v.wins + v.missing < 3) edges.add(v.course);
          if (v.wins > 0 && v.state !== "met") {
            b.classList.add("change");
            b.title = lab + L(" · Cleared at least once", " · 曾成功过");
            tell(b, b.title);
          }
        }
        item.append(tiles);
        board.append(item);
      }
      summary.push([data.agents[a], wins, open, n - wins - open, n]);
    }
    const lead = node("div", "", "clue");
    lead.append(
      node("b", L("Look closer", "重点看")),
      document.createTextNode(
        version === "consecutive_ids"
          ? k === 1
            ? L("Steps changes under a stricter rule.", "条件收紧后，台阶这一关会变。")
            : L("One Astra pass drops out.", "Astra 有一关不再达标。")
          : version === "complete"
            ? k === 1
              ? L("Switch to all three. Two courses change.", "切到「3 次全过」，看两关如何改变。")
              : L(
                  "Astra loses two passes. The records are unchanged.",
                  "Astra 有两关不再达标，原始记录没变。",
                )
            : L("Inspect a miss or a missing record.", "对照已有失败和缺记录。"),
      ),
    );
    const chips = box("questions");
    for (const name of version === "shared"
      ? ["bumps_L1", "gap_L2", "gap_drop_L2"]
      : Array.from(edges)) {
      chips.append(btn(compactLabel(name) + " ↗", (ev) => showPeek(name, ev.currentTarget), "small"));
    }
    const result = summary
      .slice(0, 2)
      .map((row) => row[0] + " " + row[1] + "/" + n)
      .join(" · ");
    $("callout").replaceChildren(node("span", heading(k) + " " + result, "sr"), lead, chips);
    let table = node("table"),
      head = table.createTHead().insertRow();
    for (const col of [
      L("Agent", "方案"),
      grades.met,
      grades.open,
      L("Below", "未过"),
      L("Total", "合计"),
    ])
      head.append(node("th", col));
    for (const row of summary) {
      const tr = table.insertRow();
      row.forEach((val, j) => tr.append(node(j ? "td" : "th", val)));
    }
    $("four").replaceChildren(table);
    showPeek(peekName && names.includes(peekName) ? peekName : "");
  }
  toggleRule("threshold", (val) => {
    k = val;
    pair();
  });
  $("sample").onchange = () => {
    version = $("sample").value;
    peekName = "";
    pair();
  };
  pair();

  const allLabel = L("All", "全部");
  function counts(container, view, selection) {
    const stateKeys = Object.keys(view.totals);
    if (!stateKeys.includes(selection.state)) selection.state = "all";
    const stats = $(container);
    stats.replaceChildren();
    for (const state of stateKeys) {
      const num = view.totals[state];
      const tile = btn(
        "",
        () => {
          selection.state = state === selection.state ? "all" : state;
          selection.page = 0;
          refresh();
          $(container)
            .querySelector('[data-option="' + state + '"]')
            .focus({ preventScroll: true });
        },
        "count " + state,
      );
      flag(tile, state === selection.state);
      tile.dataset.option = state;
      tile.append(node("span", grades[state]), node("b", num));
      if (view.mode === "repeat") {
        const detail = {
          met: L("Enough wins", "成功数足够"),
          ruled_out: L("Too many misses", "失败数已超限"),
          open: L("Could change", "缺记录可能改变结果"),
        };
        tile.append(node("small", detail[state]));
      }
      stats.append(tile);
    }
    function refresh() {
      for (const el of stats.children) flag(el, el.dataset.option === selection.state);
      selection.draw();
    }
  }
  const limit = 10;
  function description(v) {
    if (v.state === "open") {
      return L(
        "Need " + v.needed + " more confirmed " + (v.needed === 1 ? "pass" : "passes"),
        "还需确认 " + v.needed + " 次成功",
      );
    }
    return v.state === "met"
      ? L("Enough recorded passes", "通过记录已足够")
      : L("Inspect recorded misses", "回查失败记录");
  }
  function path(v) {
    const seq = box("sequence");
    for (const r of v.records) {
      const item = node("span", r.index + " " + routeName[r.route], "step");
      item.append(node("i", marks[r.mark], "mark " + r.mark));
      item.title =
        L("Step " + r.index + ": ", "第 " + r.index + " 步 ") +
        routeName[r.route] +
        " " +
        { P: L("pass", "成功"), F: L("failed", "失败"), U: L("pending", "待定") }[r.mark];
      tell(item, item.title);
      seq.append(item);
    }
    return seq;
  }
  function renderList(container, selection, view, published = false) {
    const root = $(container),
      repeat = view.mode === "repeat";
    const rows =
      selection.state === "all" ? view.rows : view.rows.filter((v) => v.state === selection.state);
    const begin = selection.page * limit,
      end = Math.min(rows.length, begin + limit);
    selection.rows = rows;
    const head = box("line list-head");
    const status = node(
      "p",
      (selection.state === "all" ? allLabel : grades[selection.state]) +
        " · " +
        (rows.length ? begin + 1 + "–" + end + " / " + rows.length : "0"),
      "caption",
    );
    status.setAttribute("role", "status");
    head.append(status);
    const jumpAll = btn(
      allLabel + " (" + view.rows.length + ")",
      () => {
        selection.state = "all";
        selection.page = 0;
        selection.refresh();
        $(container).querySelector(".list-head button").focus({ preventScroll: true });
      },
      "plain",
    );
    flag(jumpAll, selection.state === "all");
    head.append(jumpAll);
    const list = node("ul", "", "case-rows");
    for (const v of rows.slice(begin, end)) {
      const item = node("li", "", "case-row");
      const name = published ? label(v.course) : v.id;
      const details = box("code-cell");
      details.append(node("b", name));
      if (published) details.append(node("small", data.agents[v.agent]));
      else if (repeat) details.append(node("small", explain(v)));
      const desc = box("record-cell");
      if (repeat) {
        desc.append(seals(v, "inline"));
        if (!published) desc.append(node("small", v.trace));
      } else desc.append(path(v));
      const judgement = box("judge");
      judgement.append(node("b", stateText(v), "state " + v.state));
      if (repeat) judgement.append(node("small", description(v)));
      if (published) {
        const row = node("details", "", "case-detail");
        const toggle = node("summary");
        toggle.append(details, desc, judgement, node("span", "+", "plus"));
        toggle.title = L("Show or hide source", "展开或关闭证据");
        row.append(toggle, evidence(v));
        item.append(row);
      } else item.append(details, judgement, desc);
      list.append(item);
    }
    const nav = box("line pager");
    function pageTo(offset) {
      selection.page += offset;
      selection.draw();
      const el = $(container).querySelector(".list-head");
      el.tabIndex = -1;
      el.focus({ preventScroll: true });
      el.scrollIntoView({ block: "nearest" });
    }
    if (begin > 0) nav.append(btn(L("← Previous", "← 上一页"), () => pageTo(-1), "small"));
    if (end < rows.length) nav.append(btn(L("Next →", "下一页 →"), () => pageTo(1), "small"));
    root.replaceChildren(head);
    if (!rows.length)
      root.append(
        node(
          "p",
          L(
            "No cases here. Select another count or show all.",
            "这里没有记录。可切换数量卡片或查看全部。",
          ),
          "empty",
        ),
      );
    else root.append(list);
    if (nav.childElementCount) root.append(nav);
    if (published) $("public-save").disabled = !rows.length;
  }
  const review = { k: 3, page: 0, state: "open" };
  const pubdata = () => {
    const crossed = $("passed").checked;
    const groups = source.filter((g) => !crossed || g.records.some((v) => v.mark === "P"));
    const v = Tries.evaluate(groups, "repeat", review.k);
    review.view = v;
    const t = v.totals;
    review.draw = () => {
      let hint = "";
      if (review.state === "open") {
        if (t.open) {
          const unfilled = v.rows.filter((r) => r.state === "open").reduce((s, r) => s + r.missing, 0);
          hint = L(
            t.open +
              " designs · " +
              unfilled +
              " empty slots. Check for original records before planning more tests.",
            t.open + " 个设计共 " + unfilled + " 个空位。先找现有记录，确认后再安排复测。",
          );
        } else
          hint = L("All included cases are resolved under this rule.", "这组样本按当前条件都能判断。");
      } else if (review.state === "ruled_out")
        hint = L(
          "Even if every remaining slot were a success, these cases would fall short. Review the failures first.",
          "即便把所有空位都补成成功，这组记录也无法达标。先查失败原因。",
        );
      else if (review.state === "met")
        hint = L(
          "The records are sufficient for this rule. A pass does not predict another success.",
          "按当前条件已有足够记录。达标不保证下次也成功。",
        );
      else
        hint = L(
          "Review any case by expanding its row. Export follows this filter across all pages.",
          "展开查看原记录。清单按当前筛选导出，含所有页。",
        );
      write("what", hint);
      renderList("case-list", review, v, true);
      $("public-save").textContent = L(
        "Export " + review.rows.length + " as CSV ↓",
        "导出 " + review.rows.length + " 项 ↓",
      );
    };
    review.refresh = () => {
      counts("main-stats", v, review);
      review.draw();
    };
    if (!t[review.state]) review.state = "all";
    review.refresh();
  };
  toggleRule("audit-rule", (val) => {
    review.k = val;
    review.page = 0;
    review.state = "open";
    pubdata();
  });
  $("passed").onchange = () => {
    review.page = 0;
    review.state = "open";
    pubdata();
  };
  $("raw-study").onclick = () => save("crossings.csv", data.exact);
  $("public-save").onclick = () =>
    save(
      "three-tries-" + review.k + "-of-3-" + review.state + ".csv",
      Tries.report(review.view, review.rows),
    );
  pubdata();

  const issues = {
    size: L("Use a UTF-8 file no larger than 1 MB.", "请使用不超过 1 MB 的 UTF-8 文件。"),
    file: L(
      "Cannot read this UTF-8 file. Try pasting the table.",
      "无法读取 UTF-8 文件。可直接粘贴表格。",
    ),
    rows: L(
      "Use at most 12,000 data rows. Remove extra blank lines.",
      "最多 12,000 行数据。请清除多余空行。",
    ),
    line: L("Check long rows or control characters.", "请检查过长的行或控制字符。"),
    quote: L(
      "Use matched double quotes. Multiline fields are unsupported.",
      "请使用配对的双引号。不支持跨行字段。",
    ),
    header: L(
      "Use only the headers in this mode’s example. Choose the other mode for a different table.",
      "请只保留当前示例所列的表头。另一类数据请切换模式。",
    ),
    columns: L("The number of columns differs from the header.", "列数与表头不一致。"),
    id: L(
      "Use a short anonymous code of 1–40 letters or digits. A dash or underscore may appear after the first character.",
      "请用 1 至 40 位匿名英数字编号。非首位可含横线或下划线。",
    ),
    case: L(
      "Two IDs differ only in case. Resolve the ambiguity first.",
      "两个编号只有大小写不同。请先确认是否是同一个编号。",
    ),
    number: L("Use 1–6 digits for a record number.", "记录号请用 1 至 6 位数字。"),
    step: L("Steps must be numbered 1–24.", "步骤号须在 1 至 24 之间。"),
    result: L(
      "Result must be pass, fail or unknown. Use unknown instead of a blank.",
      "结果填成功、失败或未知。未知请明确填写，不能留空。",
    ),
    route: L("Use primary, backup or human.", "执行方填主方案、备用或人工。"),
    duplicate: L(
      "Repeated number for the same ID. Remove duplicates or correct the number.",
      "同一编号下的记录号或步骤重复。请去重或纠正。",
    ),
    many: L(
      "This rule takes at most three records per case. Do not split one case to force a pass.",
      "一个样本最多三条记录。请勿拆分同一样本来制造通过。",
    ),
    empty: L(
      "No records to check. Try the example or paste data with headers.",
      "没有可核对的记录。请试用示例或粘贴含表头的表格。",
    ),
    gap: L(
      "Start at step 1 with no gaps. An unrecorded step can change who gets credit.",
      "步骤须从 1 开始且连续。缺失步骤会影响完成归属。",
    ),
    entry: L("This workflow tracks jobs that start with primary.", "该模式要求工单第一步由主方案执行。"),
    end: L(
      "Only a failure may be followed by another step. Check the job ID and the earlier outcome.",
      "只有失败之后才能继续。请检查工单编号及上一步的结果。",
    ),
    count: L(
      "The planned total must be a whole number from 1 to 1,000,000 and at least as large as the number of distinct IDs.",
      "计划总数须为 1 到 1,000,000 的整数，且不小于表内不同编号的个数。",
    ),
    internal: L(
      "The check did not finish. No result has been accepted.",
      "核对未完成，未采用任何结果。",
    ),
  };
  const own = { mode: "repeat", k: 3, page: 0, state: "all", view: null, source: "" };
  const drafts = { repeat: { text: "", kind: "", plan: "" }, flow: { text: "", kind: "", plan: "" } };
  let revision = 0;
  const raw = $("raw");
  function discard() {
    ++revision;
    own.view = null;
    own.rows = [];
    own.state = "all";
    own.page = 0;
    own.draw = null;
    own.refresh = null;
    $("check").disabled = false;
    $("error").hidden = true;
    $("own").hidden = true;
    for (const id of ["error", "own-heading", "own-stats", "own-text", "own-table", "coverage"])
      $(id).replaceChildren();
  }
  function kind(s) {
    own.source = s;
    write(
      "kind",
      s === "demo"
        ? L("Fictional example", "虚构示例")
        : s === "public"
          ? L("RoboBuilder · 188 records", "RoboBuilder · 188 条记录")
          : s === "custom"
            ? L("Local input", "本地输入")
            : "",
    );
  }
  function fail(err) {
    discard();
    const lead = err.line
      ? L(
          "Line " + err.line + (err.other ? " and " + err.other : "") + " · ",
          "第 " + err.line + (err.other ? "、" + err.other : "") + " 行 · ",
        )
      : "";
    write("error", lead + (issues[err.code] || issues.internal));
    $("error").hidden = false;
  }
  function explainMode() {
    const repeat = own.mode === "repeat";
    for (const b of $("mode").children) flag(b, b.dataset.mode === own.mode);
    $("own-choice").hidden = !repeat;
    $("own-stats").classList.toggle("flow", !repeat);
    write(
      "usage",
      repeat
        ? L(
            "Same design and conditions, up to three records per case. Paste columns from a spreadsheet, including the header.",
            "同一编号代表同条件下的同一设计，最多三条记录。可以从表格里连表头一起复制。",
          )
        : L(
            "One job, several attempts in order. Separate first passes, retries, switches and human help. The example is fictional.",
            "同一工单按顺序记录多次尝试。分开首过、原方案重试、切换备用和人工参与。示例是虚构的。",
          ),
    );
    const spec = repeat
      ? [
          L(
            "case_id · record · result  (columns may be reordered).",
            "样本编号、记录号、结果。英文表头为 case_id、record、result。可以换列序。",
          ),
          L(
            "The ID groups one design under the same conditions. Record numbers are unique 0–999999 within each case. Their order is ignored. Do not combine designs or repeated files. A missing slot may be untested. Only IDs present in the file count.",
            "一个样本编号只对应同条件下同一设计。记录号在组内唯一，范围 0 至 999999。编号不代表先后。不要混合不同设计或重复文件。空位可能未试过，完全缺席的样本不会计入。",
          ),
          L(
            "P and F in the report mean pass and fail. U means a row exists but the outcome is unknown. An empty slot has no row. Neither counts as a known failure.",
            "报告中 P 是成功，F 是失败，U 是有记录但结果未知。空位表示缺行。未知和空位都不计为已知失败。",
          ),
        ]
      : [
          L(
            "job_id · step · route · result. One job per ID. Start each job at step 1 with primary and use consecutive steps, up to 24. Only a failure can be followed by another step.",
            "工单编号、步骤、执行方、结果。英文表头为 job_id、step、route、result。每单必须从 1 和主方案开始，步骤连续，最多 24 步。只有失败后才能再尝试。",
          ),
          L(
            "Routes are primary, backup and human. For a completed job, any human step takes precedence, then any backup step, then a primary retry. A final fail means no pass was recorded. Unknown stays pending.",
            "执行方填主方案、备用或人工，对应 primary、backup、human。已完成的工单按全程是否有人工、是否用过备用、是否重试主方案的顺序归类。末行失败表示未见成功，未知保持待定。",
          ),
          L(
            "Only listed jobs count. The path cannot tell whether a different route would have worked. Check identical jobs and missing steps before comparing systems.",
            "仅统计出现的工单，无法推断换一条路径能否完成。比较系统前先核对工单分配和缺失步骤。",
          ),
        ];
    spec.push(
      L(
        "Use pass, fail, unknown or 1, 0, ?. Comma, semicolon or tab. No blank results or multiline fields. IDs accept 1–40 ASCII letters and digits, also _ and - after the first character. Use a letter prefix to keep leading zeros in a spreadsheet.",
        "结果填成功、失败、未知，或 pass、fail、unknown，也可用 1、0、?。分隔符支持逗号、分号或制表符。不接受空结果和跨行字段。匿名编号用 1 至 40 位英文字母或数字，非首位可含 _ 和 -。用字母前缀保留前导零。",
      ),
    );
    spec.push(
      L(
        "No account, storage API, analytics or remote processing. Each mode keeps its current text in this tab until cleared. Clear both before sharing a device. Saved reports include the IDs you supplied. Check browser history, extensions and clipboard settings separately.",
        "无账号、存储接口、埋点和远程处理。两种模式会在本页分别留住当前输入，点清空会清除两份。导出报告含你填写的编号。共享设备前还要留意浏览器历史、扩展与剪贴板。",
      ),
    );
    $("help").replaceChildren(...spec.map((s) => node("p", s)));
    raw.placeholder = data.demos[own.mode].split("\n").slice(0, 4).join("\n");
  }
  function audit() {
    discard();
    let view;
    try {
      view = Tries.evaluate(Tries.read(raw.value, own.mode), own.mode, own.k);
    } catch (e) {
      fail(e);
      return;
    }
    const entered = $("plan").value.trim();
    if (entered && !/^[1-9][0-9]{0,6}$/.test(entered)) {
      fail({ code: "count" });
      return;
    }
    const count = entered ? Number(entered) : null;
    if (count !== null && (count > 1000000 || count < view.rows.length)) {
      fail({ code: "count" });
      return;
    }
    own.planned = count;
    own.view = view;
    const repeat = own.mode === "repeat",
      n = view.rows.length,
      t = view.totals;
    const wins = repeat ? t.met : t.first + t.retry + t.backup + t.human;
    const missing = count === null ? 0 : count - n;
    const unit = repeat ? L("meet the rule", "已达标") : L("completed", "已完成");
    $("coverage").classList.toggle("warning", missing > 0);
    write(
      "coverage",
      count === null
        ? L(
            "Only listed IDs count. Enter the planned total to flag unrepresented work.",
            "只统计表内编号。填入计划总数可检查整组缺席。",
          )
        : L(
            n +
              " distinct IDs for " +
              count +
              " planned · short by " +
              missing +
              ". If every ID belongs to the plan, " +
              wins +
              "/" +
              count +
              " " +
              unit +
              ". A headcount does not verify membership.",
            "计划 " +
              count +
              " 个，表内 " +
              n +
              " 个不同编号，数量相差 " +
              missing +
              "。如果表内编号都在计划内，" +
              unit +
              " " +
              wins +
              "/" +
              count +
              "。还需对照名单。",
          ),
    );
    const prefix =
      own.source === "demo"
        ? L("Example · ", "虚构示例 · ")
        : own.source === "public"
          ? "RoboBuilder · "
          : "";
    write(
      "own-heading",
      prefix +
        (repeat
          ? L(n + " cases · " + view.records + " records", n + " 个样本 · " + view.records + " 条记录")
          : L(n + " jobs · " + view.records + " steps", n + " 个工单 · " + view.records + " 步")),
    );
    if (repeat) {
      write(
        "own-text",
        L(
          heading(own.k) +
            " in three. Across all cases: " +
            view.unknown +
            " unknown results, " +
            view.missing +
            " empty slots. Click a count to filter. Reports include every case.",
          "每组三条，" +
            heading(own.k) +
            "。所有样本共 " +
            view.unknown +
            " 条结果未知，" +
            view.missing +
            " 个空位。点击数量筛选。报告导出所有样本。",
        ),
      );
    } else {
      const auto = t.first + t.retry + t.backup,
        done = auto + t.human;
      write(
        "own-text",
        L(
          "Completed " +
            done +
            "/" +
            n +
            " · no human step recorded on " +
            auto +
            " completions. Across all jobs, " +
            view.backup +
            " used backup and " +
            view.human +
            " involved a human. These two counts can overlap. Reports include every job.",
          "完成 " +
            done +
            "/" +
            n +
            " 单，其中 " +
            auto +
            " 单没有人工步骤。全部工单中用过备用的有 " +
            view.backup +
            " 单，有人工步骤的有 " +
            view.human +
            " 单。两者可重叠。报告导出所有工单。",
        ),
      );
    }
    own.draw = () => renderList("own-table", own, view);
    own.refresh = () => {
      counts("own-stats", view, own);
      own.draw();
    };
    own.refresh();
    $("own").hidden = false;
  }
  function useDemo() {
    raw.value = data.demos[own.mode];
    $("plan").value = "";
    kind("demo");
    audit();
  }
  for (const b of $("mode").children)
    b.onclick = () => {
      if (own.mode === b.dataset.mode) return;
      drafts[own.mode] = { text: raw.value, kind: own.source, plan: $("plan").value };
      discard();
      own.mode = b.dataset.mode;
      $("plan").value = drafts[own.mode].plan || "";
      raw.value = drafts[own.mode].text;
      kind(drafts[own.mode].kind);
      explainMode();
    };
  $("demo").onclick = () => {
    if (
      raw.value.trim() &&
      own.source === "custom" &&
      !window.confirm(
        L("Replace this mode’s current table with the example?", "用示例替换当前模式的输入？"),
      )
    )
      return;
    useDemo();
  };
  $("source-to-mine").onclick = () => {
    const draft = own.mode === "repeat" ? { kind: own.source, text: raw.value } : drafts.repeat;
    if (
      draft.text.trim() &&
      draft.kind === "custom" &&
      !window.confirm(
        L(
          "Replace the repeat table with 188 public records?",
          "用 188 条公开记录替换当前重复试验表格？",
        ),
      )
    )
      return;
    if (own.mode !== "repeat") $("mode").querySelector("[data-mode=repeat]").click();
    discard();
    const rows = source.flatMap((g) =>
      g.records.map((r) =>
        [g.id.replaceAll(".", "_"), r.index, r.mark === "P" ? "pass" : "fail"].join(","),
      ),
    );
    raw.value = "case_id,record,result\n" + rows.join("\n") + "\n";
    $("plan").value = "";
    kind("public");
    $("own-rule")
      .querySelector('[data-k="' + review.k + '"]')
      .click();
    audit();
    $("mine").scrollIntoView();
    $("own-heading").tabIndex = -1;
    $("own-heading").focus({ preventScroll: true });
  };
  $("template").onclick = () => save("three-tries-" + own.mode + ".csv", data.demos[own.mode]);
  $("save-note").onclick = () => {
    const view = own.view;
    if (!view) return;
    const count = view.rows.length;
    const summary = [
      "# Three Tries · " + $("own-heading").textContent,
      "",
      own.source === "custom"
        ? L("Local table · only listed records were evaluated.", "本地表格，仅核对已列出的记录。")
        : L("Example or source data, with a local rule.", "演示或公开数据，按本地要求核对。"),
      "",
      $("coverage").textContent,
      "",
    ];
    if (view.mode === "repeat")
      summary.push(
        L("Require " + view.k + " wins in three records.", "每组三条，成功次数至少为 " + view.k + "。"),
        "",
      );
    for (const [s, n] of Object.entries(view.totals))
      summary.push("- " + grades[s] + "　" + n + " / " + count);
    summary.push(
      "",
      view.mode === "repeat"
        ? L(
            view.missing +
              " slots are unfilled and " +
              view.unknown +
              " outcomes are unknown. Gaps are unresolved only when they could change the outcome.",
            "空位 " +
              view.missing +
              " 个，未知结果 " +
              view.unknown +
              " 条。仅在结论可能改变时标为待核。",
          )
        : L(
            view.backup +
              " jobs involved backup and " +
              view.human +
              " involved a human. A completion with human involvement is counted as human-assisted, even when a machine performed the last step.",
            "用过备用 " +
              view.backup +
              " 单，含人工步骤 " +
              view.human +
              " 单。有人工步骤的已完成订单计入人工参与，即使最后一步由机器完成。",
          ),
    );
    summary.push(
      "",
      L(
        "Counts cover the full table. They do not predict another run.",
        "按完整输入表计数，不推算下次表现。",
      ),
    );
    save("three-tries-" + view.mode + "-counts.md", summary.join("\n") + "\n");
  };
  $("save-my").onclick = () => {
    if (own.view) save("three-tries-" + own.mode + "-report.csv", Tries.report(own.view));
  };
  $("plan").addEventListener("input", discard);
  raw.addEventListener("input", () => {
    discard();
    kind(raw.value ? "custom" : "");
  });
  $("check").onclick = () => {
    audit();
    if (own.view) showFocus($("own-stats"));
    else showFocus($("error"));
  };
  $("clear").onclick = () => {
    discard();
    raw.value = "";
    $("plan").value = "";
    $("upload").value = "";
    kind("");
    for (const m of ["flow", "repeat"]) drafts[m] = { text: "", kind: "", plan: "" };
    raw.focus();
  };
  toggleRule("own-rule", (val) => {
    own.k = val;
    if (own.view) audit();
  });
  async function file(files) {
    discard();
    if (files.length !== 1) {
      fail({ code: "file" });
      return;
    }
    const f = files[0],
      rev = revision;
    if (f.size > Tries.MAX_BYTES) {
      fail({ code: "size" });
      return;
    }
    $("check").disabled = true;
    try {
      const buffer = await f.arrayBuffer();
      if (rev !== revision) return;
      const text = new TextDecoder("utf-8", { fatal: true }).decode(buffer);
      if (!text.trim()) {
        fail({ code: "empty" });
        return;
      }
      raw.value = text;
      kind("custom");
      audit();
    } catch (e) {
      if (rev === revision) fail({ code: "file" });
    }
  }
  $("browse").onclick = () => {
    $("upload").click();
  };
  $("upload").onchange = () => {
    const files = Array.from($("upload").files);
    $("upload").value = "";
    if (files.length) file(files);
  };
  $("drop").addEventListener("dragover", (e) => {
    if (e.dataTransfer.types.includes("Files")) {
      e.preventDefault();
      $("drop").classList.add("over");
    }
  });
  $("drop").ondragleave = () => $("drop").classList.remove("over");
  $("drop").addEventListener("drop", (e) => {
    if (e.dataTransfer.files.length || e.dataTransfer.types.includes("Files")) {
      e.preventDefault();
      $("drop").classList.remove("over");
      file(Array.from(e.dataTransfer.files));
    }
  });
  window.addEventListener("dragover", (e) => {
    if (e.dataTransfer.types.includes("Files")) e.preventDefault();
  });
  window.addEventListener("drop", (e) => {
    if (e.dataTransfer.types.includes("Files")) e.preventDefault();
  });
  explainMode();
  if (location.hash === "#flow") {
    $("mode").querySelector("[data-mode=flow]").click();
    useDemo();
    $("mine").scrollIntoView();
  }
  if (location.hash === "#three") {
    $("threshold").querySelector('[data-k="3"]').click();
    $("compare").scrollIntoView();
  }
  if (location.hash.match(/^#(mine|all|method|compare)$/)) $(location.hash.slice(1)).scrollIntoView();
})();
