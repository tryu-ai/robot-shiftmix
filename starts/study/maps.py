"""Build shareable measurement summaries. Raw state arrays and RGB frames stay local."""

import argparse
import base64
import csv
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import startcheck as sc
from measure import array_sha, load, tables

# The first numbered position is a fixed example. Extremes are post hoc.
CHOICES = {
    ("libero_spatial_swap", 1, 4, "A"): "first",
    ("libero_spatial_swap", 1, 4, "B"): "control",
    ("libero_goal_swap", 6, 4, "A"): "pixels",
    ("libero_object_swap", 1, 4, "A"): "quiet",
    ("libero_10_swap", 9, 4, "A"): "far",
    ("libero_10_swap", 1, 4, "factory"): "tiny",
}


def zeros(image):
    # Positive channel differences are literals. A zero and n stand for n zeros.
    data = bytearray()
    for line in image:
        skip = 0
        for value in line:
            if not value:
                skip += 1
                if skip == 255:
                    data.extend((0, skip))
                    skip = 0
            else:
                if skip:
                    data.extend((0, skip))
                skip = 0
                data.append(int(value))
        if skip:
            data.extend((0, skip))
    return base64.b64encode(data).decode("ascii")


def gap(left, right):
    assert (
        left.shape == right.shape == (256, 256, 3)
        and left.dtype == right.dtype == np.uint8
    )
    return np.max(
        np.abs(left.astype(np.int16) - right.astype(np.int16)), axis=2
    ).astype(np.uint8)


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def entry(row, key, diff, state_delta):
    suite, task, seed, mode = key
    return dict(
        suite=suite,
        task=task,
        seed=seed,
        mode=mode,
        bodies=row.get("fixtures"),
        metres=row.get("max_m"),
        angle=row.get("max_rad"),
        state=row.get("state_changed"),
        delta=state_delta,
        pixels=int(np.count_nonzero(diff)),
        peak=int(diff.max()),
        over_one=int(np.count_nonzero(diff > 1)),
        data=zeros(diff),
    )


def build(root, checkout, output):
    maps = {}
    detailed = []
    logs = [[], []]
    index = {(r["suite"], int(r["task"])): r for r in sc.reference()}
    defs = checkout / "liberopro" / "liberopro" / "bddl_files"
    for batch, folder in [
        ("primary", root / "mainpanel"),
        ("secondary", root / "extra"),
    ]:
        rows, _, _ = tables(folder)
        for row in rows:
            suite, task, seed, mode = [
                row[k] for k in ("suite", "task", "seed", "mode")
            ]
            key = (suite, int(task), int(seed), mode)
            label = [suite, task, seed, mode]
            arrays = []
            for i, rep in enumerate(["1", "2"]):
                file = folder / ("-".join(label + [rep]) + ".npz")
                assert not file.is_symlink()
                m, raw = load(file, label + [rep])
                ref = index[key[:2]]
                spec = (defs / suite / ref["spec"]).read_bytes()
                assert m["definition"] == sc.digest(spec) == ref["spec_sha256"]
                assert m["bank"] == ref["bank_sha256"] and m["size"] == 50
                if mode == "A":
                    logs[i].append(
                        sc.opening(
                            suite=suite,
                            task=int(task),
                            seed=int(seed),
                            row=int(seed),
                            spec=spec,
                            initial=raw["start"],
                            fixtures=m["placements"],
                            state=raw["state"],
                            rgb=raw["agentview_image"],
                            depth=raw["agentview_depth"],
                            wrist=raw["robot0_eye_in_hand_image"],
                            wrist_depth=raw["robot0_eye_in_hand_depth"],
                        )
                    )
                arrays.append(raw)
            a, b = arrays
            delta = gap(a["agentview_image"], b["agentview_image"])
            assert int(np.count_nonzero(delta)) == row["agentview_image_elements"]
            change = float(np.max(np.abs(a["state"] - b["state"])))
            detailed.append(
                dict(
                    panel=batch,
                    suite=suite,
                    task=task,
                    seed=seed,
                    mode=mode,
                    state_max_abs=change,
                    pixels=int(np.count_nonzero(delta)),
                    over_one=int(np.count_nonzero(delta > 1)),
                    max_channel=int(delta.max()),
                )
            )
            if key in CHOICES:
                # Rotate both raw views through 180 degrees, matching RPent's main view.
                maps[CHOICES[key]] = entry(row, key, delta[::-1, ::-1], change)
    for key in CHOICES:
        if key[3] != "factory":
            continue
        suite, task, seed, _ = key
        both = []
        for r in (1, 2):
            with np.load(
                root / "factory" / f"{suite}-{task}-{seed}-A-{r}.npz",
                allow_pickle=False,
            ) as f:
                main = f["main_images"][0]
                assert np.array_equal(main, f["agentview_image"][::-1, ::-1])
                both.append(main)
        maps[CHOICES[key]] = entry({}, key, gap(*both), None)
    more = []
    for v in json.loads((root / "factory" / "setup.json").read_text())["runs"]:
        if v[-1] != "1":
            continue
        stem = "-".join(v[:4])
        with (
            np.load(root / "factory" / (stem + "-1.npz"), allow_pickle=False) as a,
            np.load(root / "factory" / (stem + "-2.npz"), allow_pickle=False) as b,
        ):
            a1, b1 = a["main_images"][0], b["main_images"][0]
            for f in (a, b):
                assert np.array_equal(
                    f["main_images"][0], f["agentview_image"][::-1, ::-1]
                )
            d = gap(a1, b1)
            more.append(
                dict(
                    suite=v[0],
                    task=v[1],
                    seed=v[2],
                    pixels=int(np.count_nonzero(d)),
                    over_one=int(np.count_nonzero(d > 1)),
                    max_channel=int(d.max()),
                    left=array_sha(a1),
                    right=array_sha(b1),
                )
            )
    assert len(detailed) == 160 and len(more) == 24 and len(maps) == len(CHOICES)
    evidence = output / "study" / "evidence"
    examples = output / "examples"
    evidence.mkdir(parents=True, exist_ok=True)
    examples.mkdir(parents=True, exist_ok=True)
    write_csv(evidence / "pixels.csv", detailed)
    write_csv(evidence / "factory-pixels.csv", more)
    (evidence / "maps.json").write_text(
        json.dumps(maps, separators=(",", ":"), sort_keys=True, allow_nan=False) + "\n"
    )
    for side, text in zip(["left", "right"], logs, strict=True):
        assert len(text) == 80
        sc.save(examples / (side + ".csv"), text)
    keys = sc.read(examples / "left.csv")
    (examples / "plan.csv").write_text(
        sc.PLAN + "\n" + "".join(",".join(map(str, k)) + "\n" for k in keys)
    )
    for slug in CHOICES.values():
        v = maps[slug]
        print(slug, v["pixels"], v["over_one"], v["peak"], v["delta"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("inputs", "checkout", "output"):
        cli.add_argument(arg, type=Path)
    a = cli.parse_args()
    build(a.inputs, a.checkout, a.output)
