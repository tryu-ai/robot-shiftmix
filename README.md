# ShiftMix · Which robot policy fits the work?

**[Try the task mixer ↗](https://tryu-ai.github.io/robot-shiftmix/#en)** · [中文体验](https://tryu-ai.github.io/robot-shiftmix/#zh)

**[Up nine. Lost thirteen.](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/)** Two public LeRobot reports go from 73 to 82 successes out of 100. On matching task, seed and episode index, 22 trials improved and 13 went the other way. [Compare your own eval_info.json files](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#mine), [test a different key](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#tie) or [use the CLI](starts/pairs/README.md). [Reports and 400 resets](starts/pairs/study/README.md)

**[Same seed, same state, different scene?](https://tryu-ai.github.io/robot-shiftmix/starts/)** In 80 paired LIBERO-PRO starts, 37 matched on settled state bytes. The main camera changed in 33 of those 37. [Compare two PNGs](https://tryu-ai.github.io/robot-shiftmix/starts/#png), [reconcile two logs with a plan](https://tryu-ai.github.io/robot-shiftmix/starts/#logs) or [try the Python kit](starts/README.md) before loading a policy. [Evidence and limits](starts/study/README.md)

**[Would one win be enough?](https://tryu-ai.github.io/robot-shiftmix/tries/)** Two robot designers each cleared 8 of the same 11 courses. Requiring all three records to show success leaves 6 and 8. Inspect [188 real trials](https://tryu-ai.github.io/robot-shiftmix/tries/#all), check your own table, or separate [first successes from handoffs](https://tryu-ai.github.io/robot-shiftmix/tries/#flow). [Cohorts and limits](tries/study/README.md) · [RoboBuilder credit](tries/NOTICE)

**[Both went 5 for 5. Within ten minutes?](https://tryu-ai.github.io/robot-shiftmix/clock/)** In two published assembly samples, A leads by first report, they tie by last report and B leads at session end. Find the two trials behind the change, examine the [arm mix](https://tryu-ai.github.io/robot-shiftmix/clock/#mix), or test your CSV offline. [Replay and counterexample](clock/study/README.md) · [Agent as Policy data credits](clock/NOTICE)

Choose tasks. Change their frequency. Inspect every denominator. Compare one policy family with a two-family shortlist and a human fallback scenario. The demo uses **3,118 real SO-101 policy attempts** from Armnet. No account, backend, analytics, device connection or model download.

**[Did it improve by 10%?](https://tryu-ai.github.io/robot-shiftmix/audit/#en)** Seven of 42 directed comparisons clear a 10% relative requirement and miss a 10-point one. Compare both units, check task weights and flag unresolved counts in a local CSV. [All outcomes and methods](audit/README.md)

[中文说明](README.zh.md) · [Open the single file](index.html) · [Sample CSV](data/armnet.csv) · [Methods and counterexample](METHOD.md)

![Equal task mix in ShiftMix](preview.png)

## Try a reversal in 30 seconds

Save [index.html](index.html) and open it locally. On GitHub use the file's **Download raw file** icon. Add `#en` or `#zh` to pin the language. The browser picks the initial language otherwise.

1. Under the default equal mix, π0.5 has the highest observed clean rate, **47.7%**. Diffusion Policy has **26.7%**.
2. Select **Lamp door**. Diffusion Policy has **22/30**, π0.5 has **7/30**. Select **Pass cube**. The same two families have **4/30** and **25/29** respectively.
3. Switch to **Clip cable**. No family recorded a clean success in **270** attempts. A leaderboard alone cannot resolve that problem.
4. Reset to **All 12**. The best observed pair combines π0.5 and Diffusion Policy. The second leads on two tasks. Expand the split check to see why picking from observed maxima can overstate the gain.

These are different tasks, sessions and task-specific checkpoints. The examples are descriptive, not deployment recommendations. This independent tool is unaffiliated with the model or benchmark authors.

## Work with local trial summaries

Click **Import data**. Prepare one row for each task × policy. Exclude demonstrations. Use UTF-8 and the exact six-column header.

```csv
task,policy,clean,partial,failed,total_seconds
Box,A,14,1,5,630
Box,B,18,0,2,820
```

- Counts are mutually exclusive. `partial` means the goal was reached with a poor finish, not an arbitrary percent progress. Strict scoring includes only clean completions.
- `total_seconds` is a positive sum over all attempts in that row, including failures and excluding resets and human recovery. Use consistent timing rules. If timings are unavailable, do not fabricate them.
- Task and policy labels are plain text up to 48 characters. Do not include quotes, commas, control characters, HTML delimiters or spreadsheet formulas. Use up to 32 tasks and 2–16 policies, with at least one trial in every cell. File size limit 350 KB. Missing trials are not zero successes.
- The optional calculator uses hypothetical rates in one currency. Enter local assumptions. It does not calculate full ROI or approve a deployment. Imported data stays in page memory. The text export contains your labels and aggregate results. Keep confidential exports local.

## Reproduce

Opening the app only requires a modern browser. Rebuilding it uses Python 3.11 or later. For tests, see [METHOD.md](METHOD.md). To report integration pain, describe only the decision and data fields that would have helped. Please do not post private logs, images, client names or identifiers.

## Source credit

Praveen Selvaraj, Lorenzo Uttini and Ville Kuosmanen, [Rollout then Recycle](https://arxiv.org/abs/2611.03168). [ArmnetBench collection](https://huggingface.co/collections/armnet/armnetbench-v01), pooled labels and durations only. Separate simulation checks from Zheng Zhang et al., [WorldFailBench](https://huggingface.co/datasets/ACERobotics/WorldFailBench). The source data cards mark Apache 2.0. This repository includes modified, aggregated results, no source trajectories or weights. [License](LICENSE) · [Attribution](NOTICE).

## Feedback

If a decision is hard to represent, share a tiny invented task mix with success counts and totals. Never publish customer, site or robot logs. [Project issues](https://github.com/tryu-ai/robot-shiftmix/issues)
