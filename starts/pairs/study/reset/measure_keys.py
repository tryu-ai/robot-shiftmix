"""Summarize the fresh-reset panel without rendering any source frames."""

from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
import numpy as np
from sweep import jobs


def hash_bytes(x):
    return hashlib.sha256(x.tobytes(order="C")).hexdigest()


def load(folder, task, slot, arm):
    filename = f"{task}-{slot}-{arm}.npz"
    with np.load(folder / filename, allow_pickle=False) as data:
        meta = json.loads(str(data["meta"]))
        assert (meta["task"], meta["slot"], meta["arm"]) == (task, slot, arm)
        assert meta["seed"] == (3000 if arm == "seed" else 1000) + slot
        assert meta["row"] == (slot + int(arm == "row")) % 10
        observed = {k: data[k] for k in ("initial", "state", "wrist", "rgb")}
    for k in ("state", "initial"):
        assert observed[k].dtype == np.float64 and np.isfinite(observed[k]).all()
    for k in ("rgb", "wrist"):
        assert observed[k].shape == (256, 256, 3) and observed[k].dtype == np.uint8
    return meta, observed


def compare(reference, target):
    m, a = reference
    n, b = target
    assert m["task"] == n["task"] and m["slot"] == n["slot"]
    assert m["source"] == n["source"] and m["spec"] == n["spec"]
    assert set(m["fixtures"]) == set(n["fixtures"])
    assert all(a[k].shape == b[k].shape and a[k].dtype == b[k].dtype for k in a)
    raw = np.abs(a["rgb"].astype(np.int16) - b["rgb"]).max(axis=2)
    wrist = np.abs(a["wrist"].astype(np.int16) - b["wrist"]).max(axis=2)
    poses = []
    for key in m["fixtures"]:
        u, v = np.asarray(m["fixtures"][key]), np.asarray(n["fixtures"][key])
        x = u[3:] / np.linalg.norm(u[3:])
        y = v[3:] / np.linalg.norm(v[3:])
        chord = min(np.linalg.norm(x + y), np.linalg.norm(x - y))
        poses.append((float(np.linalg.norm(u[:3] - v[:3])), 4 * math.asin(min(1.0, chord / 2))))
    row = {k: n[k] for k in ("task", "slot", "arm", "seed", "row")}
    row.update({k + "_change": int(hash_bytes(a[k]) != hash_bytes(b[k])) for k in a})
    row.update(
        pixels=int(np.count_nonzero(raw)),
        over_one=int(np.count_nonzero(raw > 1)),
        peak=int(raw.max()),
        wrist_pixels=int(np.count_nonzero(wrist)),
        wrist_over_one=int(np.count_nonzero(wrist > 1)),
        fixtures=len(poses),
    )
    row.update(
        max_m=max((e[0] for e in poses), default=""),
        max_rad=max((e[1] for e in poses), default=""),
        pose_change=int(any(d > 1e-6 or q > 1e-6 for d, q in poses)) if poses else "",
    )
    row.update(state_max_abs=float(np.max(np.abs(a["state"] - b["state"]))))
    return row


def write(dest, rows):
    with dest.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(folder, out):
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["keys"] == [list(v) for v in jobs()]
    assert len(list(folder.glob("*.npz"))) == len(jobs()) == 400
    out.mkdir(exist_ok=True)
    trace = []
    pairs = []
    arms = defaultdict(list)
    for t, i, k in jobs():
        m, vals = load(folder, t, i, k)
        trace.append(
            dict(
                task=t,
                slot=i,
                arm=k,
                row=m["row"],
                seed=m["seed"],
                spec=m["spec"],
                fixtures=len(m["fixtures"]),
                poses=hashlib.sha256(
                    json.dumps(m["fixtures"], sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
                **{s: hash_bytes(a) for s, a in vals.items()},
            )
        )
        if k == "reference":
            reference = (m, vals)
        else:
            record = compare(reference, (m, vals))
            pairs.append(record)
            arms[k].append(record)
    write(out / "observations.csv", trace)
    write(out / "pairs.csv", pairs)
    grouped = []
    for arm, rows in arms.items():
        for t in [*range(10), "all"]:
            r = [v for v in rows if t == "all" or v["task"] == t]
            g = dict(
                arm=arm,
                task=t,
                pairs=len(r),
                primary=sum(v["over_one"] > 0 for v in r),
                with_fixtures=sum(v["fixtures"] > 0 for v in r),
                **{
                    k: sum(int(v[k] or 0) for v in r)
                    for k in ("initial_change", "state_change", "rgb_change", "wrist_change", "pose_change")
                },
            )
            grouped.append(g)
            if t == "all":
                print(g)
    write(out / "groups.csv", grouped)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    run(a.folder, a.out)
