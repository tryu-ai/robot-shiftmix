# ShiftMix · Find the robot trials worth replaying

Open LeRobot evaluation folders, compare checkpoints and replay the wins that disappeared. For real-world trials, change the task mix, retry rule or time limit and see which results change. Everything runs locally.

**[Same push. Different finish?](https://tryu-ai.github.io/robot-shiftmix/sideways/)** · [Play the 2.6 s demo](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/) · [Add speed and capture time to a clip](https://tryu-ai.github.io/robot-shiftmix/minute/) · [Open my evaluation](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/#mine) · [Try the task mixer](https://tryu-ai.github.io/robot-shiftmix/#en) · [中文说明](README.zh.md)

[![Stop on the last target. The same distance in two directions gives 87 passes and zero.](sideways/cover.png)](https://tryu-ai.github.io/robot-shiftmix/sideways/)

## Start with the decision

| Question | Open | What we checked |
|---|---|---|
| Does a recorded push survive a shift? | [Move the T](https://tryu-ai.github.io/robot-shiftmix/sideways/) · [One more step?](https://tryu-ai.github.io/robot-shiftmix/sideways/#v2=10,-10,10,10,50,95,71,1,0) | At A the count goes from 87 to 98 with one more step. [Test your own path](sideways/README.md) · [Offline kit](https://tryu-ai.github.io/robot-shiftmix/sideways/classroom.zip) |
| What fits in one minute? | [Label an MP4](https://tryu-ai.github.io/robot-shiftmix/minute/) · [Change the cutoff](https://tryu-ai.github.io/robot-shiftmix/minute/#study) | The same 869 successful trials give 869 within 60 seconds by nominal playback, 207 by capture span and 89 by logged interval. [Reproduce](minute/study/README.md) · [CLI](minute/README.md) |
| Which clips do I need? | [Replay](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/) · [Collect selected videos](starts/pairs/replay/README.md) | Ten references called `eval_episode_1.mp4` split four passes and six misses across task folders. [Playback check and data](starts/pairs/replay/study/README.md) |
| Where did the gains come from? | [Compare reports](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#mine) · [CLI](starts/pairs/README.md) | Two public reports improved from 73 to 82 wins in 100 attempts. On shared keys, 22 trials improved and 13 regressed. [Recount and 400 resets](starts/pairs/study/README.md) |
| Did the scene change? | [Compare images](https://tryu-ai.github.io/robot-shiftmix/starts/#png) · [Python kit](starts/README.md) | In 80 pairs of LIBERO-PRO starts, 37 matched on settled state bytes. Of those 37, the main camera image changed in 33. [Method](starts/study/README.md) |
| Would I accept one good attempt? | [Inspect 188 trials](https://tryu-ai.github.io/robot-shiftmix/tries/#all) · [Separate handoffs](https://tryu-ai.github.io/robot-shiftmix/tries/#flow) | Two teams cleared 8 of 11 courses at least once. Requiring all three records to show success leaves 6 and 8. [Study](tries/study/README.md) · [RoboBuilder](tries/NOTICE) |
| Did each job finish in time? | [Compare clocks](https://tryu-ai.github.io/robot-shiftmix/clock/) | Both assembly samples finished 5 of 5. The leader at ten minutes changes with the event used for completion. [Evidence](clock/study/README.md) · [Agent as Policy](clock/NOTICE) |
| Does a 10% gain meet the requirement? | [Audit a CSV](https://tryu-ai.github.io/robot-shiftmix/audit/#en) | Seven of 42 directed comparisons clear a relative 10% threshold and miss a 10-point one. [All results](audit/README.md) |

## Which policy fits the work?

The [task mixer](https://tryu-ai.github.io/robot-shiftmix/#en) starts with **3,118 real SO-101 attempts** from Armnet. Change task frequency, inspect every denominator and compare one policy family with a two-family shortlist and a human fallback. No account, backend, analytics, device connection or model download.

[Offline file](index.html) · [Sample CSV](data/armnet.csv) · [Methods and counterexample](METHOD.md)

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
