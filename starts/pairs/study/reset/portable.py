"""Materialize the pinned public Spatial arrays as portable NPYs, outside the project tree."""

from pathlib import Path
import hashlib
import importlib.util
import io
import pickle
import sys
import zipfile
import numpy as np

WHEEL = "fc157029c5e764c682114a9844a83abde18fc6b57d37b3843b5bab2e31dc694b"


def latin(s, encoding):
    if not isinstance(s, str) or encoding != "latin1":
        raise ValueError("unexpected encoding")
    return s.encode("latin1")


class Numeric(pickle.Unpickler):
    def find_class(self, module, name):
        allow = {
            ("numpy", "ndarray"): np.ndarray,
            ("numpy", "dtype"): np.dtype,
            ("numpy.core.multiarray", "_reconstruct"): np.core.multiarray._reconstruct,
            ("_codecs", "encode"): latin,
        }
        if (module, name) not in allow:
            raise ValueError("unexpected state type")
        return allow[module, name]


def main(wheel):
    content = wheel.read_bytes()
    if hashlib.sha256(content).hexdigest() != WHEEL:
        raise ValueError("only the exact hf-libero 0.1.5 PyPI wheel is supported")
    root = Path(importlib.util.find_spec("libero").origin).resolve().parent / "libero"
    folder = root / "init_files" / "libero_spatial"
    total = 0
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        for f in sorted(folder.glob("*.pruned_init")):
            payload = z.read("libero/libero/init_files/libero_spatial/" + f.name)
            if payload != f.read_bytes() or f.is_symlink():
                raise ValueError("different input")
            with zipfile.ZipFile(io.BytesIO(payload)) as inner:
                data = Numeric(io.BytesIO(inner.read("archive/data.pkl"))).load()
            if not (
                type(data) is np.ndarray
                and data.ndim == 2
                and len(data) == 50
                and data.dtype == np.float64
                and np.isfinite(data).all()
            ):
                raise ValueError("unexpected values")
            p = f.with_suffix(f.suffix + ".npy")
            if not p.exists():
                with p.open("xb") as dest:
                    np.save(dest, data, allow_pickle=False)
            check = np.load(p, allow_pickle=False)
            if check.shape != data.shape or check.dtype != data.dtype or check.tobytes() != data.tobytes():
                raise ValueError("conversion changed values")
            total += 1
    if total != 10:
        raise ValueError("incomplete installation")
    print("Verified", total, "arrays of 50 states each")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
