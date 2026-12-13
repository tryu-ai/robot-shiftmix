# Selection and estimation

## What the demo measures

For each task and family, compute the fraction meeting the selected criterion. The headline is the weighted mean with the number of jobs entered for each task as its weight. Zero jobs excludes that task from the mean. Weights change assumed workloads, not the size of the evidence. Wilson intervals use z = 1.959963985 for one cell under a binomial model. They do not address repeated sessions, multiple comparisons, task selection, manual resets or generalization. In the demo, 14 cells combine multiple repository IDs and other cells can include repeated sessions with one ID. The data are from two single-arm cells and one bimanual cell. A family denotes a collection of separately trained task policies, not one interchangeable checkpoint.

Use the [November dataset note](https://arxiv.org/abs/2611.03168) for the scope of this release. The [original evaluation](https://arxiv.org/abs/2607.24481) describes a different scope. Our source script checks the exact hashes, episode indices, reference labels, task coverage, counts and frame rate. It excludes 600 teleoperated demonstrations from 3,718 episodes. The 3,118 remaining episodes include 724 clean, 106 imperfect and 2,288 failed trials. This is a secondary analysis of existing trials. No robot was run by this project.

## Comparing options

Selecting the best family per task on all observations gives a 57.95% observed mean against 47.74% for a single family. The best two families selected on all the same trials give 56.07%. These are optimistic comparisons. Do not compare them with a held-out estimate as if they came from an independent sample.

[Plan and thresholds](source/split-plan.md) were written **after** viewing the aggregate cells and **before** the split computation. [Exact output](data/split.json). The split procedure simulates random partitions of actual counts with a hypergeometric distribution. No synthetic successes or new rollouts are generated. Within each split and task, select using an equal number of trials per family. Compare calibration means using integers. Break ties randomly using jitter smaller than one count. Score on all remaining trials in each cell. The shared policy maximizes the sum of accepted counts across tasks. The pair maximizes the sum of the two candidates' per-task maximum counts and assigns the better member on each task. The per-task strategy can choose from all seven. A fourth rule switches from the shared choice only on a 20-point observed margin.

| 15 selection trials per cell | Selection % | Held-out % | Difference from shared, points | 5th to 95th percentile, points |
|---|---:|---:|---:|---:|
| Shared | 47.75 | 47.73 | 0 | 0 to 0 |
| By arm type | 47.76 | 47.56 | −0.17 | 0 to 0 |
| Select two | 56.11 | 55.47 | +7.74 | 3.89 to 10.56 |
| Per task | 59.47 | 53.19 | +5.45 | −0.08 to 10.00 |
| Switch on 20 points | 57.95 | 55.08 | +7.35 | 3.89 to 10.00 |

At 15 attempts per cell, selection uses 1,260 trials across 84 cells. Scoring uses the other 1,858. The primary comparison (per task vs shared) did not meet our lower-percentile criterion. The pair is an interesting secondary result. Its assignments and members can change with each draw. With only three attempts per cell the mean advantage of unrestricted choice is just +0.62 points. The apparent precision of 10,000 partitions reflects numerical averaging. They are not 10,000 independent tests. Results do not include the cost of trying seven candidates, switching between checkpoints or maintaining a family.

## A different answer in another domain

[Transfer plan](source/external-plan.md) · [Output](data/external.json) · [Public source](https://huggingface.co/datasets/ACERobotics/WorldFailBench/tree/ea0776850e3b5322932e4f25c9dae67c300d1075). Use only simulator trial labels and scene identifiers. Exclude curated boundary cases. No mixing of physical and simulated results. The default calibration count is 15 of 50 trials per cell.

| Suite | Policies × tasks | Selection trials | Mean shared | Mean pair | Pair − shared, points |
|---|---:|---:|---:|---:|---:|
| RoboTwin | 5 × 20 | 1,500 | 48.42% | 54.88% | +6.46 |
| LIBERO | 3 × 10 | 450 | 79.16% | 77.18% | −1.97 |

RoboTwin includes FastWAM, LingBot-VLA v2 and three π0.5 variants. It has only 9–50 shared seed IDs per task across policies. The full comparison uses independent within-cell splits, which can place the same seed on different sides for different policies. A sensitivity check matched on 24 common seed IDs per task on the 18 eligible tasks, with 15 selection IDs. Mean pair advantage was +5.98 points. Matching 9 common IDs on all 20 tasks, using 5 for selection, gave +6.74 points. The floors for those extra checks were chosen after inspecting overlap. Shared ID does not guarantee an identical physical state.

LIBERO uses the same policy family with different training fractions. We matched 50 initial-state IDs per task across candidates and selected and scored disjoint sets of IDs. Promoting a second variant lowered the held-out mean. Changing task difficulty, candidate diversity or evaluation procedure can change the result. This analysis does not isolate a causal mechanism, claim a universal routing strategy or replace field testing.

## Cost scenario

Every attempt consumes its recorded duration plus reset time. Each rejected attempt adds one human recovery, blocking the equipment for that time. Assume every recovery completes its unit. Machine cost is the entered hourly rate multiplied by occupied hours. Human cost is the entered labor rate multiplied by recovery hours. Compare their sum with the manual time for all jobs multiplied by the same labor rate. Break-even equipment rate is the difference between all-manual and recovery labor costs divided by occupied hours. Negative rates mean even zero machine rent does not break even in this scenario. The model ignores queues, fixed integration costs, staff availability, maintenance, parallel operation, quality loss, mandatory oversight and lost production. A quick stop can make failure look artificially cheap. The example prices and manual times are hypothetical. Raw episode durations are frames divided by 20, not audited production time.

## Relation to research

The question has substantial prior work. [RouterVLA](https://arxiv.org/abs/2606.27355) considers policy selection and adding complementary experts. [DRIVE](https://arxiv.org/abs/2612.13815) studies the evidence needed to choose a policy close to the best. [Policy evaluation guidance](https://arxiv.org/abs/2409.09491) covers statistical reliability. This tool provides a browser-based workload editor and transparent comparisons on specific public samples. It does not implement those methods or provide a sequential stopping guarantee.

## Reproduction

No installation is needed to open the HTML. To reproduce all calculations, run the following from the project root in a disposable environment. Tested with Python 3.14, PyArrow 26.0.1, NumPy 2.5.5, Playwright 1.66.0, Chrome and Node 26. The two data-download procedures are optional. They fetch only public data from the stated sources.

```sh
python3 source/build.py
node tests/test.cjs
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tests/ui.py
.venv/bin/python source/prepare.py .data --download
.venv/bin/python source/split.py
curl -fL https://huggingface.co/datasets/ACERobotics/WorldFailBench/resolve/ea0776850e3b5322932e4f25c9dae67c300d1075/dataset.tar.gz -o .data/worldfail.tar.gz
.venv/bin/python source/external.py .data/worldfail.tar.gz
.venv/bin/python source/build.py
```

The simulation archive is about 1 GB. It is checked by SHA-256 before reading standard JSON labels, without extracting files to disk. Save modified trial summaries separately. Rebuilding from the original sources overwrites only the generated example and result files. Do not add private traces to a public repository.
