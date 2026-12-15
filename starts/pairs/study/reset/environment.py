"""Validate a local asset tree and write a new, isolated LIBERO config."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

EXPECTED = "8b717f2de9b36cecd305e29eefbce38614e14aa4920193a33fcb3d11dc5cc139"


def verify(folder):
    files = sorted(
        (p.relative_to(folder).as_posix(), p)
        for p in folder.rglob("*")
        if p.is_file()
        and p.relative_to(folder).parts[0] not in (".git", ".cache", ".gitattributes")
    )
    if len(files) != 585:
        raise ValueError("expected 585 files from the pinned public snapshot")
    acc = hashlib.sha256()
    for name, p in files:
        acc.update(
            (hashlib.sha256(p.read_bytes()).hexdigest() + "  " + name + "\n").encode(
                "utf-8"
            )
        )
    if acc.hexdigest() != EXPECTED:
        raise ValueError("asset digest mismatch")
    print("Verified 585 files", EXPECTED)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--assets", type=Path, required=True)
    p.add_argument("--config", type=Path, help="optional LIBERO_CONFIG_PATH directory")
    args = p.parse_args()
    folder = args.assets.resolve(strict=True)
    verify(folder)
    if args.config is None:
        return
    root = Path(importlib.util.find_spec("libero").origin).resolve().parent / "libero"
    if root / "assets" != folder:
        raise ValueError(
            "place the snapshot at the dedicated environment's libero/libero/assets first"
        )
    data = dict(
        assets=folder,
        bddl_files=root / "bddl_files",
        benchmark_root=root,
        datasets=root / "datasets",
        init_states=root / "init_files",
    )
    args.config.mkdir(exist_ok=True, parents=True)
    with (args.config / "config.yaml").open("x", encoding="utf-8") as dest:
        json.dump({k: str(v) for k, v in data.items()}, dest, indent=2)
        dest.write("\n")
    print("Wrote a new config.yaml")


if __name__ == "__main__":
    main()
