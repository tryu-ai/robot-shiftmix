# SPDX-License-Identifier: Apache-2.0
"""Make a single clip's elapsed-time subtitles from real frame timestamps."""

from __future__ import annotations
import argparse
from dataclasses import dataclass
from fractions import Fraction
import math
from pathlib import Path
import re
import sys

MAX_ROWS = 120_000
MAX_BYTES = 10 * 1024**2
REAL = "observation.capture_timestamp"


def rate(value):
    s = str(value).strip()
    if re.fullmatch(r"[1-9][0-9]{0,5}(?:/[1-9][0-9]{0,4}|\.[0-9]{1,4})?", s):
        f = Fraction(s)
        if 1 <= f <= 240:
            return f
    raise ValueError("Use a playback rate from 1 to 240 fps, e.g. 15 or 30000/1001.")


def number(s, j):
    if len(s) > 40 or not re.fullmatch(
        r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,2})?", s
    ):
        raise ValueError(f"Invalid time at line {j}. Expected seconds.")
    value = float(s)
    if not 0 <= value < 1e10:
        raise ValueError(f"Time out of bounds at line {j}.")
    return value


@dataclass(frozen=True)
class Clip:
    fps: Fraction
    elapsed: tuple[float, ...]
    peak: float
    peak_at: int

    @property
    def duration(self):
        return len(self.elapsed) / float(self.fps)

    def timestamp(self, i):
        return (1000 * i * self.fps.denominator) // self.fps.numerator


def parse_csv(raw, fps):
    if len(raw) > MAX_BYTES:
        raise ValueError("At most 10 MiB per timing file.")
    rate_hz = rate(fps)
    lines = (
        raw.removeprefix("\ufeff")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .rstrip("\n")
        .split("\n")
    )
    delim = "\t" if "\t" in lines[0] else ","
    keys = [k.strip() for k in lines[0].split(delim)]
    keys = ["capture_s" if k == REAL else k for k in keys]
    if len(keys) != len(set(keys)) or not {"frame_index", "capture_s"} <= set(keys) <= {
        "frame_index",
        "capture_s",
        "timestamp",
    }:
        raise ValueError("Expected frame_index,capture_s and optionally timestamp.")
    if not 3 <= len(lines) <= MAX_ROWS + 1:
        raise ValueError("Expected 2 to 120,000 frames.")
    elapsed = []
    last = -1.0
    peak = 0.0
    peak_at = 0
    for i, row in enumerate(lines[1:]):
        line = i + 2
        cells = [s.strip() for s in row.split(delim)]
        if len(row) > 140 or len(cells) != len(keys):
            raise ValueError(f"Wrong number or size of fields at line {line}.")
        d = dict(zip(keys, cells, strict=True))
        if d["frame_index"] != str(i):
            raise ValueError(
                f"Expected frame {i} at line {line}. Check for a missing or repeated sample."
            )
        current = number(d["capture_s"], line)
        if i == 0:
            zero = current
        if current <= last or (i > 0 and current - zero <= elapsed[-1]):
            raise ValueError(f"Capture time must increase at line {line}.")
        if "timestamp" in d:
            ideal = i * rate_hz.denominator / rate_hz.numerator
            if abs(number(d["timestamp"], line) - ideal) > max(1e-5, ideal * 1.2e-7):
                raise ValueError(
                    f"Playback timestamp conflicts with frame index / fps at line {line}."
                )
        if i and current - last > peak:
            peak, peak_at = current - last, i
        elapsed.append(current - zero)
        last = current
    if elapsed[-1] >= 86400 or len(elapsed) >= 86400 * rate_hz:
        raise ValueError("Supply a single clip under 24 hours.")
    return Clip(rate_hz, tuple(elapsed), peak, peak_at)


