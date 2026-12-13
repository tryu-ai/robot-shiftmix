"""Produce a single network-independent app. Python 3.10+, stdlib only."""

from pathlib import Path
import json
import argparse

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "source"


def build():
    js = json.dumps(
        json.loads((ROOT / "data/sample.json").read_text(encoding="utf-8")),
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    result = (SRC / "template.html").read_text(encoding="utf-8")
    for key, content in [
        ("METRICS", (SRC / "metrics.js").read_text(encoding="utf-8")),
        ("SAMPLE", js),
        (
            "SPLIT",
            json.dumps(
                json.loads((ROOT / "data/split.json").read_text(encoding="utf8")),
                separators=(",", ":"),
            ),
        ),
        ("APP", (SRC / "app.js").read_text(encoding="utf-8")),
    ]:
        if "</script" in content.lower() or result.count("%%" + key + "%%") != 1:
            raise ValueError(key)
        result = result.replace("%%" + key + "%%", content)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "index.html")
    target = parser.parse_args().out
    target.write_text(build(), encoding="utf-8")
    print("Built", target.name, target.stat().st_size, "bytes")
