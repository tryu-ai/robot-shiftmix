"""Read five public numeric Zarr arrays only. Never load a pickle, remote code or media."""

import concurrent.futures as cf
import hashlib
import json
from pathlib import Path
import re
import sys
import time

BASE = "https://huggingface.co/datasets/haohw/pusht-controlled-mixed"
REV = "b62ef52359f143c33b9745e5dac4a83bb8fbd51f"
Z = "pusht_controlled_mixed.zarr/"
NAMES = {
    "data/action": (8060, 2),
    "data/state": (8060, 5),
    "meta/episode_modes": (100,),
    "meta/episode_coverages": (100,),
    "meta/episode_ends": (100,),
}
LOCK = Path(__file__).with_name("data.sha256")


def require(c, msg="unexpected array or source"):
    if not c:
        raise ValueError(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid(p):
    return p in ("demo_pusht.py", "README.md") or (
        p.startswith(Z)
        and p[len(Z) :].rsplit("/", 1)[0] in NAMES
        and re.fullmatch(r"(?:\.zarray|\d{1,3}(?:\.0)?)", p.rsplit("/", 1)[1])
        is not None
    )


def acquire(out):
    import requests

    out.mkdir(parents=True, exist_ok=True)
    targets = {}
    for line in LOCK.read_text().splitlines():
        h, name = line.split("  ", 1)
        require(re.fullmatch("[a-f0-9]{64}", h) is not None and name not in targets)
        targets[name] = h
    require(len(targets) == 146 and all(valid(p) for p in targets))

    def one(p):
        expected = targets[p]
        path = out / p
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            for attempt in range(5):
                try:
                    if not hasattr(local, "client"):
                        local.client = requests.Session()
                        local.client.trust_env = False
                    with local.client.get(
                        BASE + "/resolve/" + REV + "/" + p, timeout=24, stream=True
                    ) as r:
                        if r.status_code == 429:
                            time.sleep(
                                max(
                                    20,
                                    min(100, int(r.headers.get("retry-after", "50"))),
                                )
                            )
                            continue
                        r.raise_for_status()
                        b = bytearray()
                        for chunk in r.iter_content(65536):
                            b.extend(chunk)
                            require(len(b) <= 2**18)
                    require(len(b) > 0 and (digest(b) == expected))
                    with path.open("xb") as f:
                        f.write(b)
                    break
                except (requests.RequestException, ValueError):
                    if attempt == 4:
                        raise
                    time.sleep(2**attempt)
        h = digest(path.read_bytes())
        require(h == expected)
        return f"{h}  {p}\n"

    import threading

    local = threading.local()
    with cf.ThreadPoolExecutor(3) as pool:
        lines = "".join(sorted(pool.map(one, targets)))
    require(LOCK.read_text() == lines)
    (out / "download.sha256").write_text(lines)
    print(len(lines.splitlines()), digest(lines.encode()))


def load(root):
    import numpy as np
    import numcodecs

    root = Path(root)
    paths = {}
    for line in LOCK.read_text().splitlines():
        h, p = line.split("  ", 1)
        require(valid(p) and p not in paths)
        paths[p] = h
    require(len(paths) == 146)

    def get(p):
        f = (root / p).read_bytes()
        require(digest(f) == paths[p] and len(f) < 2**18, "source digest mismatch")
        return f

    for p in ("README.md", "demo_pusht.py"):
        get(p)
    vals = {}
    for key, shape in NAMES.items():
        prefix = Z + key + "/"
        z = json.loads(get(prefix + ".zarray"))
        require(z["zarr_format"] == 2 and z["order"] == "C" and z["filters"] is None)
        step = z["chunks"][0]
        require(
            tuple(z["shape"]) == shape
            and tuple(z["chunks"][1:]) == shape[1:]
            and 1 <= step <= 1024
        )
        require(
            z["dtype"] in ("<f4", "|i1", "<i8")
            and z.get("dimension_separator", ".") == "."
        )
        dt = np.dtype(z["dtype"])
        parts = []
        for i in range((shape[0] - 1) // step + 1):
            b = get(prefix + str(i) + (".0" if len(shape) == 2 else ""))
            comp = z["compressor"]
            if comp:
                require(comp["id"] == "blosc")
                b = numcodecs.blosc.decompress(b)
            parts.append(np.frombuffer(b, dtype=dt).reshape(step, *shape[1:]))
        x = np.concatenate(parts, axis=0)[: shape[0]]
        require(np.isfinite(x).all())
        vals[key.split("/")[-1]] = x
    require(np.array_equal(vals["episode_modes"], np.arange(100) % 2))
    edges = np.r_[0, vals["episode_ends"]]
    require(edges[-1] == 8060 and np.all(np.diff(edges) > 0))
    return vals


if __name__ == "__main__":
    acquire(Path(sys.argv[1]))
