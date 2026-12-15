# Trial Pairs / Replay

**Which success did the next checkpoint lose?** Open one LeRobot run to watch its failures. Add a second run to play each lost win side by side. Mark the moment that needs a second look, then take the list back to the machine holding the original videos.

[Play the 2.6 s demo](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/) · [Open my folders](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/#mine) · [Download the two runs](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/demo/runs.zip) · [中文](README.zh.md)

[![Two pushes from the same start. A reached the target, B missed.](cover.png)](https://tryu-ai.github.io/robot-shiftmix/starts/pairs/replay/)

## Try it in a minute

1. Press **Play**. In the simulation, both runs reached the target twice in four attempts. Only one win survived. Select **Gained** to see the opposite change.
2. Open a run folder at the level shown below. The page works in your browser. You can also download [index.html](index.html) with GitHub's **Download raw file** button and work offline. Use a desktop browser with folder selection and support for your video codec.
3. Pause or drag the time bar, then choose **Matches**, **Question label** or **Revisit** for either clip. Click the recorded time to jump back. Frames are aligned approximately by elapsed seconds. A shorter clip stops at its end.
4. **Save marks** before closing the tab. Reopen the original runs and **Restore marks**. A mark follows its report row only when both the report and the recording have the same SHA-256 hashes. **Export filtered TSV** gives one row per side, with labels, identifiers, relative paths and any review decisions.

```text
run-A/
  eval_info.json
  videos/
    libero_spatial_0/
      eval_episode_0.mp4
      eval_episode_1.mp4
    libero_spatial_1/
      eval_episode_0.mp4
```

## When the clips are still on a server

Open the original `eval_info.json` files with **JSON only**. Filter to **Lost**. If some references are incomplete, select **Require paths for every clip**. Export the TSV. Run [collect.py](collect.py) beside that list on the machine holding the folders. Use Python 3.11+ with the standard library.

```sh
python3 collect.py replay-lost.tsv --a run-A --b run-B
python3 collect.py replay-lost.tsv --a run-A --b run-B --write review.zip
```

The first command prints counts and bytes. The second checks the reports, writes the original reports and only the selected clips, and verifies the ZIP. Unzip and open `A` and `B` separately. Unselected clips will show as missing. In the demo the lost pair needs just **two clips, 144,075 video bytes**.

For one run, choose **Failed**, then use `python3 collect.py replay-fail.tsv --a run-A`. The command exits 0 on success, 3 on a dry run with missing clips, and 2 on invalid input or a failed write. Use a stable source and a new output path on a filesystem with hard links. A missing or empty clip blocks the write. Existing outputs are preserved.

**Keep review files private.** The ZIP contains full original reports, which may include usernames, absolute paths or other metadata. The TSV includes task names. Marks contain hashes, row numbers, decisions and times. The page reads user files locally and has no analytics or remote storage. The site host can see page requests. External links leave the page.

## What counts as a match?

- **One run.** The player reads `per_task` arrays with `metrics.successes` or `metrics.per_episode`. The last three parts of each `metrics.video_paths` entry must match `videos/<group>_<task_id>/eval_episode_<row>.mp4`. Row numbers restart at zero within each task. Explicit episode indices must agree. The player ignores earlier path components and extra renders. The correct folder must come from the same run.
- **Two runs.** A lost win requires a pass in A and a miss in B with a unique shared task group, task ID, seed and episode index. Conflicting known initial state IDs split the pair. Missing IDs are shown. These keys do not verify identical images. See [Same Start?](../../README.md).
- **Older reports.** With labels alone, play each run separately. [Trial Pairs](../README.md) can also bound losses from task counts and handle its supported grouped reports.
- **Coverage.** Files found, first frames decoded and labels confirmed are different checks. In [one public report](study/README.md), ten references to `eval_episode_1.mp4` split four passes and six misses across folders. In [another](study/compatibility.json), the eight failed tasks led to eight verified files. The demo uses only our simulated clips.

Limits per run are 16 MiB of JSON, 2,048 tasks, 50,000 trials and 110,000 selected files. Clip matching accepts ASCII letters and digits in group names, plus `_`, `-` and `.` after the first character. Playback is limited to 512 MiB per clip. Marks need a secure context with Web Crypto and clips up to 128 MiB. Restore reads at most 4 GiB per pass.

## Reproduce

From `starts/pairs/replay` in this repository, run the following. Building and checking the data need Python and Node.js only.

```sh
python3 -I -S build.py --check
node tests/core.cjs
python3 -I -S tests/collect_cases.py
node study/verify.cjs
```

For browser checks, install Python Playwright and the target engines. Run `python3 tests/browser.py --channel chrome`, then repeat with `firefox` and `webkit`. Chrome must be installed for the first command. [Study and optional playback fixtures](study/README.md).

The [simulation](demo/simulate.py) uses two actuated slides and scripted pusher offsets. The four scene IDs repeat across runs. Seeds 41–44 are deterministic pairing tokens. A win requires a puck center within 26 mm of the target in the final recorded frame. No policy weights are used.

```sh
python3 demo/simulate.py
python3 demo/simulate.py --save new-runs
python3 demo/freeze.py new-runs new-runs.zip
```

Rendering was tested with Python 3.11, MuJoCo 3.3.0, NumPy 1.26.4 and FFmpeg 8.1 with H.264 encoding. Rendering needs an OpenGL context. Codec and platform versions can change the bytes. The builder pins the bundled [sample](demo/runs.zip) by digest.

[Apache 2.0](../../../LICENSE) · [Credits](NOTICE) · [Report a problem with an invented example](https://github.com/tryu-ai/robot-shiftmix/issues)
