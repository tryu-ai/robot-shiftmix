# SPDX-License-Identifier: Apache-2.0
"""Build bilingual, self-contained pages from checked local bytes. Python 3.10+."""

import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
GH = "https://github.com/tryu-ai/robot-shiftmix"
HOME = "https://tryu-ai.github.io/robot-shiftmix/"
BASE = HOME + "minute/"
PIN = "https://huggingface.co/datasets/RoboColosseum/RoboColosseum-25K/tree/92ce78c1e34068547a8a7759736671081373316b"
MB = "https://github.com/Vanilagy/mediabunny/tree/58f25e184a75d9a83406c5d2e5c20d385aee325f"
PAPER = "https://arxiv.org/abs/2611.02497"
TITLES = [
    "给机器人演示标倍速和采集时间，直接在浏览器导出静音 MP4。看 869 次真机成功如何被三种时钟计数。",
    "Add a speed and timing strip to a robot demo in your browser. Compare three clocks across 869 successful real-world robot trials.",
]
BAR_NAMES = [
    ("视频播放", "Playback"),
    ("采集跨度", "Capture span"),
    ("记录起止", "Logged interval"),
]
COLORS = ["#355daa", "#006556", "#b9472b"]


def b64(raw):
    return b64encode(raw).decode("ascii")


def digest(s):
    return b64(sha256(s.encode("utf-8")).digest())


def read(fn):
    return (HERE / fn).read_text(encoding="utf-8")


def exact(raw, h):
    if sha256(raw).hexdigest() != h:
        raise ValueError("Sample or dependency differs from the pinned version")
    return raw


def build(zh):
    lang = 0 if zh else 1
    basepath = BASE + ("zh/" if zh else "")
    charts = json.loads(read("study/charts.json"))
    pooled = charts["clocks"]["pooled"]
    if (
        [a[60] for a in pooled["series"]] != [869, 207, 89]
        or pooled["shared"] != 7669
        or pooled["matrix"]["decisive"]
        != {"both": 28, "neither": 7580, "winner_only": 1469, "other_only": 1}
    ):
        raise ValueError("Review revised story before publishing")
    with ZipFile(HERE / "../starts/pairs/replay/demo/runs.zip") as z:
        clip = exact(
            z.read("A/videos/puck_0/eval_episode_0.mp4"),
            "33b63dc8fefd7fc9e6450f26d512344bf48a670caf293bdaf06d1743d8372505",
        )
    demo = exact(
        (HERE / "demo/sim-2x.mp4").read_bytes(),
        "521f116cb853b14679ca055ac66f7c80cd4c124ed8695ac58b5c2e4443adf632",
    )
    lib = exact(
        (HERE / "vendor/mediabunny.js").read_bytes(),
        "5078744d806a3966dad9bc2051d6945756811b504e4cba62fc93a7fd64785487",
    ).decode()
    data = dict(raw=b64(clip), demo=b64(demo), base=BASE, charts=charts)
    payload = json.dumps(data, separators=(",", ":"), sort_keys=True).replace(
        "<", "\\u003c"
    )
    css = read("src/style.css")
    js = "\n".join(
        [
            '"use strict";',
            "const BUILT=" + payload + ";",
            read("src/strip.js"),
            read("src/movie.js"),
            read("src/app.js"),
        ]
    )
    if any("</script" in x.lower() for x in (lib, js)):
        raise ValueError("Not safe to inline")
    bars = []
    for i, (name, palette) in enumerate(zip(BAR_NAMES, COLORS)):
        value = pooled["series"][i][60]
        bars.append(
            f'<div class="barchart"><div class="row"><span>{name[lang]}</span><b id="count{i}">{value}</b></div><svg aria-hidden="true" width="100%" height="14"><rect id="bar{i}" width="{100 * value / 869:.5f}%" height="14" fill="{palette}"/></svg></div>'
        )
    rows = []
    for k in charts["tests"]:
        name = (str(k["cap"]) + "s") if k["cap"] else ("不限" if zh else "No limit")
        attr = ' class="main"' if k["cap"] == 60 else ""
        rows.append(
            f'<tr{attr}><th scope="row">{name}</th><td>{k["h"]:g}</td><td>{k["q"]:g}</td><td>{k["delta"]:+.3f}</td></tr>'
        )
    notices = "\n\n".join(
        read(n) for n in ("NOTICE", "../LICENSE", "vendor/MPL-2.0.txt")
    )
    icon = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%231a3038'/%3E%3Ccircle cx='16' cy='16' r='10' stroke='%23bbf36c' stroke-width='2'/%3E%3Cpath d='M16 10v6l4 2' stroke='%23bbf36c' stroke-width='2' fill='none'/%3E%3C/svg%3E"
    vals = dict(
        DESC=TITLES[lang],
        LANG="zh-Hans" if zh else "en",
        ICON=icon,
        URL=basepath,
        BASE=BASE,
        HOME=HOME + ("#zh" if zh else ""),
        COVER="cover-zh.png" if zh else "cover.png",
        OTHER=BASE + ("" if zh else "zh/"),
        CODE=GH + "/tree/main/minute",
        PAPER=PAPER,
        DATA=PIN,
        MB=MB,
        LICENSE="https://www.mozilla.org/MPL/2.0/",
        BARS="\n".join(bars),
        FUTURE="\n".join(rows),
        NOTICES=escape(notices),
        CSS=css,
        SCRIPT=js,
        LIB=lib,
        LIBHASH=digest(lib),
        CSSHASH=digest(css),
        SCRIPTHASH=digest(js),
    )
    page = re.sub(
        r"\[\[([^|\]]+)\|([^\]]+)\]\]",
        lambda m: m.group(lang + 1),
        read("src/page.html"),
    )
    if "[[" in page or "]]" in page:
        raise ValueError("Untranslated page token")
    return re.sub(r"@([A-Z]+)@", lambda m: vals[m.group(1)], page).encode()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    arg = p.parse_args()
    for zh in [True, False]:
        dest = HERE / ("zh/index.html" if zh else "index.html")
        value = build(zh)
        if arg.check:
            if value != dest.read_bytes():
                raise ValueError("Generated page differs")
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(value)
        print(dest.relative_to(HERE), len(value), sha256(value).hexdigest()[:14])
