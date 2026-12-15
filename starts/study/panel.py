"""Collect repeated openings on a fixed public panel. Two separate jobs per condition."""

from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from probe import REVISION, SUITES


def jobs():
    for suite, task, seed in product(SUITES, (1, 4, 7), (4, 5)):
        for mode, trial in (("A", 1), ("B", 1), ("B", 2), ("A", 2)):
            yield [suite, str(task), str(seed), mode, str(trial)]


def collect(checkout, out, workers, cases):
    checkout = checkout.resolve()
    out = out.resolve()
    out.mkdir(exist_ok=True, parents=True)

    def git(*args):
        return subprocess.check_output(
            ["git", "-C", str(checkout), *args], text=True
        ).strip()

    source = Path(__file__).with_name("probe.py")
    if git("rev-parse", "HEAD") != REVISION or git(
        "status", "--porcelain", "--untracked-files=no"
    ):
        raise SystemExit("Expected a clean checkout at " + REVISION)

    def sha(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()

    lock = {
        "rev": REVISION,
        "probe": sha(source),
        "runner": sha(Path(__file__)),
        "jobs": cases,
    }
    cfg = out / "study-manifest.json"
    if cfg.exists() and json.loads(cfg.read_text()) != lock:
        raise SystemExit("Use another output directory, the protocol changed")
    cfg.write_text(json.dumps(lock, indent=2) + "\n")
    config = out / "config"
    config.mkdir(exist_ok=True)
    env = dict(
        os.environ,
        OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        VECLIB_MAXIMUM_THREADS="1",
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        LIBERO_CONFIG_PATH=str(config),
        MPLBACKEND="Agg",
    )

    def run(args):
        key = "-".join(args)
        dest = out / (key + ".npz")
        if dest.is_file():
            return True
        before = time.perf_counter()
        with (out / (key + ".log")).open("ab") as log:
            try:
                c = subprocess.run(
                    [sys.executable, str(source), str(checkout), *args[:4], str(dest)],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=130,
                )
                ok = c.returncode == 0 and dest.is_file()
            except subprocess.TimeoutExpired:
                ok = False
        print(
            "ok" if ok else "failed",
            key,
            round(time.perf_counter() - before, 2),
            flush=True,
        )
        return ok

    # Build the generated LIBERO config once before concurrent readers start.
    first = run(cases[0])
    if not first:
        raise SystemExit("First job failed, see its log")
    with ThreadPoolExecutor(workers) as pool:
        result = list(pool.map(run, cases[1:]))
    ok = 1 + sum(result)
    print("complete", ok, len(cases), flush=True)
    if ok != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--workers", type=int, default=1, choices=(1, 2, 3, 4))
    a = cli.parse_args()
    collect(a.checkout, a.out, a.workers, list(jobs()))
