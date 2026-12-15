# SPDX-License-Identifier: Apache-2.0
"""Cross-check Python and JavaScript time captions on the entire pinned open track."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import subprocess

import numpy as np
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from stamp import parse_csv, timing_csv, subtitle  # noqa: E402


def run(folder):
    meta = json.loads((HERE.parent / "study/frame-parts.json").read_bytes())
    cmd = ["node", str(HERE / "roundtrip.cjs")]
    n = 0
    total = 0
    with subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="ascii"
    ) as proc:
        for it in meta["files"]:
            tbl = pq.ParquetFile(folder / it["path"]).read(columns=meta["columns"])
            ts, idx, ep, capture = [tbl[k].to_numpy() for k in meta["columns"]]
            fps = 15 if "/franka/" in it["path"] else 30
            starts = np.r_[0, 1 + np.flatnonzero(np.diff(ep))]
            for left, right in zip(starts, np.r_[starts[1:], len(ep)], strict=True):
                s = slice(left, right)
                csv = timing_csv(idx[s].tolist(), capture[s].tolist(), ts[s].tolist())
                clip = parse_csv(csv, fps)
                digest = sha256(subtitle(clip, "srt").encode("ascii")).hexdigest()
                row = [
                    fps,
                    csv,
                    int(right - left),
                    digest,
                    float(capture[right - 1] - capture[left]),
                ]
                proc.stdin.write(json.dumps(row) + "\n")
                n += 1
                total += len(clip.elapsed)
            print(n, "records", total, "samples checked in Python", flush=True)
        proc.stdin.close()
        out = proc.stdout.read()
        if (
            proc.wait() != 0
            or json.loads(out) != [n, total]
            or (n, total) != (23996, 18643262)
        ):
            raise RuntimeError("Mismatch in the delivered subtitles")
    print(
        "JavaScript and Python SRT outputs match for every retained and unpaired record."
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
