"""Produce two portable pages with only the Python standard library."""

import csv, json, re
from base64 import b64encode
from hashlib import sha256
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent
SRC = BASE / "src"
STUDY = BASE / "study"
REV = "55b80cf4a125ba760c37f1a4894f7ce37fb64ce1"
COMMIT = "5d8ebfc07a7e99ed870d1777f53cd2ef59fec84a"
PAPER = "https://arxiv.org/html/2611.23855v1"
DATA = "https://huggingface.co/datasets/DeCoDELab/RoboBuilder"
REPO = "https://github.com/ghadinehme/RoboBuilder"
SIMPLE = {
    "gpt-6-astra": "GPT-6 Astra",
    "gpt-6.1-sol": "GPT-6.1 Sol",
    "opus-5.5": "Opus 5.5",
    "sonnet-5.5": "Sonnet 5.5",
}


def items():
    out = []
    with (STUDY / "crossings.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            agent = row["agent"]
            assert agent in SIMPLE
            code = row["course"]
            assert re.fullmatch("[a-z_]+_L[12]", code)
            assert row["reported"] in ("pass", "fail")
            marks = row["records"].split(",")
            assert 0 < len(marks) <= 3 and all(
                re.fullmatch("[0-9]+[PF]", v) for v in marks
            )
            records = [dict(index=int(v[:-1]), mark=v[-1]) for v in marks]
            assert sorted(set(t["index"] for t in records)) == [
                t["index"] for t in records
            ]
            assert (row["reported"] == "pass") == any(r["mark"] == "P" for r in records)
            assert (
                re.fullmatch(r"[a-zA-Z0-9._/-]+", row["sim_id"])
                and ".." not in row["sim_id"]
            )
            out.append(
                dict(
                    agent=agent,
                    course=code,
                    id=agent + "_" + code,
                    records=records,
                    sim=row["sim_id"],
                    task=row["task"],
                )
            )
    assert len(set(r["id"] for r in out)) == 67 == len(out)
    counts = Counter(t["mark"] for r in out for t in r["records"])
    assert counts == {"P": 127, "F": 61}
    return out


def page(zh=False):
    data = {
        "agents": SIMPLE,
        "zh": zh,
        "rows": items(),
        "revision": REV,
        "exact": (STUDY / "crossings.csv").read_text(encoding="utf-8"),
        "demos": {
            m: (BASE / (m + ".csv")).read_text(encoding="utf-8")
            for m in ["flow", "repeat"]
        },
    }
    raw = (
        json.dumps(data, ensure_ascii=True, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    doc = (
        (SRC / "page.html")
        .read_text(encoding="utf-8")
        .replace("@METHOD@", (SRC / "method.html").read_text(encoding="utf-8"))
    )
    doc = re.sub(
        r"\[\[([^\[\]]*?)\|\|([^\[\]]*?)\]\]", lambda z: z[2] if zh else z[1], doc
    )
    assert "[[" not in doc and "]]" not in doc
    for key, val in {
        "@PAPER@": PAPER,
        "@LICENSE@": (BASE / "NOTICE").read_text(encoding="utf-8")
        + "\n"
        + (BASE.parent / "LICENSE").read_text(encoding="utf-8"),
        "@HF@": DATA + "/tree/" + REV,
        "@RESULTS@": REPO + "/blob/" + COMMIT + "/reference_results/results.json",
        "@STUDY@": "https://github.com/tryu-ai/robot-shiftmix/tree/main/tries/study",
        "@CSS@": (SRC / "style.css").read_text(encoding="utf-8"),
        "@DATA@": "const data=" + raw + ";",
        "@CORE@": (SRC / "core.js").read_text(encoding="utf-8"),
        "@UI@": (SRC / "ui.js").read_text(encoding="utf-8"),
    }.items():
        assert (
            key in doc
            and "</script" not in val.lower()
            and "</style" not in val.lower()
        )
        doc = doc.replace(key, val)

    def policy(tag):
        pieces = re.findall(rf"<{tag}>(.*?)</{tag}>", doc, re.S)
        assert len(pieces) == (2 if tag == "script" else 1)
        return " ".join(
            "'sha256-"
            + b64encode(sha256(piece.encode()).digest()).decode("ascii")
            + "'"
            for piece in pieces
        )

    doc = doc.replace("@STYLEHASH@", policy("style")).replace(
        "@SCRIPTHASHES@", policy("script")
    )
    assert not re.search(r"@[A-Z]+@", doc)
    return doc


if __name__ == "__main__":
    for zh, folder in [(False, BASE), (True, BASE / "zh")]:
        folder.mkdir(exist_ok=True)
        doc = page(zh)
        (folder / "index.html").write_bytes(doc.encode())
        print("zh" if zh else "en", len(doc.encode()), "bytes")
