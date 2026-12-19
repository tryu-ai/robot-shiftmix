/* The full-precision simulator, not rounded playback frames, sets success. */
const NN = 31,
  SZ = NN * NN,
  STEPS = 151;
const num = (s) => String(s).padStart(2, "0");
const cell = (x, y) => ((y + 30) >> 1) * NN + ((x + 30) >> 1);
const dx = (i) => 2 * ((i % NN) - 15),
  dy = (i) => 2 * (Math.floor(i / NN) - 15);
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const step2 = (x) => clamp(Math.round(x / 2) * 2, -30, 30);
const ratio = Math.PI * 2;
const threshold = [0, 80, 90, 95];
const embedded = (k) => Object.hasOwn(PACK, k);
const tapeMemo = new Map();
const isWeb = /^https?:$/.test(location.protocol);

async function unpack(bytes, expected, hash) {
  if (!window.DecompressionStream) throw new Error("old");
  if (hash && globalThis.crypto?.subtle) {
    const actual = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
    if (
      Array.from(actual, (b) => b.toString(16).padStart(2, "0")).join("") !==
      hash
    )
      throw new Error("hash");
  }
  const stream = new Blob([bytes])
    .stream()
    .pipeThrough(new DecompressionStream("gzip"))
    .getReader();
  const out = new Uint8Array(expected);
  let n = 0;
  while (true) {
    const { value, done } = await stream.read();
    if (done) break;
    if (n + value.length > expected) {
      await stream.cancel();
      throw new Error("size");
    }
    out.set(value, n);
    n += value.length;
  }
  if (n !== expected) throw new Error("size");
  return out;
}

function read64(data) {
  const s = atob(data);
  const out = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
  return out;
}

async function loadLevels() {
  const buf = await unpack(read64(PACK.scores), 100 * SZ, BOOK.levels.sha256);
  if (buf.some((v) => v > 3)) throw new Error("levels");
  const data = await unpack(
    read64(PACK.finish),
    100 + 400 * SZ,
    BOOK.finish.sha256,
  );
  const lengths = data.subarray(0, 100);
  const read = (i) =>
    data.subarray(100 + i * 100 * SZ, 100 + (i + 1) * 100 * SZ);
  const recorded = read(0),
    brief = read(1),
    peaks = [read(2), read(3)];
  for (let k = 0; k < 100; k++) {
    if (lengths[k] < 1 || lengths[k] >= 150) throw new Error("length");
    for (let i = k * SZ; i < (k + 1) * SZ; i++) {
      if (
        recorded[i] > brief[i] ||
        brief[i] > buf[i] ||
        peaks[0][i] < 1 ||
        peaks[0][i] > lengths[k] ||
        peaks[1][i] < 1 ||
        peaks[1][i] > lengths[k] + 1
      )
        throw new Error("budget");
    }
  }
  return { all: [recorded, brief, buf], lengths, peaks };
}

// A view shares the pose arrays with the long run. Only its three step markers change.
function windowed(src, rule, scoreBook) {
  if (rule === 2) return src;
  const k = src.id,
    limit = scoreBook.lengths[k] + rule;
  const n = src.n.map((t) => Math.min(t, limit));
  const start = src.start.map((t, i) => (t <= n[i] ? t : 0));
  const peak = scoreBook.peaks[rule].subarray(k * SZ, (k + 1) * SZ);
  if (peak.some((p, i) => p > n[i])) throw new Error("peak");
  return { ...src, n, start, peak };
}

async function getTrack(k) {
  if (!Number.isInteger(k) || k < 0 || k > 99) throw new Error("id");
  if (tapeMemo.has(k)) return tapeMemo.get(k);
  const meta = BOOK.tapes[k];
  let z;
  if (embedded(k)) z = read64(PACK[k]);
  else {
    if (!isWeb) throw new Error("local");
    const req = await fetch(DATA_ROOT + "takes/" + num(k) + ".bin", {
      credentials: "omit",
      referrerPolicy: "no-referrer",
      redirect: "error",
      mode: "same-origin",
    });
    if (!req.ok) throw new Error("status");
    z = new Uint8Array(await req.arrayBuffer());
  }
  if (z.length !== meta.bytes) throw new Error("size");
  const raw = await unpack(
    z,
    8 + SZ * 3 + 4 * STEPS + 8 * STEPS * SZ,
    meta.sha256,
  );
  const head = new DataView(raw.buffer);
  if (
    head.getUint32(0) !== 0x50555348 ||
    head.getUint16(4, true) !== 1 ||
    head.getUint16(6, true) !== k
  )
    throw new Error("header");
  const n = raw.subarray(8, 8 + SZ),
    start = raw.subarray(8 + SZ, 8 + SZ * 2),
    peak = raw.subarray(8 + SZ * 2, 8 + SZ * 3);
  let q = 8 + SZ * 3;
  const pusher = [];
  for (let i = 0; i < STEPS; i++, q += 4)
    pusher.push([
      head.getUint16(q, true) / 32,
      head.getUint16(q + 2, true) / 32,
    ]);
  const planes = [];
  for (let a = 0; a < 4; a++) {
    const x = new Uint16Array(STEPS * SZ);
    for (let i = 0; i < x.length; i++, q += 2)
      x[i] = (i >= SZ ? x[i - SZ] : 0) + head.getUint16(q, true);
    planes.push(x);
  }
  if (
    q !== raw.length ||
    n.some(
      (t, i) => t < 1 || t > 150 || start[i] > t || peak[i] > t || peak[i] < 1,
    )
  )
    throw new Error("markers");
  const data = { id: k, n, start, peak, pusher, planes, box: meta.box };
  if (tapeMemo.size >= 5) tapeMemo.delete(tapeMemo.keys().next().value);
  tapeMemo.set(k, data);
  return data;
}

function displayOverlap(value) {
  const label = (value * 100).toFixed(2) + "%";
  for (const threshold of [0.8, 0.9, 0.95]) {
    if (Math.round(value * 10000) === threshold * 10000 && value !== threshold)
      return (value > threshold ? ">" : "<") + label;
  }
  return label;
}

function pose(run, id, t) {
  const f = clamp(t, 0, run.n[id]);
  const a = Math.floor(f),
    b = Math.min(a + 1, run.n[id]),
    p = f - a;
  const first = a * SZ + id,
    second = b * SZ + id;
  const [u, v, r, c] = run.planes;
  const dot = (arr) => (arr[first] + (arr[second] - arr[first]) * p) / 32;
  let angle = (r[second] - r[first]) / 10000;
  if (angle > Math.PI) angle -= ratio;
  if (angle < -Math.PI) angle += ratio;
  const m = run.pusher[a],
    z = run.pusher[b];
  return {
    x: dot(u),
    y: dot(v),
    angle: r[first] / 10000 + angle * p,
    coverage: c[first] / 60000,
    step: a,
    px: m[0] + (z[0] - m[0]) * p,
    py: m[1] + (z[1] - m[1]) * p,
  };
}

function matrix(levels, a, b, cut) {
  const counts = new Uint8Array(SZ);
  const status = new Uint8Array(100);
  const both = [0, 0, 0, 0];
  for (let t = 0; t < 100; t++) {
    const r = t * SZ;
    for (let i = 0; i < SZ; i++) if (levels[r + i] >= cut) counts[i]++;
    status[t] = Number(levels[r + a] >= cut) + Number(levels[r + b] >= cut) * 2;
    both[status[t]]++;
  }
  return { counts, status, both };
}
