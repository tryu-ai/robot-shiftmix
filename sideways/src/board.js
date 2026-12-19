/* All positions are in simulator coordinates. The drawing has no collision logic. */
const cache = new Map();
const TPTS = [
  [-60, 0],
  [60, 0],
  [60, 30],
  [15, 30],
  [15, 120],
  [-15, 120],
  [-15, 30],
  [-60, 30],
];
const square = (c, x, y, r) => {
  c.beginPath();
  c.arc(x, y, r, 0, ratio);
};
const stop = (g, ...colors) => {
  colors.forEach((t, i) => g.addColorStop(i / (colors.length - 1), t));
  return g;
};
function shape(c, inset = 0) {
  c.beginPath();
  TPTS.forEach(([x, y], i) => {
    const yy = y === 0 ? y + inset : y - inset;
    (i === 0 ? c.moveTo : c.lineTo).call(c, x - Math.sign(x) * inset, yy);
  });
  c.closePath();
}
function tee(c, x, y, a) {
  c.save();
  c.translate(x, y);
  c.rotate(a);
  c.lineJoin = "round";
}
function cog(c, x, y, r, color) {
  c.fillStyle = color;
  square(c, x, y, r);
  c.fill();
}
function patina(ctx, N) {
  let seed = 193;
  const rand = () =>
    (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const b = document.createElement("canvas");
  b.width = b.height = 128;
  const s = b.getContext("2d");
  const g = s.createImageData(128, 128);
  for (let i = 0; i < g.data.length; i += 4) {
    const t = rand() > 0.41 ? 255 : 0;
    g.data[i] = g.data[i + 1] = g.data[i + 2] = t;
    g.data[i + 3] = rand() * 9;
  }
  s.putImageData(g, 0, 0);
  ctx.fillStyle = ctx.createPattern(b, "repeat");
  ctx.fillRect(0, 0, N, N);
}
function drawMat(c, n, box) {
  const [x, y, w] = box;
  c.save();
  c.setTransform(1, 0, 0, 1, 0, 0);
  c.fillStyle = stop(
    c.createLinearGradient(n * 0.1, 0, n * 0.75, n),
    "#205c58",
    "#175550",
    "#0e4743",
  );
  c.fillRect(0, 0, n, n);
  patina(c, n);
  c.scale(n / w, n / w);
  c.translate(-x, -y);
  for (let i = -64; i <= 576; i += 16) {
    c.beginPath();
    c.moveTo(x, i);
    c.lineTo(x + w, i);
    c.moveTo(i, y);
    c.lineTo(i, y + w);
    c.lineWidth = i % 64 === 0 ? 0.77 : 0.5;
    c.strokeStyle = i % 64 === 0 ? "#e0f8db28" : "#b2e2ca12";
    c.stroke();
  }
  for (let i = 0; i <= 512; i += 64)
    for (let j = 0; j <= 512; j += 64) {
      c.lineWidth = 0.7;
      c.strokeStyle = "#c7ffd54a";
      c.beginPath();
      c.moveTo(i - 2.7, j);
      c.lineTo(i + 2.7, j);
      c.moveTo(i, j - 2.7);
      c.lineTo(i, j + 2.7);
      c.stroke();
    }
  // The milled outline is an inlay on the table, not a second object.
  tee(c, 256, 256, Math.PI / 4);
  shape(c);
  c.fillStyle = "#a1d9c02d";
  c.fill();
  c.save();
  c.clip();
  c.lineWidth = 1.25;
  c.strokeStyle = "#d9f8cc47";
  for (let i = -190; i <= 130; i += 6) {
    c.beginPath();
    c.moveTo(i, 0);
    c.lineTo(i + 120, 120);
    c.stroke();
  }
  c.restore();
  shape(c);
  c.lineWidth = 2.2;
  c.strokeStyle = "#f6f3c9";
  c.stroke();
  c.beginPath();
  c.moveTo(0, -7);
  c.lineTo(0, 37);
  c.moveTo(-5, 15);
  c.lineTo(5, 15);
  c.strokeStyle = "#fffbde8c";
  c.lineWidth = 1;
  c.stroke();
  c.restore();
  const v = c.createRadialGradient(
    x + w * 0.5,
    y + w * 0.5,
    w * 0.34,
    x + w * 0.5,
    y + w * 0.5,
    w * 0.72,
  );
  v.addColorStop(0, "#062c2900");
  v.addColorStop(1, "#001e2546");
  c.fillStyle = v;
  c.fillRect(x, y, w, w);
  c.lineWidth = 0.95;
  c.strokeStyle = "#daead08c";
  for (const i of [0, 1])
    for (const j of [0, 1]) {
      const u = x + w * i + (i ? -1 : 1) * w * 0.038;
      const v = y + w * j + (j ? -1 : 1) * w * 0.038;
      c.beginPath();
      c.moveTo(u, v + (j ? -8 : 8));
      c.lineTo(u, v);
      c.lineTo(u + (i ? -8 : 8), v);
      c.stroke();
    }
  c.restore();
}
function runway(c, run, id, f) {
  const list = run.pusher;
  const n = run.n[id];
  c.save();
  c.lineCap = "round";
  c.lineJoin = "round";
  c.setLineDash([3, 5]);
  c.strokeStyle = "#d1edde65";
  c.lineWidth = 1.3;
  c.beginPath();
  c.moveTo(...list[0]);
  for (let i = 1; i <= n; i++) c.lineTo(...list[i]);
  c.stroke();
  c.setLineDash([]);
  c.beginPath();
  c.moveTo(...list[0]);
  for (let i = 1; i <= f; i++) c.lineTo(...list[i]);
  c.lineWidth = 1.8;
  c.strokeStyle = "#baebda99";
  c.stroke();
  for (let i = 0; i < n; i += 10)
    cog(c, ...list[i], 1.9, i <= f ? "#e2f9df" : "#cee9d974");
  c.restore();
}
function orange(c, q, k) {
  tee(c, q.x, q.y, q.angle);
  c.shadowBlur = 8 * k;
  c.shadowOffsetX = 1 * k;
  c.shadowOffsetY = 5 * k;
  c.shadowColor = "rgba(0,23,20,.52)";
  shape(c);
  c.fillStyle = "#7f2e13";
  c.fill();
  c.shadowColor = "transparent";
  c.save();
  c.translate(2 * Math.sin(q.angle), 2 * Math.cos(q.angle));
  shape(c);
  c.fillStyle = "#ae401e";
  c.fill();
  c.restore();
  shape(c);
  c.fillStyle = stop(
    c.createLinearGradient(-40, 5, 64, 62),
    "#ffad5d",
    "#ff733c",
    "#ef572d",
  );
  c.fill();
  c.lineWidth = 1.1;
  c.strokeStyle = "#ffb66b";
  c.stroke();
  shape(c, 2.5);
  c.lineWidth = 0.7;
  c.strokeStyle = "#ce431842";
  c.stroke();
  // Recessed fasteners and a pair of machined grooves.
  for (const [x, y] of [
    [-47, 15],
    [47, 15],
    [0, 106],
  ]) {
    cog(c, x, y + 0.6, 3.5, "#ffc680");
    cog(c, x, y, 3.5, "#b9431b");
    cog(c, x, y, 2.6, "#f2864c");
    c.beginPath();
    c.moveTo(x - 1.3, y - 1.3);
    c.lineTo(x + 1.3, y + 1.3);
    c.lineWidth = 1;
    c.strokeStyle = "#a63b14";
    c.stroke();
  }
  c.lineWidth = 1;
  c.strokeStyle = "#8629004d";
  for (const y of [65, 69, 73]) {
    c.beginPath();
    c.moveTo(-8, y);
    c.lineTo(8, y);
    c.stroke();
  }
  c.restore();
}
function puck(c, q, k) {
  const { px: x, py: y } = q;
  c.save();
  c.translate(x, y);
  c.shadowColor = "rgba(0,20,20,.7)";
  c.shadowBlur = k * 7;
  c.shadowOffsetY = k * 3;
  cog(c, 0, 0, 15, "#e7eadb");
  c.shadowColor = "transparent";
  const g = stop(
    c.createLinearGradient(-11, -14, 12, 13),
    "#fffff1",
    "#e3eadc",
    "#a1b7aa",
    "#fffce7",
  );
  cog(c, 0, 0, 15, g);
  c.lineWidth = 0.8;
  c.strokeStyle = "#fffced";
  c.stroke();
  cog(c, 0, 0, 10.5, "#fffff5");
  cog(
    c,
    0,
    -0.6,
    10.5,
    stop(c.createLinearGradient(-7, -7, 7, 9), "#738a82", "#feffed"),
  );
  cog(c, 0, 0, 8, "#ebf2db");
  cog(c, 0, 0, 4.2, "#284d49");
  cog(c, -0.5, -0.4, 2, "#0b3734");
  c.restore();
}
function drawStage(c, n, run, id, t, path = true) {
  const [x, y, w] = run.box;
  const sig = n + "-" + run.box.join("-");
  let bg = cache.get(sig);
  if (!bg) {
    if (cache.size > 3) cache.delete(cache.keys().next().value);
    bg = document.createElement("canvas");
    bg.width = bg.height = n;
    drawMat(bg.getContext("2d"), n, run.box);
    cache.set(sig, bg);
  }
  c.save();
  c.drawImage(bg, 0, 0);
  const k = n / w;
  c.scale(k, k);
  c.translate(-x, -y);
  const q = pose(run, id, t);
  if (path) runway(c, run, id, q.step);
  if (path && run.start[id] && t >= run.start[id]) {
    const start = pose(run, id, 0);
    tee(c, start.x, start.y, start.angle);
    shape(c);
    c.lineWidth = 1.3;
    c.setLineDash([4, 4]);
    c.strokeStyle = "#ffad749c";
    c.stroke();
    c.restore();
  }
  orange(c, q, k);
  puck(c, q, k);
  c.restore();
  return q;
}

function tint(p) {
  if (p === 0) return "#e6e8dd";
  const t = Math.sqrt(p / 100);
  const a = [185, 215, 183],
    b = [3, 81, 73];
  return (
    "rgb(" + a.map((v, i) => Math.round(v + (b[i] - v) * t)).join(",") + ")"
  );
}
function drawMap(c, n, data, a, b) {
  const z = n / 31;
  const mid = (i) => [((i % NN) + 0.5) * z, (Math.floor(i / NN) + 0.5) * z];
  c.save();
  c.fillStyle = "#f9f8f3";
  c.fillRect(0, 0, n, n);
  for (let i = 0; i < SZ; i++) {
    const [x, y] = mid(i);
    c.fillStyle = tint(data.counts[i]);
    const side = z * 0.91;
    c.fillRect(x - side / 2, y - side / 2, side, side);
  }
  c.lineWidth = Math.max(n * 0.0025, 0.8);
  c.strokeStyle = "#52666066";
  c.setLineDash([z * 0.48, z * 0.5]);
  c.beginPath();
  c.moveTo(n * 0.5, 0);
  c.lineTo(n * 0.5, n);
  c.moveTo(0, n * 0.5);
  c.lineTo(n, n * 0.5);
  c.stroke();
  c.setLineDash([]);
  for (const m of [a, b]) {
    const [x, y] = mid(m);
    const isB = m === b;
    const color = isB ? "#f15a2d" : "#173c3a";
    const r = z * 0.94;
    c.beginPath();
    if (isB) c.arc(x, y, r, 0, ratio);
    else c.rect(x - r, y - r, 2 * r, 2 * r);
    c.lineWidth = z * 0.62;
    c.strokeStyle = "#fffeef";
    c.stroke();
    c.lineWidth = z * 0.34;
    c.strokeStyle = color;
    c.stroke();
  }
  c.restore();
}
