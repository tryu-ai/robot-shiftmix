#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Collect selected LeRobot clips next to their original reports. Local only, dry run by default."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import zipfile

MiB = 1 << 20
GROUP = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", re.ASCII)
COLUMNS = "queue reason side task_group task_id row episode_ix seed init_state_id reported_success file_state relative_mp4 review review_time_ms report_sha256".split()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def bounded(s, limit):
    need(
        re.fullmatch(r"0|[1-9][0-9]{0,9}", s or "") and int(s) < limit, "Invalid index"
    )
    return int(s)


def pairs(items):
    result = dict(items)
    need(len(items) == len(result), "Duplicate field in report")
    return result


def safe_file(folder, parts):
    # Folder belongs to the caller. All descendants are fixed or derived from
    # exact task and row IDs. No paths, shell commands or URLs from the TSV.
    p = folder
    for i, part in enumerate(parts):
        p = p / part
        if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
            raise ValueError("Linked inputs are not supported")
        if i < len(parts) - 1 and p.exists():
            need(p.is_dir(), "Expected a directory")
    if not p.exists():
        return None
    info = p.stat()
    need(
        stat.S_ISREG(info.st_mode)
        and p.resolve().parent == p.parent.resolve()
        and folder in p.resolve().parents,
        "Not a regular file in this run",
    )
    return p


@dataclass
class Source:
    folder: Path
    data: bytes
    hexdigest: str
    tasks: dict


def source(folder):
    folder = folder.resolve(strict=True)
    p = safe_file(folder, ["eval_info.json"])
    need(
        p and 0 < p.stat().st_size <= 16 * MiB,
        "Expected eval_info.json at the run root (up to 16 MiB)",
    )
    data = p.read_bytes()
    parsed = json.loads(data.decode("utf-8-sig"), object_pairs_hook=pairs)
    need(isinstance(parsed.get("per_task"), list), "Expected a per_task array")
    tasks = {}
    for t in parsed["per_task"]:
        key = (t["task_group"], t["task_id"])
        need(key not in tasks, "Repeated task")
        tasks[key] = t["metrics"]
    return Source(folder, data, hashlib.sha256(data).hexdigest(), tasks)


def locate(src, r):
    group = r["task_group"]
    need(
        r["report_sha256"] == src.hexdigest,
        "Report SHA-256 mismatch. Check A/B order and use the original files.",
    )
    need(GROUP.fullmatch(group), "Unsupported task group")
    tid = bounded(r["task_id"], 2**31)
    row = bounded(r["row"], 50000)
    m = src.tasks.get((group, tid))
    need(isinstance(m, dict), "Missing task in report")
    rel = ("videos", f"{group}_{tid}", f"eval_episode_{row}.mp4")
    ref = m["video_paths"][row]
    need(
        isinstance(ref, str)
        and ref.replace(chr(92), "/").split("/")[-3:] == list(rel)
        and r["relative_mp4"] == "/".join(rel),
        "Row disagrees with its report reference",
    )
    ep = m["per_episode"][row] if "per_episode" in m else {}
    win = m["successes"][row] if "successes" in m else ep["success"]
    need(
        type(win) is bool and str(int(win)) == r["reported_success"], "Outcome mismatch"
    )
    if ep:
        need(ep.get("success") is win, "Per-episode label mismatch")
        for name in ["episode_ix", "episode_index"]:
            need(ep.get(name) in (None, row), "Conflicting episode index")
    f = safe_file(src.folder, rel)
    if f is None or f.stat().st_size == 0:
        return "/".join(rel), None
    need(f.stat().st_size <= 512 * MiB, "One selected clip exceeds 512 MiB")
    return "/".join(rel), f


