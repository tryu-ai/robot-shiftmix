# SPDX-License-Identifier: Apache-2.0
"""Add a permanent timing strip under a single constant-rate clip. Video output is silent."""

from __future__ import annotations
import argparse
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import stamp  # noqa: E402

LOCAL = ["-protocol_whitelist", "file", "-format_whitelist", "mov"]


@dataclass(frozen=True)
class Video:
    width: int
    height: int
    fps: Fraction
    frames: int


def ensure(value, message):
    if not value:
        raise ValueError(message)


def probe(src, generated=False):
    ensure(
        src.is_file() and src.suffix.lower() in {".mp4", ".mov"},
        "Use a local MP4 or MOV file.",
    )
    base = ["ffprobe", "-v", "error", *LOCAL]
    cmd = [
        *base,
        "-show_entries",
        "stream=codec_type,width,height,sample_aspect_ratio,pix_fmt,color_transfer,r_frame_rate,avg_frame_rate,time_base,nb_frames:stream_side_data=rotation",
        "-of",
        "json",
        "-i",
        str(src.resolve()),
    ]
    res = subprocess.run(cmd, capture_output=True)
    ensure(res.returncode == 0, "Cannot inspect this clip with ffprobe.")
    tracks = json.loads(res.stdout)["streams"]
    videos = [v for v in tracks if v["codec_type"] == "video"]
    ensure(
        len(videos) == 1 and (not generated or len(tracks) == 1),
        "Expected one video stream.",
    )
    v = videos[0]
    ensure(
        not any(s.get("rotation") for s in v.get("side_data_list", [])),
        "Apply the rotation to the pixels before adding the strip.",
    )
    ensure(
        v.get("sample_aspect_ratio", "1:1") in ["1:1", "N/A"],
        "Export with square pixels.",
    )
    ensure(
        v.get("pix_fmt")
        in {"yuv420p", "yuvj420p", "nv12", "yuv422p", "yuv444p", "rgb24", "bgr24"}
        and v.get("color_transfer", "") not in ("smpte2084", "arib-std-b67"),
        "Use an 8-bit standard dynamic range clip.",
    )
    w, h = v["width"], v["height"]
    ensure(
        320 <= w <= 4096
        and 128 <= h <= (4608 if generated else 4096)
        and w % 2 == h % 2 == 0,
        "Use even dimensions, width 320–4096 and height 128–4096.",
    )
    fps = Fraction(v["r_frame_rate"])
    unit = Fraction(v["time_base"])
    ensure(
        1 <= fps <= 240 and 0 < unit <= 1 / fps, "Invalid time scale or playback rate."
    )
    ensure(int(v.get("nb_frames", 0)) <= stamp.MAX_ROWS, "At most 120,000 frames.")
    cmd = [
        *base,
        "-select_streams",
        "v:0",
        "-show_frames",
        "-show_entries",
        "frame=best_effort_timestamp,duration",
        "-of",
        "json",
        "-i",
        str(src.resolve()),
    ]
    res = subprocess.run(cmd, capture_output=True)
    ensure(res.returncode == 0 and not res.stderr, "Cannot decode all video frames.")
    frames = json.loads(res.stdout)["frames"]
    ensure(2 <= len(frames) <= stamp.MAX_ROWS, "Expected 2–120,000 video frames.")
    if v.get("nb_frames"):
        ensure(
            int(v["nb_frames"]) == len(frames), "Container and decoded counts differ."
        )
    step = float(1 / fps / unit)
    tolerance = min(0.100 * step, 1.01)
    for i, frame in enumerate(frames):
        pts = int(frame["best_effort_timestamp"])
        ensure(
            abs(pts - i * step) <= tolerance,
            "Expected a constant-rate clip starting at zero. Export a single uncut segment.",
        )
        if frame.get("duration"):
            ensure(
                abs(int(frame["duration"]) - step) <= tolerance,
                "Variable frame durations. Export a constant-rate clip first.",
            )
    return Video(w, h, fps, len(frames))


@lru_cache(maxsize=32)
def font(size):
    return ImageFont.load_default(size=size)


def fit(draw, text, max_width, size):
    while size > 8 and draw.textlength(text, font=font(size)) > max_width:
        size -= 1
    return font(size)


def tag(ratio):
    # Avoid calling a small positive speed "0x" or silently showing 1x at a boundary.
    if ratio < 0.001:
        return "<0.001x"
    if ratio > 99999:
        return ">99999x"
    if 0.9995 <= ratio <= 1.0005 and abs(ratio - 1) > 1e-9:
        return ">1x" if ratio > 1 else "<1x"
    return f"{ratio:.3f}".rstrip("0").rstrip(".") + "x"


def label(i, video, opts, timing):
    if timing:
        end = i + 1 == video.frames
        ratio = (
            (timing.elapsed[i + 1] - timing.elapsed[i]) * float(video.fps)
            if not end
            else 0
        )
        return (
            "END" if end else tag(ratio),
            "LAST SAMPLE" if end else "TO NEXT SAMPLE",
            "CAPTURE +" + stamp.stamp(stamp.milliseconds(timing.elapsed[i]), "."),
        )
    if opts.speedup:
        return (
            tag(opts.speedup),
            "SPEED-UP",
            "SOURCE +"
            + stamp.stamp(stamp.milliseconds(i * opts.speedup / video.fps), "."),
        )
    return (
        tag(opts.label),
        "PLAYBACK",
        "CLIP +" + stamp.stamp(stamp.milliseconds(i / video.fps), "."),
    )


def strip_height(w):
    return 2 * max(24, round(w * 0.049))


