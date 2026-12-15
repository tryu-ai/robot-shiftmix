# SPDX-License-Identifier: Apache-2.0
"""Separate SQL implementation of the timing counters and the optional frame audit."""

import argparse
import json
from pathlib import Path
import duckdb

HERE = Path(__file__).resolve().parent


def same(a, b):
    if a != b:
        raise ValueError("Disagreement in independent recount")


def check(folder, frames):
    db = duckdb.connect(":memory:", config={"threads": "3"})
    sets = json.loads((HERE / "source.json").read_bytes())["inputs"]
    for j, it in enumerate(sets):
        db.execute(
            ("insert into source_rows " if j else "create table source_rows as ")
            + "select ? robot,* from read_parquet(?)",
            [it["robot"], str(folder / (it["robot"] + ".parquet"))],
        )
    db.execute((HERE / "check.sql").read_text(encoding="utf-8"))
    db.execute("""create temp view runs as
       select a.robot r, a.episode_index id, a.success done,
              a.frames::double/if(a.robot='franka',15,30) movie, a.capture_span_s c,
              epoch(a.ended_at::timestamptz-a.started_at::timestamptz) w,
              d.r is not null paired
       from source_rows a left join duels d on a.comparison_id=d.cid and a.robot=d.r""")
    charts = json.loads((HERE / "charts.json").read_bytes())["clocks"]
    for name, c in charts.items():
        actual = db.execute(
            """select count(*),countif(paired),countif(paired and done),
             countif(paired and w>0),countif(paired and w>0 and done),
             countif(paired and done and movie<=60),countif(paired and done and c<=60)
             from runs where r=? or ?='pooled'""",
            [name, name],
        ).fetchone()
        same(
            actual,
            tuple(c[k] for k in ["trials", "paired", "full", "shared", "good"])
            + tuple(c["allMinute"]),
        )
        series = db.execute(
            """select countif(movie<=i),countif(c<=i),countif(w<=i)
             from runs cross join range(181) v(i)
             where (r=? or ?='pooled') and paired and w>0 and done group by i order by i""",
            [name, name],
        ).fetchall()
        same(series, list(zip(*c["series"], strict=True)))
        print(name, "three cumulative counts at every second")
    row = db.execute("""select countif(c<=60 and w<=60), countif(c<=60 and w>60),
        countif(c>60 and w<=60), countif(c>60 and w>60),
        round(median(movie),2), round(median(c),2), round(median(w),2)
        from runs where paired and w>0 and done""").fetchone()
    same(row, (89, 118, 0, 662, 26.67, 79.54, 92.96))
    print("At 60 s, both, capture only, logged only, neither", row[:4])
    print("Median playback, capture span and logged time in seconds", row[4:])
    if not frames:
        return
    trace = json.loads((HERE / "frames.json").read_bytes())
    manifest = json.loads((HERE / "frame-parts.json").read_bytes())
    for it in sets:
        name = it["robot"]
        files = [
            str(frames / f["path"])
            for f in manifest["files"]
            if f["path"].startswith(f"open-track/{name}/data/")
        ]
        db.execute(
            """create or replace temp table spans as with timing as (
            select episode_index id,"observation.capture_timestamp" c,
                "observation.capture_timestamp"-lag("observation.capture_timestamp") over (partition by episode_index order by frame_index) diff
            from read_parquet(?)
        ) select id,max(c)-min(c) realtime,sum(if(diff>1,diff,0)) pauses,count(*) n
          from timing group by id""",
            [files],
        )
        same(
            db.execute("select sum(n) from spans").fetchone()[0], trace[name]["frames"]
        )
        for key, where in [
            ("records", "true"),
            ("matched", "paired"),
            ("shared", "paired and w>0"),
        ]:
            t = trace[name][key]
            base = f" from spans inner join runs using(id) where r=? and ({where})"
            row = db.execute(
                """select count(*),countif(done),countif(done and pauses>0),
                countif(done and pauses*2>realtime)"""
                + base,
                [name],
            ).fetchone()
            same(
                row,
                tuple(
                    t[f]
                    for f in ["n", "full", "full_any_long_gap", "full_gap_over_half"]
                ),
            )
            for threshold, expected in t["changes"].items():
                row = db.execute(
                    """select countif((c<=?)<>(realtime<=?)),
                    countif(done and c>? and realtime<=?),countif(done and c<=? and realtime>?)"""
                    + base,
                    [int(threshold)] * 6 + [name],
                ).fetchone()
                same(
                    row,
                    tuple(
                        expected[k]
                        for k in ["all_records", "successes_to_yes", "successes_to_no"]
                    ),
                )
        print(name, "matched span, gap and boundary counts")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--frames", type=Path)
    opts = p.parse_args()
    check(opts.folder, opts.frames)
