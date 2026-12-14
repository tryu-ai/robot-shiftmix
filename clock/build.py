# SPDX-License-Identifier: Apache-2.0
"""Make two offline HTML builds from the reviewed local tables and sources."""

from pathlib import Path
import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
import re
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D / "study"))
from audit import collect, LABELS, as_csv
from extension import sample as arm_sample

ROOT = "https://tryu-ai.github.io/robot-shiftmix/clock/"
CODE = "https://github.com/tryu-ai/robot-shiftmix/tree/main/clock"
PAPER = "https://arxiv.org/abs/2609.12541"
TABLE = "https://github.com/agent-as-policy-2026/agent-as-policy/blob/ec6cba9de4de24060ad9bb10e89e666da6fd8b06/agp/paper_runs/table2_metrics.csv"
DATA = "https://huggingface.co/datasets/Agent-as-Policy/agent-as-policy/tree/bc7cd0c957528eae309e724970c758906ba54d5e"
TITLES = ["五次全成，十分钟内呢？ · ShiftMix", "Five for five. By when? · ShiftMix"]
DESC = [
    "同一批真机装配试验。换个计时点，五次成功能变成四次、三次。拖动时限，或在本机检查自己的 CSV。",
    "The same five robot trials. Count by first report, last report and session end. Change the deadline or check your CSV offline.",
]


def read(name):
    return (D / name).read_text(encoding="utf8")


def js(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )


def build(zh):
    i = 0 if zh else 1
    words = []

    def node(m, aria=False):
        v = list(m.groups())
        text = escape(v[i])
        n = len(words)
        words.append(v)
        if aria:
            return f'data-aria="{n}" aria-label="{text}"'
        return f'<span data-t="{n}">{text}</span>'

    page = read("src/page.html")
    page = re.sub(r'aria-label="\[\[(.*?)\|(.*?)\]\]"', lambda m: node(m, True), page)
    page = re.sub(r"\[\[(.*?)\|(.*?)\]\]", node, page)
    assert "[[" not in page
    data = collect()
    sample = read("arm-example.csv")
    assert sample == arm_sample(data)
    assert read("example.csv") == as_csv(data, ["C1", "C2"])
    assert read("comparison.csv") == as_csv(data, LABELS)
    citation = (
        "Adapted from Agent as Policy, Jia, Lin, Zhang, Zhang and Jiang (2026), CC BY 4.0, and AgP table 2 metrics, Apache-2.0. "
        + PAPER
        + " · "
        + DATA
        + " · "
        + TABLE
        + " · https://creativecommons.org/licenses/by/4.0/"
    )
    conf = dict(
        titles=TITLES,
        zh=zh,
        example=sample,
        citation=citation,
        groups=[
            dict(
                name=v,
                rows=[
                    {
                        **{k: x[k] for k in ["ok", "times", "offset"] if k in x},
                        **({"stratum": x["arm"]} if "arm" in x else {}),
                    }
                    for x in data[key]
                ],
            )
            for key, v in LABELS.items()
        ],
    )
    script = (
        '"use strict";\nconst CONFIG='
        + js(conf)
        + ";\nconst DICT="
        + js(words)
        + ";\n"
        + read("src/clock.js")
        + "\n"
        + read("src/app.js")
    )
    license = read("NOTICE") + "\n" + read("../LICENSE")
    assert "</script" not in (license + script).lower()
    values = dict(
        lang="zh-Hans" if zh else "en",
        title=TITLES[i],
        desc=DESC[i],
        url=ROOT + ("zh/" if zh else ""),
        code=CODE,
        root=ROOT,
        cover="cover-zh.png" if zh else "cover.png",
        hash=b64encode(sha256(script.encode()).digest()).decode("ascii"),
        license=license,
        js=script,
        css=read("src/style.css"),
        paper=PAPER,
        reports=TABLE,
        sessions=DATA,
    )
    assert set(re.findall(r"@([a-z]+)@", page)) == set(values)
    return re.sub(r"@([a-z]+)@", lambda m: values[m[1]], page).encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    for zh in [False, True]:
        path = D / ("zh" if zh else "") / "index.html"
        source = build(zh)
        if args.check:
            if path.read_bytes() != source:
                raise SystemExit("Rebuild the two pages.")
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(source)
    print(
        "Verified both standalone pages."
        if args.check
        else "Built both standalone pages."
    )


if __name__ == "__main__":
    main()
