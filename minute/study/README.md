# What fits into one minute?

[Change the cutoff](https://tryu-ai.github.io/robot-shiftmix/minute/#study/pooled/60) · [中文交互图](https://tryu-ai.github.io/robot-shiftmix/minute/zh/#study/pooled/60) · [Label a local video](../README.md)

An independent reanalysis of [RoboColosseum 25K, revision 92ce78c](https://huggingface.co/datasets/RoboColosseum/RoboColosseum-25K/tree/92ce78c1e34068547a8a7759736671081373316b), Tan Sang Nguyen et al., [RoboColosseum](https://arxiv.org/abs/2611.02497), 2026. Open track only. The authors supply human judgments, acquisition times and trial metadata. The clock comparison, retrospective selection experiment and application here are ours.

### Takeaway for readers

Say which clock you mean when sharing a demonstration. **The same 869 successful trials** give three different answers. At a limit of 60 seconds inclusive, the first column is guaranteed by the frame cap. Only the next two tell you about elapsed intervals in the source records.

| Group | Trials with all clocks | Marked successful | Within 60 s at nominal playback | Within 60 s by capture span | Within 60 s by logged endpoints |
| --- | ---: | ---: | ---: | ---: | ---: |
| Franka | 1,858 | 163 | 163 | 13 | 6 |
| Bimanual YAM | 4,525 | 590 | 590 | 175 | 69 |
| SO-101 | 1,286 | 116 | 116 | 19 | 14 |
| Total | 7,669 | 869 | **869** | **207** | **89** |

Among the 869 successes, 89 clear both elapsed-time limits, 118 clear only the capture limit, none clear only the logged limit and 662 clear neither. Median durations are 26.67, 79.54 and 92.96 seconds, respectively, in the order of the last three columns. These are separate medians of the same rows.

- **Playback** is the frame count divided by the documented rate, 15 fps on Franka and 30 fps elsewhere. At most 800 frames appear per trial. This is a nominal duration, computed without downloading videos.
- **Capture span** uses the released `capture_span_s` from first to last sample. In 773 of the 869 successes, at least one interval between samples exceeded one second. In 543, those intervals together exceeded half the full span. A gap counts in full when it is strictly longer than one second. It tells us nothing about motion, decisions or the cause of the gap.
- **Logged interval** is `ended_at` minus `started_at` with positive duration required. These fields appear from November 3, 2026 according to the dataset card, so this selection favors later trials. We require both endpoints for the individual row being counted. Its comparison partner may lack them.

None of these clocks tells us when the task first succeeded. A task could be complete before recording ends. These counts cannot establish production throughput, editing intent or the speed of a particular robot.

### Population

Of 26,472 records, 2,476 belong to the separate fine-tuning track. Under the open track we check sides A and B, reciprocal episode links, common comparison, robot, instruction, site, scene and evaluator, coherent preferences and outcomes, and valid timing. There are 1,240 single rows without their counterpart in this snapshot. We exclude them from all paired counts. [Full checks](audit.py) · [Column checks](verify_frames.py)

| Robot | Open rows | Unpaired rows | Complete pairs | Successful rows in those pairs |
| --- | ---: | ---: | ---: | ---: |
| Franka | 10,907 | 925 | 4,991 | 744 |
| Bimanual YAM | 10,535 | 209 | 5,163 | 771 |
| SO-101 | 2,554 | 106 | 1,224 | 142 |
| Total | 23,996 | 1,240 | 11,378 | 1,657 |

With no endpoint requirement the paired population has 22,756 rows. Of 1,657 successes, 267 fit the 60 s capture limit. Keep this denominator separate from the three-clock chart. A check of **18,643,262 frame entries** across all 23,996 open-track trials found one row whose rounded span changed its position relative to 60 seconds. It was unsuccessful. All success counts at 60 seconds were unchanged. The slider uses the published table's precision. [Frame audit](frames.json) · [Chart data](charts.json)

## Would a different selection rule deliver more qualifying trials?

The original question was whether to choose a policy using its number of early qualifying runs or its early head-to-head votes. For this test a run qualifies if it was labeled successful and its capture span was at most 60 seconds. This definition screens for a short recorded interval, with no claim about time to first completion.

We wrote the [local plan](plan.md) after reading the public description and before fetching the episode tables. The [digest](plan.sha256) records the file version. The plan was not publicly preregistered. The three-clock chart and gap analysis are descriptive follow-ups. The date split is retrospective.

**Preference and completion measure different things.** In 9,078 comparisons with a winner, the preferred side alone completed the task 1,469 times, the other side alone once, both 28 times, and neither 7,580 times. In 2,300 preference ties, both completed it 63 times, one side 5 times and neither 2,232 times. The evaluator provided both judgments. Preference can still distinguish partial progress. No video was independently rescored.

**Method.** Within each robot, order pairs by the later creation timestamp. Split near two thirds, moving the whole boundary time to the later set. For each robot and unordered pair of policies with at least 40 earlier and 20 later comparisons, pick one policy from the earlier records. H uses more preference votes with half a vote for ties. Q uses more qualifying records. Evaluate the chosen side on the same later pairs. An early tie between policies uses an equal mixture, so the expected counts can be fractional.

Twenty matchups survived, with 1,489 later Franka pairs and 477 Bimanual YAM pairs. SO-101 had no eligible matchup. At 60 seconds, H and Q made the same clear choice in 5, switched sides in 6 and had a tied choice in 9. Seven of the ties had zero early qualifiers on both sides. The planned example with the largest later sample among differing choices had 73 to 29 early votes plus 50 ties and zero early qualifiers. Neither side qualified in its 290 later comparisons.

| Capture cutoff used for selection and scoring | H, expected count | Q, expected count | Q minus H per 100 later pairs |
| --- | ---: | ---: | ---: |
| 30 s | 3 | 2 | −0.051 |
| **60 s, primary** | **13** | **14** | **+0.051** |
| 90 s | 118 | 146 | +1.424 |
| 120 s | 118 | 148 | +1.526 |
| Success alone | 173 | 176 | +0.153 |

**The planned threshold was missed.** One additional expected record among 1,966 pairs falls short of two per 100. A 5,000-draw percentile interval resampling 23 (robot, site, evaluator) clusters with early choices fixed spans −0.607 to +0.440 per 100. One cluster covers 978 pairs. Leaving one cluster out can reverse the sign. On 1,623 later pairs with prompts unseen earlier on that robot, H scored 11 and Q 10.5. The 60-second 50/50 baseline scored 10.5 over all 1,966 pairs. Dependence, changes in tasks and sites, and sparse successes limit extrapolation. The result does not justify changing the selection rule. [All thresholds, matchups and stress tests](results.json)

## Reproduce

Run from `minute/study/`. The checked environment used Python 3.14 with the pinned dependencies. Use a new data path outside the checkout. Keep assertions enabled for the independent SQL check. The data goes to your chosen local folder. Do not publish raw rows, evaluator identifiers or free-text inputs.

```sh
python -m pip install -r requirements.txt
data=$(mktemp -d)
python -I fetch.py "$data"
python -I audit.py "$data" --check results.json
python -I independent.py "$data"
python -I charts.py "$data" --check charts.json
python -I recount.py "$data"
```

The three episode tables total 4,500,112 bytes. [source.json](source.json) pins the release and SHA-256 digests. `audit.py` checks pairing, exclusions and the selection analysis. `independent.py` and `recount.py` use a second implementation in [DuckDB SQL](check.sql). `charts.py` uses the prepared [frame audit](frames.json) for gap counts. For an independent reconstruction of those counts, continue below.

```sh
python -I fetch.py "$data" --frames
python -I verify_frames.py "$data" "$data/timing" --column-only --check frames.json
python -I recount.py "$data" --frames "$data/timing"
python -I ../tests/public.py "$data/timing"
```

The optional check requests 156,922,551 bytes across 24 files, using HTTPS byte ranges for timing columns and Parquet footers. [frame-parts.json](frame-parts.json) gives offsets and digests. Re-running the fetch reuses verified complete downloads. The files under `timing/` are **sparse partial files**. Their apparent size is about 1.57 GB. Only use the four specified columns. If your network cannot serve ranges, supply the complete pinned frame Parquet files under their original paths starting at `open-track/` and omit `--column-only`. The final test also needs Node.js. It compares Python and JavaScript SRT output hashes on every open-track episode. No robot videos, instructions or action trajectories are distributed here.

[Dataset card](https://huggingface.co/datasets/RoboColosseum/RoboColosseum-25K/blob/92ce78c1e34068547a8a7759736671081373316b/README.md) · [Source credits and licenses](../NOTICE) · [Return to the editor](../README.md)
