"""Recreate both example sheets and exercise missing, duplicate and no-pass cells."""

from pathlib import Path
import csv
import tempfile
import xml.etree.ElementTree as ET
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "study"))
import printmap as m  # noqa: E402


def main():
    path = ROOT / "study/waypoints.csv"
    grid = m.parse(path)
    assert m.nearest(grid) == [(-2, 0), (0, -2), (0, 2), (2, 0)]
    assert sum(v > 0.95 for v in grid.values()) == 43
    assert not m.nearest(dict.fromkeys(grid, 1))
    assert m.nearest(dict.fromkeys(grid, 0.95)) == [(0, 0)]
    for z in (True, False):
        source = m.sheet(grid, z)
        assert (
            source
            == path.with_name("waypoints-zh.svg" if z else "waypoints.svg").read_text()
        )
        assert len(ET.fromstring(source).findall(".//{*}rect")) == 962
    with path.open(newline="") as f:
        rows = list(csv.reader(f))
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "test.csv"
        broken = []
        for index, value in [(0, "changed"), (1, "7"), (3, "1"), (6, "nan")]:
            r = rows[1].copy()
            r[index] = value
            broken.append([rows[0], r, *rows[2:]])
        assert m.parse(path, include_ending=True)[1] == "to_150"
        trial = [[*rows[0], "ending"], *([*row, "one_more"] for row in rows[1:])]
        with p.open("w", newline="") as f:
            csv.writer(f).writerows(trial)
        data, end = m.parse(p, include_ending=True)
        assert data == grid and end == "one_more"
        assert "Hold +0.1 s" in m.sheet(data, False, end)
        assert "录完即停" in m.sheet(data, True, "as_recorded")
        broken.append([*trial[:-1], [*rows[-1], "as_recorded"]])
        broken.append([trial[0], *([*row, "unknown"] for row in rows[1:])])
        for v in [rows[:-1], rows + [rows[1]], *broken]:
            with p.open("w", newline="") as f:
                csv.writer(f).writerows(v)
            try:
                m.parse(p)
            except ValueError:
                continue
            raise AssertionError("Expected invalid input")
    print("2 sheets, 3 endings, 3 nearest-cell cases, 8 broken grids")


if __name__ == "__main__":
    main()
