"""Recreate the table, vary the start, or replay a new series of cursor targets."""

import argparse
import csv
import json
from contextlib import closing
from pathlib import Path

import numpy as np

from source import load
from tabletop import begin, environment, xy

LIMIT = 150
ENDINGS = ("as_recorded", "one_more", "to_150")


def horizon(actions, ending):
    count = len(actions)
    if not 1 <= count <= LIMIT or ending not in ENDINGS:
        raise ValueError("Use 1–150 targets and a known ending")
    return {"as_recorded": count, "one_more": min(count + 1, LIMIT), "to_150": LIMIT}[
        ending
    ]


CENTER = (327.0, 185.0)
AX = range(-30, 31, 2)
HERE = Path(__file__).resolve().parent


def command(z, k):
    e = z["episode_ends"]
    first = 0 if k == 0 else int(e[k - 1])
    return z["action"][first : e[k]].astype(np.float64)


def read_csv(path):
    if path.stat().st_size > 2**16:
        raise ValueError("Expected a small two-column file")
    with path.open(encoding="utf-8-sig", newline="") as f:
        file = csv.reader(f, strict=True)
        if next(file, []) != ["x", "y"]:
            raise ValueError("Expected header x,y for absolute targets at 10 Hz")
        rows = list(file)
    if not 1 <= len(rows) <= LIMIT or any(len(row) != 2 for row in rows):
        raise ValueError("Use 1 to 150 rows, each with exactly two numbers")
    a = np.asarray(rows, dtype=np.float64)
    if not np.isfinite(a).all() or a.min() < 0 or a.max() > 512:
        raise ValueError("Expected finite coordinates from 0 to 512")
    return a


def trial(e, actions, delta, pusher=CENTER, save=None, watch=None, *, ending="to_150"):
    s = begin(e, pusher, shift=delta)
    if save is not None:
        save[0] = [*s, e._get_coverage()]
    if watch is not None:
        touched = []

        def collide(a, space, data):
            e._handle_collision(a, space, data)
            if {shape.body for shape in a.shapes} == {e.agent, e.block}:
                touched.append(True)

        e.collision_handeler.post_solve = collide
    best = 0.0
    route = 0
    for step in range(1, horizon(actions, ending) + 1):
        old = s
        s, _, success, _, info = e.step(actions[min(step, len(actions)) - 1])
        if watch is not None and touched and not watch:
            watch.extend([step, *old])
        overlap = float(info["coverage"])
        if not 0 <= overlap <= 1.000000001 or bool(success) != (overlap > 0.95):
            raise ValueError("Unexpected score semantics")
        best = max(best, overlap)
        if not route:
            side = (s[0] + s[1] - s[2] - s[3]) / (2.0**0.5)
            if abs(side) > 60:
                route = 1 if side > 0 else -1
        if save is not None:
            save[step] = [*s, overlap]
        if success:
            break
    return int(success), step, route, best, overlap


def grid(e, actions, k, out, save=True, *, ending="to_150"):
    paths = np.zeros((31, 31, LIMIT + 1, 6)) if save else None
    with (out / f"grid-{k}.csv").open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        extra = ending != "to_150"
        w.writerow(
            ["tape", "x", "y", "ok", "n", "side", "peak", "last"]
            + (["ending"] if extra else [])
        )
        hits = 0
        for j, y in enumerate(AX):
            for i, x in enumerate(AX):
                ref = paths[j, i] if save else None
                r = trial(e, actions, (x, y), save=ref, ending=ending)
                w.writerow([k, x, y, *r] + ([ending] if extra else []))
                hits += r[0]
    if save:
        with (out / f"grid-{k}.npy").open("xb") as f:
            np.save(f, paths, allow_pickle=False)
    return hits


