# SPDX-License-Identifier: Apache-2.0
"""Build the reader's cumulative counts. Integer thresholds include equality."""

import argparse
from bisect import bisect_right
from collections import Counter
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from audit import rate, read, require, span, RATE  # noqa: E402


def summarize(rows):
    """A row is (label, nominal playback duration, capture span, optional endpoint interval)."""
    visible = [x for x in rows if x[-1] is not None]
    complete = [x for x in visible if x[0]]
    success = [x for x in rows if x[0]]
    series = []
    for k in (1, 2, 3):
        ts = sorted(x[k] for x in complete)
        require(all(t > 0 and math.isfinite(t) for t in ts), "Invalid duration")
        series.append([bisect_right(ts, cap) for cap in range(181)])
    return dict(
        paired=len(rows),
        full=len(success),
        shared=len(visible),
        good=len(complete),
        allMinute=[sum(x[k] <= 60 for x in success) for k in (1, 2)],
        series=series,
    )


def run(folder):
    results = json.loads((HERE / "results.json").read_bytes())
    meta = json.loads((HERE / "source.json").read_bytes())
    frames = json.loads((HERE / "frames.json").read_bytes())
    clocks = {}
    allrows = []
    for it in meta["inputs"]:
        r = it["robot"]
        pairs, hist = read(it, folder)
        require(hist == results["coverage"][r]["counts"], "Different pair population")
        rows = [
            (s["success"], s["frames"] / RATE[r], s["capture_span_s"], span(s))
            for p in pairs
            for s in (p.x, p.y)
        ]
        clocks[r] = summarize(rows)
        allrows.extend(rows)
    clocks["pooled"] = summarize(allrows)
    for name, c in clocks.items():
        groups = [frames[name]] if name in frames else list(frames.values())
        s = [j["shared"] for j in groups]
        require(
            c["shared"] == sum(row["n"] for row in s)
            and c["good"] == sum(row["full"] for row in s),
            "Different clock subset",
        )
        c["gap"] = sum(row["full_gap_over_half"] for row in s)
        c["any"] = sum(row["full_any_long_gap"] for row in s)
        c["allFrames"] = sum(row["frames"] for row in groups)
        c["trials"] = sum(row["records"]["n"] for row in groups)
        c["rounded"] = sum(row["changes"]["60"]["all_records"] for row in s)
        c["changed"] = sum(
            row["changes"]["60"]["successes_to_yes"]
            + row["changes"]["60"]["successes_to_no"]
            for row in s
        )
        c["matrix"] = results["matrices"][name]["full"]
    tests = []
    for item in results["results"]:
        ps = item["matchups"]
        s = item["all"]
        stress = item["sensitivity"]
        decisions = Counter()
        for pair in ps:
            if pair["q"] == pair["h"]:
                decisions["same"] += 1
            elif pair["q"] * pair["h"] < 0:
                decisions["switch"] += 1
            else:
                decisions["tie"] += 1
                if pair["early"]["qual_x"] == pair["early"]["qual_y"] == 0:
                    decisions["zero"] += 1
        require(
            decisions["tie"] + decisions["switch"] == item["different_choices"],
            "Ambiguous matchup totals",
        )
        require(s["points"] == rate(s["Q"] - s["H"], s["n"]), "Score mismatch")
        tests.append(
            dict(
                cap=item["cap"],
                n=s["n"],
                groups=len(ps),
                d=decisions,
                h=s["H"],
                q=s["Q"],
                delta=s["points"],
                range=stress["cluster_band"],
            )
        )
    first = results["results"][0]
    sensitivity = first["sensitivity"]
    return dict(
        clocks=clocks,
        tests=tests,
        clusters=sensitivity["clusters"],
        largest=sensitivity["largest_cluster"],
        unseen=sensitivity["unseen"]["n"],
        unseenH=sensitivity["unseen"]["H"],
        unseenQ=sensitivity["unseen"]["Q"],
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--check", type=Path)
    args = ap.parse_args()
    data = run(args.folder)
    if args.check:
        require(json.loads(args.check.read_bytes()) == data, "Reader counts differ")
        print("All curves and decisions reproduced")
    else:
        print(
            json.dumps(
                data,
                ensure_ascii=True,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
        )
