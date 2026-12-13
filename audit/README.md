# Did it improve by 10%?

[Try the comparison](https://tryu-ai.github.io/robot-shiftmix/audit/#en) · [中文复核](https://tryu-ai.github.io/robot-shiftmix/audit/#zh) · [Download locally](index.html) · [All comparisons](pairs.csv) · [Plan](plan.md)

A baseline of 72% and a new rate of 80% give **11.11% relative improvement** and **8 percentage points**. One clears a relative 10% requirement. The other falls short of an increase of 10 points. Set the rule in advance, including whether the new version must clear a separate absolute target.

From 3,118 real robot attempts we found **7 of 42** ordered comparisons that cleared one of these illustrative requirements and missed the other. The 42 comparisons use the same underlying data. None of these requirements is a benchmark standard. A difference between policy families cannot establish the benefit of an upgrade.

## Three quick checks

1. **Units.** Begin with GR00T N1.7 and π0. Equal task weights, strict success, cross-family comparison. The rates are 29.44% and 35.21%. This gives a relative increase of 19.58% and a change of 5.77 points. Minimum candidate rates are 32.39% and 39.44%, respectively. This is the first differing pair in source order.
2. **Who gets more weight?** Choose ACT → Diffusion Policy. At equal task weights, the change is 8.61 points. Pool each side's trials and it becomes 12.08 points. The second comparison can give the two families different task mixes. The ranking direction never changed for any of the 21 unordered pairs in this sample. A threshold decision still changed.
3. **Unresolved outcomes.** Choose **2 outcomes missing**. The fictional example has 79 known candidate successes in 100 attempts, with two outcomes unresolved. The rate can range from 79% to 81%. The candidate could clear the 80% floor, yet its best case cannot reach 82%. An incomplete report remains on hold. Set the expected number of tasks or a minimum number of resolved outcomes to see separate warnings.

## Use your own summary offline

Open the single [HTML file](index.html). No third-party code, account, upload or model required. Download the example from **Local CSV**. Visiting the public page makes an ordinary hosting request. Keep a separate offline copy when isolation matters. Only enter authorized, anonymous counts. The expected number of tasks has to be specified independently for local data.

```text
task,weight,base_pass,base_fail,base_unknown,new_pass,new_fail,new_unknown
1,1,36,14,0,40,10,0
2,1,36,14,0,39,9,2
```

One row per matched task. Use integer values from 0 to 1,000,000. The task code must be unique and positive. Weights must be positive, fixed across the two versions, and only enter the custom weighted score. Each arm requires a positive total on each task. Use UTF-8 with the exact header, commas, no quotes or blank cells. Limit 80 kB and 300 rows. No labels, people, robot identifiers or timestamps. The tool rejects duplicates. Counts alone cannot detect a missing task replaced by a different task. Verify identities against the original plan.

Unknown means an included trial with no resolved outcome. An invalid test outside the denominator or a trial never run is different. Do not silently remove failures or declare unknown outcomes failures. Keep excluded, out-of-scope and skipped tests in the original record with reasons. For a fixed denominator, the lower rate counts only confirmed successes and the upper rate counts all unresolved results as successes too. The per-arm minimum uses resolved outcomes only. Missing tasks, insufficient counts or any unknowns block a complete count verdict. The arithmetic shown on incomplete cases describes available rows only.

Export saves one line of counts, diagnostic results and settings. It excludes task IDs and row data. A private label or input filename is never exported. Keep the export private. It is a snapshot, insufficient to reproduce an underlying trial log or prove which input was used. Print uses the browser's print workflow.

## Computation

For each task and version, first divide successes by all included attempts. A shared weighted mean uses the same task weights across both versions. Equal weights are the special case where they are all one. Under pooling, calculate each side's total successes divided by its total attempts. Equal trials per task within each arm make equal and pooled means identical. Unequal trials can make pooling a comparison of two different workloads.

Let b be the baseline fraction and c the candidate fraction. A relative requirement of r percent means c ≥ b × (1 + r / 100), where b must be positive. A requirement of p points means c ≥ b + p / 100. The candidate must also meet the specified floor. If the baseline can be zero, relative change is undefined. To check both limits jointly for every possible outcome, use the highest baseline and lowest candidate. To check whether meeting both is possible at all, use the lowest baseline and highest candidate. This assumes no other coupling between unresolved outcomes. Thresholds are inclusive and use exact fractions. Near a rounding boundary, trust exact comparisons over the rounded display.

This is a check on recorded counts. It cannot assess the physical environment, the quality of the success definition, pairing at the attempt level, independence or statistical significance. Verify versions, run order, exclusions, and agreed thresholds before drawing conclusions. The results are unsuitable for safety or certification decisions.

## Complete diagnostic on the public example

[ArmnetBench v0.1](https://arxiv.org/abs/2611.03168) by Praveen Selvaraj, Lorenzo Uttini and Ville Kuosmanen, Armnet. [Credits and changes](../NOTICE). The [source counts](../data/armnet.csv) aggregate different checkpoints and sessions, including multiple repository IDs in 14 cells. There are seven families and twelve tasks. Across the 84 cells, 61 have 30 attempts, 19 have 60, two have 45 and two have 29. All calculations use the same data. We had examined the data for prior questions before writing this [exploratory plan](plan.md). The accompanying checksum is a local integrity record, without an outside timestamp. No holdout claim.

| Success criterion | Threshold | Neither | Relative only | Points only | Both | Relative changes under pooling | Points change under pooling |
|---|---:|---:|---:|---:|---:|---:|---:|
| Strict | 10 | 21 | 7 | 0 | 14 | 1 | 1 |
| Strict | 5 | 21 | 3 | 0 | 18 | 1 | 1 |
| Including suboptimal | 10 | 21 | 6 | 0 | 15 | 1 | 1 |
| Including suboptimal | 5 | 21 | 3 | 0 | 18 | 1 | 1 |

The first four count columns use equal task weights and a zero absolute floor. There were no zero aggregate baselines. Percent and point requirements are asymmetrical for a nonnegative improvement. On a nonzero baseline below 100%, a 10-point gain always clears a 10% relative requirement. Comparing both directions includes decreases, which do not pass either positive requirement. The seven cases are a count of rule differences on this sample, not an estimate of how often teams disagree.

## Recount

Python 3.11+, Node, and optionally Playwright with Chrome. Use the parent checkout.

```sh
python3 study.py
python3 build.py
node check.cjs
python3 site.py --channel chrome
```

The Python reference uses Fraction. JavaScript uses BigInt. The tests check every directed pair against the independent table, enumerate small tasks with unresolved outcomes under three weighting rules, and exercise threshold ties, zero baselines, invalid CSVs and a 300-task case. For Playwright's Chromium omit the channel argument. Independent, AI-assisted project. Apache 2.0.

## 中文摘要

先确认约定的提升是相对百分比还是百分点，再核对每项任务、每个版本是否收齐有效结果。任务等权回答“每项一样重要时如何”，各自汇总回答“按各自实际试验次数如何”。两版试验组成不同就可能换了问题。未知结果对上下界都要算，已知数量不足时暂缓判断。不能根据分数事后挑一个有利的规则。真实数据只能在有权使用的范围内离线处理。数字核对不能替代正式验收。
