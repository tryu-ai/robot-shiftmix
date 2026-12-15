# SPDX-License-Identifier: Apache-2.0
"""Verify frame timing in the December open track; no motion or image data."""

from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
import pyarrow.parquet as pq

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from audit import RATE, read, require, span  # noqa: E402

EXPECTED = {"franka": 8591073, "bimanual-yam": 8183667, "so101": 1868522}
COLUMNS = ["timestamp", "frame_index", "episode_index", "observation.capture_timestamp"]


def segments(episode, frame, nominal, capture, fps):
    require(len(frame) > 0 and np.isfinite(capture).all(), "Empty or invalid time axis")
    require(
        np.all(np.abs(nominal.astype("float64") - frame / fps) <= 0.00001),
        "Unexpected nominal timestamps",
    )
    changes = np.diff(episode)
    require(np.all((changes == 0) | (changes == 1)), "Unexpected episode order")
    start = np.r_[0, 1 + np.flatnonzero(changes)]
    stop = np.r_[start[1:], len(frame)]
    require(np.all(frame[start] == 0), "Expected zero-based frame indices")
    require(np.all(np.diff(frame)[changes == 0] == 1), "Missing or repeated frame")
    gaps = np.diff(capture, prepend=capture[0])
    require((gaps[1:][changes == 0] > 0).all(), "Capture timestamps not increasing")
    gaps[start] = 0
    long_time = np.add.reduceat(np.where(gaps > 1.0, gaps, 0.0), start)
    elapsed = capture[stop - 1] - capture[start]
    return episode[start], stop - start, elapsed, long_time


def check_blocks(filename, item, allow_partial):
    require(filename.stat().st_size == item["size"], "Unexpected frame file length")
    with filename.open("rb") as g:
        if not allow_partial:
            from hashlib import file_digest

            require(
                file_digest(g, "sha256").hexdigest() == item["sha256"],
                "SHA-256 mismatch",
            )
        else:
            # This mode attests only to the column chunks and footer actually read.
            for part in item["blocks"]:
                g.seek(part["off"])
                data = g.read(part["size"])
                require(
                    len(data) == part["size"]
                    and sha256(data).hexdigest() == part["sha256"],
                    "Changed column bytes",
                )


def collect(folder, items, fps, allow_partial):
    # Some files contain more than one row group. Read each whole file's timing columns.
    out = {}
    for it in items:
        f = folder / it["path"]
        check_blocks(f, it, allow_partial)
        tab = pq.ParquetFile(f).read(columns=COLUMNS, use_threads=False)
        require(
            len(tab) == it["rows"] and not any(t.null_count for t in tab.columns),
            "Missing timing data",
        )
        time, idx, episode, capture = [tab[name].to_numpy() for name in COLUMNS]
        ids, n, seconds, waits = segments(episode, idx, time, capture, fps)
        for i, count, sec, paused in zip(ids, n, seconds, waits, strict=True):
            require(int(i) not in out, "Repeated or split episode")
            out[int(i)] = int(count), float(sec), float(paused)
    return out


def compare(robot, samples, tables, src):
    meta = (
        pq.ParquetFile(tables / (robot + ".parquet"))
        .read(
            columns=[
                "episode_index",
                "frames",
                "capture_span_s",
                "capture_time_in_pauses_over_1s",
                "success",
                "partial_success",
            ]
        )
        .to_pylist()
    )
    pairs, hist = read(src, tables)
    matched = [r for pair in pairs for r in [pair.x, pair.y]]
    shared = [r for r in matched if span(r) is not None]
    require(len(samples) == len(meta) == hist["rows"], "Coverage mismatch")
    worst = 0.0
    worst_wait = 0.0
    for r in meta:
        n, sec, paused = samples[r["episode_index"]]
        require(n == r["frames"] and n <= 800, "Frame-count mismatch")
        require(
            r["success"] == (r["partial_success"] == 1), "Progress and success disagree"
        )
        worst = max(worst, abs(sec - r["capture_span_s"]))
        worst_wait = max(worst_wait, abs(paused - r["capture_time_in_pauses_over_1s"]))
    total = sum(a for a, b, c in samples.values())
    require(total == EXPECTED[robot], "Frame count differs from the card")

    def group(rows):
        v = [r for r in rows if r["success"]]
        changes = {}
        for cut in [30, 60, 90, 120]:

            def move(r, limit=cut):
                return int(samples[r["episode_index"]][1] <= limit) - int(
                    r["capture_span_s"] <= limit
                )

            changed = [r for r in rows if move(r)]
            changes[str(cut)] = dict(
                all_records=len(changed),
                successes_to_yes=sum(move(r) > 0 and r["success"] for r in changed),
                successes_to_no=sum(move(r) < 0 and r["success"] for r in changed),
            )
        s = [samples[r["episode_index"]] for r in v]
        return dict(
            n=len(rows),
            full=len(v),
            changes=changes,
            full_long_gaps_s=round(sum(e[2] for e in s), 3),
            full_span_s=round(sum(e[1] for e in s), 3),
            full_any_long_gap=sum(e[2] > 0 for e in s),
            full_gap_over_half=sum(e[2] > e[1] / 2 for e in s),
        )

    return dict(
        frames=total,
        records=group(meta),
        matched=group(matched),
        shared=group(shared),
        max_span_error_ms=round(1000 * worst, 6),
        max_pause_error_ms=round(1000 * worst_wait, 6),
    )


def run(tables, data, allow_partial):
    sources = json.loads((BASE / "source.json").read_bytes())
    parts = json.loads((BASE / "frame-parts.json").read_bytes())
    require(
        all(sources[k] == parts[k] for k in ["repo", "revision"])
        and parts["columns"] == COLUMNS,
        "Version mismatch",
    )
    out = {}
    for src in sources["inputs"]:
        robot = src["robot"]
        prefix = f"open-track/{robot}/data/"
        items = sorted(
            (i for i in parts["files"] if i["path"].startswith(prefix)),
            key=lambda x: x["path"],
        )
        values = collect(data, items, RATE[robot], allow_partial)
        out[robot] = compare(robot, values, tables, src)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "tables",
        type=Path,
        help="Directory with pinned episode-level files, as for audit.py",
    )
    ap.add_argument("data", type=Path, help="Dataset root containing open-track")
    ap.add_argument(
        "--column-only",
        action="store_true",
        help="Only check the documented column byte ranges and footer",
    )
    ap.add_argument(
        "--check", type=Path, help="Require agreement with an existing aggregate report"
    )
    args = ap.parse_args()
    out = run(args.tables, args.data, args.column_only)
    if args.check:
        require(
            json.loads(args.check.read_bytes()) == out, "Frame-level recount differs"
        )
        print("All frame-timing aggregates match")
    else:
        print(json.dumps(out, indent=2, sort_keys=True, allow_nan=False))
