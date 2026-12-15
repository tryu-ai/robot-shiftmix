"""Build two static, offline-capable pages from pinned local summaries."""

from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import argparse
import csv
import json
import re

BASE = Path(__file__).resolve().parent
SRC = BASE / "src"
STUDY = BASE / "study"
RESET = STUDY / "reset"
SITE = "https://tryu-ai.github.io/robot-shiftmix/starts/pairs/"
GH = "https://github.com/tryu-ai/robot-shiftmix"
REPO = GH + "/tree/main/starts/pairs"
FILE = GH + "/blob/main/starts/pairs/"
ADAPTER = "https://github.com/huggingface/lerobot/blob/56d1c5b1829bb3f06e719f1bd80441bb117de77d/src/lerobot/sim/integrations/libero.py#L375-L387"
EVAL = "https://github.com/huggingface/lerobot/blob/8912ef53d00283fb39fcceeeda51c014ad547f6a/src/lerobot/scripts/lerobot_eval.py#L765-L797"
LABELS = {
    "repeat": "[[原样重复|Exact repeat]]",
    "seed": "[[只改种子|Seed changed]]",
    "row": "[[只换状态行|Row changed]]",
}


def text(p):
    return p.read_text(encoding="utf-8")


def read(p):
    return json.loads(text(p))


def evidence():
    stats = {}
    with (RESET / "pairs.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for arm in LABELS:
        sub = [r for r in rows if r["arm"] == arm]
        assert len(sub) == 100
        a = [int(r["pixels"]) for r in sub]
        b = [int(r["over_one"]) for r in sub]
        stats[arm] = [sum(i > 0 for i in a), sum(i > 0 for i in b), min(a), min(b)]
    assert stats["seed"][3] == 2006 and stats["row"][3] == 5966
    assert stats["repeat"] == [0] * 4
    facts = read(STUDY / "facts.json")
    assert facts["nine"]["both"]["total"]["lost"] == 13
    assert facts["tie"]["both"]["total"]["paired"] == 0
    assert facts["tie"]["slot"]["total"]["conflicts"] == 100
    assert facts["old"]["both"]["bounds"]["maxLost"] == 15
    return {
        "cases": facts,
        "sources": read(STUDY / "sources.json"),
        "before": text(BASE / "examples/before.json"),
        "after": text(BASE / "examples/after.json"),
        "keys": stats,
        "maps": read(RESET / "examples.json"),
        "site": SITE,
    }


def digest(s):
    return b64encode(sha256(s.encode("utf-8")).digest()).decode()


def card(arm, s):
    return f"""<figure>
    <h3>{s}</h3>
    <strong id="{arm}-pairs"></strong>
    <canvas role="img" id="{arm}-map" width="256" height="256"></canvas>
    <figcaption><span id="{arm}-pixels"></span></figcaption>
    </figure>"""


def html(zh, data):
    content = text(SRC / "page.html").replace("@PROBE@", text(SRC / "probe.html"))
    inline = json.dumps(data, ensure_ascii=True, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    js = "\n".join(
        [text(SRC / "pair.js"), "const DATA=" + inline + ";", text(SRC / "ui.js")]
    )
    css = text(SRC / "style.css")
    assert "</script" not in js.lower() and "</style" not in css.lower()
    a, b = data["sources"]["cases"]["nine"]
    slots = {
        "LANG": "zh-Hans" if zh else "en",
        "SITE": SITE,
        "CANON": SITE + ("zh/" if zh else ""),
        "ALT": "../index.html" if zh else "zh/index.html",
        "PARENT": "../../zh/index.html" if zh else "../index.html",
        "REPO": REPO,
        "COVER": "cover-zh.png" if zh else "cover.png",
        "GUIDE": FILE + ("README.zh.md" if zh else "README.md"),
        "CREDIT": FILE + "NOTICE",
        "STUDY": FILE + "study/README.md",
        "PLAN": FILE + "study/reset/plan.md",
        "ADAPTER": ADAPTER,
        "EVAL": EVAL,
        "A": data["sources"]["files"][str(a)]["source"],
        "B": data["sources"]["files"][str(b)]["source"],
        "MAPS": "\n".join(card(k, v) for k, v in LABELS.items()),
    }
    for key, value in slots.items():
        content = content.replace("@" + key + "@", value)
    content = re.sub(
        r"\[\[([^|\n]*?)\|([^\n]*?)\]\]", lambda m: m[1] if zh else m[2], content
    )
    assert "[[" not in content
    credits = "\n".join(
        text(p)
        for p in (
            BASE / "NOTICE",
            BASE.parent / "study/LICENSE-LIBERO-PRO.txt",
            BASE.parent.parent / "LICENSE",
        )
    )
    assert "-->" not in credits
    content = (
        content.replace("@CREDITS@", credits)
        .replace("@STYLEHASH@", digest(css))
        .replace("@CSS@", css)
    )
    content = content.replace("@HASH@", digest(js)).replace("@JS@", js)
    assert not re.search(r"@[A-Z]+@", content)
    return content


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    data = evidence()
    for zh in (False, True):
        out = BASE / ("zh/index.html" if zh else "index.html")
        s = html(zh, data)
        if args.check:
            if text(out) != s:
                raise SystemExit("Stale build: " + out.relative_to(BASE).as_posix())
        else:
            out.write_text(s, encoding="utf-8", newline="\n")
        print(out.relative_to(BASE), len(s.encode("utf-8")))


if __name__ == "__main__":
    main()
