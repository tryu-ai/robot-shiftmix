"""Score identical replay prefixes. Changes the stopping time, never the motion."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np

from encode import CELLS, STEPS, TESTS, prepare, table, compress, write, pos
from source import load

NAMES = ("as_recorded", "one_more", "to_150")
SPOTS = ((0, 0), (10, -10), (10, 10), (-10, 10), (-10, -10))


def score(cov, limit):
    a = cov[:, 1 : limit + 1]
    hi = a.max(axis=1)
    peak = (a >= hi[:, None] - 1e-10).argmax(axis=1) + 1
    seen = cov[np.arange(CELLS), peak]
    assert np.array_equal(np.rint(hi * 60000), np.rint(seen * 60000))
    levels = np.zeros(CELLS, dtype="u1")
    for t in TESTS:
        assert np.array_equal(hi > t, seen > t)
        levels += hi > t
    return levels, peak


def process(inputs, grids, base, dest, out):
    z = load(inputs)
    lengths = np.diff(np.r_[0, z["episode_ends"]])
    assert len(lengths) == 100 and min(lengths) > 0 and max(lengths) < STEPS - 1
    reference = table(base)
    levels = np.empty((3, 100, CELLS), dtype="u1")
    peaks = np.empty((2, 100, CELLS), dtype="u1")
    durations = np.empty((100, CELLS), dtype="u1")
    rows = []
    for k, length in enumerate(lengths):
        m = np.load(grids / f"grid-{k}.npy", allow_pickle=False)
        blocks, _, markers, _ = prepare(m, reference[k])
        cov = blocks[..., 3]
        durations[k] = markers[0]
        for ix, cap in enumerate([length, length + 1, 150]):
            lv, p = score(cov, cap)
            levels[ix, k] = lv
            assert np.all((p >= 1) & (p <= np.minimum(cap, markers[0])))
            if ix < 2:
                peaks[ix, k] = p
            else:
                assert np.array_equal(markers[2], p)
                for j, t in enumerate(TESTS):
                    assert np.array_equal(lv > j, reference[k, :, 1] > t)
        for x, y in SPOTS:
            i = pos(x, y)
            first = int(markers[0, i]) if levels[2, k, i] == 3 else None
            rows.append(
                [
                    k,
                    x,
                    y,
                    int(length),
                    first if first else "",
                    *(int(v == 3) for v in levels[:, k, i]),
                    *(round(float(cov[i, j]), 10) for j in (length, length + 1)),
                ]
            )
    assert np.all(levels[2] >= levels[1]) and np.all(levels[1] >= levels[0])
    for ix in (0, 1):
        assert np.array_equal(
            levels[ix] == 3, (levels[2] == 3) & (durations <= lengths[:, None] + ix)
        )
    body = lengths.astype("u1").tobytes() + levels[:2].tobytes() + peaks.tobytes()
    assert len(body) == 100 + 4 * 100 * CELLS
    info = write(dest, compress(body))
    info["n_targets"] = [int(x) for x in lengths]
    info["modes"] = list(NAMES)
    info["totals"] = {
        str(round(t * 100)): [int((a > j).sum()) for a in levels]
        for j, t in enumerate(TESTS)
    }
    info["starts"] = [
        dict(
            x=x,
            y=y,
            counts={
                str(round(t * 100)): [int((a[:, pos(x, y)] > j).sum()) for a in levels]
                for j, t in enumerate(TESTS)
            },
            late=[
                int(k)
                for k in np.where(
                    (levels[0, :, pos(x, y)] < 3) & (levels[2, :, pos(x, y)] == 3)
                )[0]
            ],
        )
        for x, y in SPOTS
    ]
    h = durations.astype(int) - lengths[:, None]
    info["extra_steps_until_95"] = {
        str(j): int(((levels[2] == 3) & (h == j)).sum())
        for j in range(1, int(h[levels[2] == 3].max()) + 1)
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "finish.json").write_text(
        json.dumps(info, indent=2) + "\n", encoding="ascii"
    )
    with (out / "finish.csv").open("w", newline="", encoding="ascii") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "tape",
                "dx",
                "dy",
                "targets",
                "first_above_95_step",
                *NAMES,
                "at_end",
                "one_more_step",
            ]
        )
        w.writerows(rows)
    return info


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    p = argparse.ArgumentParser()
    for k in ("inputs", "grids", "outcomes", "binary", "out"):
        p.add_argument(k, type=Path)
    args = p.parse_args()
    result = process(args.inputs, args.grids, args.outcomes, args.binary, args.out)
    print(result["totals"], result["sha256"])
