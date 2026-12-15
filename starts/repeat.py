"""Start two fresh LIBERO-PRO processes without a model. Optional diagnostic pair.

Requires a trusted simulator installation and the exact task files in study/banks.csv.
No training or checkpoint download. For the version check alone, use startcheck.py banks.
"""

from __future__ import annotations
import argparse
import importlib.util
import io
import os
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import zipfile

import startcheck as sc


def package_root():
    spec = importlib.util.find_spec("liberopro")
    if spec is None or not spec.submodule_search_locations:
        raise ValueError("liberopro is not installed in this Python environment")
    roots = list(spec.submodule_search_locations)
    if len(roots) != 1:
        raise ValueError("expected a single installed liberopro package")
    return sc.resolve_root(roots[0])


def known_row(root, suite, task):
    (result,) = sc.inspect_banks(root, suite=suite, task=task)
    if result["status"] != "present":
        raise ValueError(
            f"refusing to start, initialization bank or task definition is {result['status']}"
        )
    return next(
        r for r in sc.reference() if r["suite"] == suite and int(r["task"]) == task
    )


def load_verified(payload, entry):
    """Decode only exact allowlisted arrays from this task-file revision."""
    import numpy as np

    if sc.digest(payload) != entry["bank_sha256"]:
        raise ValueError("initialization bank changed")

    class Numeric(pickle.Unpickler):
        def find_class(self, module, name):
            allowed = {
                ("numpy", "ndarray"): np.ndarray,
                ("numpy", "dtype"): np.dtype,
                (
                    "numpy.core.multiarray",
                    "_reconstruct",
                ): np.core.multiarray._reconstruct,
            }
            if (module, name) not in allowed:
                raise ValueError("unexpected state type")
            return allowed[(module, name)]

    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        (item,) = [x for x in z.infolist() if x.filename.endswith("/data.pkl")]
        sc.validate(item.file_size <= 4_000_000, "state file size")
        values = Numeric(io.BytesIO(z.read(item))).load()
    sc.validate(
        type(values) is np.ndarray
        and values.ndim == 2
        and len(values) == int(entry["states"])
        and values.dtype == np.float64
        and np.isfinite(values).all(),
        "unexpected initial state array",
    )
    return values


def worker(a):
    """Only the short-lived child imports or seeds the simulator."""
    import numpy as np

    root = package_root()
    entry = known_row(root, a.suite, a.task)
    from liberopro.liberopro import benchmark as bm
    from liberopro.liberopro.envs import OffScreenRenderEnv

    if Path(bm.get_libero_path("benchmark_root")).resolve() != root:
        raise ValueError("LIBERO config points to another package")
    suite = bm.get_benchmark(a.suite)()
    t = suite.get_task(a.task)
    sc.validate(
        t.problem_folder == a.suite
        and t.bddl_file == entry["spec"]
        and t.init_states_file == entry["file"],
        "task mapping changed",
    )
    spec = root / "bddl_files" / a.suite / t.bddl_file
    definition = sc.regular(spec)
    sc.validate(sc.digest(definition) == entry["spec_sha256"], "definition changed")
    values = load_verified(
        sc.regular(root / "init_files" / a.suite / t.init_states_file), entry
    )
    row = a.seed % len(values)
    initial = values[row].copy()
    env = OffScreenRenderEnv(
        bddl_file_name=str(spec),
        camera_heights=256,
        camera_widths=256,
        camera_depths=True,
        horizon=10000,
        ignore_done=True,
    )
    try:
        env.seed(a.seed)
        env.seed(a.seed)
        if a.arm == "control":
            np.random.seed(a.seed)
        env.reset()
        env.set_init_state(initial.copy())
        for _ in range(15):
            obs, _, _, _ = env.step(np.asarray([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0]))
        rec = sc.libero_opening(
            env,
            obs,
            suite=a.suite,
            task=a.task,
            seed=a.seed,
            row=row,
            spec=definition,
            initial=initial,
        )
        sc.save(a.internal / "entry.csv", [rec])
        with (a.internal / "pixels.npy").open("xb") as f:
            np.save(f, obs["agentview_image"], allow_pickle=False)
    finally:
        env.close()


