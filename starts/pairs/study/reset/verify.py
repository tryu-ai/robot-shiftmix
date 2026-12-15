"""Check all published pair tables, sample-selection counts and hashes. Standard library."""

import base64
from collections import Counter
import csv
import hashlib
from itertools import product
import json
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
ARMS = ("reference", "repeat", "seed", "row")


def read(name):
    with (BASE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def index(rows):
    a = {(int(v["task"]), int(v["slot"]), v["arm"]): v for v in rows}
    assert len(a) == len(rows)
    return a


def verify():
    if not __debug__:
        raise ValueError("Assertions required")
    assert (
        hashlib.sha256(
            (BASE / "plan.md").read_bytes().replace(b"\r\n", b"\n")
        ).hexdigest()
        == (BASE / "plan.sha256").read_text().split()[0]
    )
    obs = index(read("observations.csv"))
    pairs = index(read("pairs.csv"))
    assert set(obs) == set(product(range(10), range(10), ARMS))
    assert set(pairs) == set(product(range(10), range(10), ARMS[1:]))
    assert len({v["spec"] for v in obs.values()}) == 10
    for (t, slot, arm), r in obs.items():
        assert int(r["seed"]) == (3000 if arm == "seed" else 1000) + slot
        assert int(r["row"]) == (slot + int(arm == "row")) % 10
        for signal in ("spec", "poses", "initial", "state", "wrist", "rgb"):
            assert re.fullmatch("[0-9a-f]{64}", r[signal])
        if arm == "reference":
            continue
        v = pairs[t, slot, arm]
        baseline = obs[t, slot, "reference"]
        assert r["spec"] == baseline["spec"]
        assert (
            int(r["fixtures"]) > 0
            and r["fixtures"] == v["fixtures"] == baseline["fixtures"]
        )
        for signal in ("initial", "state", "wrist", "rgb"):
            assert int(v[signal + "_change"]) == int(r[signal] != baseline[signal])
        assert int(v["pose_change"]) == int(
            float(v["max_m"]) > 1e-6 or float(v["max_rad"]) > 1e-6
        )
        assert int(v["pose_change"]) == int(r["poses"] != baseline["poses"])
        assert (int(v["peak"]) > 1) == (int(v["over_one"]) > 0)
        for prefix, flag in (("", "rgb_change"), ("wrist_", "wrist_change")):
            assert (
                0 <= int(v[prefix + "over_one"]) <= int(v[prefix + "pixels"]) <= 65536
            )
            assert int(v[flag]) == (int(v[prefix + "pixels"]) > 0)
        assert v["seed"] == r["seed"] and v["row"] == r["row"]
        assert r["initial"] == obs[t, int(r["row"]), "reference"]["initial"]
    totals = read("groups.csv")
    assert len(totals) == len({(r["arm"], r["task"]) for r in totals}) == 33
    for r in totals:
        sub = [
            v
            for v in pairs.values()
            if v["arm"] == r["arm"] and r["task"] in (v["task"], "all")
        ]
        assert len(sub) == int(r["pairs"]) == (100 if r["task"] == "all" else 10)
        assert sum(int(v["over_one"]) > 0 for v in sub) == int(r["primary"])
        assert sum(int(v["fixtures"]) > 0 for v in sub) == int(r["with_fixtures"])
        for name in r:
            if name.endswith("_change"):
                assert sum(int(v[name]) for v in sub) == int(r[name])
    for arm, expected in [
        ("repeat", (0, 0, 0, 0)),
        ("seed", (100, 0, 58, 100)),
        ("row", (100, 100, 100, 0)),
    ]:
        r = next(v for v in totals if v["task"] == "all" and v["arm"] == arm)
        assert (
            tuple(
                int(r[k])
                for k in ("primary", "initial_change", "state_change", "pose_change")
            )
            == expected
        )
    maps = json.loads((BASE / "examples.json").read_text())
    assert set(maps) == set(ARMS[1:])
    for arm, item in maps.items():
        c = Counter()
        seq = iter(base64.b64decode(item, validate=True))
        for x in seq:
            if x:
                c[x] += 1
            else:
                n = next(seq)
                assert n > 0
                c[0] += n
        r = pairs[0, 0, arm]
        assert sum(c.values()) == 65536
        assert int(r["peak"]) == max(c) and int(r["pixels"]) == 65536 - c[0]
        assert int(r["over_one"]) == 65536 - c[0] - c[1]
    print(
        "Checked all 400 observations, 300 comparisons, 33 summaries and 3 example maps."
    )


if __name__ == "__main__":
    verify()
