"""Standard-library tests. Node and NumPy enable additional parity and recorder checks."""

from collections import Counter
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
import startcheck as sc  # noqa: E402
import repeat  # noqa: E402


def triple():
    return [
        (BASE / "examples" / f"{k}.csv").read_text() for k in ("left", "right", "plan")
    ]


def records(texts):
    return tuple(sc.loads(v, plan=i == 2) for i, v in enumerate(texts))


def record(**kwargs):
    raw = dict(
        suite="demo",
        task=0,
        seed=4,
        repeat=0,
        row=4,
        poses_v1="none",
        **{k: "a" * 64 for k in sc.STREAMS},
    )
    raw.update(kwargs)
    return ",".join(str(raw[k]) for k in sc.FIELDS)


def log(*rows):
    return sc.HEAD + "\n" + "\n".join(rows) + "\n"


def pose(x=0, q="1/0/0/0", name="b"):
    return name * 32 + f"/{x}/0/0/{q}"


def changed(**kw):
    return sc.compare(sc.loads(log(record())), sc.loads(log(record(**kw))))[0]


def bad_inputs():
    invalid = [
        "",
        sc.HEAD,
        sc.HEAD + "\n",
        sc.HEAD + ",\n" + record(),
        log(record(), record()),
        log(record(), "", record(seed=7)),
        log(record() + ","),
        log(record() + "\rA"),
        log("a" * 20001),
        log(record(suite="A")),
        log(record(suite="démo")),
        log(record(suite="a" * 65)),
        log(record(suite="=2")),
        log(record(suite="\x00")),
        log(record(suite="a\r")),
        log(record(suite="a\t")),
        "\ufeff\ufeff" + log(record()),
        log(record() + "\n"),
        log(record(row="1e6")),
        log(record(rgb="f" * 63)),
        log(record(rgb="F" * 64)),
        log(record(poses_v1=pose() + "|" + pose())),
        log(record(poses_v1="")),
        log(record(poses_v1=pose("0.0", q="0/0/0/0"))),
        log(record(poses_v1=pose(q="1.00002/0/0/0"))),
        log(record(poses_v1=pose(q="1/0/0/0/0"))),
        log(record(poses_v1="|".join(f"{i:032x}/0/0/0/1/0/0/0" for i in range(65)))),
        log(*[record(seed=i) for i in range(4097)]),
    ]
    invalid.extend(
        log(record(seed=v))
        for v in ("00", "01", "+1", "-1", " 1", "1 ", "1.0", 2147483648)
    )
    invalid.extend(
        log(record(poses_v1=pose(v)))
        for v in (
            "NaN",
            "Inf",
            "-Infinity",
            1000001,
            "0.01e800",
            "+1",
            "0.1234567890123456789012345",
            "-01",
        )
    )
    return invalid


def application(*args):
    return subprocess.run(
        [sys.executable, str(BASE / "startcheck.py"), *args],
        capture_output=True,
        text=True,
        timeout=15,
    )


def node(values):
    script = """
    const core=require("./src/check.js");
    const input=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
    const out=input.map(parts=>{
      try{return core.csv(core.compare(...parts.map((s,i)=>core.parse(s,i===2))));}
      catch(e){if(typeof e.code==="string")return null; throw e;}
    });
    process.stdout.write(JSON.stringify(out));
    """
    r = subprocess.run(
        ["node", "-e", script],
        cwd=BASE,
        input=json.dumps(values),
        check=True,
        text=True,
        capture_output=True,
        timeout=20,
    )
    return json.loads(r.stdout)


