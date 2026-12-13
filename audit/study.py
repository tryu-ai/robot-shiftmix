"""Enumerate all directed pair comparisons, using exact fractions.
Run locally in a copy of ShiftMix with data/armnet.csv.
"""

import csv
import json
from collections import Counter
from fractions import Fraction as F
from itertools import permutations
from pathlib import Path

BASE = Path(__file__).resolve().parent


def read():
    with (BASE.parent / "data/armnet.csv").open() as f:
        stats = {}
        for row in csv.DictReader(f):
            family = row["policy"]
            tasks = stats.setdefault(family, {})
            values = [int(row[s]) for s in ("clean", "partial", "failed")]
            assert row["task"] not in tasks and min(values) >= 0 and sum(values) > 0
            tasks[row["task"]] = values
    assert len(stats) == 7 and all(len(d) == 12 for d in stats.values())
    assert len({task for group in stats.values() for task in group}) == 12
    return stats


def classify(a, b, value):
    rel = "undefined" if a == 0 else "yes" if b * 100 >= a * (100 + value) else "no"
    pp = "yes" if (b - a) * 100 >= value else "no"
    return dict(relative=rel, points=pp)


def rate(table, partial, pooled):
    ns = [sum(v) for v in table.values()]
    wins = [c + partial * p for c, p, _ in table.values()]
    return (
        F(sum(wins), sum(ns))
        if pooled
        else sum(F(w, n) for w, n in zip(wins, ns)) / len(ns)
    )


def study():
    stats = read()
    n = Counter(sum(v) for group in stats.values() for v in group.values())
    assert sum(k * v for k, v in n.items()) == 3118
    details = []
    for partial in [False, True]:
        for a, b in permutations(stats, 2):
            values = dict(partial=int(partial), base=a, candidate=b)
            for how, pooled in [("equal", False), ("pool", True)]:
                x, y = [rate(stats[key], partial, pooled) for key in [a, b]]
                values[how + "_base"] = str(x)
                values[how + "_candidate"] = str(y)
                values[how + "_direction"] = int(y > x) - int(y < x)
                for t in (5, 10):
                    for k, state in classify(x, y, t).items():
                        values[how + "_" + str(t) + "_" + k] = state
            details.append(values)
    summary = {"task_family_counts": dict(n)}
    for flag, label in [(0, "strict"), (1, "including_suboptimal")]:
        rows = [v for v in details if v["partial"] == flag]
        out = {
            "pairs": len(rows),
            "reversed": sum(
                r["equal_direction"] * r["pool_direction"] < 0 for r in rows
            )
            // 2,
        }
        examples = []
        for value in (10, 5):
            key = "equal_" + str(value) + "_"
            out[str(value)] = dict(
                Counter(r[key + "relative"] + " / " + r[key + "points"] for r in rows)
            )
            for suffix in ("relative", "points"):
                col = str(value) + "_" + suffix
                out["pool_changes_" + col] = sum(
                    r["equal_" + col] != r["pool_" + col] for r in rows
                )
            if value == 10:
                examples = [
                    (r["base"], r["candidate"])
                    for r in rows
                    if r[key + "relative"] != r[key + "points"]
                ]
        out["disagreements"] = examples
        summary[label] = out
    with (BASE / "pairs.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(details[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(details)
    (BASE / "totals.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    )
    print(summary)
    return summary


if __name__ == "__main__":
    study()
