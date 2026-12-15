"""Derive the three example maps. Only maximum absolute channel differences survive."""

from pathlib import Path
import argparse
import base64
import json
import numpy as np
from measure_keys import load


def compact(gap):
    out = bytearray()
    skip = 0
    for d in gap.ravel():
        if d or skip == 255:
            if skip:
                out.extend([0, skip])
            skip = 0
        if d:
            out.append(int(d))
        else:
            skip += 1
    if skip:
        out.extend([0, skip])
    return base64.b64encode(out).decode("ascii")


def build(folder):
    data = {}
    ref = load(folder, 0, 0, "reference")[1]["rgb"].astype(np.int16)
    for arm in ("repeat", "seed", "row"):
        image = load(folder, 0, 0, arm)[1]["rgb"]
        grid = np.abs(ref - image).max(axis=2)
        data[arm] = compact(grid)
    return json.dumps(data, separators=(",", ":"), sort_keys=True) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("input", type=Path)
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    args.dest.write_text(build(args.input), encoding="utf-8")
