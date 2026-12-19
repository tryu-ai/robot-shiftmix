"""Check the shipped outcomes without extra packages. Optionally compare a new run."""

import argparse
import csv
import gzip
import json
import math
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
AX = range(-30, 31, 2)
KEYS = ("ok", "n", "side", "peak", "last")


def read(path):
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def key(r, group):
    t = int(r["tape"])
    assert t in range(100)
    if group == "map":
        x, y = int(r["x"]), int(r["y"])
        assert x in AX and y in AX
        return t, x, y
    g, k = r["group"], int(r["seed"])
    if g == "offset":
        x, y = (int(r.get("fixed_" + s, r.get(s))) for s in ("x", "y"))
        assert k in range(15001, 15033) and abs(x) == abs(y) == 10
        return t, g, k, x, y
    assert g in ("home", "move") and k in range(12001, 12129)
    return t, g, k, 0, 0


def metric(r):
    ok, n, side, peak, last = tuple(float(r[k]) for k in KEYS)
    assert ok == int(peak > 0.95) and 0 <= last <= peak <= 1.000000001
    assert n in range(1, 151) and (ok or n == 150) and (not ok or last == peak)
    assert side in (-1, 0, 1)
    return (ok, n, side, peak, last)


def get(path, group, expected):
    vals = {}
    for r in read(path):
        point = key(r, group)
        assert point not in vals
        vals[point] = metric(r)
    assert len(vals) == expected
    return vals


def compare(root, values, group, file):
    max_error = 0.0
    count = 0
    for i in range(100):
        for row in read(root / f"{file}-{i}.csv"):
            k = key(row, group)
            assert k[0] == i and k in values, k
            old = values.pop(k)
            new = metric(row)
            assert old[:3] == new[:3], (k, old, new)
            err = max(abs(u - v) for u, v in zip(old, new, strict=True))
            assert err < 1.0e-11, (k, old, new)
            max_error = max(max_error, err)
            count += 1
    assert not values
    return {"matched": count, "max_abs": max_error}


def contact(root, i):
    seq = list(read(root / f"contacts-{i}.csv"))
    assert [int(r["seed"]) for r in seq] == list(range(12001, 12129))
    step = (58, 41)[i]
    for r in seq:
        assert int(r["step"]) == step
        assert (float(r["pre_u"]), float(r["pre_v"])) == (185, 327)
        assert abs(float(r["pre_angle"]) - math.pi / 4) < 1.0e-12

    def span(key):
        vals = [float(r[key]) for r in seq]
        return max(vals) - min(vals)

    a = [span(x) for x in ("px", "py")]
    b = [span(x) for x in ("pre_x", "pre_y")]
    assert min(a) > 28 and max(b) < 1.0e-9
    return dict(recording=i, step=step, spread_at_start=a, spread_before_contact=b)


def check(root=None):
    grid = get(HERE / "outcomes.csv.gz", "map", 96100)
    checks = get(HERE / "checks.csv.gz", "random", 38400)
    levels = gzip.decompress((HERE.parent / "takes/levels.bin").read_bytes())
    assert len(levels) == 96100
    peak_over = Counter()
    num = Counter()
    for (t, x, y), (ok, n, side, peak, last) in grid.items():
        index = t * 961 + ((y + 30) // 2) * 31 + (x + 30) // 2
        v = 0
        for level in [80, 90, 95]:
            if peak > level / 100:
                peak_over[x, y, level] += 1
                v += 1
        assert v == levels[index]
        if ok:
            num["passes"] += 1
        num["steps"] += int(n)
    assert num["steps"] == 14128568 and num["passes"] == 4124
    saved = list(read(HERE / "summary.csv"))
    assert len(saved) == 961
    for i, r in enumerate(saved):
        x, y = AX[i % 31], AX[i // 31]
        assert (x, y) == (int(r["x"]), int(r["y"]))
        for lev in (80, 90, 95):
            assert peak_over[x, y, lev] == int(r[f"above_{lev}"])
        for k in (0, 1):
            assert grid[k, x, y][0] == int(r[f"tape_{k}"])
    agrees = {
        str((x, y)): peak_over[x, y, 95]
        for x, y in [(0, 0), (10, -10), (10, 10), (-10, 10), (-10, -10)]
    }
    assert list(agrees.values()) == [100, 98, 0, 52, 0]
    assert [t for t in range(100) if not grid[t, 10, -10][0]] == [65, 86]
    counts = Counter()
    for (t, g, k, x, y), v in checks.items():
        if g == "offset":
            assert v[0] == grid[t, x, y][0]
        else:
            counts[g] += int(v[0])
    assert counts == {"home": 12800, "move": 777}
    result = dict(grid=len(grid), extra=len(checks), fixed=agrees, counts=counts, **num)
    if root:
        result.update(
            grid_check=compare(root, grid, "map", "grid"),
            other_check=compare(root, checks, "random", "extra"),
            contacts=[contact(root, k) for k in [0, 1]],
        )
    return result


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Enable assertions")
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=Path)
    print(json.dumps(check(ap.parse_args().run), indent=2))
