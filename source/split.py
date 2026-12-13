"""Sensitivity of workload-based shortlisting to limited pilot labels. See split-plan.md."""

import hashlib
import json
import itertools
import argparse
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SHA = "4f9814e1b4cfb3280285d30ea086b9f23e2e1490a23189668eed6a7214244bcd"


def summarize(x, baseline, train):
    dif = (x - baseline) * 100
    return {
        k: round(float(z), 6)
        for k, z in dict(
            held_pct=100 * np.mean(x),
            cal_pct=100 * np.mean(train),
            diff_pp=np.mean(dif),
            p05_pp=np.quantile(dif, 0.05),
            p95_pp=np.quantile(dif, 0.95),
            positive_pct=np.mean(dif > 1e-8) * 100,
        ).items()
    }


def run(data, k, loose, repetitions=10000):
    gen = np.random.Generator(np.random.PCG64([20261213, k, int(loose)]))
    tasks = list(data["tasks"])
    rows = data["rows"]
    names = list(dict.fromkeys(r["policy"] for r in rows))
    assert len(names) == 7 and len(tasks) == 12
    table = {(r["task"], r["policy"]): r for r in rows}

    def mat(s):
        return np.array([[table[t, p][s] for p in names] for t in tasks])

    yes = mat("clean") + (mat("partial") if loose else 0)
    no = mat("failed") + (0 if loose else mat("partial"))
    train = gen.hypergeometric(yes, no, k, size=(repetitions, *yes.shape))
    test = (yes - train) / (yes + no - k)
    assert test.min() >= 0 and test.max() <= 1

    def best(score):
        return np.argmax(score + gen.random(score.shape) * 0.0001, axis=-1)

    def fetch(x, idx):
        return np.take_along_axis(x, idx[:, :, None], axis=-1)[..., 0]

    def score(x, idx):
        return fetch(x, idx).mean(axis=1)

    global_ = best(train.sum(axis=1))[:, None].repeat(12, axis=1)
    arms = np.hstack(
        [
            best(train[:, p:q, :].sum(axis=1))[:, None].repeat(q - p, axis=1)
            for p, q in [(0, 8), (8, 12)]
        ]
    )
    pairs = np.asarray(list(itertools.combinations(range(len(names)), 2)))
    by_task = best(train)
    pair_totals = np.stack(
        [np.maximum(train[:, :, a], train[:, :, b]).sum(axis=1) for a, b in pairs],
        axis=1,
    )
    pair = pairs[best(pair_totals)]
    a, b = (pair[:, i : i + 1].repeat(12, axis=1) for i in range(2))
    dual = np.where(
        best(np.stack([fetch(train, a), fetch(train, b)], axis=-1)) == 1, b, a
    )
    conservative = np.where(
        5 * (fetch(train, by_task) - fetch(train, global_)) >= k, by_task, global_
    )
    out = {}
    choices = {
        "shared": global_,
        "arm": arms,
        "pair": dual,
        "task": by_task,
        "margin20": conservative,
        "retrospectivePi05": np.full_like(global_, names.index("π0.5")),
    }
    baseline = score(test, global_)
    for label, idx in choices.items():
        out[label] = summarize(score(test, idx), baseline, score(train, idx) / k)
    return {
        "calibration_attempts_per_cell": k,
        "trials_for_selection": k * 84,
        "trials_for_scoring": int((yes + no - k).sum()),
        "results": out,
    }


def main(out):
    plan = (ROOT / "source/split-plan.md").read_bytes()
    if hashlib.sha256(plan).hexdigest() != SHA:
        raise ValueError("unexpected plan hash")
    raw = (ROOT / "data/sample.json").read_bytes()
    data = json.loads(raw)
    meta = {
        "repeats": 10000,
        "plan_sha256": SHA,
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "numpy": np.__version__,
    }
    for end, loose in (("clean", False), ("inclusive", True)):
        meta[end] = [run(data, k, loose) for k in [3, 5, 10, 15, 20]]
        for row in meta[end]:
            b = row["results"]["task"]
            print(
                end,
                row["calibration_attempts_per_cell"],
                *[
                    round(b[k], 2)
                    for k in ("diff_pp", "p05_pp", "p95_pp", "positive_pct")
                ],
            )
    out.write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=ROOT / "data/split.json")
    main(cli.parse_args().out)
