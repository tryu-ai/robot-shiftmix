# SPDX-License-Identifier: Apache-2.0
"""Independent CSV analysis. No network or optional packages. All cutoffs inclusive."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import itertools
import json
from pathlib import Path
from statistics import median

D = Path(__file__).resolve().parent
US = 1_000_000
LABELS = {
    "C1": "GPT-6 Astra · high",
    "C2": "GPT-6 Astra · medium",
    "C3": "GPT-6 Astra · low",
    "C4": "GPT-5.6 Sol · high",
    "C5": "Claude Opus 5 · high",
    "C6": "Claude Fable 5.1 · high",
    "C7": "GPT-5.6 Terra · high",
    "C8": "GPT-5.6 Luna · high",
}


def read(name):
    with (D / name).open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def fmt(us):
    if us is None:
        return "?"
    whole, part = divmod(us, US)
    return f"{whole}.{part:06d}".rstrip("0").rstrip(".")


def collect():
    r = read("reports.csv")
    s = read("sessions.csv")
    assert len(s) == 117 and len(r) == 30
    assert len(set((x["cell"], x["trial"]) for x in s)) == 117
    reports = {(x["cell"], x["trial"]): x for x in r}
    assert len(reports) == len(r)
    out = defaultdict(list)
    for x in s:
        k = x["cell"]
        ok = int(x["result"])
        end = int(x["end_s"]) * US
        assert end > 0 and ok in (0, 1)
        rec = reports.pop((k, x["trial"]), None)
        row = {"ok": ok, "times": [None, None, end]}
        if rec:
            first, last, offset, trace = [
                int(rec[q])
                for q in ("first_us", "last_us", "task_offset_us", "trace_end_us")
            ]
            assert (
                0 <= offset <= first <= last < trace <= end
                and x["label_source"] == "paper_code"
            )
            row.update(
                times=[first, last, end], offset=offset, trace=trace, arm=rec["arm"]
            )
        out[k].append(row)
    assert not reports and len(out) == 18
    counts = read("counts.csv")
    for x in counts:
        rows = out[x["cell"]]
        assert len(rows) == int(x["released"])
        assert sum(v["ok"] for v in rows) == int(x["success"])
        assert f"{median(v['times'][2] / US for v in rows) / 60:.1f}" == x["median_min"]
        for sec in (5, 10, 15, 20, 30):
            assert sum(v["ok"] for v in rows if v["times"][2] <= sec * 60 * US) == int(
                x[f"by_{sec}m"]
            )
    for k in ("C6", "C8"):
        assert len(out[k]) == {"C6": 4, "C8": 3}[k]
        while len(out[k]) < 5:
            out[k].append({"ok": None, "times": [None] * 3})
    assert all(len(out[k]) == 5 for k in LABELS)
    return out


def as_csv(data, keys):
    lines = ["group,success,first_s,last_s,end_s"]
    for key in keys:
        for x in data[key]:
            lines.append(
                ",".join(
                    [
                        key,
                        "?" if x["ok"] is None else str(x["ok"]),
                        *map(fmt, x["times"]),
                    ]
                )
            )
    return "\n".join(lines) + "\n"


def count(rows, d, clock="common"):
    assert all(x["ok"] is not None and x["times"][0] is not None for x in rows)
    a = []
    for r in rows:
        if not r["ok"]:
            continue
        first, last, end = r["times"]
        if clock == "published":
            first -= r["offset"]
            last -= r["offset"]
        if clock == "trace":
            end = r["trace"]
        a.append((first, last, end))
    return [sum(v[k] <= d * US for v in a) for k in range(3)]


def compare(a, b, clock):
    # Independent brute-force sweep of every whole second. All complete cells have n=5.
    cap = max(v["times"][2] for v in (a + b)) // US
    flags = []
    for d in range(cap + 1):
        x = count(a, d, clock)
        y = count(b, d, clock)
        delta = [r - s for r, s in zip(x, y)]
        if min(delta) < 0 < max(delta):
            if flags and flags[-1][1] == d - 1:
                flags[-1][1] = d
            else:
                flags.append([d, d])
    return flags


def report(data):
    complete = [k for k in LABELS if k not in ("C6", "C8")]
    result = {}
    for mode in ("common", "published", "trace"):
        cases = {}
        for a, b in itertools.combinations(complete, 2):
            cases[a + "-" + b] = compare(data[a], data[b], mode)
        result[mode] = {
            "cutoff_600s": {k: count(data[k], 600, mode) for k in complete},
            "reversals": cases,
        }
    assert result["common"]["cutoff_600s"]["C1"] == [5, 4, 3]
    assert result["common"]["cutoff_600s"]["C2"] == [4, 4, 4]
    assert result["common"]["reversals"]["C1-C2"] == [[591, 614]]
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    assert (
        sha256((D / "design.md").read_bytes()).hexdigest()
        == (D / "design.sha256").read_text().split()[0]
    )
    data = collect()
    res = report(data)
    artifacts = {
        D / "sweep.json": json.dumps(res, indent=2) + "\n",
        D.parent / "example.csv": as_csv(data, ["C1", "C2"]),
        D.parent / "comparison.csv": as_csv(data, LABELS),
    }
    for path, text in artifacts.items():
        if args.write:
            path.write_bytes(text.encode())
        else:
            assert path.read_bytes() == text.encode(), path.name
    for mode, case in res.items():
        print(
            mode,
            sum(bool(v) for v in case["reversals"].values()),
            "of 15 pairs reverse at some deadline. C1 vs C2",
            case["reversals"]["C1-C2"],
        )


if __name__ == "__main__":
    main()
