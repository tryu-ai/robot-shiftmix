# SPDX-License-Identifier: Apache-2.0
"""Create local clips with numbered frame stripes and round-trip timing tests."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from hashlib import sha256
import sys
from fractions import Fraction
from types import SimpleNamespace
from PIL import Image, ImageChops, ImageStat

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import render  # noqa: E402
import stamp  # noqa: E402


def eq(cond):
    if not cond:
        raise ValueError("Timing test failed")


def rejects(opts):
    try:
        render.render(opts)
    except ValueError:
        return
    raise ValueError("Invalid input accepted")


def source(root, fps, n, variant=""):
    path = root / f"source{variant}.mp4"
    opts = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "320x160",
        "-framerate",
        str(fps),
        "-i",
        "pipe:0",
    ]
    if variant == "vfr":
        opts += ["-vf", "select='not(eq(n,4))'", "-fps_mode", "vfr"]
    # A single solid stripe carries an exact frame index, independent of the strip.
    with subprocess.Popen(
        opts
        + ["-an", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "12", str(path)],
        stdin=subprocess.PIPE,
    ) as proc:
        for i in range(n):
            im = Image.new("RGB", (320, 160), (30, 50, 60))
            left = 6 * (i % 50) + 4
            im.paste((251, 249, 234), (left, 0, left + 4, 160))
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        eq(proc.wait() == 0)
    return path


def opts(src, out, **kw):
    d = dict(
        file=src,
        out=out,
        speedup=None,
        times=None,
        episode=None,
        capture=stamp.REAL,
        label=None,
        simulation=True,
    )
    d.update(kw)
    return SimpleNamespace(**d)


def compare(o):
    original = render.probe(o.file)
    previous = sha256(o.file.read_bytes()).hexdigest()
    render.render(o)
    eq(previous == sha256(o.file.read_bytes()).hexdigest())
    after = render.probe(o.out, True)
    data = subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(o.out),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ]
    )
    stride = after.height * after.width * 3
    eq(len(data) == stride * after.frames)
    t = render.timing_file(original, o)
    for i in range(after.frames):
        frame = Image.frombytes(
            "RGB", (after.width, after.height), data[i * stride : (i + 1) * stride]
        )
        band = frame.crop((0, original.height, after.width, after.height))
        expected_fields = render.label(i, original, o, t)
        target = Image.frombytes(
            "RGB", band.size, render.paint(after.width, expected_fields, o.simulation)
        )
        diff = ImageStat.Stat(ImageChops.difference(band, target))
        eq(max(diff.mean) < 14)
        stripe = 4 + 6 * ((i * (o.speedup or 1)) % 50)
        bright = [p for p in range(320) if frame.getpixel((p, 60))[0] > 172]
        eq(bright == list(range(stripe, stripe + 4)))
    rejects(o)
    return after.frames


def main():
    total = 0
    with TemporaryDirectory() as name:
        root = Path(name)
        source_vfr = source(root, 30, 35, "vfr")
        rejects(opts(source_vfr, root / "variable.mp4", speedup=2))
        for j, rate in enumerate(
            (15, 25, 30, Fraction(30000, 1001), Fraction(24000, 1001), 60)
        ):
            n = 71
            src = source(root, rate, n, str(j))
            eq(render.probe(src).fps == rate)
            dead = root / f"off{j}.csv"
            dead.write_text(stamp.timing_csv(range(n - 1), range(n - 1)))
            rejects(opts(src, root / f"misaligned{j}.mp4", times=dead))
            eq(not (root / f"misaligned{j}.mp4").exists())
            cv = root / f"demo{j}.csv"
            cv.write_text(
                stamp.timing_csv(
                    range(n),
                    [x / float(rate) + (5 if x >= 23 else 0) for x in range(n)],
                )
            )
            for mode, kw in enumerate(
                (dict(times=cv), dict(speedup=3), dict(label=1.25))
            ):
                o = opts(src, root / f"result{j}-{mode}.mp4", **kw)
                total += compare(o)
            rejects(opts(src, src, speedup=3))
            rejects(opts(src, root / "zero.mp4", label=0))
            rejects(opts(src, root / "short.mp4", speedup=120))
    print("Verified rendered frame order and strip pixels:", total)


if __name__ == "__main__":
    main()