def shifted(e, actions, k, out):
    with (out / f"extra-{k}.csv").open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["tape", "group", "seed", "x", "y", "ok", "n", "side", "peak", "last"]
        )
        contacts = []
        for seed in range(12001, 12129):
            pusher = xy(seed)
            delta = np.random.RandomState(seed + 10000).uniform(-15.0, 15.0, 2)
            watch = [] if k in [0, 1] else None
            w.writerow(
                [k, "home", seed, 0, 0, *trial(e, actions, (0, 0), pusher, watch=watch)]
            )
            if watch is not None:
                assert len(watch) == 6
                contacts.append([seed, *pusher, *watch])
            w.writerow([k, "move", seed, *delta, *trial(e, actions, delta, pusher)])
        if contacts:
            with (out / f"contacts-{k}.csv").open("x") as g:
                np.savetxt(
                    g,
                    contacts,
                    fmt="%.17g",
                    delimiter=",",
                    header="seed,px,py,step,pre_x,pre_y,pre_u,pre_v,pre_angle",
                    comments="",
                )
        for seed in range(15001, 15033):
            for x in (-10, 10):
                for y in (-10, 10):
                    w.writerow(
                        [k, "offset", seed, x, y, *trial(e, actions, (x, y), xy(seed))]
                    )


def five(e, actions, *, ending="to_150"):
    return [
        dict(dx=x, dy=y, passed=bool(hit), stop=n, peak=peak, last=end)
        for x, y in ((0, 0), (10, -10), (10, 10), (-10, 10), (-10, -10))
        for hit, n, _, peak, end in [trial(e, actions, (x, y), ending=ending)]
    ]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument(
        "--inputs", type=Path, help="Pinned dataset directory from source.py"
    )
    src.add_argument(
        "--csv", type=Path, help="Your own absolute PushT mouse targets, x,y"
    )
    p.add_argument(
        "--out", type=Path, help="New results directory (needed for --grid or --random)"
    )
    p.add_argument("--tape", type=int, default=0, help="First recording, inclusive")
    p.add_argument("--stop", type=int, help="Exclusive end, default one recording")
    p.add_argument("--stride", type=int, default=1)
    p.add_argument("--grid", action="store_true", help="Run all 961 locations")
    p.add_argument(
        "--random",
        action="store_true",
        help="Also run 128 random starts and 32 paired checks",
    )
    p.add_argument(
        "--save-motion", action="store_true", help="Save every step of the grid to .npy"
    )
    p.add_argument(
        "--ending",
        choices=ENDINGS,
        default="to_150",
        help="Stop after recorded targets, hold for one extra tick, or hold to step 150 (default). Every run stops when coverage first exceeds 95%%.",
    )
    a = p.parse_args()
    if (a.random or a.save_motion) and a.ending != "to_150":
        p.error(
            "Use to_150 for --random and --save-motion. The full traces support all three endings."
        )
    if (a.grid or a.random) and a.out is None:
        p.error("--out is required for the grid or random starts")
    if a.save_motion and not a.grid:
        p.error("--save-motion requires --grid")
    end = a.stop if a.stop is not None else a.tape + 1
    if not 0 <= a.tape < end <= 100 or a.stride <= 0:
        p.error("Use increasing integers, 0 <= tape < stop <= 100")
    if a.csv and (a.random or a.tape or end != 1 or a.stride != 1):
        p.error("Use --csv alone or in combination with --grid and --out")
    if a.csv:
        new = read_csv(a.csv)
    else:
        z = load(a.inputs)
    if a.out:
        a.out.mkdir(parents=True, exist_ok=True)
    with closing(environment()) as e:
        for i in range(a.tape, end, a.stride):
            k = "custom" if a.csv else i
            actions = new if a.csv else command(z, i)
            if a.grid:
                hits = grid(e, actions, k, a.out, a.save_motion, ending=a.ending)
                print(k, hits, "/ 961", a.ending, flush=True)
            if a.random:
                shifted(e, actions, k, a.out)
            if not (a.grid or a.random):
                print(
                    json.dumps(
                        {
                            "tape": k,
                            "locations": five(e, actions, ending=a.ending),
                            **({"ending": a.ending} if a.ending != "to_150" else {}),
                        },
                        allow_nan=False,
                    )
                )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable Python assertions")
    main()
