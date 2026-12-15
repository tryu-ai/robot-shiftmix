# Which trials can you compare?

Three separate checks. The first describes report formats in a search sample. The second recounts outcomes in five selected files. The third measures first observations in an independent simulator setup. None estimates model quality or customer demand.

[Open the comparison](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/) · [Inputs and CLI](../README.md) · [中文](../README.zh.md)

## 1. How much of an old report is usable?

On 15 December 2026 we inspected public, non-fork GitHub Code Search results for `filename:eval_info.json "per_task" "successes" size:1000..2500000`. We recorded a local selection plan after viewing search metadata and before opening those result files. It was not publicly preregistered.

- The returned first 95 of 1,252 hits included 79 exact basenames ignoring case. One repeated Git blob left 78 unique files from 27 repositories. We retrieved and verified all 78 at their listed blob digests. There were 378 task entries and 2,498 booleans. All 78 had `metrics.successes`, none had the supported individual records with numeric seeds. Fifteen repositories had multiple distinct files. In 14, at least two had different lists of task keys or success labels.
- A targeted second search replaced `"successes"` with `"per_episode"`. Of 14 hits, 11 more unique exact files came from two further repositories. Nine had 900 detailed trials in the array layout. Two had 20 in the grouped layout. All 920 rows had numeric seeds and episode indices.
- We deduplicated by Git blob across both searches. [Sample](sample.csv) gives an internal repository number and Git blob for each included file. [Structural counts](survey.csv) give the measured fields. Do not combine these searches into a percentage of users or releases. Search order changes, the sample is concentrated and the second search selected for detail. These files do not establish independent adoption of this tool.

