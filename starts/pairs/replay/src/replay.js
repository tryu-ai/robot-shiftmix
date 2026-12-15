// SPDX-License-Identifier: Apache-2.0
// Pure matching. Never open, fetch or export a path copied from the report.
"use strict";
const Replay = ((P) => {
  const MAX_FILES = 110000,
    MAX_VIDEO = 512 * 1024 ** 2,
    MARK_BYTES = 128 * 1024 ** 2;
  const marks = ["matches", "dispute", "check"];
  const requireIt = (test, code) => {
    if (!test) throw Object.assign(new Error(code), { code });
  };
  const safe = /^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}$/;
  const REL = /^videos\/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}_[0-9]{1,10}\/eval_episode_[0-9]{1,5}\.mp4$/;
  function folder(list) {
    requireIt(list.length > 0 && list.length <= MAX_FILES, "folderSize");
    const files = new Map();
    let report = null,
      root = null;
    for (const f of list) {
      const at = f.webkitRelativePath;
      requireIt(typeof at === "string" && at.includes("/"), "directory");
      const seg = at.split("/");
      if (root === null) root = seg[0];
      requireIt(root && root === seg[0], "directory");
      if (seg.length === 2 && seg[1] === "eval_info.json") {
        requireIt(report === null, "duplicateFile");
        report = f;
      } else if (seg.length === 4) {
        const name = seg.slice(1).join("/");
        if (!REL.test(name)) continue;
        requireIt(!files.has(name), "duplicateFile");
        files.set(name, f);
      }
    }
    requireIt(report, "rootReport");
    return { report, files };
  }
  function prepare(raw) {
    const parsed = P.parse(raw);
    requireIt(parsed.schema === "per_task", "perTask");
    // P.parse has already checked for duplicate JSON keys, bounds and type conflicts.
    const source = JSON.parse(raw.replace(/^\uFEFF/, ""));
    let ordinal = 0,
      overhang = 0;
    const all = [],
      names = new Map();
    for (const t of source.per_task) {
      const group = t.task_group,
        id = t.task_id,
        rec = parsed.tasks.get(group + "#" + id).records;
      const m = t.metrics,
        paths = m.video_paths ?? [];
      requireIt(Array.isArray(paths) && paths.length <= P.MAX_TRIALS, "references");
      // The official writer counts rendered episodes separately within each task.
      // There may be extra rendered videos in the last vectorized batch. Never
      // turn a surplus render into a trial or shift a later row into a gap.
      overhang += Math.max(0, paths.length - rec.length);
      rec.forEach((r, i) => {
        const name = safe.test(group)
          ? "videos/" + group + "_" + id + "/eval_episode_" + i + ".mp4"
          : "";
        const s = paths[i];
        let state = "ref";
        if (s == null || s === "") state = "absent";
        else if (
          !name ||
          typeof s !== "string" ||
          s.length > 8192 ||
          /[\u0000-\u001f\u007f]/.test(s) ||
          s.replaceAll("\\", "/").split("/").slice(-3).join("/") !== name ||
          (r.slot != null && r.slot !== i)
        )
          state = "mismatch";
        // A root may have been relocated. We only use these three validated parts.
        Object.assign(r, {
          group,
          id,
          index: i,
          serial: ordinal++,
          name: state === "ref" ? name : "",
          stateOfRef: state,
          availability: state,
          file: null,
        });
        if (r.name) {
          const leaf = r.name.split("/").pop();
          names.set(leaf, (names.get(leaf) || 0) + 1);
        }
        all.push(r);
      });
    }
    const repeated = all.filter((r) => r.name && names.get(r.name.split("/").pop()) > 1).length;
    return { parsed, all, overhang, repeated };
  }
  function bind(side, files = null) {
    for (const r of side.all) {
      r.file = null;
      r.availability = r.stateOfRef;
      if (!files || r.availability !== "ref") continue;
      const f = files.get(r.name);
      if (!f) r.availability = "missing";
      else if (!Number.isSafeInteger(f.size) || f.size <= 0) r.availability = "empty";
      else if (f.size > MAX_VIDEO) r.availability = "large";
      else {
        r.availability = "found";
        r.file = f;
      }
    }
    return side;
  }
  function census(one) {
    const n = { entries: one.all.length, refs: 0, repeated: one.repeated, unlisted: one.overhang };
    for (const r of one.all) {
      if (r.stateOfRef === "ref") n.refs++;
      n[r.availability] = (n[r.availability] || 0) + 1;
    }
    return n;
  }
  const rank = { lost: 0, gained: 1, missed: 2, kept: 3, fail: 0, pass: 1, conflict: 4, alone: 5 };
  const sides = (row) => [row.left, row.right].filter(Boolean);
  const ready = (row) => sides(row).every((r) => r.availability === "found");
  function review(a, b = null) {
    let pairs = null,
      bounds = null,
      rows = [],
      conflicts = 0;
    if (b) {
      const j = P.join(a.parsed, b.parsed, "both", true);
      pairs = j.total;
      bounds = j.bounds;
      for (const item of j.items) {
        const { left, right, status, flags } = item;
        if (flags.length) {
          conflicts++;
          // Incompatible state IDs must not appear as an A/B comparison.
          for (const r of [left, right])
            rows.push({
              status: "conflict",
              left: r === left ? r : null,
              right: r === right ? r : null,
              why: "state",
            });
        } else if (!left || !right) {
          rows.push({ status: "alone", left, right, why: status.split("_")[0] });
        } else rows.push({ status, left, right, why: "" });
      }
    } else {
      for (const r of a.all)
        rows.push({ status: r.win ? "pass" : "fail", left: r, right: null, why: "" });
    }
    const counts = {},
      found = {};
    for (const row of rows) {
      const k = row.status;
      counts[k] = (counts[k] || 0) + 1;
      if (ready(row)) found[k] = (found[k] || 0) + 1;
      row.key = (row.left?.serial ?? "") + "|" + (row.right?.serial ?? "");
    }
    rows.sort(
      (x, y) =>
        rank[x.status] - rank[y.status] ||
        Number(ready(y)) - Number(ready(x)) ||
        (x.left ?? x.right).serial - (y.left ?? y.right).serial,
    );
    return { rows, counts, found, conflicts, pairs, bounds };
  }
  function select(rows, by) {
    if (by === "all") return rows;
    if (by === "incomplete") return rows.filter((r) => !ready(r));
    if (by === "single") return rows.filter((r) => r.status === "alone" || r.status === "conflict");
    if (by === "change") return rows.filter((r) => ["lost", "gained"].includes(r.status));
    if (by === "issues") return rows.filter((r) => sides(r).some((s) => !s.win));
    return rows.filter((r) => r.status === by);
  }
  function tsv(rows, answers = new Map(), reports = {}) {
    const cols = [
      "queue",
      "reason",
      "side",
      "task_group",
      "task_id",
      "row",
      "episode_ix",
      "seed",
      "init_state_id",
      "reported_success",
      "file_state",
      "relative_mp4",
      "review",
      "review_time_ms",
      "report_sha256",
    ];
    const lines = [cols.join("\t")];
    for (const row of rows) {
      for (const r of sides(row)) {
        const ans = answers.get(r);
        const fields = [
          row.status,
          row.why,
          r === row.left ? "A" : "B",
          r.group,
          r.id,
          r.index,
          r.slot,
          r.seed,
          r.state,
          Number(r.win),
          r.availability,
          r.name,
          ans?.label,
          ans?.time,
          r === row.left ? reports.A : reports.B,
        ];
        // All strings are fixed values or fields with a strict alphabet.
        requireIt(
          !fields.some((x) => typeof x === "string" && (/^[=+\-@\s]/.test(x) || /[\t\r\n]/.test(x))),
          "export",
        );
        lines.push(fields.map((x) => x ?? "").join("\t"));
      }
    }
    return lines.join("\n") + "\n";
  }
  function markId(digest, r) {
    return digest + "-" + String(r.serial);
  }
  function readMarks(text) {
    requireIt(typeof text === "string" && text.length <= 32 * 1024 ** 2, "markFormat");
    let data;
    try {
      data = JSON.parse(text);
    } catch {
      requireIt(false, "markFormat");
    }
    requireIt(
      data?.schema === "trial-pairs/replay/1" &&
        Array.isArray(data.marks) &&
        data.marks.length <= P.MAX_TRIALS * 2,
      "markFormat",
    );
    const out = new Map();
    const hex = /^[0-9a-f]{64}$/;
    for (const m of data.marks) {
      requireIt(
        m &&
          typeof m === "object" &&
          typeof m.report === "string" &&
          hex.test(m.report) &&
          Number.isInteger(m.entry) &&
          m.entry >= 0 &&
          m.entry < P.MAX_TRIALS &&
          typeof m.video === "string" &&
          hex.test(m.video) &&
          Number.isSafeInteger(m.time) &&
          m.time >= 0 &&
          m.time <= 2147483647 &&
          marks.includes(m.label),
        "markFormat",
      );
      const k = m.report + "-" + m.entry + "-" + m.video;
      requireIt(!out.has(k), "markFormat");
      out.set(k, { report: m.report, entry: m.entry, video: m.video, time: m.time, label: m.label });
    }
    return out;
  }
  return {
    MAX_FILES,
    MAX_VIDEO,
    MARK_BYTES,
    MAX_REPORT: P.MAX,
    REL,
    marks,
    folder,
    prepare,
    bind,
    census,
    review,
    select,
    tsv,
    markId,
    readMarks,
    sides,
    ready,
  };
})(typeof module !== "undefined" && module.exports ? require("../../src/pair.js") : TrialPairs);
if (typeof module !== "undefined" && module.exports) module.exports = Replay;
