# Trial Pairs

[Compare two reports](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#mine) · [Three public examples](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/) · [400 resets](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#probe) · [中文](README.zh.md)

**Have the run folders?** [Replay the losses side by side](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/#mine), mark a time in each clip or [collect selected clips from a server](replay/README.md). [Try it with eight simulated pushes](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/)

![Up nine. Lost thirteen. 100 paired outcomes from two public LeRobot reports.](cover.png)

**Which earlier successes should I replay first?** Drop in the two `eval_info.json` files you already have. Trial Pairs shows which trials switched, which ones cannot be matched and which results depend on the identifiers you picked. It works locally in a browser or from the command line. No server, account, policy or GPU required.

## Try it in a minute

1. Open [the local comparison](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#mine), or download [index.html](index.html) as a raw file and open it offline. Click **Try 8 synthetic trials** or use [before.json](examples/before.json) and [after.json](examples/after.json). B is deliberately out of order.
2. You should see 2 kept, 2 gained, 3 lost and 1 missed twice. Expand **Inspect lost trials** to find the task, seed, index and state ID. Swap A and B and watch the losses become gains.
3. Use your own reports. Start with **Seed + episode index**, then test one field at a time. A count that appears only under a looser key merits a look at the reset logs. [Compare first frames or check a manifest](https://tryu-ai.github.io/robot-shiftmix/starts/#tools).
4. Save the aggregate JSON to document the key and coverage. The CSV contains all matches and leftovers, including group and trial IDs. Inspect it before sharing. Neither export contains local filenames. Refreshing or switching language clears the inputs. Links to other sites require a connection.

| Selected public comparison | What can be counted |
|---|---|
| [73 to 82 out of 100](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#nine) | 60 kept, 22 gained, 13 lost, 5 missed twice under the two-field key |
| [82 and 82 out of 100](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#tie) | Index alone suggests 10 gains and 10 losses. Every one of its 100 pairs has different seeds. Adding seed leaves zero matches. |
| [34 and 34 out of 60](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#old) | Older reports lack trial keys. If each task covers identical trials, between 3 and 15 earlier successes could have been lost. |

These are our post hoc comparisons, with no new policy rollouts. See the [five pinned sources, survey and replay instructions](study/README.md). A matched record does not establish that two scenes were identical. In a separate check using LeRobot's `LiberoEnv`, all 100 seed-only changes and all 100 row-only changes affected the first main camera image. None of the 100 repeats did. These observations concern one pinned configuration.

## CLI

From `starts/pairs` with a recent Node.js version (tested on 26). No packages to install.

```sh
node compare.cjs examples/before.json examples/after.json
node compare.cjs examples/before.json examples/after.json --by both --csv > trials.csv
node compare.cjs examples/before.json examples/after.json --aggregate --require-full
```

- `--by both` is the default. `slot` uses episode index alone, `seed` uses seed alone and `state` uses seed plus the recorded initial state ID. All include task group and task ID. A state ID is a number assigned by a logger, with no guarantee about bank version or row modulo.
- Default JSON includes a per-task table. `--aggregate` omits the table. `--csv` returns one line per match and one per unresolved input row. Choose just one of these switches.
- With no matches the transition fields are `null`. Full-report success counts always use the original denominators. A partial overlap describes only that subset. `--require-full` emits the report but exits 3 if either side has leftovers or if other recorded IDs conflict. Missing optional fields alone do not fail that check. Invalid inputs or arguments exit 2. Otherwise exit 0.
- CSV outcomes `kept`, `gained`, `lost` and `missed` mean (1,1), (0,1), (1,0) and (0,0) in A,B order. `disagree` lists other mutually observed identifiers that differ. `unconfirmedState` counts matched pairs missing either state ID.
- `absent_A` means a row in A whose task is absent from B. Within shared tasks, `missing_A` has an incomplete key, `duplicate_A` belongs to a key repeated on either side, and `other_A` has a unique key absent from B. B is symmetric. A duplicated key is excluded in full. No greedy or order-based matching.

## Supported inputs

- UTF-8 JSON. Up to 16 MiB, 50,000 trials, 2,048 tasks, 48 nested containers and 1,200,000 object properties per file. Duplicate object fields, empty tasks, duplicate tasks, malformed IDs and ambiguous success values are rejected.
- Standard `per_task[]` objects with `task_group`, `task_id` and `metrics`. Read `metrics.per_episode[]` with boolean `success` and optionally `seed`, `episode_ix` or `episode_index`, and `metrics.init_state_id` inside a trial. Missing or null IDs stay missing. `metrics.successes` alone supplies boolean outcomes for task totals. If both lists exist their labels must agree in order.
- Group names must match `[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,95}`. Integer identifiers are nonnegative and at most 2³¹−1, except seeds up to 2³²−1. Use plain decimal integers or integral decimals ending in zeros. Counts and percentages where checked must agree with the labels within 0.005 percentage points for rounded percentages.
- Also supports a grouped layout with a `task` string, a `per_task` object keyed by decimal task IDs and matching `per_episode` arrays both within tasks and at the top level. Each row must identify its own task. A flat list without task identity is unsupported.
- Older reports only get conditional bounds when both lack detailed trials and all tasks have equal sample sizes across reports. Within each task, if the same n trials yielded a and b successes, losses range from max(0, a − b) to min(a, n − b). Reverse A and B for gains. Sum the bounds across tasks. Differences in task definitions, state banks or sampling can invalidate the premise.

## Verify

```sh
node tests/core.cjs
python3 -S build.py --check
python3 -S study/reset/verify.py
```

For browser QA with Playwright and the corresponding browser installed, run `python3 tests/browser.py --channel chrome`, `--channel firefox` or `--channel webkit`. The tests exercise both languages at three widths and cut the network after loading. `python3 build.py` rebuilds the two offline files. `python3 tests/cover.py` uses local Chrome for the preview cards.

Original work is distributed under [Apache 2.0](../../LICENSE). See [NOTICE](NOTICE) for credits. This is an independent utility.
