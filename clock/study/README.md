# Audit of three recorded boundaries

[Interactive results](https://tryu-ai.github.io/robot-shiftmix/clock/) · [How to run it on a CSV](../README.md) · [中文](../README.zh.md)

**A question for an acceptance test**. What share of planned trials eventually received a successful label and reached a named event by a deadline? These are retrospective counts. Success can be adjudicated after the deadline. A report is a record of an agent's activity, with no guarantee of physical completion or successful verification at that point.

## Evidence and scope

- Jia, Lin, Zhang, Zhang and Jiang, [Agent as Policy for Robotic Manipulation](https://arxiv.org/abs/2609.12541) (2026). See the [authors' results](https://agent-as-policy-2026.github.io/results.html).
- Pinned [dataset](https://huggingface.co/datasets/Agent-as-Policy/agent-as-policy/tree/bc7cd0c957528eae309e724970c758906ba54d5e), [membership definitions](https://huggingface.co/datasets/Agent-as-Policy/agent-as-policy/blob/bc7cd0c957528eae309e724970c758906ba54d5e/docs/DETAILS.md) and [label sources](https://huggingface.co/datasets/Agent-as-Policy/agent-as-policy/blob/bc7cd0c957528eae309e724970c758906ba54d5e/docs/LABELS.md).
- Pinned [Table 2 timing data](https://github.com/agent-as-policy-2026/agent-as-policy/blob/ec6cba9de4de24060ad9bb10e89e666da6fd8b06/agp/paper_runs/table2_metrics.csv), [boundary logic](https://github.com/agent-as-policy-2026/agent-as-policy/blob/ec6cba9de4de24060ad9bb10e89e666da6fd8b06/agp/tools/paper_table2_metrics.py#L147-L156), [description of the human review and of the additional runs](https://github.com/agent-as-policy-2026/agent-as-policy/blob/ec6cba9de4de24060ad9bb10e89e666da6fd8b06/agp/paper_runs/RELEASED_EXPERIMENTS.md). The authors distinguish their paper tables, a larger snapshot and the run logs. Their counts differ by design.

The [local design note](design.md) preceded reading individual duration and report values. The public medians, rates, experiment assignments and outcomes were already available. It proposed five session cutoffs. Matching the two report boundaries, searching all whole seconds and selecting a pair for the illustration were later exploratory choices. The [extension note](extension-plan.md) records what was known before reading extra durations. Neither note was registered with an external service. Hash files check for edits, not dates. No new robot or model runs were conducted.

## Audit trail

1. Check source lengths and SHA-256 digests in [sources.json](sources.json). Match all 117 Parquet trial keys to experiment membership. Verify every final label, the elapsed time against the two session timestamps, all 18 dataset-card counts, success totals and median session lengths. There are 70 main-task sessions, 37 model-comparison sessions on two-pair assembly and 10 experience trials. Three sessions were marked timed out. None were marked aborted.
2. [sessions.csv](sessions.csv) keeps one row per released trial. The `trial` column is a one-based position within its cell after sorting by the original trial code. It need not equal the source code. The 117 label sources are 57 `paper_code`, 26 `astra_self`, 15 `results_csv`, 10 `operator_review`, 6 `claude_review` and 3 `timed_out`. These are counts in the selected dataset, not the larger snapshot. We do not present all labels as human reviews.
3. Link the metrics table by session key and verify batch, trial, model, effort and final outcome. Each of 30 records in [reports.csv](reports.csv) comes from the `paper_code` subset, which the authors describe as human-adjudicated. No new review of images or videos was performed.
4. The script filters report writes using the last motion it identifies. We take `first_report_s` and `report_start_s` as the first and last eligible report boundaries. Codex uses creation time with a logged-event fallback. Opus uses the start of the turn containing the write. The published script can fall back to trace end. In all 30 matches, report boundaries precede trace end and at least one write is present. The `writes` field counts **all** writes, including any outside that filter.
5. Subtract the dataset session start from both report boundaries and trace end. Keep integer microseconds for arithmetic, with the precision of the recorded sources. Session endpoints are recorded in integer seconds. Precision of the representation does not imply physical subsecond accuracy. A cutoff `d` is inclusive. The table button uses the ceiling of each elapsed time. No observed event is moved earlier.

## Results

[All 18 cells at five session limits](counts.csv) · [All 15 pair comparisons at three boundary conventions](sweep.json) · [Application inputs](../comparison.csv)

| Cell and reasoning setting | Released | Final successes | First by 600 s | Last by 600 s | End by 600 s |
|---|---:|---:|---:|---:|---:|
| C1 · GPT-6 Astra high | 5 | 5 | 5 | 4 | 3 |
| C2 · GPT-6 Astra medium | 5 | 5 | 4 | 4 | 4 |
| C3 · GPT-6 Astra low | 5 | 5 | 3 | 3 | 3 |
| C4 · GPT-5.6 Sol high | 5 | 5 | 1 | 1 | 1 |
| C5 · Claude Opus 5 high | 5 | 5 | 0 | 0 | 0 |
| C6 · Claude Fable 5.1 high | 4 | 3–4 | 0–4 | 0–4 | 0–1 |
| C7 · GPT-5.6 Terra high | 5 | 1 | 0 | 0 | 0 |
| C8 · GPT-5.6 Luna high | 3 | 0–2 | 0–2 | 0–2 | 0–2 |

The four outcome columns are out of five **planned** slots. Event counts require final success. Missing C6 and C8 records appear as one and two unknown placeholders in the app. Those cells lack matched report rows. Lower bounds count definite hits. Upper bounds also include unresolved slots without imputing from other clocks or a published aggregate score. A final failure or a known late event cannot count. These are deliberately conservative, clock-by-clock bounds, never confidence intervals. [counts.csv](counts.csv) uses released rows only, with no placeholders.

The Python sweep checks every integer from zero to the longer group's last session. Beyond it, no status can change in these complete cells. The JavaScript implementation uses sorted transition seconds and compares proportions by cross multiplication. A reversal needs strict opposite directions on two clocks at the **same** deadline. A tie alone does not qualify.

| Convention | C1 vs C2 | C1 vs C3 | Other 13 pairs |
|---|---|---|---|
| Same session origin for all three events | 591–614 s | 582–588 s | None |
| Reports from the source task origin, session duration unchanged | 591–614 s | 581–588 s | None |
| Same origin, trace end in place of session end | 591–611 s | None | None |

The task origin is 0 to 2.630 seconds after recorded session start. All ranges include their endpoints. C1 trial 2 reaches the first report at 590.938920 seconds, the last at 637.377159, and session end at 660. C1 trial 4 reaches both report boundaries at 581.236390 and ends at 615. At 600 seconds these two rows explain the three C1 counts. The illustration is sensitive to boundary choice. It does not contradict the paper's time metric.

## Arm mix

[Category example](../arm-example.csv) · [Exact fractions, six supported comparisons and all deletions](arms.json)

The published 600-second C1 and C2 counts at session end imply 3/5 vs 4/5. On the left arm they give 2/2 vs 4/4. On the right arm they give 1/3 vs 0/1. Applying half the weight to each arm gives (1 + 1/3)/2 vs (1 + 0)/2. The order changes because the observed category frequencies differ. This does not identify an arm effect.

Only C1, C2, C3 and C5 contain both arms and matched reports. At 600 seconds, among the six pairs made from those four cells, one comparison reverses order with equal arm weights, one tie becomes strict, one strict ordering becomes a tie, and three stay unchanged. No missing arm is assigned a rate. The app treats an absent category differently from a present row with an unknown outcome.

Remove one of the ten original C1/C2 trials at a time. C2 remains ahead by pooled session rate in all ten deletions. With equal arm weights C1 is ahead in eight, one ties, and one has no support in a required cell. Removing C2's sole right-arm row is enough to make that comparison unavailable. These deletions are dependent sensitivity checks.

## Extra

The authors list additional high, medium and low runs in six [AgP result files](extra-sources.json) at the same revision. The check matches all fifteen Astra paper rows and keeps the fifteen other runs separate. It does not transfer the original human success labels to the additional rows, assume success from self-reports or recompute report times that are absent. **The entries below count session endings alone, whatever the outcome.** Each block of five is ordered by the authors' trial code in [session-extension.csv](session-extension.csv).

| Setting and set | Rows | 5 min | 10 min | 15 min | 20 min | 30 min | Equal arms at 10 min |
|---|---:|---:|---:|---:|---:|---:|---:|
| High · table | 5 | 0 | 3 | 5 | 5 | 5 | 2/3 |
| High · extra | 5 | 0 | 1 | 3 | 4 | 5 | 1/6 |
| High · all | 10 | 0 | 4 | 8 | 9 | 10 | 2/5 |
| Medium · table | 5 | 0 | 4 | 4 | 5 | 5 | 1/2 |
| Medium · extra | 5 | 0 | 1 | 3 | 4 | 5 | Missing left |
| Medium · all | 10 | 0 | 5 | 7 | 9 | 10 | 7/12 |
| Low · table | 5 | 0 | 3 | 4 | 5 | 5 | 1/2 |
| Low · extra | 5 | 0 | 4 | 4 | 4 | 5 | Missing right |
| Low · all | 10 | 0 | 7 | 8 | 9 | 10 | 7/16 |

For high and medium the direction change disappears in this broader, end-only check. A single extra medium session ends at 601 seconds. Small samples, different arms, run conditions, backend event definitions, and the lack of a comparable success review all limit generalization. A short failure can also end early. The counts do not measure factory throughput, cost, intervention-free operation or a causal model effect.

## Replay

Run these from the `clock` directory. The first four checks are offline with Python 3.10+ and Node 20+. Keep Python assertions enabled.

```sh
python3 -I study/audit.py
python3 -I study/extension.py
python3 -I build.py --check
node --test tests/check.cjs
```

For an optional source replay use a trusted environment with PyArrow installed. The public commands contact Hugging Face and GitHub. The first reads about 248 MB. The second verifies the six additional result files and the shared reference table. No downloaded code is run. Do not put raw source files in a public project.

```sh
python3 -I study/replay.py --public
python3 -I study/extension.py --public
```

For the first command, `--cache DIRECTORY` in place of `--public` uses trusted copies at paths listed in [sources.json](sources.json). `--out NEW_DIRECTORY` writes the three small derived tables instead of comparing them. Run `study/audit.py --write` and `study/extension.py --write` only to intentionally regenerate reviewed local artifacts. The six extra files can be replayed into their small derived table with `study/extension.py --public --write`.

Adapted from Agent as Policy (Jia et al., 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) and AgP (Apache-2.0). See [NOTICE](../NOTICE) for modifications, copies and attribution.
