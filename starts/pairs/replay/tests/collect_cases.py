"""Run with python3 -I -S tests/collect_cases.py and Node.js available."""

from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

BASE = Path(__file__).resolve().parents[1]
arc = BASE / "demo/runs.zip"
assert (
    hashlib.sha256(arc.read_bytes()).hexdigest()
    == "a91a2f714d83e182e5b5fc3df6d2a40fc55c545b8d40a80cfeec5350c8729ff0"
)
with TemporaryDirectory() as temp:
    fp = Path(temp)
    with ZipFile(arc) as z:
        z.extractall(fp)
    tsv = fp / "list.tsv"
    target = fp / "review.zip"
    exporter = """const R=require('./src/replay.js'),fs=require('node:fs'),crypto=require('node:crypto');
const inputs=['A','B'].map(k=>fs.readFileSync(process.argv[1]+'/'+k+'/eval_info.json'));
const [A,B]=inputs.map(x=>R.prepare(x.toString('utf8')));
const [a,b]=inputs.map(x=>crypto.createHash('sha256').update(x).digest("hex"));
process.stdout.write(R.tsv(R.select(R.review(A,B).rows,'lost'),new Map(),{A:a,B:b}));"""
    listing = subprocess.check_output(
        ["node", "-e", exporter, str(fp)], cwd=BASE
    ).decode()
    tsv.write_text(listing, encoding="utf8")
    cmd = [
        sys.executable,
        "-I",
        "-S",
        str(BASE / "collect.py"),
        str(tsv),
        "--a",
        str(fp / "A"),
        "--b",
        str(fp / "B"),
    ]

    def check(status, write=True):
        r = subprocess.run(
            cmd + (["--write", str(target)] if write else []),
            capture_output=True,
            timeout=20,
        )
        assert r.returncode == status, (r.stdout, r.stderr)
        if status not in [0, 3]:
            assert r.stderr
        else:
            return json.loads(r.stdout.splitlines()[0])

    name = "videos/puck_0/eval_episode_0.mp4"
    a = fp / "A" / name
    before = a.read_bytes()
    amount = a.stat().st_size + (fp / "B" / name).stat().st_size
    brief = check(0, False)
    assert (
        not target.exists()
        and brief["found"] == brief["requested"] == 2
        and brief["clip_bytes"] == amount
    )
    assert check(0) == brief
    with ZipFile(target) as z:
        assert len(z.infolist()) == 4
        for item in z.infolist():
            assert item.filename in [
                s + "/" + f for s in "AB" for f in (name, "eval_info.json")
            ]
            assert z.read(item) == (fp / item.filename).read_bytes()
    digest = hashlib.sha256(target.read_bytes()).digest()
    check(2)
    assert hashlib.sha256(target.read_bytes()).digest() == digest
    target.unlink()
    data = (fp / "B/eval_info.json").read_bytes()
    (fp / "B/eval_info.json").write_bytes(data + b"\n")
    check(2)
    assert not target.exists()
    (fp / "B/eval_info.json").write_bytes(data)
    for changed in [
        listing.replace(name, "other.mp4"),
        listing.replace(name, "videos/puck_1/eval_episode_0.mp4"),
        listing.replace("\tpuck\t", "\tpuck2\t"),
        listing + listing.splitlines()[1] + "\n",
        listing.replace("report_sha256", "unknown"),
    ]:
        assert changed != listing
        tsv.write_text(changed, encoding="utf8")
        check(2)
        assert not target.exists()
    tsv.write_text(listing, encoding="utf8")
    a.unlink()
    assert check(3, False)["found"] == 1
    check(2)
    assert not target.exists()
    if os.name == "posix":
        a.symlink_to(fp / "B" / name)
        check(2)
        assert not target.exists()
        a.unlink()
    a.write_bytes(before)
    unknown = fp / "A/videos/take_me_too.mp4"
    shutil.copyfile(a, unknown)
    check(0)
    assert hashlib.sha256(target.read_bytes()).digest() == digest
    print(
        "2 selected clips,",
        amount,
        "video bytes. No extra files, no overwrite. Inconsistent inputs refused.",
    )
