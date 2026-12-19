"""Turn one complete grid into a plain SVG. No source paths or cursor data."""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
from xml.sax.saxutils import escape

AX = range(-30, 31, 2)
PROBES = [(0, 0), (10, -10), (10, 10), (-10, 10), (-10, -10)]


def parse(csv_file, *, include_ending=False):
    rows = {}
    tape = None
    end = None
    with csv_file.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, strict=True):
            if tape is None:
                tape = r["tape"]
                end = r.get("ending", "to_150")
            if (
                end not in ("as_recorded", "one_more", "to_150")
                or r.get("ending", "to_150") != end
            ):
                raise ValueError("Expected the same ending for every row.")
            k = int(r["x"]), int(r["y"])
            fraction = float(r["peak"])
            if r["tape"] != tape or k in rows or any(n not in AX for n in k):
                raise ValueError("Use one grid, with one row per cell.")
            if not 0 <= fraction <= 1.000000001 or int(r["ok"]) != int(fraction > 0.95):
                raise ValueError("Unexpected peak or threshold.")
            rows[k] = fraction
    if len(rows) != 961:
        raise ValueError("Expected all 961 cells.")
    return (rows, end) if include_ending else rows


def nearest(rows):
    failed = sorted((x * x + y * y, (x, y)) for (x, y), v in rows.items() if v <= 0.95)
    if not failed:
        return []
    return [xy for d, xy in failed if d == failed[0][0]]


def sheet(rows, zh, ending="to_150"):
    def L(a, b):
        return b if zh else a

    bg = "#faf9f2"
    ink = "#123b36"
    passcol = "#006653"
    failcol = "#dce4db"
    sub = "#526962"
    mark = "#b33817"
    short = L("One push, 961 starts", "同一次推，换 961 个起点")
    count = sum(v > 0.95 for v in rows.values())
    fence = nearest(rows)
    desc = L(
        f"{count} passes. Each cell moves the part by two units.",
        f"{count} 处过线。每格移动工件两个单位。",
    )
    v = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1160" height="742" viewBox="0 0 1160 742" role="img"><title>{short}</title><desc>{desc}</desc>',
        f'<rect width="1160" height="742" fill="{bg}"/>',
        '<g font-family="system-ui, sans-serif" fill="#123b36">',
    ]
    add = v.append

    def text(x, y, s, size, color=ink, weight=500, anchor="start"):
        add(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>'
        )

    def dot(a, b):
        return 83 + 17 * (15 + a // 2), 141 + 17 * (15 + b // 2)

    def coord(k):
        return "  ".join(f"{n:+}" if n else "0" for n in k)

    text(46, 63, short, 38, ink, 780)
    label = {
        "as_recorded": L("Last target", "录完即停"),
        "one_more": L("Hold +0.1 s", "多追 0.1 秒"),
        "to_150": L("Up to 15 s", "最长 15 秒"),
    }[ending]
    text(1111, 60, "ShiftMix   /   PushT   ·   " + label, 22, sub, 700, "end")
    add('<path d="M47 88H1113" stroke="#94a79e"/>')
    for (x, y), fraction in rows.items():
        i, j = dot(x, y)
        color = passcol if fraction > 0.95 else failcol
        add(
            f'<rect x="{i - 8}" y="{j - 8}" width="16" height="16" rx="2" fill="{color}"/>'
        )
    for x in range(-30, 31, 10):
        i, j = dot(x, x)
        text(i, 121, x, 16, sub, 500, "middle")
        text(64, j + 5, x, 16, sub, 500, "end")
    for k in fence:
        i, j = dot(*k)
        add(
            f'<path d="M{i - 4} {j - 4}l8 8m0-8l-8 8" fill="none" stroke="{mark}" stroke-width="3"/>'
        )
    i, j = dot(0, 0)
    add(
        f'<circle cx="{i}" cy="{j}" r="6" fill="none" stroke="#ffffff" stroke-width="3"/><circle cx="{i}" cy="{j}" r="6" fill="none" stroke="#0c2726" stroke-width="1.5"/>'
    )
    text(
        664,
        146,
        L("PASS   /   PEAK OVER 95%", "过线　/　峰值严格超过 95%"),
        19,
        sub,
        670,
    )
    text(660, 225, count, 74, passcol, 780)
    text(862, 223, "/ 961", 36, sub, 600)
    text(664, 277, L("Start shift (x, y)", "工件偏移 (x, y)"), 21, sub, 620)
    text(1108, 277, L("Peak", "峰值"), 21, sub, 620, "end")
    for index, k in enumerate(PROBES):
        y = 327 + index * 44
        ok = rows[k] > 0.95
        tone = passcol if ok else mark
        text(665, y, coord(k), 24, ink, 600)
        text(854, y, L("pass", "过") if ok else L("miss", "未过"), 19, tone, 700)
        text(1110, y, f"{100 * rows[k]:.3f}%", 24, ink, 660, "end")
    add('<path d="M665 530H1112" stroke="#94a79e"/>')
    if fence:
        dist = math.hypot(*fence[0])
        text(
            664,
            573,
            L(
                f"Nearest miss at {dist:.2f} units",
                f"距原位最近的未过点　{dist:.2f} 单位",
            ),
            24,
            mark,
            720,
        )
        text(
            664,
            612,
            L(
                f"× marks all {len(fence)} nearest misses.",
                f"叉号标出同样近的 {len(fence)} 处。",
            ),
            20,
            sub,
        )
    else:
        text(
            664,
            573,
            L("All tested starts passed.", "所测起点全部过线。"),
            23,
            passcol,
            720,
        )
    text(
        664,
        646,
        L("Circle = origin. Green = pass.", "圆圈是原位，绿色是过线的点。"),
        20,
        sub,
    )
    text(
        46,
        703,
        L(
            "Simulation units. One cell = 2. Right is +x, down is +y. Each cell counts once, regardless of frequency.",
            "单位是仿真坐标。每格 2，向右为正 x，向下为正 y。每个起点只试一次，未按实际出现频率加权。",
        ),
        18,
        sub,
    )
    add("</g></svg>")
    return "\n".join(v) + "\n"


def write(grid, out, zh=False):
    rows, ending = parse(grid, include_ending=True)
    data = sheet(rows, zh, ending)
    with out.open("x", encoding="utf-8") as f:
        f.write(data)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("grid", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--zh", action="store_true")
    args = ap.parse_args()
    write(args.grid, args.out, args.zh)
