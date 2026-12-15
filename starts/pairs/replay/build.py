"""Build the two self-contained HTML files using Python 3. No external packages."""

from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import argparse
import json
import re

BASE = Path(__file__).resolve().parent
SRC = BASE / "src"
SITE = "https://tryu-ai.github.io/robot-shiftmix/starts/pairs/"
GH = "https://github.com/tryu-ai/robot-shiftmix"
REL = "starts/pairs/replay/"
GITHUB = GH + "/tree/main/" + REL
RAW = "https://raw.githubusercontent.com/tryu-ai/robot-shiftmix/main/" + REL
DOWNLOAD = "https://tryu-ai.github.io/robot-shiftmix/" + REL
CODE = "https://github.com/huggingface/lerobot/blob/8912ef53d00283fb39fcceeeda51c014ad547f6a/src/lerobot/scripts/lerobot_eval.py#L690-L714"
PUBLIC = "https://github.com/Prithvijai/vla_panda_arm/blob/87751a722f7044490a0b75562c2a69ef9bf142d6/results/libero_eval/eval_info.json"
RUNS = "a91a2f714d83e182e5b5fc3df6d2a40fc55c545b8d40a80cfeec5350c8729ff0"


def b64(data):
    return b64encode(data).decode("ascii")


def digest(s):
    return b64(sha256(s.encode("utf-8")).digest())


def sample():
    raw = BASE / "demo/runs.zip"
    if sha256(raw.read_bytes()).hexdigest() != RUNS:
        raise ValueError("Changed ZIP")
    out = {}
    with ZipFile(raw) as f:
        assert len(f.infolist()) == 12 and f.testzip() is None
        trace = json.loads(f.read("trace.json"))
        for k in "AB":
            report = f.read(k + "/eval_info.json")
            side = out[k] = {"report": b64(report), "media": {}, "trace": []}
            rows = [v for v in trace if v["side"] == k]
            for i, v in enumerate(rows):
                path = f"videos/puck_{i}/eval_episode_0.mp4"
                data = f.read(k + "/" + path)
                assert data[4:8] == b"ftyp" and sha256(data).hexdigest() == v["sha256"]
                side["media"][path] = b64(data)
                side["trace"].append(v["end_mm"])
    return json.dumps(out, separators=(",", ":"))


def inputs(side):
    return f"""<div class="input">
  <b>[[第 {side} 轮|Run {side}]]</b>
  <small id="summary{side}"></small>
  <div class="buttons"><button type="button" id="folder{side}" class="dark">[[选择文件夹 {side}|Choose folder {side}]]</button>
   <input type="file" id="inputfolder{side}" webkitdirectory multiple hidden>
   <button type="button" id="report{side}">[[仅报告 {side}|JSON only {side}]]</button>
   <input type="file" id="inputreport{side}" accept=".json,application/json" hidden></div></div>"""


def render(zh):
    strings = (SRC / "page.html").read_text(encoding="utf-8").strip()
    strings = strings.replace("@SOURCES@", inputs("A") + inputs("B"))
    strings = re.sub(
        r"\[\[([^\]|]*)\|([^\]]*)\]\]", lambda m: m[1 if zh else 2], strings
    )
    assert "[[" not in strings
    css = (SRC / "style.css").read_text(encoding="utf-8").strip()
    collision = json.loads((BASE / "study/collision.json").read_text(encoding="utf-8"))
    assert collision["source"] == PUBLIC
    flags = collision["episode_1"]
    assert len(flags) == 10 and sum(flags) == 4
    snippets = [
        (BASE.parent / "src/pair.js").read_text(encoding="utf-8"),
        *((SRC / f).read_text(encoding="utf-8") for f in ("replay.js", "media.js")),
        "const SAMPLE=" + sample() + ";\nconst COLLISION=" + json.dumps(flags) + ";",
        (SRC / "app.js").read_text(encoding="utf-8"),
    ]
    script = "\n".join(s.strip() for s in snippets)
    assert not re.search(r"</script", script, re.I)
    suff = "zh/" if zh else ""
    credits = "\n".join(
        (
            p.read_text(encoding="utf-8")
            for p in [BASE / "NOTICE", BASE.parents[2] / "LICENSE"]
        )
    )
    assert "-->" not in credits
    values = {
        "CREDITS": credits,
        "LANG": "zh-Hans" if zh else "en",
        "CSS_HASH": digest(css),
        "JS_HASH": digest(script),
        "CSS": css,
        "JS": script,
        "GITHUB": GITHUB,
        "RAW": RAW + suff + "index.html",
        "PAIR": SITE + suff,
        "SITE": DOWNLOAD,
        "CANON": DOWNLOAD + suff,
        "CODE": CODE,
        "PUBLIC": PUBLIC,
        "COVER": DOWNLOAD + ("cover-zh.png" if zh else "cover.png"),
        "ALT": DOWNLOAD + ("" if zh else "zh/"),
        "COLLECT": GH + "/blob/main/" + REL + "collect.py",
        "SIM": GH + "/blob/main/" + REL + "demo/simulate.py",
        "FIXTURE": DOWNLOAD + "demo/runs.zip",
        "METHOD": GITHUB + "study",
    }
    return re.sub(r"@([A-Z_]+)@", lambda m: values[m[1]], strings) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for zh in [False, True]:
        out = BASE / ("zh" if zh else "") / "index.html"
        data = render(zh).encode("utf-8")
        if args.check:
            if out.read_bytes() != data:
                raise ValueError("Rebuild pages first.")
        else:
            out.parent.mkdir(exist_ok=True, parents=True)
            out.write_bytes(data)
        print(out.relative_to(BASE), len(data), sha256(data).hexdigest()[:12])
