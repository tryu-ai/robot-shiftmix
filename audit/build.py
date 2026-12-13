"""Build the offline audit from ShiftMix counts and the complete directed pair table."""

import csv
import json
from pathlib import Path

D = Path(__file__).resolve().parent


def pack():
    counts = {}
    with (D.parent / "data/armnet.csv").open() as f:
        for r in csv.DictReader(f):
            counts.setdefault(r["policy"], {})[r["task"]] = [
                int(r[x]) for x in ("clean", "partial", "failed")
            ]
    totals = json.loads((D / "totals.json").read_text())
    assert len(counts) == 7 and len(counts["π0"]) == 12
    assert sum(sum(v) for task in counts.values() for v in task.values()) == 3118
    assert (
        totals["strict"]["10"]["yes / no"] == 7
        and totals["including_suboptimal"]["10"]["yes / no"] == 6
    )
    first = totals["strict"]["disagreements"][0]
    return json.dumps(
        {"counts": counts, "first": first}, ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c")


if __name__ == "__main__":
    template = (D / "template.html").read_text()
    for key, value in {
        "FIXTURE": pack(),
        "RULES": (D / "rules.js").read_text(),
        "APP": (D / "app.js").read_text(),
        "CSS": (D / "style.css").read_text(),
    }.items():
        assert template.count("__" + key + "__") == 1
        template = template.replace("__" + key + "__", value)
    (D / "index.html").write_text(template)