def paint(w, fields, sim):
    ratio, kind, time = fields
    h = strip_height(w)
    im = Image.new("RGB", (w, h), (17, 28, 43))
    d = ImageDraw.Draw(im)
    lime = (187, 243, 108)
    fg = (247, 247, 243)
    muted = (181, 196, 215)
    m = round(w * 0.025)
    split = round(w * 0.282)
    d.rectangle((0, 0, split, h), fill=lime)
    face = fit(d, ratio, split - 2 * m, round(h * 0.51))
    d.text((split / 2, h / 2), ratio, fill=(16, 36, 39), font=face, anchor="mm")
    desc = ("SIM  /  " if sim else "") + kind
    x = split + m
    d.text(
        (x, h * 0.27),
        desc,
        font=fit(d, desc, w - x - m, max(10, round(h * 0.22))),
        fill=muted,
        anchor="lm",
    )
    d.text(
        (x, h * 0.68),
        time,
        font=fit(d, time, w - x - m, max(12, round(h * 0.34))),
        fill=fg,
        anchor="lm",
    )
    return im.tobytes()


def timing_file(video, opts):
    if not opts.times:
        return None
    fps = video.fps
    raw = opts.times
    ensure(raw.is_file(), "Missing timing file.")
    if raw.suffix.lower() == ".parquet":
        txt = stamp.from_parquet(raw, opts.episode, opts.capture)
    else:
        ensure(
            opts.episode is None and opts.capture == stamp.REAL,
            "Use --episode or --capture with a Parquet input.",
        )
        ensure(raw.stat().st_size <= stamp.MAX_BYTES, "Timing file exceeds 10 MiB.")
        txt = raw.read_text(encoding="utf-8")
    timeline = stamp.parse_csv(txt, str(fps))
    ensure(
        len(timeline.elapsed) == video.frames,
        "Sample count differs from video. Provide one timestamp per frame.",
    )
    return timeline


def render(opts):
    dest = opts.out
    ensure(
        dest.suffix.lower() == ".mp4" and not os.path.lexists(dest),
        "Choose a new .mp4 output file.",
    )
    ensure(dest.parent.is_dir(), "Create the output folder first.")
    ensure(
        opts.speedup is None or 2 <= opts.speedup <= 120,
        "Use an integer speed-up from 2 through 120.",
    )
    ensure(
        opts.label is None
        or (math.isfinite(opts.label) and 0.001 <= opts.label <= 1000),
        "Use a known multiplier from 0.001 through 1000.",
    )
    ensure(
        opts.times or (opts.episode is None and opts.capture == stamp.REAL),
        "Use --episode and --capture only with --times.",
    )
    video = probe(opts.file)
    timing = timing_file(video, opts)
    step = opts.speedup or 1
    count = (video.frames + step - 1) // step
    ensure(count >= 2, "Use a longer source or a smaller speed-up.")
    add = strip_height(video.width)
    fps = video.fps
    fmt = f"{fps.numerator}/{fps.denominator}"
    tb = f"{fps.denominator}/{fps.numerator}"
    graph = (
        f"[0:v:0]select='not(mod(n,{step}))',settb={tb},setpts=N,format=yuv420p[a];"
        f"[1:v]settb={tb},setpts=N,format=yuv420p[b];"
        "[a][b]vstack=inputs=2:shortest=1[out]"
    )
    with TemporaryDirectory(dir=dest.parent) as tmp:
        target = Path(tmp).resolve() / "captioned.mp4"
        args = [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-xerror",
            "-nostdin",
            "-n",
            *LOCAL,
            "-noautorotate",
            "-i",
            str(opts.file.resolve()),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{video.width}x{add}",
            "-framerate",
            fmt,
            "-i",
            "pipe:0",
            "-filter_complex",
            graph,
            "-map",
            "[out]",
            "-an",
            "-sn",
            "-dn",
            "-map_metadata",
            "-1",
            "-map_chapters",
            "-1",
            "-fps_mode",
            "passthrough",
            "-threads",
            "4",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "16",
            "-movflags",
            "+faststart",
            str(target),
        ]
        with subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL
        ) as proc:
            for i in range(count):
                proc.stdin.write(
                    paint(video.width, label(i, video, opts, timing), opts.simulation)
                )
            proc.stdin.close()
            ensure(proc.wait() == 0, "Encoding failed. Check FFmpeg and libx264.")
        checked = probe(target, generated=True)
        ensure(
            checked == Video(video.width, video.height + add, fps, count),
            "Output frame check failed.",
        )
        # Only publish a complete result to a new name. Never replace the original.
        os.link(target, dest)
    print(
        f"Silent copy | {count} frames | {fmt} fps | {video.width} x {video.height + add} | source left intact"
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--out", type=Path, required=True, help="A new, silent MP4")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--speedup",
        type=int,
        help="Take every Nth source frame and mark Nx. Use a real-time source.",
    )
    mode.add_argument(
        "--label",
        type=float,
        help="Display a known multiplier on an already edited constant-speed clip",
    )
    mode.add_argument(
        "--times",
        type=Path,
        help="Frame-aligned CSV/Parquet. Show elapsed time and the next gap / media frame period.",
    )
    p.add_argument("--episode", type=int, help="Parquet episode index")
    p.add_argument(
        "--capture", default=stamp.REAL, help="Parquet capture-time column in seconds"
    )
    p.add_argument(
        "--simulation", action="store_true", help="Label the clip as a simulation"
    )
    try:
        render(p.parse_args())
    except FileNotFoundError:
        p.error("Check local files, ffmpeg and ffprobe on PATH.")
    except (
        KeyError,
        IndexError,
        ZeroDivisionError,
        subprocess.SubprocessError,
        OSError,
    ):
        p.error(
            "Cannot read or create the clip. Check format, timing, output name and FFmpeg."
        )
    except ValueError as err:
        p.error(str(err))


if __name__ == "__main__":
    main()
