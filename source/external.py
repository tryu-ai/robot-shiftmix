"""Independent simulator checks on two WorldFailBench suites. Read only JSON, never extract the archive."""

import argparse
import hashlib
import itertools
import json
import tarfile
from pathlib import Path
import numpy as np
from split import summarize

ROOT = Path(__file__).resolve().parents[1]
SHA = "02a648d37e0a9c0b7999e5ae5ed88a1d7d6ba4160b4e7171b2ddf4da79297346"
PLAN = "9e90cd918cad00adf0fc7959c90209d415fa6063c16a19f4073aae3da5514887"
URL = "https://huggingface.co/datasets/ACERobotics/WorldFailBench/resolve/ea0776850e3b5322932e4f25c9dae67c300d1075/dataset.tar.gz"


def read(path):
    assert (
        hashlib.sha256((ROOT / "source/external-plan.md").read_bytes()).hexdigest()
        == PLAN
    )
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
            raise ValueError("Use the pinned public archive")
    out = {"RoboTwin": {}, "LIBERO": {}}
    with tarfile.open(path, mode="r|gz") as tar:
        for member in tar:
            parts = member.name.split("/")
            if not (
                member.isfile()
                and len(parts) == 6
                and parts[0] == "dataset"
                and parts[1] in out
            ):
                continue
            _, suite, model, task, episode, name = parts
            if name != ("metadata.json" if suite == "RoboTwin" else "scene.json"):
                continue
            if member.size > 800_000:
                raise ValueError("invalid metadata")
            meta = json.load(tar.extractfile(member))
            assert type(meta["success"]) is bool
            seed = meta["seed" if suite == "RoboTwin" else "init_state_id"]
            sample = out[suite].setdefault(task, {}).setdefault(model, {})
            if episode in sample:
                raise ValueError("duplicate episode")
            sample[episode] = (str(seed), int(meta["success"]))
    return out


def simulate(cube, k, runid, repeats=10000, matched=True):
    rng = np.random.default_rng([20261213, k, runid, int(matched)])
    T, P, N = cube.shape
    total = cube.sum(axis=2)
    assert N > k and (matched or N == 50)
    if matched:
        per = []
        for row in cube:
            subset = np.argpartition(rng.random((repeats, N)), k - 1, axis=1)[:, :k]
            per.append(row.T[subset].sum(axis=1))
        fit = np.stack(per, axis=1)
    else:
        fit = rng.hypergeometric(total, N - total, k, size=(repeats, T, P))
    val = (total - fit) / (N - k)

    def best(x):
        return np.argmax(x + rng.random(x.shape) * 0.0001, axis=-1)

    i, j = np.ogrid[:repeats, :T]
    shared = np.broadcast_to(best(fit.sum(axis=1))[:, None], (repeats, T))
    any_ = best(fit)
    pairs = np.array(list(itertools.combinations(range(P), 2)))
    fit_pair = np.stack(
        [np.maximum(fit[:, :, a], fit[:, :, b]).sum(axis=1) for a, b in pairs], axis=1
    )
    idx = pairs[best(fit_pair)]
    left, right = idx[:, 0:1], idx[:, 1:2]
    pair = np.where(
        best(np.stack((fit[i, j, left], fit[i, j, right]), axis=2)) == 0, left, right
    )
    margin = np.where((fit[i, j, any_] - fit[i, j, shared]) * 5 >= k, any_, shared)
    baseline = val[i, j, shared].mean(axis=1)
    return {
        name: summarize(
            val[i, j, selection].mean(axis=1),
            baseline,
            fit[i, j, selection].mean(axis=1) / k,
        )
        for name, selection in [
            ("shared", shared),
            ("pair", pair),
            ("task", any_),
            ("margin20", margin),
        ]
    }


def shared_case(table, k, runid, minimum):
    # Compare only common seed IDs. Balance every cell within each task.
    # Pre-specified partial-overlap sensitivity, floor determined by overlap before this rerun.
    mats = []
    for task, group in sorted(table.items()):
        seeds = sorted(
            set.intersection(*[{i for i, _ in group[p].values()} for p in group])
        )
        if len(seeds) < minimum:
            continue
        if any(len(set(i for i, _ in v.values())) != 50 for v in group.values()):
            raise ValueError("duplicate seed IDs")
        chosen = np.random.default_rng([20261213, k, runid, len(mats)]).choice(
            seeds, minimum, replace=False
        )
        mats.append(
            [[dict(group[p].values())[i] for i in chosen] for p in sorted(group)]
        )
    d = np.array(mats, dtype=np.int64)
    return {
        "selected_tasks": len(mats),
        "scenes_per_cell": minimum,
        "selection_per_cell": k,
        "scores": simulate(d, k, runid, matched=True),
    }


def cube_for(suite, table):
    models = sorted(next(iter(table.values())))
    ts = sorted(table)
    cube = np.zeros((len(ts), len(models), 50), dtype=np.int64)
    common = {}
    for t, task in enumerate(ts):
        assert sorted(table[task]) == models
        allseeds = []
        for p, model in enumerate(models):
            examples = table[task][model]
            assert len(examples) == 50
            entries = sorted(examples.values(), key=lambda v: v[0])
            cube[t, p, :] = [hit for _, hit in entries]
            allseeds.append({seed for seed, _ in entries})
        common[task] = len(set.intersection(*allseeds))
    assert (cube.shape, int(cube.sum())) == (
        ((20, 5, 50), 1774) if suite == "RoboTwin" else ((10, 3, 50), 1056)
    )
    return cube, common, models


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("archive", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "data/external.json")
    args = ap.parse_args()
    table = read(args.archive)
    evidence = dict(url=URL, sha256=SHA, plan=PLAN, repeats=10000, numpy=np.__version__)
    for j, (suite, groups) in enumerate(table.items()):
        cube, overlap, models = cube_for(suite, groups)
        matched = min(overlap.values()) == 50
        print(suite, models, cube.shape, matched, sorted(overlap.values()), flush=True)
        e = dict(
            scenes_shared=overlap,
            policies=models,
            matched=matched,
            n=int(cube.size),
            accepted=int(cube.sum()),
            results={},
        )
        for k in [3, 5, 10, 15, 20]:
            e["results"][k] = simulate(cube, k, j, matched=matched)
            if k == 15:
                print(e["results"][k]["pair"], flush=True)
        if matched:
            e["unmatched15"] = simulate(cube, 15, j, matched=False)
        elif suite == "RoboTwin":
            e["matched_sensitivity"] = [
                shared_case(groups, 15, 12, 24),
                shared_case(groups, 5, 13, 9),
            ]
        evidence[suite] = e
    args.out.write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
