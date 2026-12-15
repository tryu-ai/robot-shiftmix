"""Run one independent interpreter per first observation."""

from pathlib import Path
import argparse
import concurrent.futures
import hashlib
import itertools
import json
import os
import subprocess
import sys


def jobs():
    return list(itertools.product(range(10), range(10), ("reference", "repeat", "seed", "row")))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--workers", type=int, default=1, choices=[1, 2, 3, 4])
    args = parser.parse_args()
    root = args.directory
    root.mkdir(exist_ok=True)
    here = Path(__file__).resolve().parent
    plan = {
        "scripts": {
            name: hashlib.sha256((here / name).read_bytes()).hexdigest()
            for name in ("plan.md", "sweep.py", "one.py", "portable.py")
        },
        "keys": [list(v) for v in jobs()],
    }
    dest = root / "manifest.json"
    if dest.exists():
        if json.loads(dest.read_text()) != plan:
            raise ValueError("use a new directory")
    else:
        dest.write_text(json.dumps(plan, indent=2) + "\n")

    def collect(key):
        filename = "-".join(map(str, key))
        out = root / (filename + ".npz")
        if out.exists():
            return "existing"
        with (root / (filename + ".log")).open("a") as log:
            try:
                worker = subprocess.run(
                    [sys.executable, str(here / "one.py"), *map(str, key), str(out)],
                    env=dict(
                        os.environ,
                        LEROBOT_SIM_REQUIRE_NUMPY="1",
                        HF_HUB_OFFLINE="1",
                        PYTHONDONTWRITEBYTECODE="1",
                    ),
                    timeout=150,
                    stdout=log,
                    stderr=log,
                )
            except subprocess.TimeoutExpired:
                return "timeout"
        return "ok" if worker.returncode == 0 and out.exists() else "error"

    completed = 0
    with concurrent.futures.ThreadPoolExecutor(args.workers) as pool:
        for i, (key, result) in enumerate(zip(jobs(), pool.map(collect, jobs()), strict=True), 1):
            if result in ("ok", "existing"):
                completed += 1
            else:
                print("incomplete", key, result, flush=True)
            if i % 20 == 0:
                print(i, completed, flush=True)
    if completed != len(jobs()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
