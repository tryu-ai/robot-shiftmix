"""Package the narrow sample format so the same input works in the offline app and tests."""

from pathlib import Path
from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo
import argparse
import json

HERE = Path(__file__).resolve().parent
LICENSE = HERE.parents[3] / "LICENSE"


def freeze(source, output):
    trace = json.loads((source / "trace.json").read_text(encoding="utf-8"))
    checks = [(t["side"], t["trial"]) for t in trace]
    if checks != [(side, n) for side in "AB" for n in range(4)]:
        raise ValueError("Expected four tasks per side")
    members = {
        "LICENSE": LICENSE.read_bytes(),
        "trace.json": (source / "trace.json").read_bytes(),
    }
    for n, t in enumerate(trace):
        side, j = t["side"], t["trial"]
        key = side + "/eval_info.json"
        members[key] = (source / key).read_bytes()
        rel = f"videos/puck_{j}/eval_episode_0.mp4"
        m = json.loads(members[key])["per_task"][j]["metrics"]
        clip = (source / side / rel).read_bytes()
        if (
            len(clip) > 400000
            or clip[4:8] != b"ftyp"
            or sha256(clip).hexdigest() != t["sha256"]
            or m["video_paths"] != [rel]
            or m["successes"] != [t["success"]]
            or (t["end_mm"] <= 26) != t["success"]
        ):
            raise ValueError("Clip/trace mismatch")
        members[side + "/" + rel] = clip
    with ZipFile(output, "w") as z:
        for key, raw in sorted(members.items()):
            i = ZipInfo(key, (2026, 1, 1, 0, 0, 0))
            i.create_system = 3
            i.external_attr = 0o100644 << 16
            i.compress_type = ZIP_STORED if key.endswith(".mp4") else ZIP_DEFLATED
            z.writestr(i, raw)
    return sha256(output.read_bytes()).hexdigest()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    print(freeze(args.input, args.output))
