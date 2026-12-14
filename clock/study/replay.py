# SPDX-License-Identifier: Apache-2.0
"""Verify the pinned source bytes, link published trials, and reproduce the small tables.

No network unless --public is given. With only --cache read a local copy under
its source paths. Never downloads code to execute. Read NOTICE before reuse.
"""

import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from statistics import median
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

D = Path(__file__).resolve().parent
DATA = "bc7cd0c957528eae309e724970c758906ba54d5e"
METRICS = "ec6cba9de4de24060ad9bb10e89e666da6fd8b06"
MICRO = 1_000_000
GROUPS = [
    ("gpt-6-astra", "high"),
    ("gpt-6-astra", "medium"),
    ("gpt-6-astra", "low"),
    ("gpt-5.6-sol", "high"),
    ("claude-opus-5", "high"),
    ("claude-fable-5-1", "high"),
    ("gpt-5.6-terra", "high"),
    ("gpt-5.6-luna", "high"),
]


def require(ok, message):
    if not ok:
        raise SystemExit(message)


class PublicFiles(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        v = urlsplit(newurl)
        if (
            v.scheme != "https"
            or not v.hostname
            or v.username
            or v.password
            or not (
                v.hostname == "huggingface.co"
                or v.hostname.endswith((".hf.co", ".huggingface.co"))
            )
        ):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def retrieve(url, n):
    req = Request(
        url, headers={"User-Agent": "ShiftMix-replay/1", "Accept-Encoding": "identity"}
    )
    for step in range(3):
        try:
            with build_opener(PublicFiles()).open(req, timeout=60) as f:
                return f.read(n + 1)
        except (OSError, HTTPError) as exc:
            if getattr(exc, "code", None) in {401, 403, 404, 429} or step == 2:
                raise SystemExit(
                    "Source unavailable. Retry later or use a verified local copy."
                ) from None
            time.sleep(3 * (step + 1))


def read(kind, path, n, digest, cache):
    require(
        re.fullmatch(r"[a-zA-Z0-9_./-]+", path)
        and not path.startswith("/")
        and ".." not in path
        and 0 < n < 25_000_000,
        "Unexpected path or size.",
    )
    if cache:
        local = (cache / path).resolve()
        require(
            local.is_relative_to(cache.resolve())
            and local.is_file()
            and local.stat().st_size == n,
            "Unexpected file for " + kind,
        )
        raw = local.read_bytes()
    else:
        if kind == "metrics":
            url = f"https://raw.githubusercontent.com/agent-as-policy-2026/agent-as-policy/{METRICS}/{path}"
        else:
            method = "resolve" if kind.startswith("part-") else "raw"
            url = f"https://huggingface.co/datasets/Agent-as-Policy/agent-as-policy/{method}/{DATA}/{path}"
        raw = retrieve(url, n)
    require(
        len(raw) == n and sha256(raw).hexdigest() == digest, "Wrong bytes for " + kind
    )
    return raw


def inputs(cache):
    import pyarrow.parquet as pq

    db = json.loads((D / "sources.json").read_bytes())
    require(
        db["data"] == DATA and db["analysis"] == METRICS and len(db["files"]) == 22,
        "Different source list.",
    )
    source = {}
    rows = []
    cols = "session_id batch trial task model effort outcome labeling.source timing.start_epoch_s timing.end_epoch_s timing.duration_s timing.timed_out timing.aborted".split()
    for kind, path, n, digest in db["files"]:
        raw = read(kind, path, n, digest, cache)
        if kind.startswith("part-"):
            f = pq.ParquetFile(io.BytesIO(raw))
            rows.extend(f.read(columns=cols).to_pylist())
            del f
            print("Checked", kind, flush=True)
        else:
            source[kind] = raw.decode("utf8")
        del raw
    return rows, json.loads(source["labels"]), source["metrics"], source["card"]


def table(lines):
    stream = io.StringIO()
    csv.writer(stream, lineterminator="\n").writerows(lines)
    return stream.getvalue()


def us(text):
    v = Decimal(text) * MICRO
    require(v == int(v), "Unexpected clock precision.")
    return int(v)


def extract(rows, labels, text, card):
    """Compute elapsed times only. Do not persist source identifiers or absolute times."""
    meta = {v["session_id"]: v for v in labels}
    require(
        len(rows)
        == len(labels)
        == len(meta)
        == len({x["session_id"] for x in rows})
        == 117,
        "Different trial set.",
    )
    require(len({(r["batch"], r["trial"]) for r in rows}) == 117, "Duplicate trial.")
    observed = defaultdict(list)
    for v in rows:
        x = meta[v["session_id"]]
        v["paper_group"] = x["paper_group"]
        require(all(v[k] == x[k] for k in x), "Session key mismatch.")
        t = v["timing"]
        require(
            t["duration_s"] == t["end_epoch_s"] - t["start_epoch_s"]
            and isinstance(t["duration_s"], int)
            and t["duration_s"] > 0,
            "Broken session duration.",
        )
        require(
            v["outcome"] in ("success", "fail") and not t["aborted"], "Check outcomes."
        )
        kind = v["paper_group"]
        if kind == "model_comparison":
            require(v["task"] == "twopairs", "Unexpected comparison task.")
            k = "C" + str(1 + GROUPS.index((v["model"], v["effort"])))
        elif kind == "main_tasks":
            k = "main/" + v["task"]
        else:
            require(
                kind in ("experience_refinement", "experience_transfer"),
                "Unrecognized group.",
            )
            k = kind
        observed[k].append(v)
    for k in observed:
        observed[k].sort(key=lambda x: x["trial"])
        require(
            len(set(x["trial"] for x in observed[k])) == len(observed[k]),
            "Trial numbers are not unique within a group.",
        )
    require(len(observed) == 18, "Unexpected group count.")
    sessions = [["cell", "trial", "result", "end_s", "label_source", "timed_out"]]
    counts = [
        [
            "cell",
            "released",
            "success",
            "median_min",
            "by_5m",
            "by_10m",
            "by_15m",
            "by_20m",
            "by_30m",
        ]
    ]
    lookup = {}
    for k, vv in sorted(observed.items()):
        for i, v in enumerate(vv, 1):
            t = v["timing"]
            sessions.append(
                [
                    k,
                    i,
                    int(v["outcome"] == "success"),
                    t["duration_s"],
                    v["labeling"]["source"],
                    int(t["timed_out"]),
                ]
            )
            lookup[v["session_id"]] = (k, i, v)
        ok = [v["timing"]["duration_s"] for v in vv if v["outcome"] == "success"]
        med = median(v["timing"]["duration_s"] for v in vv) / 60
        m = f"{med:.1f}"
        counts.append(
            [
                k,
                len(vv),
                len(ok),
                m,
                *[sum(t <= 60 * min_ for t in ok) for min_ in (5, 10, 15, 20, 30)],
            ]
        )
        # Check the corresponding row on the frozen dataset card.
        if k.startswith("C"):
            model, effort = GROUPS[int(k[1:]) - 1]
            prefix = "| " + chr(96) + model + chr(96) + " | " + effort + " | 5 | "
        elif k.startswith("main/"):
            prefix = "| " + chr(96) + k.split("/")[1] + chr(96) + " | "
        else:
            prefix = "| " + (
                "Astra shared memory | "
                if k == "experience_refinement"
                else "Terra shared memory, read-only | "
            )
        (line,) = [v for v in card.splitlines() if v.startswith(prefix)]
        parts = [s.strip() for s in line.strip().strip("|").split("|")]
        require(
            parts[-1] == m and int(parts[-4]) == len(vv) and int(parts[-3]) == len(ok),
            "Card count or median changed in " + k,
        )
    reports = [
        [
            "cell",
            "trial",
            "arm",
            "task_offset_us",
            "first_us",
            "last_us",
            "trace_end_us",
            "writes",
        ]
    ]
    seen = set()
    for r in csv.DictReader(io.StringIO(text)):
        k, i, v = lookup[r["session"]]
        require(
            k.startswith("C") and r["session"] not in seen, "Unexpected report match."
        )
        require(
            r["batch"] == v["batch"]
            and r["model_id"] == v["model"]
            and r["trial"] == v["trial"]
            and r["effort"] == v["effort"],
            "Different trials.",
        )
        require(
            (v["outcome"] == "success") == bool(int(r["success"]))
            and v["labeling"]["source"] == "paper_code",
            "Different verdicts.",
        )
        t = v["timing"]
        require(
            abs(t["duration_s"] - Decimal(r["session_min"]) * 60) <= Decimal("0.3"),
            "Different session times.",
        )
        seen.add(r["session"])
        start = t["start_epoch_s"] * MICRO
        offset, first, last, end = [
            us(r[name]) - start
            for name in (
                "task_started_s",
                "first_report_s",
                "report_start_s",
                "task_complete_s",
            )
        ]
        require(
            0 <= offset <= first <= last < end <= t["duration_s"] * MICRO
            and int(r["n_report_writes"]) >= 1,
            "Unexpected event order or report fallback.",
        )
        for event, key in ((first, "time_first_report_min"), (last, "time_min")):
            require(
                abs(Decimal(event - offset) / MICRO - Decimal(r[key]) * 60)
                <= Decimal("0.031"),
                "Inconsistent report timing.",
            )
        require(r["arm"] in ("left", "right"), "Unknown arm.")
        reports.append(
            [k, i, r["arm"], offset, first, last, end, int(r["n_report_writes"])]
        )
    require(
        Counter(row[0] for row in reports[1:])
        == Counter({k: 5 for k in ("C1", "C2", "C3", "C4", "C5", "C7")}),
        "Incomplete source comparison.",
    )
    reports[1:] = sorted(reports[1:])
    return {
        "sessions.csv": table(sessions),
        "reports.csv": table(reports),
        "counts.csv": table(counts),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--public",
        action="store_true",
        help="Fetch ~248 MB of public data into memory. The hosts see your IP and requests.",
    )
    mode.add_argument(
        "--cache",
        type=Path,
        help="Use trusted local files with paths listed in sources.json. No downloads.",
    )
    p.add_argument(
        "--out",
        type=Path,
        help="Write new tables in a new directory instead of comparing.",
    )
    a = p.parse_args()
    tables = extract(*inputs(a.cache))
    if a.out:
        a.out.mkdir(exist_ok=False)
    for k, v in tables.items():
        if a.out:
            (a.out / k).write_bytes(v.encode())
        else:
            require(v.encode() == (D / k).read_bytes(), "Different " + k)
    print("Verified 117 durations, 18 card rows and 30 matched report records.")


if __name__ == "__main__":
    main()
