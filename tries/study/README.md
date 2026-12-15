# Can three records support a stricter acceptance rule?

[Open the comparison](https://tryu-ai.github.io/robot-shiftmix/tries/) · [中文](../README.zh.md) · [Source credit and changes](../NOTICE) · [Designs](crossings.csv) · [All thresholds](thresholds.csv)

This is a secondary measurement on the recorded outcomes of Ghadi Nehme, Dahyun Nam, Akshay Govind Srinivasan and Faez Ahmed, [RoboBuilder](https://arxiv.org/html/2611.23855v1), 2026. The authors score real crossing success as at least one crossing in up to three tries. Their original verdict remains unchanged. Our question is what evidence the existing records provide if a reviewer wants more than one success.

## Two ways to count the same evidence

For each included design, let `p` count observed passes, `f` observed failures and `u = 3 − p − f` all unknown outcomes and empty slots. With a minimum of `k` wins in three records, classify the design as met if `p ≥ k`, ruled out if `p + u < k`, and open otherwise. This is a finite logical bound. No estimated pass probability, independence assumption, retry policy or extrapolation to a future run is needed. An empty slot could correspond to a test that never happened.

| Requirement | Already met | Ruled out | Open | Denominator |
| --- | ---: | ---: | ---: | ---: |
| Authors’ one actual crossing | 49 | 18 | 0 | 67 |
| One in three slots | 49 | 16 | 2 | 67 |
| Two in three slots | 41 | 21 | 5 | 67 |
| Three in three slots | 37 | 24 | 6 | 67 |

Two designs have two observed failures and no third record. They did not cross in the published trials. A hypothetical third slot could still change the one-of-three bound. Within the 49 designs with a crossing, 37 have three passes, six have a known failure, and six have only passes but ten empty slots between them. The last two groups merit different follow-up. Inspect known misses or locate existing records before deciding to rerun. A fresh attempt cannot replace an observed failure in the original set.

## How to reproduce

The included CSVs need no downloads. For a full check, use Python 3.14, PyArrow 26.0.1, DuckDB 2.0.1 and curl. Run these commands from this directory in an environment with those packages.

```sh
python3 derive.py --fetch --sql
```

This fetches only four small inputs into a temporary directory, pins revisions and verifies SHA-256 before parsing. The four inputs are treated as data. No upstream program is downloaded. To repeat offline, pass a directory once and keep it. To write newly derived CSVs, add `--out` and a directory name that does not already exist.

```sh
python3 derive.py ./source-cache --fetch --sql
python3 derive.py ./source-cache --sql
python3 derive.py ./source-cache --out ./derived
```

[derive.py](derive.py) uses PyArrow and dictionary joins. [recount.sql](recount.sql) starts independently from the original JSON and three Parquets. The program checks every agent, course, threshold, record label, mark and state across all four scopes. All 597 comparisons agreed on the pinned data. Overlapping scopes and threshold settings reuse records, so this is a consistency check, not 597 experiments.

1. Start with the [official accepted routes](https://github.com/ghadinehme/RoboBuilder/blob/5d8ebfc07a7e99ed870d1777f53cd2ef59fec84a/reference_results/results.json). There are 4 agents × 10 obstacles × 3 levels. The `passed_with` field selects 77 Cross, 9 Cross+Print and 34 unaccepted assignments. A simulation’s `crossed` flag alone does not reconstruct this choice.
2. Join [the pinned data](https://huggingface.co/datasets/DeCoDELab/RoboBuilder/tree/55b80cf4a125ba760c37f1a4894f7ce37fb64ce1/data) on the agent, obstacle, level and selected task. Check simulation and robot IDs, task, course and reported success against `simulations`. Use only `used_in=benchmark`. The release includes 16,427 benchmark simulations and 423 later simulations. The total of 16,850 cannot be used as the denominator for physical trials.
3. Among 417 rows in `real_videos`, 115 are tagged round1, 69 all_in_one, 42 hardware_loop and 191 benchmark. Match using the accepted design path, agent, obstacle, level and paired simulation. Three unpaired Sonnet U-turn L1 rows point to a Light design outside the reference route. Do not relabel these. The remaining 188 match 67 distinct designs at levels 1 and 2. Video identifiers and paths are unique, with one to three records per design. The source paper’s broader clip total is not a count of measurement rows in this release. We do not attribute that difference to any particular cause.
4. The 19 level-3 qualifying designs lack an equivalent trial-level match. Their `real_pass` fields have four true, five false and ten null values in this revision. Table 23 in the paper reports eight crossings for that level. Keep its aggregate separate. Never treat these nulls as failures or invent individual outcomes.
5. Reproduce Table 23 for L1 and L2. L1 has 30/39 designs and 77/112 actual trials. L2 has 19/28 designs and 50/76 actual trials. Together 49/67 designs and 127/188 trials had a crossing. The same 188 records can be summarized as 58 groups of three, five groups of two and four groups of one. Counts of tests and designs answer different questions.

## Course selection and sensitivity

The opening comparison was selected **after seeing the results**. It is a teaching example, not a preselected contest. The complete [threshold grid](thresholds.csv) includes the four agents and a total. Each design counts once, regardless of how many trials were recorded.

| Scope | Courses | Agent–course pairs | Astra ≥1 → 3 | Sol ≥1 → 3 |
| --- | ---: | ---: | ---: | ---: |
| All 4 agents have 3 records | 11 | 44 | 8 → 6 | 8 → 8 |
| All 4 agents have IDs 0, 1, 2 | 9 | 36 | 7 → 6 | 7 → 7 |
| All 4 agents have a qualifying design | 13 | 52 | 10 → 6, 2 open | 10 → 9, 1 open |

The two changed Astra cases in the first row are Bumps L1 and Steps L1. Both have two misses and one pass. The two agents pass different courses even at the one-win threshold. Limiting the comparison to shared or complete courses conditions on earlier success and availability. It may disproportionately retain easier tasks. Models, harnesses and underlying physical builds differ. Samples per build are tiny. No population ranking, model-only effect or causal effect of a retry follows.

## A check that changed the question

The [initial local plan](protocol.md) asked first about the first attempt and incremental retries. It was written after reading the paper and metadata, before calculating the row-level comparison. Its [local hash](protocol.sha256) is an integrity record, not a public timestamp. Some groups have IDs 2, 3 and 5 or 0, 2 and 3. No documented ordering of all executions can be recovered from those IDs. File number zero is present for 64 designs, with 42 passes and 22 failures. Three lack that number. Counting those 42 as first-try passes would require more evidence. The interface therefore uses **unordered** recorded outcomes. The separate ordered job example is fictional. It is never inferred from RoboBuilder files.

A spreadsheet cross-check is enough for a small, clean table. Group by design and count known passes and failures. For a threshold in E1, pass count B2 and failure count C2, try `=IF(B2>=$E$1,"met",IF(3-C2<$E$1,"ruled_out","open"))`. Confirm there are no duplicate attempts or more than three rows per design first. The tool adds those validations, per-case evidence links, a check on planned totals, and separate rules for ordered handoffs.

## Reading the files

- `crossings.csv` preserves the agent key, course, accepted route, simulation and robot identifiers and marks such as `0F,2F,3P`. Numbers are original record IDs, P is a crossing and F a miss. `reported` preserves the result of the original real trials. Click a tile in the app to see each source link.
- `thresholds.csv` has one row per scope, agent or total and threshold. `met + ruled_out + open = designs`. The `all` scope is agent-specific and has different course coverage. All four agents contribute to the three shared scopes.
- [Data license and attribution](../NOTICE). Code is under the repository license. No inference service or trackers are used.
