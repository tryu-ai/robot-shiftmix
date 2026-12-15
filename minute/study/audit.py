# SPDX-License-Identifier: Apache-2.0
"""Recount the three pinned public tables. Offline, no videos, no individual outputs."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean, median

import numpy as np
import pyarrow.parquet as pq

BASE = Path(__file__).resolve().parent
BUDGETS = (60, 30, 90, 120, None)
RATE = {"franka": 15, "bimanual-yam": 30, "so101": 30}
EXPECTED = {
    "franka": (10907, 5916, 4991, 4517, 4430, 1960),
    "bimanual-yam": (10535, 5372, 5163, 4249, 4289, 1997),
    "so101": (2554, 1330, 1224, 787, 840, 927),
}
COLS = """episode_index comparison_id side opponent_episode_index policy model_kind
instruction scene site evaluator_id created_at started_at ended_at frames capture_span_s
partial_success success preference result""".split()


def require(flag, msg):
    if not flag:
        raise ValueError(msg)


def stamp(s):
    if not s:
        return None
    try:
        t = datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None
    if t.tzinfo is None:
        return None
    return t.astimezone(timezone.utc)


def span(row):
    start, finish = stamp(row["started_at"]), stamp(row["ended_at"])
    if start and finish and finish > start:
        return (finish - start).total_seconds()
    return None


def pos(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def qualifies(row, cap):
    return int(row["success"] and (cap is None or row["capture_span_s"] <= cap))


def reject(v):
    if len(v) == 1:
        return "only_one_side_in_snapshot"
    if len(v) != 2 or [r["side"] for r in v] != ["A", "B"]:
        return "structure"
    a, b = v
    if any(
        x["episode_index"] != y["opponent_episode_index"] for x, y in ((a, b), (b, a))
    ):
        return "opponent"
    for k in ("comparison_id", "instruction", "scene", "site", "evaluator_id"):
        if not a[k] or a[k] != b[k]:
            return "context_" + k
    if a["policy"] == b["policy"] or not all(x["policy"] for x in v):
        return "policy"
    pref = a["preference"]
    if pref != b["preference"] or pref not in ("A", "B", "tie"):
        return "verdict"
    for x in v:
        expected = "tie" if pref == "tie" else "win" if pref == x["side"] else "loss"
        if x["result"] != expected:
            return "result"
        if type(x["success"]) is not bool:
            return "success"
        if not pos(x["capture_span_s"]):
            return "clock"
    return None


@dataclass(frozen=True)
class Pair:
    robot: str
    # x is the alphabetically first policy, independent of A/B order.
    x: dict
    y: dict

    @property
    def moment(self):
        v = [stamp(r["created_at"]) for r in (self.x, self.y)]
        return max(v) if all(v) else None

    @property
    def cluster(self):
        return self.robot, self.x["site"], self.x["evaluator_id"]

    @property
    def prompt(self):
        return " ".join(self.x["instruction"].casefold().split())

    @property
    def matchup(self):
        return self.robot, self.x["policy"], self.y["policy"]

    @property
    def pref(self):
        return {"win": 1, "loss": -1, "tie": 0}[self.x["result"]]


def read(src, folder):
    robot = src["robot"]
    p = folder / (robot + ".parquet")
    require(
        p.stat().st_size == src["bytes"]
        and sha256(p.read_bytes()).hexdigest() == src["sha256"],
        "Input digest mismatch",
    )
    t = pq.read_table(p, columns=COLS)
    rows = t.to_pylist()
    require(
        len({r["episode_index"] for r in rows}) == len(rows), "Duplicate episode index"
    )
    by = defaultdict(list)
    for r in rows:
        by[r["comparison_id"]].append(r)
    count = Counter(r["result"] for r in rows)
    actual = (
        len(rows),
        len(by),
        sum(len(v) == 2 for v in by.values()),
        count["win"],
        count["loss"],
        count["tie"],
    )
    require(actual == EXPECTED[robot], "Unexpected counts against card")
    excluded = Counter()
    pairs = []
    for v in by.values():
        v.sort(key=lambda r: r["side"])
        problem = reject(v)
        if problem:
            excluded[problem] += 1
        else:
            x, y = sorted(v, key=lambda r: r["policy"])
            pairs.append(Pair(robot, x, y))
    hist = dict(
        rows=len(rows),
        comparisons=len(by),
        complete=len(pairs),
        wins=count["win"],
        losses=count["loss"],
        ties=count["tie"],
        all_full=sum(r["success"] for r in rows),
        excluded=dict(excluded),
    )
    hist["missing_created_at"] = sum(p.moment is None for p in pairs)
    return pairs, hist


def details(ps):
    return dict(
        pairs=len(ps),
        matchups=len(set(p.matchup for p in ps)),
        sites=len(set(p.x["site"] for p in ps)),
        clusters=len(set(p.cluster for p in ps)),
        scenes=len(set(p.x["scene"] for p in ps)),
        prompts=len(set(p.prompt for p in ps)),
        policies=len({r["policy"] for p in ps for r in [p.x, p.y]}),
    )


def split(ps):
    ordered = sorted(
        [p for p in ps if p.moment], key=lambda p: (p.moment, p.x["comparison_id"])
    )
    point = len(ordered) * 2 // 3
    require(0 < point < len(ordered), "Too few pairs")
    cut = ordered[point].moment
    first = [p for p in ordered if p.moment < cut]
    second = ordered[len(first) :]
    require(
        first and max(x.moment for x in first) < min(x.moment for x in second),
        "Split failed",
    )
    old = {p.prompt for p in first}
    changes = {}
    for name, key in [
        ("matchup", lambda p: p.matchup),
        ("scene", lambda p: p.x["scene"]),
        ("prompts", lambda p: p.prompt),
        ("site", lambda p: p.x["site"]),
    ]:
        before = set(map(key, first))
        after = set(map(key, second))
        changes[name] = dict(
            later_new_groups=len(after - before),
            early_only_groups=len(before - after),
            later_pairs_in_new_groups=sum(key(p) not in before for p in second),
        )
    buckets = defaultdict(lambda: [[], []])
    for i, s in enumerate([first, second]):
        for p in s:
            buckets[p.matchup][i].append(p)
    eligible = {
        k: v for k, v in sorted(buckets.items()) if len(v[0]) >= 40 and len(v[1]) >= 20
    }
    coverage = dict(
        split_utc_day=cut.date().isoformat(),
        early=details(first),
        later=details(second),
        shift=changes,
        eligible_matchups=len(eligible),
        all_matchups=len(buckets),
        eligible_n_early=sum(len(x) for x, _ in eligible.values()),
        eligible_n_later=sum(len(y) for _, y in eligible.values()),
    )
    return eligible, old, coverage


def matrix(ps, cap):
    counts = Counter()
    for p in ps:
        a, b = qualifies(p.x, cap), qualifies(p.y, cap)
        if a == b:
            k = "both" if a else "neither"
        elif p.pref == 0:
            k = "one"
        else:
            k = "winner_only" if (a - b) * p.pref > 0 else "other_only"
        counts["tie" if p.pref == 0 else "decisive", k] += 1
    return {
        mode: {k: counts[mode, k] for k in keys}
        for mode, keys in [
            ("tie", ("neither", "one", "both")),
            ("decisive", ("neither", "winner_only", "other_only", "both")),
        ]
    }


def clocks(ps, robot):
    d = []
    for key, func in [
        ("frame_seconds", lambda r: r["frames"] / RATE[robot]),
        ("start_to_end", span),
    ]:
        rows = [r for p in ps for r in (p.x, p.y) if pos(func(r))]
        whole = [p for p in ps if pos(func(p.x)) and pos(func(p.y))]
        diff = [r["capture_span_s"] - func(r) for r in rows]

        def mismatch(r):
            return qualifies(r, 60) != int(r["success"] and func(r) <= 60)

        d.append(
            dict(
                clock=key,
                rows=len(rows),
                both_sides=len(whole),
                median_difference=round(median(diff), 6) if diff else None,
                median_abs_difference=round(median(map(abs, diff)), 6)
                if diff
                else None,
                flips=sum(mismatch(r) for r in rows),
                pairs_changed=sum(mismatch(p.x) or mismatch(p.y) for p in whole),
                capture_qualifies=sum(qualifies(r, 60) for r in rows),
                other_qualifies=sum(r["success"] and func(r) <= 60 for r in rows),
            )
        )
    return d


def sign(x):
    return int(x > 0) - int(x < 0)


def select(ps, cap):
    return sign(sum(qualifies(p.x, cap) - qualifies(p.y, cap) for p in ps))


def table(ps, cap):
    return dict(
        pairs=len(ps),
        prefer_x=sum(p.pref == 1 for p in ps),
        prefer_y=sum(p.pref == -1 for p in ps),
        ties=sum(p.pref == 0 for p in ps),
        full_x=sum(p.x["success"] for p in ps),
        full_y=sum(p.y["success"] for p in ps),
        qual_x=sum(qualifies(p.x, cap) for p in ps),
        qual_y=sum(qualifies(p.y, cap) for p in ps),
    )


@dataclass(frozen=True)
class Scored:
    pair: Pair
    unseen: bool
    H: float
    Q: float
    F: float
    R: float

    @property
    def delta(self):
        return self.Q - self.H


def rate(num, n):
    return round(100 * num / n, 6) if n else None


def average(xs):
    if not xs:
        return {"n": 0, "delta": None, "points": None}
    n = len(xs)
    summary = {"n": n}
    for m in ("H", "Q", "F", "R"):
        num = sum(getattr(x, m) for x in xs)
        summary[m] = num
        summary[m + "_per100"] = rate(num, n)
    summary["delta"] = sum(x.delta for x in xs)
    summary["points"] = rate(summary["delta"], n)
    summary["benefit"] = sum(max(x.delta, 0) for x in xs)
    summary["harm"] = sum(max(-x.delta, 0) for x in xs)
    return summary


def drop_range(by):
    if len(by) < 2:
        return None
    delta = sum(x[1] for x in by.values())
    n = sum(x[0] for x in by.values())
    out = [rate(delta - s, n - m) for m, s in by.values()]
    return [min(out), max(out)]


def grouped(xs, key):
    out = defaultdict(list)
    for x in xs:
        out[key(x)].append(x)
    return {k: (len(g), sum(v.delta for v in g)) for k, g in sorted(out.items())}


def stress(xs):
    if not xs:
        return {}
    c = grouped(xs, lambda v: v.pair.cluster)
    match = grouped(xs, lambda v: v.pair.matchup)
    robot = grouped(xs, lambda v: v.pair.robot)
    rng = np.random.default_rng(20261215)
    source = np.array(list(c.values()), dtype=np.float64)
    sums = source[rng.integers(0, len(c), size=(5000, len(c)))].sum(axis=1)
    band = (
        np.percentile(100 * sums[:, 1] / sums[:, 0], [2.5, 97.5]).round(6).tolist()
        if len(c) > 1
        else None
    )
    sites = sorted(set(x.pair.x["site"] for x in xs))
    return dict(
        clusters=len(c),
        largest_cluster=max(n for n, _ in c.values()),
        cluster_band=band,
        leave_cluster=drop_range(c),
        leave_matchup=drop_range(match),
        matchup_weighted=round(100 * mean(s / n for n, s in match.values()), 6),
        robot_weighted=round(100 * mean(s / n for n, s in robot.values()), 6),
        unseen=average([v for v in xs if v.unseen]),
        by_site={
            site: average([v for v in xs if v.pair.x["site"] == site]) for site in sites
        },
    )


def heldout(data, cap):
    matchups = []
    rows = []
    for robot in sorted(data):
        eligible, old, _ = data[robot]
        for key, (early, late) in sorted(eligible.items()):
            h = sign(sum(p.pref for p in early))
            q = select(early, cap)
            f = select(early, None)
            here = []
            for pair in late:
                a = qualifies(pair.x, cap)
                b = qualifies(pair.y, cap)

                def pick(which, a=a, b=b):
                    return ((1 + which) * a + (1 - which) * b) / 2

                here.append(
                    Scored(
                        pair, pair.prompt not in old, pick(h), pick(q), pick(f), pick(0)
                    )
                )
            rows += here
            matchups.append(
                dict(
                    robot=robot,
                    x=key[1],
                    y=key[2],
                    early=table(early, cap),
                    later=table(late, cap),
                    h=h,
                    q=q,
                    f=f,
                    score=average(here),
                )
            )
    require(rows, "No eligible matchups")
    robots = {r: average([x for x in rows if x.pair.robot == r]) for r in sorted(data)}
    choice = sorted(
        matchups,
        key=lambda d: (
            d["h"] == d["q"],
            -d["later"]["pairs"],
            d["robot"],
            d["x"],
            d["y"],
        ),
    )[0]
    return dict(
        cap=cap,
        all=average(rows),
        robots=robots,
        sensitivity=stress(rows),
        different_choices=sum(m["q"] != m["h"] for m in matchups),
        matchups=matchups,
        exhibit=[choice[k] for k in ("robot", "x", "y")],
    )


def run(folder):
    manifest = json.loads((BASE / "source.json").read_bytes())
    require(
        sha256((BASE / "plan.md").read_bytes()).hexdigest()
        == (BASE / "plan.sha256").read_text().split()[0],
        "Changed plan",
    )
    sets = {}
    audits = {}
    pairs = []
    matrices = {}
    for item in manifest["inputs"]:
        name = item["robot"]
        observations, counts = read(item, folder)
        sets[name] = split(observations)
        pairs += observations
        audits[name] = dict(
            counts=counts, coverage=sets[name][2], clocks=clocks(observations, name)
        )
        matrices[name] = dict(
            full=matrix(observations, None), minute=matrix(observations, 60)
        )
    matrices["pooled"] = dict(full=matrix(pairs, None), minute=matrix(pairs, 60))
    stats = [heldout(sets, cap) for cap in BUDGETS]
    main = stats[0]
    ci = main["sensitivity"]["cluster_band"]
    verdict = (
        main["all"]["points"] >= 2
        and ci is not None
        and ci[0] > 0
        and all(r["points"] >= 0 for r in main["robots"].values() if r["n"])
    )
    return dict(coverage=audits, matrices=matrices, results=stats, advance=verdict)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "folder",
        type=Path,
        help="Folder containing the three original robot-name.parquet files",
    )
    p.add_argument(
        "--check",
        type=Path,
        help="Require exact agreement with an existing JSON report",
    )
    args = p.parse_args()
    data = run(args.folder)
    if args.check:
        require(json.loads(args.check.read_bytes()) == data, "Recount differs")
        print("Reproduced all counts, choices and stress tests")
    else:
        print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))
