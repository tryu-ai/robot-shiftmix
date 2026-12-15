"""Build both self-contained pages and a deterministic, source-only Python kit."""

import argparse
from base64 import b64encode
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
STUDY = ROOT / "study"
SITE = "https://tryu-ai.github.io/robot-shiftmix/starts/"
REPO = "https://github.com/tryu-ai/robot-shiftmix"
LIB = (
    "https://github.com/RLinf/LIBERO-PRO/tree/d1e11fb181b8544487d27742c0caa3a4d46452ad"
)
SERVER = "https://github.com/RLinf/RPent/blob/e63e22a2bd1d9f3cfbf8f2b33403f0968270398e/components/sim/libero/env_server.py#L106-L135"
EXAMPLES = ("examples/left.csv", "examples/right.csv", "examples/plan.csv")
KIT = (
    "LICENSE",
    "NOTICE",
    "README.md",
    "README.zh.md",
    "startcheck.py",
    "repeat.py",
    "study/banks.csv",
    "study/LICENSE-LIBERO-PRO.txt",
    *EXAMPLES,
)


def text(p):
    return p.read_text(encoding="utf-8")


def records(p):
    with p.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def stats(rows):
    a = [r for r in rows if r["mode"] == "A"]
    b = [r for r in rows if r["mode"] == "B"]
    assert len(a) == len(b)
    cells = [0] * 4
    for r in a:
        cells[2 * int(r["state_changed"]) + int(r["agentview_image_changed"])] += 1
        assert bool(int(r["fixtures"])) == bool(int(r["pose_changed"] or "0"))
    poses = sum(int(r["fixtures"]) > 0 for r in a)
    matched = sum(
        all(
            r[k + "_changed"] == "0"
            for k in ("state", "agentview_image", "robot0_eye_in_hand_image")
        )
        for r in b
    )
    return {"cells": cells, "poses": poses, "matched": matched, "n": len(a)}


def evidence():
    panels = {
        k: records(STUDY / "evidence" / k / "pairs.csv")
        for k in ("primary", "secondary")
    }
    panels["all"] = panels["primary"] + panels["secondary"]
    stats_by_group = {k: stats(rows) for k, rows in panels.items()}
    assert stats_by_group["all"] == {
        "cells": [4, 33, 26, 17],
        "matched": 80,
        "poses": 50,
        "n": 80,
    }
    banks = [
        [r["suite"], int(r["task"]), int(r["states"]), r["file"]]
        for r in records(STUDY / "banks.csv")
    ]
    assert len(banks) == 160 and sum(item[2] == 0 for item in banks) == 4
    return {
        "maps": json.loads(text(STUDY / "evidence/maps.json")),
        "panels": stats_by_group,
        "examples": [text(ROOT / k) for k in EXAMPLES],
        "banks": banks,
        "site": SITE,
    }


def choose(s, zh):
    return re.sub(r"\[\[([^|\n]*?)\|([^\n]*?)\]\]", lambda m: m[1] if zh else m[2], s)


def pick(key, label, accept):
    return f'<label for="{key}">{label}<input type="file" autocomplete="off" id="{key}" accept="{accept}"></label>'


def javascript():
    data = json.dumps(
        evidence(), separators=(",", ":"), ensure_ascii=True, sort_keys=True
    ).replace("<", r"\u003c")
    js = "\n".join(
        (text(SRC / "check.js"), "const DATA=" + data + ";", text(SRC / "ui.js"))
    )
    assert "</script" not in js.lower()
    return js


def html(zh, js):
    out = text(SRC / "page.html").replace("@METHOD@", text(SRC / "method.html"))
    values = {
        "@SITE@": SITE,
        "@CANON@": SITE + ("zh/" if zh else ""),
        "@REPO@": REPO + "/tree/main/starts",
        "@LIB@": LIB,
        "@SERVER@": SERVER,
        "@LANG@": "zh-Hans" if zh else "en",
        "@LOCAL@": "../" if zh else "",
        "@PARENT@": "../../index.html#zh" if zh else "../index.html#en",
        "@ALT@": "../index.html" if zh else "zh/index.html",
        "@SUFFIX@": ".zh" if zh else "",
        "@COVER@": "cover-zh.png" if zh else "cover.png",
        "@PICS@": pick("picA", "[[画面 A|Image A]]", ".png,image/png")
        + pick("picB", "[[画面 B|Image B]]", ".png,image/png"),
        "@LOGS@": pick("left", "[[清单 A|Manifest A]]", ".csv")
        + pick("right", "[[清单 B|Manifest B]]", ".csv")
        + pick("plan", "[[计划（可选）|Plan (optional)]]", ".csv"),
    }
    for k, v in values.items():
        out = out.replace(k, v)
    out = choose(out, zh)
    assert "[[" not in out and "]]" not in out
    for name in ("README.md", "README.zh.md", "NOTICE", "study/plan.md"):
        out = out.replace(
            f"/tree/main/starts/{name}" + '"', f"/blob/main/starts/{name}" + '"'
        )
    css = text(SRC / "style.css")
    style_digest = b64encode(sha256(css.encode()).digest()).decode()
    credits = "\n".join(
        text(p)
        for p in (
            ROOT / "NOTICE",
            STUDY / "LICENSE-LIBERO-PRO.txt",
            ROOT.parent / "LICENSE",
        )
    )
    assert "<" not in credits
    digest = b64encode(sha256(js.encode()).digest()).decode()
    out = (
        out.replace("@CSS@", css)
        .replace("@STYLEHASH@", style_digest)
        .replace("@CREDITS@", credits)
        .replace("@HASH@", digest)
        .replace("@JS@", js)
    )
    assert not re.search(r"@[A-Z]+@", out)
    return out


def kit():
    with zipfile.ZipFile(
        ROOT / "startcheck.zip", "w", compression=zipfile.ZIP_STORED
    ) as z:
        for key in KIT:
            info = zipfile.ZipInfo("startcheck/" + key, (2026, 12, 15, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            p = ROOT.parent / key if key == "LICENSE" else ROOT / key
            z.writestr(info, p.read_bytes())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pages-only", action="store_true")
    args = cli.parse_args()
    js = javascript()
    for zh in (False, True):
        dest = ROOT / ("zh" if zh else "") / "index.html"
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(html(zh, js).encode("utf-8"))
    if not args.pages_only:
        kit()


if __name__ == "__main__":
    main()
