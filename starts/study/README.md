# When equal state vectors miss different camera views

[Explore six measured examples](https://tryu-ai.github.io/robot-shiftmix/starts/) · [Use the checker](../README.md) · [中文使用说明](../README.zh.md) · [Original plan](plan.md) · [Digest](plan.sha256)

An [earlier RPent report](https://github.com/RLinf/RPent/issues/317#issuecomment-7606478592) described fixture differences across processes and a NumPy seeding experiment. That report motivated the first 24 task/seed combinations here. The result I wanted as a user was more specific. **How often would comparing the final state vector miss a change in the first camera view?** Here is an independent sweep, including the negative cases, a local factory check and tools to run the same kind of comparison.

### Short answer

| Settled state bytes | Main RGB identical | Main RGB differs |
|---|---:|---:|
| Identical | 4 | 33 |
| Different | 26 | 17 |

Ordinary arm only, all 80 paired starts in this panel. Every pair matched on the selected initial vector and the immediately restored simulator state. The table compares the state **after** 15 settling steps to RGB from the same point. If your check accepted every pair with equal settled state bytes, it would accept 37 pairs here. Of these, **33 have different main camera images**. In the other direction, 26 show a state-only discrepancy. An exact hash can pick up tiny floating-point changes. [Example with a maximum absolute state difference around 1.65 × 10⁻¹⁴](https://tryu-ai.github.io/robot-shiftmix/starts/#quiet).

| Direct wrapper | Pairs per arm | Pairs with fixtures | Pose changes in A | Main RGB changes in A | Equal state but different main RGB in A | Pose / state / RGB changes in B |
|---|---:|---:|---:|---:|---:|---:|
| [First panel](evidence/primary/pairs.csv) | 24 | 12 | 12 | 12 | 6 | 0 / 0 / 0 |
| [Additional tasks](evidence/secondary/pairs.csv) | 56 | 38 | 38 | 38 | 27 | 0 / 0 / 0 |
| Combined | 80 | 50 | 50 | 50 | 33 | 0 / 0 / 0 |

The 30 pairs with no listed fixtures have no pose comparison. All 50 comparable pairs changed in arm A under a Euclidean translation tolerance of 10⁻⁶ m and a rotation tolerance of 10⁻⁶ rad, allowing the two signs of a quaternion. Both camera views and both depth arrays differed in those same 50 pairs. The largest translation was 33.383 mm. A different pair had the largest number of changed main-view pixels, 17,987 / 65,536. In B, 50 pose comparisons were available, all matching within tolerance. Both RGB views, both depth arrays and the settled state bytes matched across all 80 B pairs.

The [pixel counts](evidence/pixels.csv) give a second way to look at this. Under the ordinary wrapper, all 50 exact RGB mismatches still show at least 2,685 pixel differences when ignoring changes of only one intensity level. This does not establish a universal perceptual threshold. The [local factory check](evidence/factory-pixels.csv) below shows why the distinction matters.

### What ran

1. The four LIBERO-PRO Swap suites are `libero_spatial_swap`, `libero_object_swap`, `libero_goal_swap` and `libero_10_swap`. Use zero-based task IDs 1, 4 and 7 and seeds 4 and 5 in each. The first panel and ordering were specified locally before constructing an environment. The plan was written after reading upstream observations and source. It has no public preregistration timestamp. A smoke case used spatial swap task 0, seed 2, outside this panel.
2. For each combination, launch four fresh Python processes, A1, B1, B2, A2. The wrappers use `OffScreenRenderEnv`, two 256 × 256 color and depth cameras, a 10,000-step horizon and ignore-done mode. Index the selected task bank by seed for these two seeds, both below 50. Call the wrapper seed twice, reset, restore the selected vector and take 15 steps with zero movement and the gripper-open component −1. Record the static fixtures in the simulator model at reset, after restoration and after settling.
3. **A** uses the wrapper's seed calls. **B** additionally calls `np.random.seed(seed)` immediately before reset in its isolated worker. Compare A1 against A2 and B1 against B2, never A against B for these counts. B is a diagnostic condition. A process-global change could alter other users of the same random stream.
4. The extension adds the other seven task IDs at both seeds in the same four suites. This gives 96 + 224 = 320 counted launches, with no missing scheduled observations. The [primary](evidence/primary/runs.csv) and [secondary](evidence/secondary/runs.csv) run tables identify every trial. Follow the per-fixture details in [first 24](evidence/primary/fixtures.csv) and [additional 56](evidence/secondary/fixtures.csv). All recorded placements stayed fixed within each individual run across reset, restore and settling.
5. RGB means byte equality of each uint8 array. A pixel counts once if any channel differs. For a threshold, count pixels whose maximum absolute channel difference strictly exceeds it. For depth or numeric state, bit differences can exist even if numeric comparisons report zero unequal elements. The hash uses contiguous raw array bytes. The separate CLI manifests hash dtype and shape as well. The plots rotate the direct main view 180° to agree with the orientation verified in the local factory. They contain scalar difference magnitudes only. Cases 05 and 06 were deliberately selected as extrema.

### Check through the local RPent factory

I separately called the pinned `make_env` and `reset` with the 24 original settings, twice per setting in fresh processes. These 48 launches are **outside** the 320 above. The [factory report](factory_report.py) checks actual task and trial IDs in each raw file against the requested values before producing the [table](evidence/verified-factory.csv). All passed. In all 48, the returned main view matched the corresponding raw camera array rotated by 180°.

Main RGB differed in **14 / 24** pairs on the exact criterion. For 12 of those, more than a single intensity level changed somewhere. The two remaining pairs changed just 5 or 9 pixels at one level each. [Try the second one](https://tryu-ai.github.io/robot-shiftmix/starts/#tiny). No fixture or numeric-state result is inferred from these returned frames. This check uses the local factory with its own reset sequence. It does not test network serialization, a checkpoint, a policy rollout, or any published success rate.

### Why inspect different signals

- [Wrapper seeding and restoration](https://github.com/RLinf/LIBERO-PRO/blob/d1e11fb181b8544487d27742c0caa3a4d46452ad/liberopro/liberopro/envs/env_wrapper.py#L143-L164) have a branch for a non-callable seed attribute. All 320 direct launches took this form in the tested installation. It constructs a generator. Some [position sampling](https://github.com/RLinf/LIBERO-PRO/blob/d1e11fb181b8544487d27742c0caa3a4d46452ad/liberopro/liberopro/envs/regions/base_region_sampler.py#L80-L113) uses NumPy's separate legacy stream.
- Some [fixture poses](https://github.com/RLinf/LIBERO-PRO/blob/d1e11fb181b8544487d27742c0caa3a4d46452ad/liberopro/liberopro/envs/bddl_base_domain.py#L775-L785) are written into model position and quaternion arrays. A dynamic-state restore can leave them in place. [Reset and settling](https://github.com/RLinf/RLinf/blob/2348ece3df113874671478be1360ae3115b346e3/rlinf/envs/sim/libero/libero_env.py#L805-L855) are separate operations.
- The [factory](https://github.com/RLinf/RPent/blob/e63e22a2bd1d9f3cfbf8f2b33403f0968270398e/components/sim/libero/env_server.py#L106-L135) checks state counts and uses seed modulo trial count. For [all 160 tasks](banks.csv) the upstream reader and a restricted numeric reader agreed. Each of 156 files had 50 distinct rows within that file. Four had zero rows, and this factory explicitly rejected them. They were `libero_spatial_task` 3 and 7, `libero_10_task` 2, and `libero_10_object` 4. None is part of the 80 Swap pairs.
- Check protocol, files, identifiers, model fixtures and final observations separately. [OpenVLA #342](https://github.com/openvla/openvla/issues/342) concerns a different reset pattern. [LeRobot #4152](https://github.com/huggingface/lerobot/issues/4152) concerns trial order. Neither is an additional observation for the table above.

These are fixed tasks with two selected seeds, shared software and a single rendering stack. Conditions are dependent. Co-occurrence does not assign the cause of each pixel change. Agreement for this diagnostic arm does not guarantee a fix on another platform or in a persistent worker. The data cannot estimate the frequency of failed evaluations elsewhere, the size of any score change or a real robot's behavior.

## Recheck without a simulator

From `starts/` run `python3 study/verify.py`. It uses the standard library, checks the original plan and probe digests, coverage, run-pair hashes, fixture maxima, images, counts, examples and all [six encoded maps](evidence/maps.json). Nonzero bytes are literal intensity differences. A zero followed by a count denotes that many zeros. Raw images, assets, initial state vectors and local logs are omitted. This verifies table consistency, not the provenance of unshared arrays.

## Collect new data

Recorded on macOS arm64 with Python 3.11.15. [Direct environment](env-mac.txt) and [combined package inventory for the factory](env-with-workers.txt) describe two local environments. The second added worker dependencies, including Ray, with the direct environment's packages accessible. They are version records for this machine. Inspect dependencies before installing. The factory helper explicitly selects the macOS renderer. Other graphics setups require adaptation. The direct panel and the CLI are separate entry points. Installing the simulation, graphics libraries, assets and optional worker stack can be substantial.

Only use trusted upstream code and assets. Some upstream readers load serialized objects. Use isolated environments and an empty scratch directory. The following shell snippets assume POSIX, the source tree and Python with the relevant dependencies. The logs and arrays can include machine paths. Keep them local.

```sh
# Start in starts/
BASE="$PWD"
mkdir scratch && cd scratch
cp "$BASE"/study/*.py .
export PYTHONPATH="$BASE"
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
git clone https://github.com/RLinf/LIBERO-PRO.git rpem
git -C rpem checkout --detach d1e11fb181b8544487d27742c0caa3a4d46452ad
python3 "$BASE/startcheck.py" banks rpem --summary
# The snapshot has four empty arrays. Verify that summary before proceeding.
python3 panel.py rpem mainpanel --workers 1
python3 remaining.py rpem extra --workers 1
python3 measure.py mainpanel primary
python3 measure.py extra secondary
```

Use a fresh directory for independent repetitions. The runners reuse completed files to allow resuming interrupted collection. Worker counts 1–4 are accepted. A new run can differ from the recorded numbers.

```sh
# In the same scratch directory, using the worker environment
git clone https://github.com/RLinf/RPent.git rpent
git -C rpent checkout --detach e63e22a2bd1d9f3cfbf8f2b33403f0968270398e
git clone https://github.com/RLinf/RLinf.git rle
git -C rle checkout --detach 2348ece3df113874671478be1360ae3115b346e3
git clone https://github.com/RLinf/LIBERO.git rlebas
git -C rlebas checkout --detach a8323074d93a09e32bd898630a70531b1f51bc77
export RAY_USAGE_STATS_ENABLED=0
python3 server_panel.py
python3 factory_report.py
python3 service_check.py
python3 maps.py . rpem regenerated
```

The final command checks the camera transform and writes to `regenerated/`. Its example keys were fixed for these artifacts. A new sweep's extremes and tiny-difference cases may be different. Keep new data separate. The build and verification scripts intentionally check against the original counts and are not generic claims about future runs.

[Credits and upstream licenses](../NOTICE)
