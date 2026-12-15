# SPDX-License-Identifier: Apache-2.0
"""Fetch public timing tables. Optionally include just the timing column ranges."""

import argparse
from hashlib import sha256
from http.client import HTTPException
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
URL = "https://huggingface.co/datasets/RoboColosseum/RoboColosseum-25K/resolve/92ce78c1e34068547a8a7759736671081373316b/"


def download(name, size, digest, block=None):
    if not re.fullmatch(
        r"open-track/(franka|bimanual-yam|so101)/(meta/robocolosseum/episodes|data/chunk-000/file-[0-9]{3})\.parquet",
        name,
    ):
        raise ValueError("Unknown public file")
    headers = {
        "Accept-Encoding": "identity",
        "User-Agent": "public-robot-timing-study/1.0",
    }
    expected = size
    if block:
        start, length = block["off"], block["size"]
        if not (0 <= start < start + length <= size):
            raise ValueError("Invalid column range")
        expected = length
        headers["Range"] = f"bytes={start}-{start + length - 1}"
    for attempt in range(4):
        try:
            with urlopen(Request(URL + name, headers=headers), timeout=65) as r:
                if not r.geturl().startswith("https://") or r.status != (
                    206 if block else 200
                ):
                    raise ValueError("Unexpected response to timing request")
                if (
                    block
                    and r.headers.get("Content-Range")
                    != f"bytes {start}-{start + length - 1}/{size}"
                ):
                    raise ValueError("Unexpected byte range")
                data = r.read(expected + 1)
                if len(data) < expected:
                    raise OSError("Short response")
        except (OSError, HTTPException):
            if attempt >= 3:
                raise RuntimeError(
                    "Download failed; retry later or supply the pinned files locally"
                ) from None
            print("Retrying interrupted transfer", name, flush=True)
            time.sleep(2**attempt)
            continue
        if len(data) != expected or sha256(data).hexdigest() != digest:
            raise ValueError(f"Size or digest mismatch for {name}")
        return data
    raise RuntimeError("Download incomplete")


def save_table(folder, src):
    dest = folder / (src["robot"] + ".parquet")
    if dest.parent != folder or dest.is_symlink():
        raise ValueError("Use a plain folder")
    if dest.exists():
        if sha256(dest.read_bytes()).hexdigest() != src["sha256"]:
            raise ValueError("Please choose a new empty input folder")
        return
    content = download(src["path"], src["bytes"], src["sha256"])
    with dest.open("xb") as g:
        g.write(content)


def save_columns(folder, src):
    if not re.fullmatch(
        r"open-track/(franka|bimanual-yam|so101)/data/chunk-000/file-[0-9]{3}\.parquet",
        src["path"],
    ):
        raise ValueError("Unknown column path")
    dst = folder / src["path"]
    if dst.resolve() != dst or folder not in dst.parents:
        raise ValueError("Use an empty directory with no symbolic links")
    if dst.exists():
        with dst.open("rb") as old:
            for b in src["blocks"]:
                old.seek(b["off"])
                if sha256(old.read(b["size"])).hexdigest() != b["sha256"]:
                    raise ValueError("Please choose a new empty input folder")
        return
    parts = [
        (b["off"], download(src["path"], src["size"], b["sha256"], b))
        for b in src["blocks"]
    ]
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("xb") as g:
        g.write(b"PAR1")
        for off, data in parts:
            g.seek(off)
            g.write(data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, help="Use a new folder outside this project")
    p.add_argument(
        "--frames",
        action="store_true",
        help="Also get timing blocks; these are sparse Parquet files, incomplete by design",
    )
    opts = p.parse_args()
    dest = opts.folder.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    for src in json.loads((BASE / "source.json").read_bytes())["inputs"]:
        print("Episode table", src["robot"], flush=True)
        save_table(dest, src)
    if opts.frames:
        for row in json.loads((BASE / "frame-parts.json").read_bytes())["files"]:
            print("Timing columns", row["path"], flush=True)
            save_columns(dest / "timing", row)


if __name__ == "__main__":
    main()
