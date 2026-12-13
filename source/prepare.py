"""Rebuild the public example from Armnet's published episode metadata on Hugging Face.
Only numeric aggregates leave this script. No video, robot control or model inference.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from collections import Counter, defaultdict
import urllib.request
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
FILE = "meta/episodes/chunk-000/file-000.parquet"
SETS = [
    (
        "armnetbench_v01_lerobot_so101",
        "1db69c82b589c7172ee31a6b8f7ef58d1fc2c663",
        "13500b8e45ec14536dfb2a4bbe29f1be70de7bae521db094c498bb6bcd710b45",
        "2bba6714747f578d6d5afe0376e6dd001e59dcdd600f2d70d8cbdd98a74a8cab",
        2499,
    ),
    (
        "armnetbench_v01_lerobot_bimanual_so101",
        "c4841758bd3fd8a7144105930c16c9aa2b4e6920",
        "744b53ae95a717fc4f06bcaa2dd3369c70183d7a6a767841cd12216f4763fbc1",
        "46f5d4077faddd5ca3111ab3e210ae19f337f88a4c9e07dad56dc7882e5a2c33",
        1219,
    ),
]
# Unique fragments in the pinned 12 task strings, IDs and original short labels.
TASKS = [
    ("colourful ring", "ring", "套环", "Ring on peg"),
    ("colouful blocks", "stack", "叠积木", "Stack blocks"),
    ("missing tool", "insert", "工具归位", "Insert tool"),
    ("middle tool", "remove", "取出工具", "Remove tool"),
    ("on the shelf", "shelf", "眼药水上架", "Bottle to shelf"),
    ("drops into", "basket", "眼药水入篮", "Bottle to basket"),
    ("Displayport", "clip", "线缆入夹", "Clip cable"),
    ("power cable", "unclip", "线缆出夹", "Unclip cable"),
    ("pink lamp", "door", "开粉色灯门", "Open lamp door"),
    ("between your arms", "transfer", "双臂传递方块", "Pass cube"),
    ("tea towel", "fold", "叠茶巾", "Fold towel"),
    ("candle", "candle", "放蜡烛并关门", "Place candle"),
]
POLICIES = {
    "pi0.5": "π0.5",
    "pi0": "π0",
    "grootn1.7": "GR00T N1.7",
    "diffusion": "Diffusion Policy",
    "act": "ACT",
    "smolvla": "SmolVLA",
    "molmoact2": "MolmoAct 2",
}
OUTCOMES = {"successful": 0, "suboptimal": 1, "failure": 2}
HEADER = ["task", "policy", "clean", "partial", "failed", "total_seconds"]


def checked(root, repo, rev, rel, sha, online):
    path = root / repo / rel
    if not path.is_file() and online:
        for ref in (rev, "main"):
            try:
                with urllib.request.urlopen(
                    f"https://huggingface.co/datasets/armnet/{repo}/resolve/{ref}/{rel}",
                    timeout=50,
                ) as r:
                    data = r.read(8_000_000)
                if hashlib.sha256(data).hexdigest() != sha:
                    raise ValueError("hash mismatch")
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as fd:
                    fd.write(data)
                break
            except (OSError, ValueError):
                if ref == "main":
                    raise
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError(f"Unexpected content in {rel}")
    return path


def aggregate(root, online=False):
    counts = defaultdict(lambda: [0] * 4)
    variants = defaultdict(Counter)
    demos = Counter()
    for index, (repo, rev, sha, info_sha, n) in enumerate(SETS):
        info = json.loads(
            checked(root, repo, rev, "meta/info.json", info_sha, online).read_bytes()
        )
        if info["fps"] != 20 or info["total_episodes"] != n:
            raise ValueError("manifest drift")
        rows = pq.read_table(
            checked(root, repo, rev, FILE, sha, online),
            columns=[
                "episode_index",
                "tasks",
                "length",
                "success",
                "policy_type",
                "success_class",
                "policy_repo_id",
            ],
        ).to_pylist()
        if sorted(r["episode_index"] for r in rows) != list(range(n)):
            raise ValueError("index mismatch")
        for r in rows:
            if len(r["tasks"]) != 1:
                raise ValueError("ambiguous task")
            matches = [
                t[1]
                for t in TASKS[(8 if index else 0) : (12 if index else 8)]
                if t[0] in r["tasks"][0]
            ]
            if len(matches) != 1:
                raise ValueError("task changed")
            tid = matches[0]
            result = OUTCOMES[r["success_class"]]
            if r["success"] != int(result == 0) or r["length"] <= 0:
                raise ValueError("label mismatch")
            if r["policy_type"] == "teleoperated":
                demos[tid] += 1
                if result:
                    raise ValueError("reference not clean")
                continue
            key = tid, POLICIES[r["policy_type"]]
            counts[key][result] += 1
            counts[key][3] += r["length"]
            if not r["policy_repo_id"]:
                raise ValueError("missing repo")
            variants[key][r["policy_repo_id"]] += 1
    if demos != Counter({t[1]: 50 for t in TASKS}):
        raise ValueError("reference counts")
    if [sum(c[i] for c in counts.values()) for i in range(3)] != [724, 106, 2288]:
        raise ValueError("unexpected label totals")
    return [
        dict(
            task=tid,
            policy=pol,
            clean=c[0],
            partial=c[1],
            failed=c[2],
            total_seconds=c[3] / 20,
            variants=len(variants[tid, pol]),
        )
        for _, tid, _, _ in TASKS
        for pol in POLICIES.values()
        for c in [counts[tid, pol]]
        if 29 <= sum(c[:3]) <= 60
    ]


def build(data, out):
    if len(data) != 84:
        raise ValueError("missing tasks")
    out.mkdir(parents=True, exist_ok=True)
    with (out / "armnet.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f, fieldnames=HEADER, extrasaction="ignore", lineterminator="\n"
        )
        w.writeheader()
        w.writerows(data)
    blob = {"tasks": {t[1]: t[2:] for t in TASKS}, "rows": data}
    (out / "sample.json").write_text(
        json.dumps(blob, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        f"{len(data)} groups | {sum(r['variants'] > 1 for r in data)} groups use >1 checkpoint ID | {sum(sum(r[k] for k in HEADER[2:5]) for r in data)} trials"
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("cache", type=Path, nargs="?", default=ROOT / ".data")
    a.add_argument("--out", type=Path, default=ROOT / "data")
    a.add_argument("--download", action="store_true")
    args = a.parse_args()
    build(aggregate(args.cache, args.download), args.out)