LeRobot [writes per-episode outcomes](https://github.com/huggingface/lerobot/blob/8912ef53d00283fb39fcceeeda51c014ad547f6a/src/lerobot/scripts/lerobot_eval.py#L765-L797) and [groups task metrics](https://github.com/huggingface/lerobot/blob/8912ef53d00283fb39fcceeeda51c014ad547f6a/src/lerobot/scripts/lerobot_eval.py#L1123-L1133). The need to retain seeds and state IDs is discussed [upstream](https://github.com/huggingface/lerobot/issues/5418#issuecomment-7054584522). An episode index in a report is an ordinal, not a measurement of the state that was actually loaded.

## 2. Recount outcomes and check the key

The two source projects are [exploreanand/smolvla-libero](https://github.com/exploreanand/smolvla-libero/tree/e99d0241709a591848c9f870c185036263aa1b39) and [athorneak13/adam-vla-libero](https://github.com/athorneak13/adam-vla-libero/tree/7481b93ad88a55071bcb4b04c78abf322ba859c8). We chose examples **after** seeing the files. We propose these comparisons for teaching. They need not be the authors' comparisons. Different runs can involve different settings, checkpoint versions and hardware.

| File | Directory label | Git blob |
|---|---|---|
| [42](https://github.com/athorneak13/adam-vla-libero/blob/7481b93ad88a55071bcb4b04c78abf322ba859c8/results/raw/lora-checks/040000/eval_info.json) | adam-vla-libero · 040000 | `f9cc88c7baa3da2b646f90c9bbd038687b93c41e` |
| [44](https://github.com/athorneak13/adam-vla-libero/blob/7481b93ad88a55071bcb4b04c78abf322ba859c8/results/raw/lora-checks/025000/eval_info.json) | adam-vla-libero · 025000 | `e1025ebe37d77e570fe14bed6ed8a19257a406ff` |
| [83](https://github.com/exploreanand/smolvla-libero/blob/e99d0241709a591848c9f870c185036263aa1b39/results/ours_eval/ours_nas1_seed3000/eval_info.json) | smolvla-libero · ours nas1 seed3000 | `921cda7d4097ce92e930ecad050b0104772883cf` |
| [86](https://github.com/exploreanand/smolvla-libero/blob/e99d0241709a591848c9f870c185036263aa1b39/results/ours_l40s/oursL40S_nas1_seed1000/eval_info.json) | smolvla-libero · L40S nas1 seed1000 | `029f3d1221f399de66782ef1f2cefc6480260d20` |
| [87](https://github.com/exploreanand/smolvla-libero/blob/e99d0241709a591848c9f870c185036263aa1b39/results/ours_l40s/oursL40S_nas10_seed1000/eval_info.json) | smolvla-libero · L40S nas10 seed1000 | `26b49fe8da9823a0b0f8e9634e062d1fbf3985d8` |

- **86 → 87.** Same ten tasks, 100 unique pairs on task, seed and episode index. Of the 73 earlier successes, 60 were successes again and 13 were failures. Of 27 failures, 22 were successes and 5 were failures again. Net +9. The result concerns recorded labels on these keys.
- **83 → 87.** Same 82/100. Pairing by task plus index gives 72 kept, 10 gained, 10 lost and 8 missed twice. Every pair has different seeds. These files use disjoint seed ranges 3000–3009 and 1000–1009. Requiring both fields leaves no paired observations. This is a sensitivity example, not evidence that the original runs had different scenes.
- **44 → 42.** 34/60 in each report. The six task success counts are (3, 7, 8, 6, 2, 8) and (1, 8, 9, 5, 3, 8). If the same ten trials were used within each task, the numbers of losses can range respectively over 2–3, 0–2, 0–1, 1–5, 0–2 and 0–2. Adding lower and upper bounds gives 3–15. With no shared trial set, no such statement follows. We never match by file order.

Download each of the five raw JSON files using the table above and save the unmodified bytes as `<git_blob>.json` in a separate folder. [sources.json](sources.json) includes the exact URLs. No third-party reports or weights are bundled. From `starts/pairs`, run the checks below.

```sh
node study/reports.cjs /path/to/files
python3 -S tests/crosscheck.py /path/to/files
node tests/core.cjs
```

The [JS replay](reports.cjs) verifies each Git blob and recomputes [case totals](facts.json). Each case stores a distinct view once and points repeated views to the equivalent rule. The [independent Python check](../tests/crosscheck.py) compares individual pairs by a Cartesian product and enumerates the possible allocations in the older case. Supplying all 89 blobs under the same naming scheme allows `--survey` on the JS replay. The other 84 sources are represented by blob digests and counts only. Their locations are not bundled and the search result ranking may not be recoverable. `--write` replaces derived summaries. The default verifies without writing.

## 3. Do seed and loaded row both matter to a reset?

[Local plan](reset/plan.md) · [Digest](reset/plan.sha256) · [400 observation fingerprints](reset/observations.csv) · [300 paired differences](reset/pairs.csv) · [33 group summaries](reset/groups.csv) · [Visual examples](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/#probe)

We used a fresh process for each run, with one direct call to the unmodified LeRobot [LiberoEnv](https://github.com/huggingface/lerobot/blob/56d1c5b1829bb3f06e719f1bd80441bb117de77d/src/lerobot/sim/integrations/libero.py#L375-L387) wrapper. Its seed and the loaded initial state row can vary independently. For each of 10 LIBERO-Spatial tasks, slot i runs from 0 through 9. Reference uses seed 1000+i and row i. Initial states enabled, `n_envs=10`, hard reset, ten waiting steps. Every condition uses the first returned observation. The third comparison intentionally breaks the usual association between seed and row.

| Compared with reference | Main pairs with any change >1 | Different restored rows | Different settled states | Changed fixture poses | Changed main pixels >1, min / median / max |
|---|---:|---:|---:|---:|---|
| Fresh repeat | 0/100 | 0 | 0 | 0 | 0 / 0 / 0 |
| Only seed → 3000+i | 100/100 | 0 | 58 | 100 | 2,006 / 4,017 / 6,445 |
| Only row → (i+1) mod 10 | 100/100 | 100 | 100 | 0 | 5,966 / 7,953 / 11,347 |

The primary threshold was written down locally before running this LeRobot panel. At least one of the 65,536 main pixels must have a maximum absolute channel difference greater than one level on the 0–255 scale. Exact byte comparisons gave the same pair counts for both cameras. Fixture changes use model body positions and sign-invariant quaternion distances above 10⁻⁶ m or radians. A difference is not a claim of policy relevance. A byte-identical image does not prove equal dynamics.

The 400 scheduled starts all returned data. One preliminary smoke check with seed 77 and one later packaging check of the first reference are excluded. The plan followed work on a [different LIBERO-PRO stack](https://tryu-ai.github.io/robot-shiftmix/starts/) and public reports. The panel is descriptive, not an independent sample of all simulators. It does not reconstruct third-party observations. There was no policy, vector runner, rollout, task performance test or hardware robot.

### Reproduce

Run `python3 -S study/reset/verify.py` in `starts/pairs` to check coverage, summaries, fingerprints, maps and plan digest with only Python's standard library. This verifies published arithmetic and internal consistency. Raw camera data are not included.

To repeat the resets, use a dedicated environment. Our system was macOS arm64 with Python 3.11.15, NumPy 1.26.4, MuJoCo 3.3.0, robosuite 1.4.0 and [hf-libero 0.1.5](https://pypi.org/project/hf-libero/0.1.5/). [Package manifest](reset/packages.txt) records installed versions, including transitive and build tools. It is not a cross-platform lockfile. The [LeRobot source](https://github.com/huggingface/lerobot/tree/56d1c5b1829bb3f06e719f1bd80441bb117de77d) was on `PYTHONPATH`. The runner checks the adapter SHA-256. Do not assume equivalent rendering across platforms or library builds.

1. Prepare the dependencies in a fresh virtual environment. Some published dependency constraints differ from this tested set. Keep the exact PyPI hf-libero wheel. In that environment put [lerobot/libero-assets at revision 0b3ea86](https://huggingface.co/datasets/lerobot/libero-assets/tree/0b3ea86be5fe169d0fd036ae63d1070ec09e90f6) in `libero/libero/assets` with actual file contents, including the snapshot README. We matched all 585 non-metadata files to the revision using upstream file sizes and Git blob or LFS hashes, reusing byte-identical public assets locally.
2. Set `ASSETS`, `WHEEL` and `LEROBOT_SOURCE` to those paths and the pinned LeRobot source root. Run the commands below in `starts/pairs`. The environment helper verifies the asset tree and writes a new config without modifying an existing one. The converter accepts only the hash-pinned wheel and checks all ten 50-row arrays before and after conversion. It adds portable NPYs next to the original initial states. Use a disposable environment with write access.
3. Use a fresh output directory. `sweep.py` records scripts and job keys in a local manifest, creates one independent child per observation and can resume with the same scripts. Existing arrays are rechecked by the analysis. Compare the regenerated group counts, not only pixel hashes.

```sh
export PYTHONPATH="$LEROBOT_SOURCE/src"
export LIBERO_CONFIG_PATH="$PWD/replay-config"
export LIBERO_TYPE=libero LEROBOT_SIM_REQUIRE_NUMPY=1 HF_HUB_OFFLINE=1
export PYTHONNOUSERSITE=1 MPLBACKEND=Agg
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 study/reset/environment.py --assets "$ASSETS" --config "$LIBERO_CONFIG_PATH"
python3 study/reset/portable.py "$WHEEL"
python3 study/reset/sweep.py replay-input --workers 3
python3 study/reset/measure_keys.py replay-input replay-output
python3 study/reset/plots.py replay-input replay-output/examples.json
```

Upstream software, datasets and reports retain their licenses. [Credits](../NOTICE) · [LIBERO MIT notice](../../study/LICENSE-LIBERO-PRO.txt)
