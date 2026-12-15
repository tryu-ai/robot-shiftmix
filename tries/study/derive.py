"""Build and cross-check the small Three Tries table. No videos or executable inputs."""

import argparse
import collections
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile

BASE = Path(__file__).resolve().parent
REV = "55b80cf4a125ba760c37f1a4894f7ce37fb64ce1"
COMMIT = "5d8ebfc07a7e99ed870d1777f53cd2ef59fec84a"
HF = "https://huggingface.co/datasets/DeCoDELab/RoboBuilder/resolve/" + REV + "/"
GH = "https://raw.githubusercontent.com/ghadinehme/RoboBuilder/" + COMMIT + "/"
DIGESTS = {
    "reference_results/results.json": "a900c42ef9422bc67857b400b3589d091b27b39bbd274bb4b1d0c443987856e7",
    "data/final_designs.parquet": "e73006fa28b7459f2f67e095b241df57a4b2583840696e628656baf3a9e14e22",
    "data/simulations.parquet": "0b2456e8e9c79ba4e608d3efdd4be48a24aeef2e34e1a222b38bd69b9708eac6",
    "data/real_videos.parquet": "acd4c6e39d355ec3bda76fd4bcb59ab2d42d0520da547ef91c15b4b872b67832",
}
AGENTS = {
    "gpt-6-astra": "GPT-6 Astra",
    "gpt-6.1-sol": "GPT-6.1 Sol",
    "opus-5.5": "Opus 5.5",
    "sonnet-5.5": "Sonnet 5.5",
}
TASKS = {"cross": "Cross", "print": "Cross+Print"}


def check(cond, why):
    if not cond:
        raise ValueError(why)


def prepare(target, fetch):
    for rel, sha in DIGESTS.items():
        p = target / rel
        if not p.is_file():
            check(fetch, "Missing " + rel + ". Supply --fetch or populate the cache.")
            prefix = HF if rel.startswith("data/") else GH
            content = subprocess.run(
                [
                    "curl",
                    "-q",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--connect-timeout",
                    "10",
                    "--max-time",
                    "80",
                    "--max-filesize",
                    "2000000",
                    prefix + rel,
                ],
                stdout=subprocess.PIPE,
                check=True,
            ).stdout
            check(
                hashlib.sha256(content).hexdigest() == sha, "Unexpected download " + rel
            )
            p.parent.mkdir(exist_ok=True, parents=True)
            with p.open("xb") as f:
                f.write(content)
        check(
            p.stat().st_size <= 2_000_000
            and hashlib.sha256(p.read_bytes()).hexdigest() == sha,
            "Changed file " + rel,
        )


def only(rows, key):
    out = {}
    for row in rows:
        k = key(row)
        check(k not in out, "Duplicate key " + str(k))
        out[k] = row
    return out


def dims(r):
    return r["agent"], r["obstacle"], r["level"]


def stage(r):
    return (*dims(r), r["task"])


def cid(r):
    return r["obstacle"] + "_" + r["level"]


def derive(target):
    import pyarrow.parquet as pq

    ref = json.loads((target / "reference_results/results.json").read_text())["agents"]

    def records(name):
        return pq.read_table(target / ("data/" + name + ".parquet")).to_pylist()

    designs = records("final_designs")
    sim = records("simulations")
    videos = records("real_videos")
    check(
        (len(designs), len(sim), len(videos)) == (296, 16850, 417),
        "Unexpected source counts",
    )
    check(AGENTS == {k: v["label"] for k, v in ref.items()}, "Unknown agent")
    passed = {}
    for a, v in ref.items():
        check(len(v["tasks"]) == 30, "Course count changed")
        for course, r in v["tasks"].items():
            obstacle, level = course.rsplit("_", 1)
            via = r["passed_with"]
            if via is not None:
                passed[(v["label"], obstacle, level)] = (TASKS[via], a)
    check(len(passed) == 86, "Accepted route count")
    runs = only(sim, lambda r: r["sim_id"])
    finals = only(
        (
            d
            for d in designs
            if d["used_in"] == "benchmark" and d["task"] in TASKS.values()
        ),
        stage,
    )
    main = [r for r in videos if r["used_in"] == "benchmark"]
    check(len(main) == 191, "Different original trial count")
    only(main, lambda r: r["video_id"])
    only(main, lambda r: r["video"])
    by_design = collections.defaultdict(list)
    for v in main:
        by_design[v["design"]].append(v)
    linked = set()
    rows = []
    level3 = []
    for key, (task, agent_key) in sorted(passed.items()):
        design = finals[(*key, task)]
        path = design["design"]
        sim_id = design["sim_id"]
        s = runs[sim_id]
        check(
            design["crossed"] is True
            and s["crossed"] is True
            and stage(s) == stage(design)
            and s["robot_id"] == design["robot_id"]
            and s["used_in"] == "benchmark",
            "Design mismatch",
        )
        trials = sorted(by_design.get(path, []), key=lambda x: x["try"])
        if design["level"] == "L3":
            check(not trials, "New level 3 evidence")
            level3.append(design["real_pass"])
            continue
        check(
            design["level"] in ("L1", "L2") and 1 <= len(trials) <= 3,
            "Unsupported cohort",
        )
        only(trials, lambda r: r["try"])
        marks = []
        for v in trials:
            check(dims(v) == key and v["paired_sim_id"] == sim_id, "Unmatched outcome")
            num = v["try"]
            check(
                type(num) is int and num >= 0 and v["verdict"] in ("pass", "fail"),
                "Unexpected trial",
            )
            stem = f"benchmark/{key[2]}/{key[1]}/{agent_key}/try_{num}"
            check(
                v["video_id"] == stem
                and v["video"] == "real/" + stem + ".mp4"
                and stem not in linked,
                "Noncanonical trace",
            )
            linked.add(stem)
            marks.append(str(num) + ("P" if v["verdict"] == "pass" else "F"))
        check(
            any(v["verdict"] == "pass" for v in trials) == design["real_pass"],
            "Summary disagreeing with trials",
        )
        rows.append(
            dict(
                agent=agent_key,
                course=cid(design),
                task=task,
                sim_id=sim_id,
                robot_id=s["robot_id"],
                records=",".join(marks),
                reported="pass" if design["real_pass"] else "fail",
            )
        )
    residual = [r for r in main if r["video_id"] not in linked]
    check(
        len(residual) == 3
        and all(
            dims(r) == ("Sonnet 5.5", "u_turn", "L1")
            and "/light/" in r["design"]
            and r["paired_sim_id"] is None
            for r in residual
        ),
        "Unexpected exclusions",
    )
    check(
        len(rows) == 67 and len(linked) == 188 and len(level3) == 19,
        "Incomplete cohort",
    )
    only(rows, lambda r: r["robot_id"])
    only(rows, lambda r: (r["course"], r["agent"]))
    check(
        collections.Counter(level3) == {None: 10, False: 5, True: 4}, "Level 3 coverage"
    )
    return sorted(rows, key=lambda r: (r["course"][-1], r["course"], r["agent"]))