class Comparison(unittest.TestCase):
    def test_sample(self):
        a, b, plan = records(triple())
        rows = sc.compare(a, b, plan)
        self.assertEqual(len(rows), 80)
        self.assertEqual(
            Counter(r["status"] for r in rows),
            {"changed": 50, "match": 4, "state_only": 26},
        )
        self.assertTrue(all(r["status"] == "match" for r in sc.compare(a, a, plan)))
        self.assertEqual(rows, sc.compare(b, a, plan))

    def test_plan(self):
        a, b, p = records(
            [
                log(record(seed=0), record(seed=1)),
                log(record(seed=1), record(seed=2)),
                sc.PLAN + "\ndemo,0,3,0",
            ]
        )
        rows = sc.compare(a, b, p)
        self.assertEqual(
            [r["flags"] for r in rows],
            ["no_right|extra", "extra", "no_left|extra", "no_left|no_right"],
        )
        self.assertEqual({r["status"] for r in rows}, {"unknown"})
        self.assertRaises(
            ValueError, sc.loads, sc.PLAN + "\ndemo,0,3,0\ndemo,0,3,0\n", plan=True
        )

    def test_streams(self):
        self.assertEqual(changed(state="b" * 64)["status"], "state_only")
        self.assertEqual(changed(rgb="b" * 64, poses_v1="?")["status"], "changed")
        self.assertEqual(changed(poses_v1="?", state="b" * 64)["status"], "unknown")
        self.assertEqual(changed(poses_v1=pose())["flags"], "bodies")
        for k in ["row", *sc.STREAMS]:
            self.assertEqual(changed(**{k: "?"})["status"], "unknown")
            a = sc.loads(log(record(**{k: "?"})))
            self.assertEqual(
                sc.compare(a, a)[0]["status"],
                "match" if k in {"depth", "wrist", "wrist_depth"} else "unknown",
            )
        self.assertEqual(changed(row="2")["status"], "changed")

    def test_pose_math(self):
        a = sc.loads(log(record(poses_v1=pose())))

        def compare(*args, **kwargs):
            return sc.compare(a, sc.loads(log(record(poses_v1=pose(*args, **kwargs)))))[
                0
            ]

        self.assertEqual(compare(1e-6, q="-1/0/0/0")["status"], "match")
        self.assertEqual(compare(1.0001e-6)["flags"], "position")
        self.assertEqual(compare(0, q="1/0/4.9e-7/0")["status"], "match")
        self.assertEqual(compare(0, q="1/0/5.1e-7/0")["status"], "changed")
        self.assertEqual(float(compare(0, q="0/1/0/0")["max_deg"]), 180)
        self.assertEqual(float(compare(-0.001)["max_mm"]), 1)
        self.assertEqual(compare(name="c")["flags"], "bodies")

    def test_strict_input(self):
        for n, s in enumerate(bad_inputs()):
            with self.subTest(case=n):
                self.assertRaises(ValueError, sc.loads, s)
        self.assertRaises(ValueError, sc.loads, " " * sc.MAX_BYTES + "a")
        ln = log(record(seed=2147483647))
        self.assertEqual(sc.loads(ln), sc.loads("\ufeff" + ln.replace("\n", "\r\n")))
        self.assertEqual(sc.loads(ln), sc.loads(ln[:-1]))

    def test_cli(self):
        a, b = (BASE / "examples" / k for k in ("left.csv", "right.csv"))
        ok = application("diff", a, a, "--summary")
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(ok.stdout, "")
        self.assertIn("match 80", ok.stderr)
        review = application("diff", a, b, "--plan", BASE / "examples" / "plan.csv")
        self.assertEqual(review.returncode, 1)
        self.assertEqual(len(review.stdout.splitlines()), 81)
        self.assertEqual(application("diff", a, BASE).returncode, 2)

    def test_save(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "z"
            self.assertRaises(ValueError, sc.save, f, [record(), record()])
            self.assertRaises(ValueError, sc.save, f, [record() + "\n"])
            self.assertFalse(f.exists())
            sc.save(f, [record()])
            self.assertEqual(sc.read(f), sc.loads(log(record())))
            self.assertRaises(FileExistsError, sc.save, f, [record()])
            f.write_bytes(("\ufeff\ufeff" + log(record())).encode())
            self.assertRaises(ValueError, sc.read, f)
            f.write_bytes(b"\xff")
            self.assertRaises(ValueError, sc.read, f)

    def test_banks(self):
        ref = sc.reference()
        self.assertEqual(len(ref), 160)
        self.assertEqual(len({(r["suite"], r["task"]) for r in ref}), 160)
        self.assertEqual(Counter(r["states"] for r in ref), {"50": 156, "0": 4})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "liberopro" / "liberopro"
            bank = root / "init_files" / "demo" / "a"
            spec = root / "bddl_files" / "demo" / "b"
            for p in (bank, spec):
                p.parent.mkdir(parents=True)
            row = dict(
                suite="demo",
                task="0",
                states="50",
                file="a",
                spec="b",
                bank_sha256=sha256(b"ab").hexdigest(),
                spec_sha256=sha256(b"cd").hexdigest(),
            )

            def read():
                return sc.inspect_banks(tmp)[0]

            with patch.object(sc, "reference", return_value=[row]):
                self.assertEqual(read()["status"], "unknown")
                self.assertEqual(read()["bank"], "missing")
                bank.write_bytes(b"ab")
                spec.write_bytes(b"cd")
                self.assertEqual(read()["status"], "present")
                row["states"] = "0"
                self.assertEqual(read()["status"], "empty")
                self.assertRaises(ValueError, repeat.known_row, tmp, "demo", 0)
                spec.write_bytes(b"changed")
                self.assertEqual(read()["status"], "unknown")
                self.assertEqual(read()["spec"], "different")
                bank.write_bytes(b"ab" * 2_000_001)
                self.assertEqual(read()["bank"], "unreadable")
                bank.unlink()
                try:
                    bank.symlink_to(spec)
                except OSError:
                    return
                self.assertEqual(read()["bank"], "unreadable")

    def test_record_arrays(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("NumPy unavailable")
        values = np.arange(9, dtype=">f8")
        self.assertEqual(sc.array_hash(values), sc.array_hash(values.astype("<f8")))
        self.assertNotEqual(sc.array_hash(values), sc.array_hash(values.reshape(3, 3)))
        self.assertNotEqual(sc.array_hash(values), sc.array_hash(values.astype("f4")))
        self.assertNotEqual(sc.array_hash(values), sc.array_hash(values[::-1]))
        self.assertRaises(ValueError, sc.array_hash, np.array([math.nan]))
        self.assertRaises(ValueError, sc.array_hash, np.array(["image"]))
        row = sc.opening(
            suite="test",
            task=1,
            seed=4,
            row=4,
            spec=b"test",
            state=values,
            initial=values,
            rgb=np.zeros((2, 2, 3), dtype="u1"),
            fixtures={"fixture name": [0, 0, 0, 1, 0, 0, 0]},
        )
        self.assertNotIn("fixture name", row)
        self.assertEqual(len(sc.loads(log(row))), 1)
        self.assertRaises(
            ValueError, repeat.load_verified, b"unknown", {"bank_sha256": "a" * 64}
        )

    @unittest.skipUnless(shutil.which("node"), "Node unavailable")
    def test_node_parity(self):
        rng = random.Random(20261215)
        left = []
        right = []
        plan = []
        for n in range(1000):
            z = rng.uniform(-0.2, 0.2)
            for dest, side in [(left, 0), (right, 1)]:
                if rng.random() < 0.12:
                    continue
                x = z + side * rng.choice([0, 2e-7, 1.2e-6, 0.01])
                theta = side * rng.choice([0, 3e-6, 0.4, 1.1])
                sign = rng.choice([-1, 1])
                q = f"{sign * math.cos(theta)}/{sign * math.sin(theta)}/0/0"
                dest.append(
                    record(
                        task=n,
                        poses_v1=rng.choice([pose(x, q), pose(x, q), "none", "?"]),
                        depth=rng.choice(["?", "a" * 64]),
                        state=rng.choice(["a" * 64, "b" * 64]),
                    )
                )
            if rng.random() > 0.08:
                plan.append("demo," + str(n) + ",4,0")
        tests = [triple(), [log(*left), log(*right), "\n".join([sc.PLAN, *plan])]]
        good = [log(record()), "\ufeff" + log(record()).replace("\n", "\r\n")]
        tests.append(good)
        failures = bad_inputs()
        output = node(tests + [[v, good[0]] for v in failures])
        self.assertEqual(output[len(tests) :], [None] * len(failures))
        for entry, result in zip(tests, output):
            actual = list(csv.DictReader(io.StringIO(result)))
            expected = sc.compare(*records(entry))
            self.assertEqual(len(expected), len(actual))
            for a, b in zip(actual, expected):
                for k, v in b.items():
                    if k in ("max_mm", "max_deg") and v != "":
                        self.assertTrue(
                            math.isclose(
                                float(a[k]), float(v), rel_tol=1e-8, abs_tol=1e-12
                            )
                        )
                    else:
                        self.assertEqual(a[k], str(v))


if __name__ == "__main__":
    unittest.main()