def stamp(ms, sep):
    h, t = divmod(ms, 3600000)
    m, t = divmod(t, 60000)
    s, t = divmod(t, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{t:03d}"


def milliseconds(seconds):
    """Match Math.round on finite, nonnegative input, including half milliseconds."""
    x = seconds * 1000
    return math.floor(x) + int((x - math.floor(x)) >= 0.5)


def subtitle(clip, kind):
    if kind not in ("srt", "vtt"):
        raise ValueError("Unknown caption type.")
    sep = "," if kind == "srt" else "."
    cues = ["WEBVTT", ""] if kind == "vtt" else []
    for i, t in enumerate(clip.elapsed):
        first = stamp(clip.timestamp(i), sep)
        end = stamp(clip.timestamp(i + 1), sep)
        millis = milliseconds(t)
        cues.extend(
            [
                str(i + 1),
                f"{first} --> {end}",
                f"Capture +{stamp(millis, '.')}   |   #{i}",
                "",
            ]
        )
    return "\n".join(cues) + "\n"


def timing_csv(frame_ids, capture, playback=None):
    text = ["frame_index,capture_s" + (",timestamp" if playback is not None else "")]
    if playback is not None and len(frame_ids) != len(playback):
        raise ValueError("Missing playback samples.")
    for i, (f, t) in enumerate(zip(frame_ids, capture, strict=True)):
        text.append(f"{f},{t}" + (f",{playback[i]}" if playback is not None else ""))
    return "\n".join(text) + "\n"


def from_parquet(path, episode, field):
    try:
        import pyarrow.parquet as pq
        import pyarrow.compute as pc
    except ImportError:
        raise ValueError(
            "Parquet input needs pyarrow. Plain CSV input uses only Python."
        ) from None
    src = pq.ParquetFile(path)
    names = set(src.schema_arrow.names)
    if (
        field in ("timestamp", "frame_index", "episode_index")
        or not {"frame_index", field} <= names
    ):
        raise ValueError(
            "An independent acquisition column in seconds is required. A nominal timestamp cannot recover it."
        )
    selected = ["frame_index", field]
    if "timestamp" in names:
        selected.append("timestamp")
    if "episode_index" in names:
        if episode is None or episode < 0:
            raise ValueError("Choose one episode with --episode INDEX.")
        selected.append("episode_index")
    elif episode is not None:
        raise ValueError("No episode_index field.")
    count = 0
    ids, times = [], []
    media = [] if "timestamp" in selected else None
    for batch in src.iter_batches(
        batch_size=65536, columns=selected, use_threads=False
    ):
        if episode is not None:
            batch = batch.filter(pc.equal(batch.column("episode_index"), episode))
        count += len(batch)
        if count > MAX_ROWS:
            raise ValueError("Too many frames.")
        ids.extend(batch.column("frame_index").to_pylist())
        times.extend(batch.column(field).to_pylist())
        if media is not None:
            media.extend(batch.column("timestamp").to_pylist())
    return timing_csv(ids, times, media)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "file", type=Path, help="A single clip's CSV or a local frame table (.parquet)"
    )
    p.add_argument("--episode", type=int, help="Episode index within a Parquet file")
    p.add_argument(
        "--capture",
        default=REAL,
        help="Real capture-time column in Parquet, in seconds",
    )
    p.add_argument(
        "--fps", required=True, help="Playback rate e.g. 15, 30 or 30000/1001"
    )
    p.add_argument(
        "--format",
        choices=("csv", "srt", "vtt"),
        default="srt",
        help="csv contains only frame index and relative acquisition seconds",
    )
    p.add_argument(
        "--out", type=Path, help="Write a new file instead of standard output"
    )
    args = p.parse_args()
    try:
        if args.file.suffix.lower() == ".parquet":
            raw = from_parquet(args.file, args.episode, args.capture)
        else:
            if args.episode is not None or args.capture != REAL:
                raise ValueError("Use --episode or --capture only for a Parquet input.")
            if args.file.stat().st_size > MAX_BYTES:
                raise ValueError("CSV exceeds 10 MiB.")
            raw = args.file.read_text(encoding="utf-8")
        clip = parse_csv(raw, args.fps)
        text = (
            timing_csv(range(len(clip.elapsed)), clip.elapsed)
            if args.format == "csv"
            else subtitle(clip, args.format)
        )
        if args.out:
            with args.out.open("xb") as out:
                out.write(text.encode("ascii"))
        else:
            sys.stdout.buffer.write(text.encode("ascii"))
        print(
            f"{len(clip.elapsed)} frames | playback {clip.duration:.3f}s | capture {clip.elapsed[-1]:.3f}s | largest gap {clip.peak:.3f}s before #{clip.peak_at}",
            file=sys.stderr,
        )
    except FileExistsError:
        p.error("Output exists. Choose a new filename.")
    except (OSError, UnicodeError):
        p.error("Check the input path, output permissions and file encoding.")
    except ValueError as err:
        p.error(str(err))


if __name__ == "__main__":
    main()
