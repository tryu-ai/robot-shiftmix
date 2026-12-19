"""Test the local CSV route on a fresh installation. No network or recordings needed."""

import contextlib
import csv
import json
import tempfile
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "study"))
import run  # noqa: E402
import waypoints  # noqa: E402


def exercise(path):
    path.write_text("x,y\n100,200\n", encoding="utf-8-sig")
    assert run.read_csv(path).tolist() == [[100.0, 200.0]]
    bad = [
        "",
        "0,1\n",
        "xy\n",
        "y,x\n4,5\n",
        "x,y\n",
        "x,y\nNaN,0\n",
        "x,y\n0,-1\n",
        "x,y\n1,2,3\n",
        "x,y\ninf,1\n",
        "x,y\n1,512.1\n",
        "x,y\nx,3\n",
        "x,y\n" + "1,4\n" * 151,
        "x,y\n" + "8" * 70000,
    ]
    for txt in bad:
        path.write_text(txt)
        try:
            run.read_csv(path)
        except ValueError:
            continue
        raise AssertionError("accepted malformed input")
    with path.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("x", "y"))
        w.writerows(waypoints.motion())
    a = run.read_csv(path)
    assert a.shape == (102, 2)
    expected = json.loads((ROOT / "study/waypoints.json").read_bytes())["locations"]
    with contextlib.closing(run.environment()) as e:
        actual = run.five(e, a)
        fixed = np.asarray([[327.0, 185.0]])
        stationary = run.five(e, fixed)
        for mode, expected_stop in zip(run.ENDINGS, (1, 2, 150), strict=True):
            assert all(
                not x["passed"] and x["stop"] == expected_stop
                for x in run.five(e, fixed, ending=mode)
            )
            assert run.horizon([None] * 150, mode) == 150
            assert all(
                x["stop"] <= run.horizon(a, mode) for x in run.five(e, a, ending=mode)
            )
        try:
            run.horizon(a, "arbitrary")
        except ValueError:
            pass
        else:
            raise AssertionError("unexpected end mode")
    for row, old in zip(actual, expected, strict=True):
        assert set(row) == set(old)
        for k in row:
            assert abs(row[k] - old[k]) < 1e-9, k
    assert sum(t["passed"] for t in actual) == 3
    assert all(not v["passed"] and v["stop"] == 150 for v in stationary)
    print(
        "CSV:",
        len(bad),
        "rejected inputs, one generated route and one stationary control passed",
    )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    with tempfile.TemporaryDirectory() as temp:
        exercise(Path(temp) / "input.csv")
