# Frame Clock

[**Make a silent MP4**](https://tryu-ai.github.io/robot-shiftmix/minute/) · [Compare three clocks](https://tryu-ai.github.io/robot-shiftmix/minute/#study) · [简体中文](README.zh.md) · [Example video](demo/sim-2x.mp4)

[![Simulation of a puck being pushed, with 2× speed and source time below the image](cover.png)](https://tryu-ai.github.io/robot-shiftmix/minute/)

Keep the entire picture and add timing **below** it. Choose a local clip, set the speed, then download a new MP4. Or try the built-in 65-frame simulation. No account or upload. Save the [single HTML file](https://raw.githubusercontent.com/tryu-ai/robot-shiftmix/main/minute/index.html) as `frame-clock.html` to work offline.

## Which setting fits?

| Your material | Choose | What viewers see |
| --- | --- | --- |
| Uncut, real-time footage | Speed up by an integer N, 2–120 | Every Nth frame, starting at 0. Nx plus the source frame's original playback time |
| A clip already edited to one known speed | Label only, 0.001–1,000× | The multiplier you supply and the position in the clip. No speed change |
| One acquisition timestamp per video frame | Frame times | Capture time since the first sample and the next sampling interval divided by one playback frame period. The last frame says END |

At 25 fps, a jump of 0.8 seconds between two acquisitions takes one 0.04-second frame interval to show. The strip reads **20x to next sample**. The robot's motion during the gap is unknown. Watch for cuts, skipped frames, and time-lapse exports. The tool cannot infer the original speed or verify the input's provenance.

Mark simulations explicitly. Split footage at speed changes. Review legibility in the final edit. [RoboCup@Home criterion S-V7](https://athome.robocup.org/rules/submission-review-criteria/) scores sustained speed labels. [IEEE RAS video guidance](https://www.ieee-ras.org/publications/how-to-make-a-good-robot-video/) also discusses edits, power and assistance.

## Bring a recording

Use a single H.264, constant-rate MP4 starting at zero, with square pixels, no rotation and standard dynamic range. Even dimensions, width 320–1,920, height 128–1,920, at most 2,073,600 pixels. Browser limits are 1–60 fps, 180 seconds, 256 MiB input and an estimated 132 MiB encoded video budget. H.264 decoding and encoding via WebCodecs depend on your device. The output is re-encoded, silent and taller. Check any resolution or audio requirements before submitting.

The browser works with local files in memory. All processing code, sample footage, license notices and aggregate data are inside the HTML. The app sends no requests during processing and stores no clip history. Downloaded videos still show everything in the original frames. The study link shares only a public robot group and time cutoff.

### Optional timing table

For the **Frame times** option only, use a numeric UTF-8 CSV or TSV with one row per frame, in order. Start at frame 0. For this three-frame example, choose 25 fps.

```csv
frame_index,capture_s,timestamp
0,135.70,0
1,135.74,0.04
2,136.54,0.08
```

- `capture_s` or `observation.capture_timestamp` must contain strictly increasing acquisition times in seconds. The optional `timestamp` column checks the playback schedule against frame number / fps.
- No quoted cells or extra columns. Two to 120,000 frames, at most 10 MiB, less than one day. Enter the exact rate, e.g. `30000/1001`.
- No video needed for SRT or WebVTT. Each cue covers one nominal frame, at millisecond precision. Players may skip fast cues. Render the strip when every label must survive playback.

## Local scripts

Use Python 3.11+ in this directory. CSV subtitles require only the standard library. For MP4 export install Pillow 10.1+ and FFmpeg with `ffprobe` and `libx264` on PATH. To read Parquet install PyArrow. Tested with Pillow 13.0.0, FFmpeg 8.1 and PyArrow 26.0.1.

```sh
# Run in minute/. Choose new file names.
unzip -n ../starts/pairs/replay/demo/runs.zip A/videos/puck_0/eval_episode_0.mp4 -d example
python render.py example/A/videos/puck_0/eval_episode_0.mp4 --speedup 2 --simulation --out demo-out.mp4

# Examples with your own clips or timestamps
python render.py edited.mp4 --label 1.5 --out labeled.mp4
python render.py clip.mp4 --times times.csv --out timed.mp4
python stamp.py times.csv --fps 25 --format vtt --out times.vtt
python stamp.py file-000.parquet --episode 0 --fps 15 --format csv --out relative.csv
```

`render.py` also accepts MOV and larger constant-rate clips, up to 4,096 pixels on either axis, 1–240 fps and 120,000 frames. Output files must be new on a filesystem that supports hard links. A speed-up keeps `ceil(frames / N)` frames at the original frame rate. The last one can extend the result by less than a frame versus exact division.

For Parquet, choose one whole episode in one file with `--episode` if `episode_index` exists. Override the default `observation.capture_timestamp` with `--capture` only for a genuine acquisition clock in seconds. The exported CSV contains only frame numbers and relative times. Match the exact frames and their order before using it.

## What changes at one minute?

In [one public release](https://huggingface.co/datasets/RoboColosseum/RoboColosseum-25K/tree/92ce78c1e34068547a8a7759736671081373316b), 7,669 paired trial records have three clocks. Of the 869 labeled successful, **869** fit one minute at nominal playback rates, **207** by acquisition span and **89** by logged start and end. Playback has an upper bound of 800 frames at 15 or 30 fps. None of the three identifies the instant of task success. [Explore the cutoffs](https://tryu-ai.github.io/robot-shiftmix/minute/#study/pooled/60) or [reproduce the analysis and its negative selection result](study/README.md).

## Build and check

```sh
python build.py --check
node tests/check.cjs
python tests/sequences.py
python tests/browser.py
```

Run `python build.py` after editing `src/`. The browser checks need Python Playwright, Chrome, Playwright Firefox and WebKit with H.264 support, plus FFmpeg. They load both pages offline, replace local clips, render, download and decode the outputs. `tests/covers.py` draws cover cards from the bundled simulation. [Rebuild the browser dependency](vendor/README.md).

Original code, analysis and demonstration under [Apache-2.0](../LICENSE). Mediabunny retains its [MPL-2.0 license](vendor/MPL-2.0.txt). [Sources and credits](NOTICE).
