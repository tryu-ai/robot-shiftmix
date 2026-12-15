"""Replay five pinned public logs independently. Uses Python's standard library."""

import csv
import hashlib
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "study"


def read(fn):
    return json.loads((ROOT / fn).read_text(encoding="utf-8"))


def load(folder, blob):
    b = (folder / (blob + ".json")).read_bytes()
    assert (
        len(b) < 2500000 and hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest() == blob
    )
    v = json.loads(b)
    parsed = {}
    for task in v["per_task"]:
        key = (task["task_group"], task["task_id"])
        assert key not in parsed
        metrics = task["metrics"]
        trials = metrics.get("per_episode")
        if trials is not None:
            keys = [(r["seed"], r["episode_ix"]) for r in trials]
            assert all(type(x) is int for k in keys for x in k)
            assert len(keys) == len(set(keys))
            assert [r["success"] for r in trials] == metrics["successes"]
        else:
            keys = [None] * len(metrics["successes"])
        assert all(type(v) is bool for v in metrics["successes"])
        parsed[key] = list(zip(keys, metrics["successes"], strict=True))
    return parsed


def main(folder):
    if not __debug__:
        raise RuntimeError("Assertions required")
    s = read("sources.json")
    f = read("facts.json")
    files = {int(k): load(folder, v["blob"]) for k, v in s["files"].items()}
    for case, (a, b) in s["cases"].items():
        left, right = files[a], files[b]
        assert set(left) == set(right)
        for rule in ("slot", "seed", "both", "state"):
            counts = Counter()
            raw = f[case][rule]
            view = f[case][raw] if isinstance(raw, str) else raw
            rows = {(r["group"], r["id"]): r for r in view["table"]}
            assert set(rows) == set(left)
            lo = hi = 0
            for key, first in left.items():
                second = right[key]
                n = len(first)
                x = sum(v for _, v in first)
                y = sum(v for _, v in second)
                assert n == len(second)
                item = rows[key]
                assert (n, x, y) == (item["a"], item["hitA"], item["hitB"])
                if case == "old":
                    # Enumerate each possible allocation of B successes to the same n rows.
                    losses = [
                        sum(v and i not in ok for i, (_, v) in enumerate(first))
                        for ok in itertools.combinations(range(n), y)
                    ]
                    assert (min(losses), max(losses)) == (item["low"], item["high"])
                    lo += min(losses)
                    hi += max(losses)
                found = Counter()
                for (id_a, i), (id_b, j) in itertools.product(first, second):
                    if id_a is None or id_b is None or rule == "state":
                        continue
                    if rule == "seed" and id_a[0] != id_b[0]:
                        continue
                    if rule == "slot" and id_a[1] != id_b[1]:
                        continue
                    if rule == "both" and id_a != id_b:
                        continue
                    found["paired"] += 1
                    found["conflicts"] += int(id_a != id_b)
                    found[
                        {
                            (0, 0): "missed",
                            (0, 1): "gained",
                            (1, 0): "lost",
                            (1, 1): "kept",
                        }[i, j]
                    ] += 1
                for col in ("paired", "conflicts", "kept", "lost", "gained", "missed"):
                    assert (item[col] or 0) == found[col]
                counts += found
            if case == "old":
                assert (lo, hi) == (3, 15)
            for k in ("paired", "kept", "lost", "gained", "missed", "conflicts"):
                assert (view["total"][k] or 0) == counts[k]
            print(
                case,
                rule,
                counts["paired"],
                counts["conflicts"],
                counts["gained"],
                counts["lost"],
            )
    with (ROOT / "survey.csv").open(encoding="utf-8", newline="") as fd:
        rows = list(csv.DictReader(fd))
    for q, expected in (("code", (78, 27, 2498, 0)), ("seeds", (11, 2, 920, 920))):
        sub = [r for r in rows if r["search"] == q]
        assert (
            len(sub),
            len({r["repository"] for r in sub}),
            sum(int(r["trials"]) for r in sub),
            sum(int(r["seeds"]) for r in sub),
        ) == expected


if __name__ == "__main__":
    main(Path(sys.argv[1]))
