"""Cross-check the published artifacts with Python alone. Does not run a simulator."""

from base64 import b64decode
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE))
import startcheck as sc  # noqa: E402

if not __debug__:
    raise RuntimeError("verification requires assertions, run without -O")

E = HERE / "evidence"
S = ("libero_spatial_swap", "libero_object_swap", "libero_goal_swap", "libero_10_swap")
PANELS = {"primary": (1, 4, 7), "secondary": (0, 2, 3, 5, 6, 8, 9)}
RGB = ("agentview_image", "robot0_eye_in_hand_image")
DEPTH = ("agentview_depth", "robot0_eye_in_hand_depth")
SHAPE = 256 * 256


def read(name):
    with (E / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def key(r):
    return r["suite"], int(r["task"]), int(r["seed"])


def pair(r):
    return (*key(r), r["mode"])


def index(rows, by):
    d = {by(r): r for r in rows}
    assert len(d) == len(rows)
    return d


def dist(encoded):
    """Decode zero-run lengths independently from the browser."""
    raw = iter(b64decode(encoded, validate=True))
    bins = Counter()
    for b in raw:
        if not b:
            n = next(raw)
            assert n > 0
            bins[0] += n
        else:
            bins[b] += 1
    assert sum(bins.values()) == SHAPE
    return SHAPE - bins[0], SHAPE - bins[0] - bins[1], max(bins)


def check_panel(group, tasks, catalog, details):
    expected = set(product(S, tasks, (4, 5), ("A", "B")))
    pairs = index(read(f"{group}/pairs.csv"), pair)
    assert set(pairs) == expected
    runs = index(read(f"{group}/runs.csv"), lambda r: r["id"])
    assert len(runs) == 2 * len(expected)
    by_name = defaultdict(list)
    for r in read(f"{group}/fixtures.csv"):
        assert pair(r) in expected
        by_name[pair(r)].append(r)
    cells = [0] * 4
    for k, p in pairs.items():
        suite, t, seed, arm = k
        info = catalog[(suite, t)]
        a, b = [runs["-".join(map(str, (*k, j)))] for j in (1, 2)]
        for r in (a, b):
            assert r["seed_callable"] == "0"
            assert r["size"] == info["states"] == "50"
            assert r["bank"] == info["bank_sha256"]
            assert r["definition"] == info["spec_sha256"]
            assert r["restored_input"] == r["reset_unchanged"] == "1"
            assert r["start"] == r["restored"]
        for stream in ("start", "restored", "state", *RGB, *DEPTH):
            for r in (a, b):
                assert re.fullmatch("[0-9a-f]{64}", r[stream])
            ch = a[stream] != b[stream]
            assert int(p[stream + "_changed"]) == ch
            if stream in RGB:
                assert ch == (int(p[stream + "_elements"]) > 0)
        assert p["start_changed"] == p["restored_changed"] == "0"
        fixtures = by_name[k]
        assert (
            len({f["fixture"] for f in fixtures}) == len(fixtures) == int(p["fixtures"])
        )
        changed = bool(fixtures) and arm == "A"
        if fixtures:
            d = max(float(f["metres"]) for f in fixtures)
            q = max(float(f["radians"]) for f in fixtures)
            assert d == float(p["max_m"]) and q == float(p["max_rad"])
            assert (d > 1e-6 or q > 1e-6) == bool(int(p["pose_changed"])) == changed
            assert (a["positions"] != b["positions"]) == changed
        else:
            assert not any(p[h] for h in ("max_m", "max_rad", "pose_changed"))
        d = details[k]
        assert d["panel"] == group
        assert int(p["agentview_image_elements"]) == int(d["pixels"])
        assert float(p["main_fraction"]) == int(d["pixels"]) / SHAPE
        assert 0 <= int(d["over_one"]) <= int(d["pixels"]) <= SHAPE
        assert (int(d["over_one"]) > 0) == (int(d["max_channel"]) > 1) == changed
        for s in (*RGB, *DEPTH):
            assert int(p[s + "_changed"]) == changed
        if arm == "A":
            cells[2 * int(p["state_changed"]) + int(p["agentview_image_changed"])] += 1
        else:
            assert p["state_changed"] == "0" and float(d["state_max_abs"]) == 0
    assert cells == {"primary": [2, 6, 10, 6], "secondary": [2, 27, 16, 11]}[group]
    print(group, len(runs), "starts, ordinary matrix", cells)
    return pairs


def check_factory():
    table = index(read("verified-factory.csv"), key)
    pix = index(read("factory-pixels.csv"), key)
    assert set(table) == set(pix) == set(product(S, PANELS["primary"], (4, 5)))
    for k, p in pix.items():
        r = table[k]
        assert p["left"] == r["main_images_1"] and p["right"] == r["main_images_2"]
        assert p["pixels"] == r["main_images_pixels"] == r["agentview_image_pixels"]
        assert (
            int(r["main_images_changed"])
            == (p["left"] != p["right"])
            == (int(p["pixels"]) > 0)
        )
        assert (int(p["over_one"]) > 0) == (int(p["max_channel"]) > 1)
        assert 0 <= int(p["over_one"]) <= int(p["pixels"]) <= SHAPE
    diff = [r for r in pix.values() if int(r["pixels"])]
    assert len(diff) == 14
    tiny = sorted(int(r["pixels"]) for r in diff if r["over_one"] == "0")
    assert tiny == [5, 9]
    print(
        "factory",
        2 * len(table),
        "starts,",
        len(diff),
        "changed, two with only unit changes",
        tiny,
    )
    return pix


def check_maps(pairs, pixels, factory):
    maps = json.loads((E / "maps.json").read_text())
    assert set(maps) == {"first", "far", "quiet", "control", "pixels", "tiny"}
    for label, m in maps.items():
        assert dist(m["data"]) == (m["pixels"], m["over_one"], m["peak"])
        if label == "tiny":
            f = factory[key(m)]
            assert m["mode"] == "factory" and m["pixels"] == 9
        else:
            p = pairs[pair(m)]
            assert m["state"] == int(p["state_changed"])
            assert m["bodies"] == int(p["fixtures"])
            assert m["metres"] == (float(p["max_m"]) if p["max_m"] else None)
            assert m["angle"] == (float(p["max_rad"]) if p["max_rad"] else None)
            f = pixels[pair(m)]
            assert m["delta"] == float(f["state_max_abs"])
        for a, b in (
            ("pixels", "pixels"),
            ("over_one", "over_one"),
            ("max_channel", "peak"),
        ):
            assert int(f[a]) == m[b]
    assert maps["pixels"]["pixels"] == max(
        int(v["pixels"]) for k, v in pixels.items() if k[-1] == "A"
    )
    assert maps["far"]["metres"] == max(
        float(v["max_m"] or 0) for k, v in pairs.items() if k[-1] == "A"
    )
    assert key(maps["control"]) == key(maps["first"]) == ("libero_spatial_swap", 1, 4)
    fixture = max(
        (f for f in read("primary/fixtures.csv") if pair(f) == pair(maps["first"])),
        key=lambda f: float(f["metres"]),
    )
    assert fixture["fixture"] == "flat_stove_1"
    assert round(float(fixture["metres"]) * 1000, 2) == 15.62
    print("six measured maps, first", dist(maps["first"]["data"]))


def check_logs(pairs):
    a, b, p = (
        sc.read(BASE / "examples" / (k + ".csv"), plan=k == "plan")
        for k in ("left", "right", "plan")
    )
    assert set(a) == set(b) == set(p) == set(product(S, range(10), (4, 5), (0,)))
    rows = sc.compare(a, b, p)
    assert Counter(r["status"] for r in rows) == {
        "changed": 50,
        "match": 4,
        "state_only": 26,
    }
    for r in rows:
        v = pairs[(*key(r), "A")]
        flags = set(r["flags"].split("|"))
        for flag, stream in zip(
            sc.STREAMS[2:], ("state", RGB[0], DEPTH[0], RGB[1], DEPTH[1]), strict=True
        ):
            assert (flag in flags) == bool(int(v[stream + "_changed"]))
        for name, field, mult in (
            ("max_mm", "max_m", 1000),
            ("max_deg", "max_rad", 180 / math.pi),
        ):
            if v[field]:
                assert math.isclose(
                    float(r[name]), float(v[field]) * mult, rel_tol=1e-7, abs_tol=1e-10
                )
            else:
                assert not r[name]
    print("paired manifest example", len(rows), "rows")


def main():
    for filename, expected in [
        ("plan.md", (HERE / "plan.sha256").read_text().split()[0]),
        (
            "probe.py",
            "a5f2e3cf6b438a627b3c9a06614a804b82371f4dcd283422891e39257fa952cb",
        ),
        (
            "panel.py",
            "2bbcbffaa760801db7cbdc4210bfe002fd9280c7a4ac2ccd2f2dbecf5bf3b357",
        ),
    ]:
        assert (
            sha256((HERE / filename).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            == expected
        )
    banks = index(sc.reference(), lambda r: (r["suite"], int(r["task"])))
    assert len({s for s, _ in banks}) == 16 and all(
        r["states"] == r["unique_rows"] for r in banks.values()
    )
    assert {k for k, r in banks.items() if r["states"] == "0"} == {
        ("libero_spatial_task", 3),
        ("libero_spatial_task", 7),
        ("libero_10_task", 2),
        ("libero_10_object", 4),
    }
    print("catalog", len(banks), "tasks with 4 empty arrays")
    details = index(read("pixels.csv"), pair)
    pairs = {}
    for group, tasks in PANELS.items():
        pairs.update(check_panel(group, tasks, banks, details))
    assert set(details) == set(pairs) and len(pairs) == 160
    factory = check_factory()
    check_maps(pairs, details, factory)
    check_logs(pairs)
    print("Verified the bundled tables. Raw frames and arrays are not included.")


if __name__ == "__main__":
    main()
