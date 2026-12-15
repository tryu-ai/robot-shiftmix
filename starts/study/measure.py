"""Independent summary of the two original, unmodified sets of starting arrays."""

import argparse
from pathlib import Path
import csv
import hashlib
import json
import math
import numpy as np

ARRAYS = (
    "start",
    "restored",
    "state",
    "agentview_image",
    "agentview_depth",
    "robot0_eye_in_hand_image",
    "robot0_eye_in_hand_depth",
)


def array_sha(v):
    if v.dtype.kind not in "fui" or not np.isfinite(v).all():
        raise ValueError("expected finite numeric arrays")
    return hashlib.sha256(v.tobytes(order="C")).hexdigest()


def compare(x, y):
    if x.dtype != y.dtype or x.shape != y.shape:
        raise ValueError("incompatible arrays")
    changed = array_sha(x) != array_sha(y)
    if x.ndim == 1:
        return int(changed), int(np.count_nonzero(x != y))
    return int(changed), int(np.count_nonzero((x != y).any(axis=2)))


def delta(a, b):
    names = sorted(a.keys())
    assert names == sorted(b.keys())
    if not names:
        return None, None, []
    rows = []
    for k in names:
        x, y = np.asarray(a[k]), np.asarray(b[k])
        d = float(np.linalg.norm(x[:3] - y[:3]))
        qa = x[3:] / np.linalg.norm(x[3:])
        qb = y[3:] / np.linalg.norm(y[3:])
        chord = min(np.linalg.norm(qa + qb), np.linalg.norm(qa - qb))
        angle = 4 * math.asin(min(float(chord) / 2, 1))
        rows.append(dict(fixture=k, metres=d, radians=angle))
    return max(row["metres"] for row in rows), max(row["radians"] for row in rows), rows


def load(p, case):
    with np.load(p, allow_pickle=False) as f:
        assert set(f.files) == set(ARRAYS) | {"meta"}
        meta = json.loads(str(f["meta"]))
        assert [str(meta[k]) for k in ("suite", "task", "seed", "mode")] == case[:4]
        a = {k: f[k] for k in ARRAYS}
        assert (
            a["state"].shape == a["start"].shape == a["restored"].shape
            and a["state"].ndim == 1
        )
        assert all(np.isfinite(q).all() for q in a.values())
        assert all(
            a[k].shape == (256, 256, 3 if k.endswith("image") else 1)
            for k in ARRAYS[3:]
        )
        return meta, a


def tables(folder):
    manifest = json.loads((folder / "study-manifest.json").read_text())
    by_pair = {}
    transcripts = []
    for run in manifest["jobs"]:
        code = "-".join(run)
        p = folder / (code + ".npz")
        meta, a = load(p, run)
        key = tuple(run[:-1])
        c = by_pair.setdefault(key, {})
        if run[-1] in c:
            raise ValueError("duplicate trial")
        c[run[-1]] = (meta, a)
        fingerprint = dict(
            id=code,
            size=meta["size"],
            seed_callable=int(meta["seed_callable"]),
            definition=meta["definition"],
            bank=meta["bank"],
            reset_unchanged=int(
                meta["placements_reset"]
                == meta["placements_restored"]
                == meta["placements"]
            ),
            restored_input=int(array_sha(a["start"]) == array_sha(a["restored"])),
        )
        fingerprint.update({k: array_sha(v) for k, v in a.items()})
        fingerprint.update(
            positions=hashlib.sha256(
                json.dumps(
                    meta["placements"], sort_keys=True, separators=(",", ":")
                ).encode()
            ).hexdigest()
        )
        transcripts.append(fingerprint)
    pairs = []
    detail = []
    for key, items in by_pair.items():
        assert set(items) == {"1", "2"}
        (m, a), (n, b) = items["1"], items["2"]
        assert all(
            m[k] == n[k]
            for k in ["definition", "bank", "size", "mode", "suite", "task", "seed"]
        )
        row = dict(zip(("suite", "task", "seed", "mode"), key, strict=True))
        d, q, records = delta(m["placements"], n["placements"])
        row["fixtures"] = len(records)
        row["pose_changed"] = None if not records else int(d > 1e-6 or q > 1e-6)
        row["max_m"] = d
        row["max_rad"] = q
        for entry in records:
            detail.append({**row, **entry})
        for k in ARRAYS:
            row[k + "_changed"], row[k + "_elements"] = compare(a[k], b[k])
        assert row["start_changed"] == 0
        row["main_fraction"] = row["agentview_image_elements"] / (256**2)
        pairs.append(row)
    return pairs, transcripts, detail


def make(folder, out):
    pairs, runs, detail = tables(folder)
    out.mkdir(exist_ok=True, parents=True)
    for name, rows in [("pairs", pairs), ("runs", runs), ("fixtures", detail)]:
        if rows:
            with (out / (name + ".csv")).open("w", newline="") as dst:
                writer = csv.DictWriter(dst, rows[0].keys(), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
    print(
        "total",
        len(pairs),
        len(runs),
        "same placements within each run",
        sum(x["reset_unchanged"] for x in runs),
        "exact restore",
        sum(x["restored_input"] for x in runs),
        "callable",
        sum(x["seed_callable"] for x in runs),
    )
    print(
        "suite mode n applicable position restored state rgb depth wrist wrist_depth max_mm max_deg most_rgb_changes"
    )
    for subset in ["all", *sorted({d["suite"] for d in pairs})]:
        for mode in sorted({r["mode"] for r in pairs}):
            p = [
                r
                for r in pairs
                if r["mode"] == mode and (subset == "all" or r["suite"] == subset)
            ]
            if not p:
                continue
            print(
                subset,
                mode,
                len(p),
                sum(r["fixtures"] > 0 for r in p),
                *[
                    sum(q[k + "_changed"] or 0 for q in p)
                    for k in ["pose", *ARRAYS[1:]]
                ],
                round(max(q["max_m"] or 0 for q in p) * 1000, 3),
                round(math.degrees(max(q["max_rad"] or 0 for q in p)), 3),
                round(100 * max(q["main_fraction"] for q in p), 3),
            )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("reports", type=Path)
    args = cli.parse_args()
    make(args.folder, args.reports)