def plan(tsv, folders):
    need(
        tsv.is_file() and 0 < tsv.stat().st_size <= 96 * MiB,
        "Expected a Replay TSV no larger than 96 MiB",
    )
    sources, media = {}, {}
    with tsv.open("r", encoding="utf-8-sig", newline="") as f:
        records = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
        need(records.fieldnames == COLUMNS, "Use the original TSV exported by Replay")
        for i, r in enumerate(records, 1):
            need(
                i <= 100000 and None not in r and None not in r.values(),
                "Unexpected row in list",
            )
            side = r["side"]
            need(
                side in ("A", "B") and folders.get(side),
                "Supply the matching --a or --b run",
            )
            if side not in sources:
                sources[side] = source(folders[side])
            need(
                r["relative_mp4"],
                "Some rows have no usable video reference. Narrow the selection.",
            )
            rel, p = locate(sources[side], r)
            entry = side + "/" + rel
            need(entry not in media, "Repeated video in list")
            media[entry] = p
    need(media, "Empty selection")
    return sources, media


def info(key):
    z = zipfile.ZipInfo(key, (2026, 1, 1, 0, 0, 0))
    z.create_system = 3
    z.external_attr = 0o100600 << 16
    return z


def write_zip(target, sources, media):
    need(
        not target.exists() and not target.is_symlink(),
        "Output exists. Choose a new file.",
    )
    need(target.suffix.lower() == ".zip", "Use a .zip output path")
    need(all(p is not None for p in media.values()), "Missing files. No ZIP written.")
    # Stage on the destination volume. Hard-linking publishes a complete file
    # with no overwrite. The temporary file starts with owner-only permissions.
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".part") as tmp:
        with zipfile.ZipFile(tmp, "w", allowZip64=True) as z:
            for side, x in sorted(sources.items()):
                z.writestr(info(side + "/eval_info.json"), x.data)
            for key, p in sorted(media.items()):
                before = p.stat()
                need(before.st_size <= 512 * MiB and not p.is_symlink(), "Clip changed")
                with p.open("rb") as src, z.open(info(key), "w") as dst:
                    need(
                        os.path.samestat(before, os.fstat(src.fileno())),
                        "Clip changed before reading",
                    )
                    shutil.copyfileobj(src, dst, length=1024 * 1024)
                    after = os.fstat(src.fileno())
                    need(
                        before.st_size == after.st_size == src.tell()
                        and before.st_mtime_ns == after.st_mtime_ns,
                        "Clip changed while copying",
                    )
        tmp.flush()
        with zipfile.ZipFile(tmp) as check:
            need(
                len(check.infolist()) == len(media) + len(sources)
                and check.testzip() is None,
                "ZIP verification failed",
            )
        os.link(tmp.name, target)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("list", type=Path, help="Filtered TSV from Replay")
    p.add_argument("--a", type=Path, help="Original run A folder")
    p.add_argument("--b", type=Path, help="Original run B folder")
    p.add_argument(
        "--write",
        type=Path,
        help="New private ZIP with original reports and selected clips",
    )
    args = p.parse_args()
    try:
        sources, media = plan(args.list, {"A": args.a, "B": args.b})
        found = [p for p in media.values() if p is not None]
        clip_bytes = sum(p.stat().st_size for p in found)
        report_bytes = sum(len(r.data) for r in sources.values())
        print(
            json.dumps(
                dict(
                    requested=len(media),
                    found=len(found),
                    clip_bytes=clip_bytes,
                    reports=len(sources),
                    report_bytes=report_bytes,
                )
            )
        )
        if args.write:
            write_zip(args.write, sources, media)
            print(
                "Private ZIP verified. Includes the original reports and selected clips. Unzip before opening each run."
            )
        elif len(found) < len(media):
            return 3
    except (
        ValueError,
        UnicodeError,
        KeyError,
        RecursionError,
        csv.Error,
        TypeError,
        IndexError,
        AttributeError,
        OSError,
        zipfile.BadZipFile,
    ) as ex:
        msg = (
            str(ex)
            if type(ex) is ValueError
            else "Check the list, report layout, original files and output location."
        )
        print(msg, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