def compare_images(a, b):
    import numpy as np

    sc.validate(
        a.shape == b.shape
        and len(a.shape) == 3
        and a.shape[2] == 3
        and a.dtype == b.dtype == np.uint8,
        "expected equal sized uint8 RGB arrays",
    )
    gap = np.max(np.abs(a.astype(np.int16) - b.astype(np.int16)), axis=2)
    return dict(
        pixels=gap.size,
        changed=int(np.count_nonzero(gap)),
        over_one=int(np.count_nonzero(gap > 1)),
        peak=int(gap.max()),
    )


def twice(a, arm):
    import numpy as np

    with tempfile.TemporaryDirectory(prefix="startcheck-") as td:
        results = []
        frames = []
        for trial in ("left", "right"):
            tmp = Path(td) / trial
            tmp.mkdir()
            settings = tmp / "config"
            settings.mkdir()
            env = dict(
                os.environ,
                LIBERO_CONFIG_PATH=str(settings),
                LIBERO_TYPE="pro",
                MPLBACKEND="Agg",
                PYTHONDONTWRITEBYTECODE="1",
            )
            source = Path(__file__).resolve()
            cmd = [
                sys.executable,
                str(source),
                "--suite",
                a.suite,
                "--task",
                str(a.task),
                "--seed",
                str(a.seed),
                "--internal",
                str(tmp),
                "--arm",
                arm,
            ]
            r = subprocess.run(
                cmd,
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=None if a.verbose else subprocess.DEVNULL,
                timeout=180,
            )
            if r.returncode:
                raise ValueError(
                    f"{arm} {trial} worker failed, check setup or retry with --verbose"
                )
            data = tmp / "entry.csv"
            results.append(sc.read(data))
            frames.append(np.load(tmp / "pixels.npy", allow_pickle=False))
            if a.save:
                with (a.save / (arm + "-" + trial + ".csv")).open("xb") as out:
                    out.write(data.read_bytes())
        (record,) = sc.compare(*results)
        gap = compare_images(*frames)
        print(
            f"{arm}  {record['status']}  {record['flags'] or 'no recorded differences'}"
        )
        print(
            f"  Main RGB | {gap['changed']} / {gap['pixels']} changed | {gap['over_one']} over 1 | peak {gap['peak']} / 255"
        )
        if record["max_mm"] != "":
            print(
                f"  Fixtures | {record['max_mm']} mm | {record['max_deg']} deg (separate maxima)"
            )
        else:
            print("  Fixtures | no paired transforms to compare")
        return record["status"] == "match"


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--suite", default="libero_spatial_swap")
    cli.add_argument("--task", type=int, default=1)
    cli.add_argument("--seed", type=int, default=4)
    cli.add_argument(
        "--control",
        action="store_true",
        help="also seed the legacy NumPy stream in two separate diagnostic workers",
    )
    cli.add_argument(
        "--save", type=Path, help="create a new directory for local manifests only"
    )
    cli.add_argument(
        "--verbose",
        action="store_true",
        help="show simulator logs, which can include local paths",
    )
    cli.add_argument("--internal", type=Path, help=argparse.SUPPRESS)
    cli.add_argument(
        "--arm", choices=("normal", "control"), default="normal", help=argparse.SUPPRESS
    )
    a = cli.parse_args(argv)
    try:
        sc.token(a.seed)
        sc.token(a.task)
        sc.validate(sc.SUITE.fullmatch(a.suite), "invalid suite")
        if a.internal:
            worker(a)
            return 0
        entry = known_row(package_root(), a.suite, a.task)
        if a.save:
            a.save.mkdir()
        print(
            f"{a.suite} | task {a.task} | seed {a.seed} | row {a.seed % int(entry['states'])}",
            flush=True,
        )
        baseline = twice(a, "normal")
        controlled = twice(a, "control") if a.control else True
        return 0 if baseline and controlled else 1
    except (
        ValueError,
        ImportError,
        OSError,
        subprocess.TimeoutExpired,
        RuntimeError,
    ) as e:
        if a.verbose:
            raise
        print(
            "check stopped:",
            str(e) if type(e) is ValueError else type(e).__name__,
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
