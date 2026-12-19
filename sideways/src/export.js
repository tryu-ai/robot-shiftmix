/* Exports never upload anything. All URL fields are numeric and come from the viewer. */
const $ = (id) => document.getElementById(id);
const lang = (en, zh) => (ZH ? zh : en);
const home = "https://tryu-ai.github.io/robot-shiftmix/sideways/";
const address = (id) => dx(id) + "," + dy(id);
function destination() {
  return home + (ZH ? "zh/" : "") + fragment();
}
function fragment() {
  return (
    "#v2=" +
    [
      dx(A),
      dy(A),
      dx(B),
      dy(B),
      tape.id,
      threshold[cut],
      Math.floor(at),
      Number($("trail").checked),
      budget,
    ].join(",")
  );
}
function parseView(hash) {
  const legacy = hash.match(
    /^#v1=(-?\d{1,2},-?\d{1,2},-?\d{1,2},-?\d{1,2},\d{1,2},\d{2},\d{1,3},[01])$/,
  );
  const m =
    legacy ||
    hash.match(
      /^#v2=(-?\d{1,2},-?\d{1,2},-?\d{1,2},-?\d{1,2},\d{1,2},\d{2},\d{1,3},[01],[012])$/,
    );
  if (!m) return null;
  const v = m[1].split(",").map(Number);
  if (
    v.slice(0, 4).some((x) => x % 2 || Math.abs(x) > 30) ||
    threshold.indexOf(v[5]) < 1 ||
    v[6] > 150
  )
    return null;
  return {
    left: cell(v[0], v[1]),
    right: cell(v[2], v[3]),
    k: v[4],
    c: threshold.indexOf(v[5]),
    f: v[6],
    path: !!v[7],
    rule: legacy ? 2 : v[8],
  };
}
async function copyView() {
  stopPlayback(true);
  const url = destination();
  try {
    await navigator.clipboard.writeText(url);
    flash(lang("Link copied", "已复制这个画面的链接"));
  } catch {
    $("url").value = url;
    if (!$("manual").open) $("manual").showModal();
    $("url").select();
  }
}

function downloadBlob(blob, name) {
  if (!blob) {
    flash(lang("The file could not be saved.", "没能保存文件。"));
    return;
  }
  const a = document.createElement("a");
  a.download = name;
  a.href = URL.createObjectURL(blob);
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
}
function downloadRows(lines, name) {
  downloadBlob(
    new Blob([lines.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" }),
    name + ".csv",
  );
}
const ruleId = () => ["as_recorded", "one_more", "to_150"][budget];
function comparison() {
  const out = [
    "tape,a_dx,a_dy,b_dx,b_dy,strictly_above_pct,passed_a,passed_b,frame_url,ending,recorded_steps,a_stop,a_plus_one,a_to_150,b_stop,b_plus_one,b_to_150",
  ];
  for (let k = 0; k < 100; k++) {
    const s = info.status[k];
    const url =
      destination().split("#")[0] +
      "#v2=" +
      [dx(A), dy(A), dx(B), dy(B), k, threshold[cut], 150, 1, budget].join(",");
    out.push(
      [
        k,
        dx(A),
        dy(A),
        dx(B),
        dy(B),
        threshold[cut],
        s & 1,
        s >> 1,
        '"' + url + '"',
        ruleId(),
        scoreBook.lengths[k],
        ...[A, B].flatMap((id) =>
          scoreBook.all.map((report) => Number(report[k * SZ + id] >= cut)),
        ),
      ].join(","),
    );
  }
  return out;
}
function mapData() {
  const out = ["dx,dy,above_80,above_90,above_95,recordings,ending"];
  const arrays = [1, 2, 3].map((k) => matrix(levels, A, B, k).counts);
  for (let i = 0; i < SZ; i++)
    out.push(
      [dx(i), dy(i), ...arrays.map((s) => s[i]), 100, ruleId()].join(","),
    );
  return out;
}
function report() {
  stopPlayback(true);
  const canvas = document.createElement("canvas");
  canvas.width = 1560;
  canvas.height = 1180;
  const ctx = canvas.getContext("2d");
  ctx.fillStyle = "#f7f5ef";
  ctx.fillRect(0, 0, 1560, 1180);
  const ink = "#163530",
    muted = "#4d665e";
  function line(text, x, y, size, bold = false, align = "left", color = ink) {
    ctx.fillStyle = color;
    ctx.textAlign = align;
    ctx.font =
      (bold ? "680 " : "475 ") +
      size +
      "px -apple-system, BlinkMacSystemFont, Arial, sans-serif";
    ctx.fillText(text, x, y);
  }
  const sides = [A, B],
    f = Math.floor(at);
  line(
    lang("Same push. Different finish?", "同样一推，能差多少？"),
    60,
    88,
    56,
    true,
  );
  line(
    lang(
      "PushT simulation   /   100 recordings per start   /   Pass above ",
      "PushT 仿真   /   每个位置照放 100 段   /   过关线 > ",
    ) +
      threshold[cut] +
      "%",
    62,
    144,
    30,
    false,
    "left",
    muted,
  );
  line("ShiftMix", 1492, 82, 38, true, "right");
  for (const [i, id] of sides.entries()) {
    const x = 60 + 737 * i;
    line((i ? "B" : "A") + "    (" + address(id) + ")", x, 228, 38, true);
    line(info.counts[id] + " / 100", x + 702, 230, 48, true, "right");
    const tmp = document.createElement("canvas");
    tmp.width = tmp.height = 935;
    const q = drawStage(
      tmp.getContext("2d"),
      935,
      tape,
      id,
      f,
      $("trail").checked,
    );
    ctx.drawImage(tmp, x, 254, 702, 702);
    const ended = q.step === tape.n[id];
    line(
      "#" +
        num(tape.id) +
        "   ·   " +
        (q.step / 10).toFixed(1) +
        " s" +
        (ended ? lang("   ·   held", "   ·   已停") : ""),
      x,
      1011,
      29,
      true,
    );
    line(
      lang("Overlap  ", "覆盖  ") + displayOverlap(q.coverage),
      x + 702,
      1011,
      29,
      false,
      "right",
    );
  }
  ctx.fillStyle = "#cad5cc";
  ctx.fillRect(60, 1052, 1440, 2);
  line(
    lang("Orange block, white target   /   ", "橙色工件进白框   /   ") +
      endName(),
    60,
    1101,
    27,
    false,
    "left",
    muted,
  );
  line(
    "haohw/pusht-controlled-mixed    ·    tryu-ai.github.io/robot-shiftmix/sideways/",
    60,
    1144,
    26,
    false,
    "left",
    muted,
  );
  canvas.toBlob(
    (blob) =>
      downloadBlob(
        blob,
        "push-" +
          num(tape.id) +
          "-" +
          A +
          "-" +
          B +
          "-" +
          f +
          "-" +
          ruleId() +
          ".png",
      ),
    "image/png",
  );
}
