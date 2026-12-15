"""Confirm the first 24 cases through RPent's actual local factory."""

import os
import sys
import json
import subprocess
from pathlib import Path

from panel import jobs
from collections import Counter


def main():
    out = Path("factory")
    out.mkdir(exist_ok=True)
    expected = {
        "rpem": "d1e11fb181b8544487d27742c0caa3a4d46452ad",
        "rpent": "e63e22a2bd1d9f3cfbf8f2b33403f0968270398e",
        "rle": "2348ece3df113874671478be1360ae3115b346e3",
        "rlebas": "a8323074d93a09e32bd898630a70531b1f51bc77",
    }
    for repo, rev in expected.items():
        read = lambda *args: subprocess.check_output(
            ["git", "-C", repo, *args], text=True
        ).strip()
        if read("rev-parse", "HEAD") != rev or read(
            "status", "--porcelain", "--untracked-files=no"
        ):
            raise SystemExit("checkout changed")
    env = dict(
        os.environ,
        OUR_CONFIG=str((out / "settings").resolve()),
        RAY_USAGE_STATS_ENABLED="0",
    )
    runs = [v for v in jobs() if v[3] == "A"]
    (out / "setup.json").write_text(
        json.dumps(dict(revisions=expected, runs=runs), indent=1)
    )
    counts = Counter()
    for v in runs:
        key = "-".join(v)
        dest = out / (key + ".npz")
        if dest.exists():
            counts["existing"] += 1
            continue
        with (out / (key + ".log")).open("a") as f:
            try:
                result = subprocess.run(
                    [sys.executable, "server_shot.py", *v[:3], str(dest)],
                    env=env,
                    stdout=f,
                    stderr=f,
                    timeout=115,
                )
                ok = result.returncode == 0 and dest.exists()
            except subprocess.TimeoutExpired:
                ok = False
        counts["ok" if ok else "failed"] += 1
        print(key, ok, flush=True)
        if not ok:
            break
    print(counts)
    if counts["ok"] + counts["existing"] != len(runs):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
