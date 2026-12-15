"""One fresh process per observation. Requires dedicated LIBERO_CONFIG_PATH."""

from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import pickle
import sys
import zipfile

import numpy as np

REVISION = "d1e11fb181b8544487d27742c0caa3a4d46452ad"
SUITES = ["libero_" + s + "_swap" for s in ["spatial", "object", "goal", "10"]]


def sha(x):
    return hashlib.sha256(x).hexdigest()


class ArraysOnly(pickle.Unpickler):
    # The pinned benchmark's seed files contain primitive NumPy arrays.
    def find_class(self, module, name):
        return {
            ("numpy.core.multiarray", "_reconstruct"): np.core.multiarray._reconstruct,
            ("numpy", "ndarray"): np.ndarray,
            ("numpy", "dtype"): np.dtype,
        }[(module, name)]


def read_states(path):
    raw = path.read_bytes()
    if len(raw) > 4_000_000:
        raise ValueError("unexpected state file size")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        (item,) = [i for i in z.infolist() if i.filename.endswith("/data.pkl")]
        assert item.file_size < 4_000_000
        payload = z.read(item)
    values = ArraysOnly(io.BytesIO(payload)).load()
    if (
        type(values) is not np.ndarray
        or values.dtype != np.float64
        or values.ndim != 2
        or not np.isfinite(values).all()
    ):
        raise ValueError("invalid initial states")
    return values, sha(raw)


def fixture(env):
    inner = env.env
    model = inner.sim.model
    data = {}
    for name in sorted(inner.fixtures_dict):
        idx = inner.obj_body_id[name]
        pos, rot = model.body_pos[idx].copy(), model.body_quat[idx].copy()
        if not (
            pos.shape == (3,)
            and rot.shape == (4,)
            and np.isfinite(pos).all()
            and np.isfinite(rot).all()
            and abs(np.linalg.norm(rot) - 1) < 1e-5
        ):
            raise ValueError("invalid fixture pose")
        data[name] = np.r_[pos, rot].tolist()
    return data


def simul(env):
    state = np.asarray(env.env.sim.get_state().flatten()).copy()
    assert state.ndim == 1 and np.isfinite(state).all()
    return state


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    cli.add_argument("suite", choices=SUITES)
    cli.add_argument("task", type=int, choices=range(10))
    cli.add_argument("seed", type=int, choices=range(50))
    cli.add_argument("mode", choices=["A", "B"])
    cli.add_argument("out", type=Path)
    a = cli.parse_args()
    config = os.environ.get("LIBERO_CONFIG_PATH", "")
    if not config or not Path(config).is_absolute():
        raise RuntimeError("Use a dedicated absolute LIBERO_CONFIG_PATH")
    if a.out.suffix != ".npz" or a.out.exists():
        raise FileExistsError(a.out)
    root = a.checkout.resolve() / "liberopro" / "liberopro"
    sys.path.insert(0, str(a.checkout.resolve()))
    from liberopro.liberopro import benchmark as bm
    from liberopro.liberopro.envs import OffScreenRenderEnv

    if Path(bm.get_libero_path("benchmark_root")).resolve() != root:
        raise RuntimeError("config points to a different source tree")
    suite = bm.get_benchmark(a.suite)()
    task = suite.get_task(a.task)
    assert suite.n_tasks == 10 and task.problem_folder == a.suite
    bddl = root / "bddl_files" / a.suite / task.bddl_file
    seedfile = root / "init_files" / a.suite / task.init_states_file
    values, id_hash = read_states(seedfile)
    start = values[a.seed].copy()
    meta = {
        "suite": a.suite,
        "task": a.task,
        "seed": a.seed,
        "mode": a.mode,
        "definition": sha(bddl.read_bytes()),
        "bank": id_hash,
        "size": len(values),
    }
    env = OffScreenRenderEnv(
        bddl_file_name=str(bddl),
        camera_heights=256,
        camera_widths=256,
        camera_depths=True,
        horizon=10000,
        ignore_done=True,
    )
    try:
        meta["seed_callable"] = callable(getattr(env.env, "seed", None))
        env.seed(a.seed)
        env.seed(a.seed)
        if a.mode == "B":
            np.random.seed(a.seed)
        env.reset()
        meta["placements_reset"] = fixture(env)
        env.set_init_state(start.copy())
        restored = simul(env)
        meta["placements_restored"] = fixture(env)
        for _ in range(15):
            obs, _, _, _ = env.step(np.asarray([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, -1.0]))
        meta["placements"] = fixture(env)
        state = simul(env)
        assert state.shape == start.shape == restored.shape
        arrays = {}
        for key in ("agentview", "robot0_eye_in_hand"):
            for suffix, dim in (("image", 3), ("depth", 1)):
                arr = obs[key + "_" + suffix].copy()
                assert arr.shape == (256, 256, dim) and np.isfinite(arr).all()
                assert arr.dtype == np.uint8 if dim == 3 else arr.dtype.kind == "f"
                arrays[key + "_" + suffix] = arr
        temp = a.out.with_suffix(".tmp")
        with temp.open("xb") as f:
            np.savez_compressed(
                f,
                meta=np.asarray(json.dumps(meta, sort_keys=True, allow_nan=False)),
                start=start,
                restored=restored,
                state=state,
                **arrays,
            )
        temp.replace(a.out)
    finally:
        env.close()


if __name__ == "__main__":
    main()
