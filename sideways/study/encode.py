"""Pack visual poses separately from threshold decisions; row order is y, then x."""

import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

CELLS, STEPS = 31 * 31, 151
SCALE = np.array([32, 32, 10000, 60000], dtype=np.float64)
TESTS = [0.80, 0.90, 0.95]
MAGIC = b"PUSH\x01\x00"


def pos(x, y):
    assert x in range(-30, 31, 2) and y in range(-30, 31, 2)
    return (y + 30) // 2 * 31 + (x + 30) // 2


def table(path):
    rows = np.full((100, CELLS, 4), np.nan)
    with gzip.open(path, "rt", encoding="ascii", newline="") as f:
        for row in csv.DictReader(f):
            k = int(row["tape"])
            i = pos(int(row["x"]), int(row["y"]))
            assert 0 <= k < 100 and np.isnan(rows[k, i]).all()
            rows[k, i] = [float(row[key]) for key in ("n", "peak", "ok", "last")]
    assert np.isfinite(rows).all()
    n, peak, ok, last = rows.transpose(2, 0, 1)
    assert np.all((n == n.astype(int)) & (n >= 1) & (n <= 150)) and np.all(
        (peak > 0.95) == ok
    )
    assert np.all((ok == 1) | (n == 150)) and np.all(
        (last >= 0) & (peak >= last) & (peak <= 1.000000001)
    )
    return rows


def extent(source):
    lo = source[:, :2].min(axis=0) - 15
    hi = source[:, :2].max(axis=0) + 15
    angle = source[:, 4]
    c, s = np.cos(angle), np.sin(angle)
    for w, a, b in [(60, 0, 30), (15, 30, 120)]:
        for u in (-w, w):
            for v in (a, b):
                pts = np.column_stack((c * u - s * v, u * s + v * c)) + source[:, 2:4]
                lo = np.minimum(lo, pts.min(axis=0))
                hi = np.maximum(hi, pts.max(axis=0))
    return np.stack([lo, hi])


