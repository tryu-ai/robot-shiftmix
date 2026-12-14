# SPDX-License-Identifier: Apache-2.0
"""Audit arm mix and the extra 15 session lengths. No network by default."""

import argparse
import csv
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from io import StringIO
from itertools import combinations
import json
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D))
from audit import collect, as_csv, read as rows
from replay import read, require, table, GROUPS

KEYS = ["C1", "C2", "C3"]
ARMS = ["left", "right"]
CUTS = [300, 600, 900, 1200, 1800]
COLUMNS = ["cell", "set", "arm", "end_s"]


def source():
    meta = json.loads((D / "sources.json").read_bytes())
    (item,) = [f for f in meta["files"] if f[0] == "metrics"]
    raw = read(*item, None).decode()
    reference = {
        r["session"]: r
        for r in csv.DictReader(StringIO(raw))
        if r["model_id"] == "gpt-6-astra"
    }
    require(len(reference) == 15, "Unexpected metrics membership.")
    runs = json.loads((D / "extra-sources.json").read_bytes())
    require(len(runs) == 6, "Expected six files.")
    seen = set()
    records = {}
    for stem, path, n, digest in runs:
        require(
            path == "agp/paper_runs/twopairs_full_" + stem + "/results.csv",
            "Wrong path.",
        )
        data = read("metrics", path, n, digest, None)
        for row in csv.DictReader(StringIO(data.decode())):
            sid = row["session"]
            require(
                sid not in seen and row["interface"] == "full",
                "Duplicate run or unexpected interface.",
            )
            seen.add(sid)
            code = "C" + str(1 + GROUPS.index((row["model"], row["effort"])))
            side = row["arms"]
            require(code in KEYS and side in ARMS, "Wrong model or arm.")
            require(
                stem
                == row["effort"] + "_6astra" + ("_right" if side == "right" else ""),
                "Unexpected batch.",
            )
            idx = (code, int(row["trial"]))
            d = int(row["duration_s"])
            require(
                d > 0 and idx not in records, "Wrong duration or duplicate position."
            )
            marked = reference.pop(sid, None)
            if marked:
                require(
                    marked["arm"] == side
                    and marked["trial"] == row["trial"]
                    and marked["effort"] == row["effort"],
                    "Join mismatch.",
                )
            records[idx] = [code, "table" if marked else "extra", side, d]
    require(
        not reference and set(records) == {(k, i) for k in KEYS for i in range(1, 11)},
        "Unexpected membership.",
    )
    return table([COLUMNS] + [records[k] for k in sorted(records)])


def sample(db):
    base = as_csv(db, KEYS[:2]).splitlines()
    arms = [r["arm"] for k in KEYS[:2] for r in db[k]]
    return (
        "\n".join(x + "," + y for x, y in zip(base, ["stratum", *arms], strict=True))
        + "\n"
    )


# Each item is (reported arm, eligible, seconds to event).
def rates(series, d=600):
    def stats(seq):
        n = len(seq)
        yes = sum(ok and t <= d for _, ok, t in seq)
        return [yes, n]

    cells = {key: stats([row for row in series if row[0] == key]) for key in ARMS}
    pooled = stats(series)
    balanced = None
    if all(n for y, n in cells.values()):
        balanced = str(sum(Fraction(*v) for v in cells.values()) / 2)
    return {**cells, "observed": pooled, "equal": balanced}


def direction(x, y):
    if x is None or y is None:
        return None
    return (x > y) - (x < y)


def pair(x, y):
    a, b = rates(x), rates(y)
    return [
        direction(*[Fraction(*q["observed"]) for q in (a, b)]),
        direction(
            *[
                (Fraction(q["equal"]) if q["equal"] is not None else None)
                for q in (a, b)
            ]
        ),
    ]


def products(db, members):
    assert len(members) == 30 and all(list(x) == COLUMNS for x in members)
    trial = {}
    for key, data in db.items():
        if key.startswith("C") and all(r.get("arm") for r in data):
            trial[key] = [(r["arm"], r["ok"], r["times"][2] // 1_000_000) for r in data]
    supported = {k: v for k, v in trial.items() if set(x[0] for x in v) == set(ARMS)}
    assert set(supported) == {"C1", "C2", "C3", "C5"}
    comparisons = {
        a + "-" + b: pair(supported[a], supported[b])
        for a, b in combinations(sorted(supported), 2)
    }
    assert len(comparisons) == 6 and comparisons["C1-C2"] == [-1, 1]
    x, y = trial["C1"], trial["C2"]
    deleted = []
    for i in range(10):
        one = x[:i] + x[i + 1 :] if i < 5 else x
        two = y if i < 5 else y[: i - 5] + y[i - 4 :]
        deleted.append(dict(a=rates(one), b=rates(two), order=pair(one, two)))
    extension = {}
    for k in KEYS:
        combined = []
        for item in ["table", "extra", "all"]:
            series = [
                (r["arm"], True, int(r["end_s"]))
                for r in members
                if r["cell"] == k and (r["set"] == item or item == "all")
            ]
            if item == "table":
                assert trial[k] == series  # each of these 15 has a final success label
            if item != "all":
                combined += series
            else:
                assert Counter(combined) == Counter(series)
            assert len(series) == (10 if item == "all" else 5)
            extension[k + "-" + item] = {t: rates(series, t) for t in CUTS}
    return {
        "end_and_success_at_600": {k: rates(v) for k, v in trial.items()},
        "observed_then_equally_weighted": comparisons,
        "remove_one_high_then_medium_at_600": deleted,
        "end_only_all_outcomes": extension,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--public",
        action="store_true",
        help="Verify six public run tables and the metrics CSV at the pinned GitHub commit.",
    )
    p.add_argument("--write", action="store_true", help="Regenerate derived summaries.")
    args = p.parse_args()
    require(__debug__, "Run Python without -O.")
    assert (
        sha256((D / "extension-plan.md").read_bytes()).hexdigest()
        == (D / "extension-plan.sha256").read_text().split()[0]
    )
    db = collect()
    if args.public:
        text = source()
        if args.write:
            (D / "session-extension.csv").write_bytes(text.encode())
        assert text.encode() == (D / "session-extension.csv").read_bytes()
    report = products(db, rows("session-extension.csv"))
    for path, content in [
        (D / "arms.json", json.dumps(report, indent=2) + "\n"),
        (D.parent / "arm-example.csv", sample(db)),
    ]:
        if args.write:
            path.write_bytes(content.encode())
        assert path.read_bytes() == content.encode()
    print("Observed and equal-arm ordering", report["observed_then_equally_weighted"])
    print(
        "Leave-one-out",
        Counter(
            tuple(x["order"]) for x in report["remove_one_high_then_medium_at_600"]
        ),
    )
    for k, v in report["end_only_all_outcomes"].items():
        print(k, v[600]["observed"], "end only, equal arms", v[600]["equal"])


if __name__ == "__main__":
    main()