def outcomes(rows):
    by_course = collections.defaultdict(list)
    for r in rows:
        by_course[r["course"]].append(r)
    check(len(by_course) == 19, "Course count")
    for name, group in by_course.items():
        cohorts = ["all"]
        if len(group) == 4:
            cohorts.append("shared")
            if all(len(r["records"].split(",")) == 3 for r in group):
                cohorts.append("complete")
                if all(
                    [s[:-1] for s in r["records"].split(",")] == ["0", "1", "2"]
                    for r in group
                ):
                    cohorts.append("consecutive_ids")
        for r in group:
            m = r["records"]
            a, b = m.count("P"), m.count("F")
            for cohort in cohorts:
                for k in (1, 2, 3):
                    state = (
                        "met"
                        if a >= k
                        else "ruled_out"
                        if a + (3 - a - b) < k
                        else "open"
                    )
                    yield cohort, AGENTS[r["agent"]], name, k, a + b, a, b, m, state


def second_route(target, rows):
    import duckdb

    db = duckdb.connect(":memory:")
    work = Path.cwd()
    try:
        os.chdir(target)
        db.execute((BASE / "recount.sql").read_text()).fetchall()
        other = db.execute(
            "SELECT cohort,agent,course,k,recorded,wins,losses,marks,state FROM policy_view"
        ).fetchall()
        check(sorted(outcomes(rows)) == sorted(other), "SQL and Python disagree")
        total = db.execute(
            "SELECT count(*),sum(recorded), sum(wins), sum(zero_pass), sum(zero_fail) FROM ledger"
        ).fetchone()
        check(total == (86, 188, 127, 42, 22), "SQL totals")
        check(
            db.execute(
                "SELECT count(*) FROM ledger WHERE recorded<>numbered OR recorded<>linked OR (level IN ('L1','L2') AND real_pass IS DISTINCT FROM (wins>0))"
            ).fetchone()
            == (0,),
            "SQL coverage",
        )
        print("DuckDB cross-check:", len(other), "cohort × threshold rows, identical")
    finally:
        db.close()
        os.chdir(work)


def files(rows):
    table = io.StringIO()
    w = csv.DictWriter(table, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    counts = collections.defaultdict(collections.Counter)
    for cohort, agent, name, k, n, a, b, m, status in outcomes(rows):
        for label in (agent, "All"):
            counts[(cohort, label, k)][status] += 1
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["cohort", "agent", "required", "met", "ruled_out", "open", "designs"])
    for (cohort, agent, k), c in sorted(counts.items()):
        w.writerow(
            [cohort, agent, k, c["met"], c["ruled_out"], c["open"], sum(c.values())]
        )
    return {"crossings.csv": table.getvalue(), "thresholds.csv": buf.getvalue()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", nargs="?", type=Path)
    cli.add_argument(
        "--fetch",
        action="store_true",
        help="Retrieve the four small, pinned files needed. Never downloads footage.",
    )
    cli.add_argument(
        "--sql",
        action="store_true",
        help="Also recompute directly from inputs with DuckDB",
    )
    cli.add_argument(
        "--out",
        type=Path,
        help="Write to a new empty directory instead of verifying the published CSVs",
    )
    args = cli.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        target = (args.cache or Path(temp)).resolve()
        prepare(target, args.fetch)
        rows = derive(target)
        if args.sql:
            second_route(target, rows)
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
        for name, data in files(rows).items():
            if args.out:
                (args.out / name).write_bytes(data.encode())
            else:
                check(
                    (BASE / name).read_text(encoding="utf-8") == data,
                    "Published output changed: " + name,
                )
            print(
                name,
                len(data.splitlines()) - 1,
                "rows",
                hashlib.sha256(data.encode()).hexdigest(),
            )


if __name__ == "__main__":
    main()
