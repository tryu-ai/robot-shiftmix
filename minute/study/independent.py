# SPDX-License-Identifier: Apache-2.0
"""Second implementation. Check paired outcomes, clocks and decisions with DuckDB."""

from pathlib import Path
from hashlib import sha256
import json
import sys
import duckdb

here = Path(__file__).resolve().parent


def check(folder):
    db = duckdb.connect(":memory:")
    inputs = json.loads((here / "source.json").read_bytes())["inputs"]
    for j, it in enumerate(inputs):
        p = folder / (it["robot"] + ".parquet")
        assert sha256(p.read_bytes()).hexdigest() == it["sha256"]
        s = "SELECT ? robot, * FROM read_parquet(?)"
        db.execute(
            ("INSERT INTO source_rows " if j else "CREATE TEMP TABLE source_rows AS ")
            + s,
            [it["robot"], str(p)],
        )
    report = json.loads((here / "results.json").read_bytes())
    db.execute((here / "check.sql").read_text(encoding="utf-8"))
    assert db.execute("select count(*) from source_rows").fetchone()[0] == 23996
    assert db.execute("select count(*) from duels").fetchone()[0] == 11378
    assert (
        db.execute("select count(*) from duels where vote is null").fetchone()[0] == 0
    )
    for name, cap in [("full", 1e30), ("minute", 60)]:
        for robot, mat in report["matrices"].items():
            query = """WITH cases AS (
              SELECT vote, sx*(tx<=?)::int u, sy*(ty<=?)::int v FROM duels WHERE r=? OR ?='pooled'
            )
            SELECT countif(vote=0 and u+v=0),countif(vote=0 and u+v=1),countif(vote=0 and u+v=2),
              countif(vote<>0 and u+v=0),countif((u-v)*vote=1),countif((u-v)*vote=-1),countif(vote<>0 and u+v=2)
            FROM cases"""
            v = db.execute(query, [cap, cap, robot, robot]).fetchone()
            a = mat[name]["tie"]
            b = mat[name]["decisive"]
            assert v == (
                a["neither"],
                a["one"],
                a["both"],
                b["neither"],
                b["winner_only"],
                b["other_only"],
                b["both"],
            )
        print("Matched seven outcome cells on each robot and pooled", name)
    db.execute("""CREATE TEMP VIEW single AS
        SELECT r,sx s, tx t, fx f, epoch(stop_x-start_x) w FROM duels
        UNION ALL SELECT r,sy,ty,fy,epoch(stop_y-start_y) FROM duels""")
    for robot, check in report["coverage"].items():
        for clock in check["clocks"]:
            other = (
                "w" if clock["clock"] == "start_to_end" else "f/if(r='franka',15,30)"
            )
            c = db.execute(
                f"""WITH ticks AS (SELECT s,t,{other} AS alt FROM single WHERE r=?)
              SELECT count(*),sum(s*(t<=60)::int),sum(s*(alt<=60)::int),countif(s=1 and (t<=60)<>(alt<=60))
              FROM ticks WHERE alt>0""",
                [robot],
            ).fetchone()
            assert c == tuple(
                clock[k]
                for k in ["rows", "capture_qualifies", "other_qualifies", "flips"]
            )
    print("Matched frame and endpoint clock counts")
    for v in report["results"]:
        cap = v["cap"] or 1e30
        x = db.execute(
            "select matchups,n,different,h,q,f,coin from scores where budget=?", [cap]
        ).fetchone()
        a = v["all"]
        assert x == (
            len(v["matchups"]),
            a["n"],
            v["different_choices"],
            a["H"],
            a["Q"],
            a["F"],
            a["R"],
        )
        for m in v["matchups"]:
            k = m["early"]
            later = m["later"]
            a = db.execute(
                """select n1,n2,pref_choice,qualify_choice,full_choice,
              later_x,later_y,wins_x,wins_y,earlier_x,earlier_y
              from decisions where budget=? and r=? and x=? and y=?""",
                [cap, m["robot"], m["x"], m["y"]],
            ).fetchone()
            assert a == (
                k["pairs"],
                later["pairs"],
                m["h"],
                m["q"],
                m["f"],
                later["qual_x"],
                later["qual_y"],
                k["prefer_x"],
                k["prefer_y"],
                k["qual_x"],
                k["qual_y"],
            )
        print(v["cap"], x)
    db.close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    check(Path(sys.argv[1]))
