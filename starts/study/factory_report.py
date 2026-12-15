"""Compare actual RPent factory observations, checking the selected IDs."""

import json
from pathlib import Path
import csv
from collections import Counter
import numpy as np
from measure import array_sha, compare


def verify(folder):
    samples = json.loads((folder / "setup.json").read_text())["runs"]
    assert len(samples) == 48
    panels = {}
    for sample in samples:
        file = folder / ("-".join(sample) + ".npz")
        with np.load(file, allow_pickle=False) as f:
            suite, task, seed, mode, repeat = sample
            assert mode == "A"
            assert list(f["task"]) == [int(task)] and list(f["trial"]) == [int(seed)]
            pair = panels.setdefault((suite, task, seed), {})
            assert repeat not in pair
            arr = {
                k: f[k]
                for k in (
                    "main_images",
                    "wrist_images",
                    "agentview_image",
                    "robot0_eye_in_hand_image",
                    "agentview_depth",
                    "robot0_eye_in_hand_depth",
                )
            }
            assert arr["main_images"].shape == (1, 256, 256, 3)
            assert arr["wrist_images"].shape == (1, 256, 256, 3)
            pair[repeat] = arr
    assert len(panels) == 24
    rows = []
    for (suite, task, seed), pair in panels.items():
        a, b = pair["1"], pair["2"]
        record = dict(suite=suite, task=task, seed=seed)
        for k in a:
            A, B = a[k], b[k]
            record[k + "_1"] = array_sha(A)
            record[k + "_2"] = array_sha(B)
            if k.endswith("_images"):
                A = A[0]
                B = B[0]
            record[k + "_changed"], record[k + "_pixels"] = compare(A, B)
        rows.append(record)
    with Path("verified-factory.csv").open("w", newline="") as out:
        w = csv.DictWriter(out, rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print("n", len(rows))
    for k in rows[0]:
        if k.endswith("_changed"):
            print(k, sum(q[k] for q in rows))
    print(Counter((d["suite"], d["main_images_changed"]) for d in rows))
    print("mean denominator", 256 * 256)
    print("max", max(d["main_images_pixels"] for d in rows))


if __name__ == "__main__":
    verify(Path("factory"))
