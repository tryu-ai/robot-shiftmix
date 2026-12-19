"""Make an example CSV without downloading any recordings. Depends on Python only."""

import csv
import math
import sys
from pathlib import Path


def motion():
    d = math.sqrt(0.5)
    stage = (185 - 148 * d, 327 + 148 * d)
    finish = (256 - 135 * d, 256 + 135 * d)
    for n, point in [(14, (40, 175)), (14, (34, 390)), (14, stage)]:
        for _ in range(n):
            yield point
    for i in range(1, 51):
        yield tuple(u + (v - u) * i / 50 for u, v in zip(stage, finish, strict=True))
    for _ in range(10):
        yield finish


if __name__ == "__main__":
    with Path(sys.argv[1]).open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("x", "y"))
        w.writerows(motion())
