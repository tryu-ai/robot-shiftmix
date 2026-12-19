# Same push. Different finish?

[**Move the orange T**](https://tryu-ai.github.io/robot-shiftmix/sideways/) · [Stop at 7.1 s](https://tryu-ai.github.io/robot-shiftmix/sideways/#v2=10,-10,10,10,50,95,71,1,0) · [Offline kit · 30.5 MB](https://tryu-ai.github.io/robot-shiftmix/sideways/classroom.zip) · [中文](README.zh.md)

[![Recording 00 at its last target. The same push lands one T on target and twists the other.](cover.png)](https://tryu-ai.github.io/robot-shiftmix/sideways/)

[Recording 50 just ended](https://tryu-ai.github.io/robot-shiftmix/sideways/#v2=10,-10,10,10,50,95,71,1,0). The T on the left covers **94.68%** of the target. A near miss. Press **Hold 0.1 s** and check the last step. [Did it make it?](https://tryu-ai.github.io/robot-shiftmix/sideways/#v2=10,-10,10,10,50,95,72,1,1)

One more step toward the same target takes it to **96.84%**. Nobody moved the mouse. Eleven of the hundred recordings pass this way. On the right, none pass even with a full 15 seconds.

## When would you stop the clock?

The two starts move the part an equal distance. The pusher always starts at the same point. The player shows one recording. Each number counts how many of the hundred went strictly over 95% before or at the chosen stop. The first crossing ends the run.

| Move the part | Offset (right, down) | Last target | Hold 0.1 s | Up to 15 s total |
|---|---|---:|---:|---:|
| Leave it where it was | (0, 0) | 100 | 100 | 100 |
| A · toward the goal | (+10, −10) | **87** | **98** | 98 |
| B · across | (+10, +10) | 0 | 0 | 0 |
| Away | (−10, +10) | 39 | 51 | 52 |
| The other way across | (−10, −10) | 0 | 0 | 0 |

A longer push can also undo good work. [Recording 86 at A](https://tryu-ai.github.io/robot-shiftmix/sideways/#v2=10,-10,10,10,86,95,85,1,2) peaks at 94.83% at 8.5 seconds and slips back to 92.80% at 15 seconds. Even its peak misses the cut.

[All 500 rows](study/finish.csv) · [Three endings at three cutoffs](study/finish.json). Across all 961 starts the counts over 95% go from 3,241 to 3,864 to 4,124. Each ending scores a prefix of the same motion. The effect of stopping time depends on where the part starts.

**Try this with a colleague.** Drag B or focus the map and use the arrow keys. Keep a start on the left, change the right one, and pick a recording that flips. Copy the link to that step, or export the paired results. For a class with no network, unzip the kit and open `sideways-en.html`. Keep the two HTML files together to switch languages. Copied links point to the public viewer.

## Test one path of your own

All commands start inside `sideways/`. Tested with CPython 3.12 on macOS. The example uses no downloads after setup. It generates a simple route around the part, waits behind the stem and pushes straight.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --only-binary=:all: -r study/requirements.txt
python study/waypoints.py cursor.csv
python study/run.py --csv cursor.csv
python study/run.py --csv cursor.csv --grid --out mine
python study/printmap.py mine/grid-custom.csv mine/starts.svg
```

Open [the example sheet](study/waypoints.svg). The route passes at the original start and at 42 other grid points. Move the T two units up, down, left or right and it misses each time. The crosses mark **all** nearest failures on the tested grid. They say nothing about untested points between cells. The route was designed after inspecting the data and is excluded from the 100 recordings. [Five starts](study/waypoints.json) · [Entire grid](study/waypoints.csv)

Replace `cursor.csv` with 1–150 rows of absolute PushT mouse targets at 10 Hz. Use a header of `x,y`, coordinates from 0 to 512, and a fresh output directory. If your policy replans, this checks what happens when you **freeze** one set of commands. To evaluate the policy itself you would need to run it again on the new observations. The runner accepts simulator coordinates only.

The viewer starts on **Stop**. The command line defaults to the 15 s limit (`--ending to_150`). Use `--ending as_recorded` or `--ending one_more` for the two shorter endings. An extra step never goes beyond step 150. The example above passes in 43 cells under each rule.

## What moved during the test

The [source dataset](https://huggingface.co/datasets/haohw/pusht-controlled-mixed/tree/b62ef52359f143c33b9745e5dac4a83bb8fbd51f) holds the part still at reset to capture two ways around it, 50 recordings per side. This experiment changes one detail of that task. It isn't a score on standard PushT or a physical tolerance for a robot.

- We replayed all 8,060 original target steps from their recorded starts in [gym-pusht 0.1.8](https://github.com/huggingface/gym-pusht). Each of the 100 recordings first passed on its last step. The reset in [tabletop.py](study/tabletop.py) compensates for the order in which the environment sets position and angle. It checks the resulting origin explicitly.
- On the map, the pusher starts at (327, 185). The T starts at (185, 327) plus an offset from −30 to +30 in steps of two along each axis. The target is at (256, 256). Both start at 45°. The pusher tracks the recorded mouse targets with position and velocity feedback. The block cannot push it back. During a hold it keeps tracking the final target. The paths of the pusher agree step by step across starts until a run stops.
- Coverage is intersection area divided by target area. Stop at the first step **strictly over** 95%, or at the selected end, capped at step 150. Lower cutoffs ask whether that same run ever exceeded them. A stopped side holds its last pose on screen. Playback interpolates between 10 Hz samples. The drawings use compressed coordinates, while pass counts use the full values. The Peak button breaks ties at the first step within 10⁻¹⁰ of the maximum fraction, starting at step 1.
- We had already seen a directional difference on two recordings when we chose the equal-distance comparison. There are 961 starts per recording. Treat these as related trials, not 96,100 independent demonstrations. The grid spacing and range are choices. An average over the map would depend on those choices.

**What if just the pusher moves?** In a separate run we shifted its start independently on two axes within ±15 units, keeping the part at its original start. All 100 recordings passed at all 128 sampled starts. On recordings 00 and 01 we checked the step before contact. The initial positions spanned over 29 units on each axis. By then they agreed to within 10⁻⁹. With the same pusher starts and an independent ±15 shift of the part, 777 of 12,800 runs passed. A further 32 pusher starts × 4 offsets × 100 recordings reproduced every corresponding pass decision. [Numerical checks](study/verified.json)

## Reproduce

`python study/verify.py` uses the standard library to check the shipped [per-run table](study/outcomes.csv.gz), [961-cell summary](study/summary.csv), [additional starts](study/checks.csv.gz) and level map. Run it with assertions enabled. Columns `x,y` in the results are **offsets**. `peak` and `last` are fractions, `n` is the stopping step, and `side` describes which direction the pusher first went around the T.

To run the physics again, use the environment above. The only research download is the first command. It checks [146 pinned files](study/data.sha256) for five numerical arrays. The scripts don't need videos, model weights or a GPU.

```sh
python study/source.py inputs
python study/replay.py inputs > original.json
python study/run.py --inputs inputs --tape 86
python study/run.py --inputs inputs --grid --random --tape 0 --stop 100 --out check
python study/verify.py --run check
```

To rebuild every motion, use this longer version instead of the last two commands. It writes roughly 700 MB of intermediate data. The manifest and compressed bytes may vary across library versions. The numerical comparison runs before encoding.

```sh
python study/run.py --inputs inputs --grid --random --stop 100 --out motion --save-motion
python study/verify.py --run motion
python study/encode.py motion study/outcomes.csv.gz new-takes
python study/finish.py inputs motion study/outcomes.csv.gz new-takes/finish.bin new-takes
python build.py --takes new-takes --manifest new-takes/run-0-100.json --out rebuilt
```

To rebuild just the player from the shipped data, run `python build.py`. For individual offline pages use `python build.py --offline --out offline`. The small player embeds 00, 01, 50, 65, 86 and the complete count map. Other selections load one same-site motion file. The download includes every motion and no tracking code.

```sh
python tests/smoke.py
python tests/test_printmap.py
python build.py --classroom
python -m pip install playwright
python -m playwright install chromium firefox webkit
python tests/browser.py chromium firefox webkit --all
python tests/classroom.py chromium firefox webkit
```

[Origin of PushT](https://github.com/real-stanford/diffusion_policy) · [Dataset credit and terms](NOTICE) · [Code and drawings](LICENSE)