def prepare(m, truth):
    n = truth[:, 0].astype(int)
    i = np.arange(CELLS)
    a = m.reshape(CELLS, STEPS, 6)
    valid = np.arange(STEPS) <= n[:, None]
    assert np.isfinite(a).all()
    assert np.array_equal(a[..., 0] != 0, valid)
    assert np.all(a[~valid] == 0)
    expected = np.column_stack(
        (
            np.full(CELLS, 327.0),
            np.full(CELLS, 185.0),
            155.0 + 2 * (i % 31),
            297.0 + 2 * (i // 31),
            np.full(CELLS, np.pi / 4),
        )
    )
    assert np.max(np.abs(a[:, 0, :5] - expected)) < 1.0e-9
    p = a[n.argmax(), :, :2]
    assert n.max() == 150
    assert np.all((a[..., :2] == p) | ~valid[..., None])
    b = a[:, :, 2:]
    b[~valid] = np.broadcast_to(b[i, n, None, :], b.shape)[~valid]
    cov = b[:, :, 3]
    err = np.abs(cov[:, 1:].max(axis=1) - truth[:, 1])
    assert err.max() < 1.0e-11
    assert np.abs(cov[i, n] - truth[:, 3]).max() < 1.0e-11
    assert np.array_equal((cov[:, 1:] > 0.95).any(axis=1), truth[:, 2])
    assert not np.any((cov > 0.95) & (np.arange(STEPS) < n[:, None]))
    assert np.all(cov[:, 0] < 0.8)
    moved = np.any(np.abs(b[:, :, :3] - b[:, 0:1, :3]) > 1.0e-8, axis=2)
    first = moved.argmax(axis=1)
    # Floating-point tails of a nearly stationary part can differ at ~1e-16.
    # Break numerical ties for the jump button only. Decisions use the full maximum.
    hi = cov[:, 1:].max(axis=1)
    peak = (cov[:, 1:] >= hi[:, None] - 1e-10).argmax(axis=1) + 1
    shown = cov[i, peak]
    assert np.array_equal(np.rint(shown * SCALE[3]), np.rint(hi * SCALE[3]))
    for level in TESTS:
        assert np.array_equal(shown > level, hi > level)
    assert np.all(first <= n) and np.all(peak <= n)
    extents = extent(a[valid])
    return (
        b,
        p,
        np.stack([n, first, peak]),
        dict(
            bounds=extents.tolist(),
            max_error=float(err.max()),
            stationary=int((first == 0).sum()),
            ticks=int(n.sum()),
        ),
    )


def compress(data):
    return gzip.compress(data, compresslevel=9, mtime=0)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def encode(k, m, truth):
    b, p, markers, check = prepare(m, truth)
    f = np.rint(p * 32)
    poses = np.rint(b * SCALE)
    assert (
        poses.min() >= 0 and poses.max() <= 65535 and f.min() >= 0 and f.max() <= 65535
    )
    assert np.max(np.abs(poses / SCALE - b) * SCALE) <= 0.50000001
    # A multiple of 1/60000 can land on the fence between two printed
    # percentages. Keep both the printed digits and the side of each cutoff.
    cov, packed = b[..., 3], poses[..., 3]
    edge = packed % 6 == 3
    packed[edge] += np.where(cov[edge] * SCALE[3] >= packed[edge], 1, -1)
    for t in TESTS:
        center = int(t * SCALE[3])
        near = packed == center
        packed[near] += np.sign(cov[near] - t)
        assert np.array_equal(np.sign(packed - center), np.sign(cov - t))
    assert np.max(np.abs(packed - cov * SCALE[3])) <= 1.00000001
    assert np.array_equal(np.floor(packed / 6 + 0.5), np.floor(cov * 10000 + 0.5))
    q = poses.astype("<u2")
    q[:, 1:] = q[:, 1:] - q[:, :-1]
    records = q.transpose(2, 1, 0).astype("<u2")
    raw = (
        MAGIC
        + np.array([k], "<u2").tobytes()
        + markers.astype("u1").tobytes()
        + f.astype("<u2").tobytes()
        + records.tobytes()
    )
    data = compress(raw)
    r = gzip.decompress(data)
    assert len(r) == 8 + 3 * CELLS + 4 * STEPS + 8 * STEPS * CELLS
    recovered = (
        np.frombuffer(r, dtype="<u2", offset=8 + 3 * CELLS + 4 * STEPS)
        .reshape(4, STEPS, CELLS)
        .transpose(2, 1, 0)
    )
    assert np.array_equal(np.cumsum(recovered, axis=1, dtype=np.uint16), poses)
    return data, check


def collect(trajectories, source, dest, start=0, stop=100):
    rows = table(source)
    peak = rows[..., 1]
    levels = sum((peak > level).astype("u1") for level in TESTS)
    assert levels.max() == 3
    data = compress(levels.tobytes())
    metadata = {"levels": write(dest / "levels.bin", data), "tapes": []}
    for k in range(start, stop):
        m = np.load(trajectories / f"grid-{k}.npy", allow_pickle=False)
        out, stats = encode(k, m, rows[k])
        chunk = write(dest / f"{k:02}.bin", out)
        chunk.update(k=k, **stats)
        metadata["tapes"].append(chunk)
        print(k, chunk["bytes"], chunk["stationary"], chunk["max_error"], flush=True)
    (dest / f"run-{start}-{stop}.json").write_text(
        json.dumps(metadata, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Do not disable assertions")
    args = argparse.ArgumentParser()
    args.add_argument("motion", type=Path)
    args.add_argument("outcomes", type=Path)
    args.add_argument("dest", type=Path)
    args.add_argument("--start", type=int, default=0)
    args.add_argument("--stop", type=int, default=100)
    opt = args.parse_args()
    collect(opt.motion, opt.outcomes, opt.dest, opt.start, opt.stop)
