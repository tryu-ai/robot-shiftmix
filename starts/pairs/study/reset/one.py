"""One first observation, in a fresh process. No policy or evaluation driver."""

from pathlib import Path
from importlib.metadata import version
import argparse
import os
import hashlib
import json
import numpy as np


def sha(data):
    return hashlib.sha256(data).hexdigest()


def placements(inner):
    data = {}
    for name in sorted(inner.fixtures_dict):
        i = inner.obj_body_id[name]
        model = inner.sim.model
        vals = np.r_[model.body_pos[i], model.body_quat[i]]
        assert vals.shape == (7,) and np.isfinite(vals).all()
        assert abs(np.linalg.norm(vals[3:]) - 1) < 1e-5
        data[name] = vals.tolist()
    return data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", type=int, choices=range(10))
    parser.add_argument("slot", type=int, choices=range(10))
    parser.add_argument("arm", choices=["reference", "repeat", "seed", "row", "smoke"])
    parser.add_argument("record", type=Path)
    a = parser.parse_args()
    assert not a.record.exists() and a.record.suffix == ".npz"
    assert os.environ["LEROBOT_SIM_REQUIRE_NUMPY"] == "1"
    assert version("robosuite") == "1.4.0" and version("hf-libero") == "0.1.5"
    from lerobot.sim.integrations import libero as adapter

    source = sha(Path(adapter.__file__).read_bytes())
    assert source == "b6d10b93d0722bdcabb120d1c2578665f8fc51e9f8c66c791fc5ae2ca44e0e43"
    suite_name = "libero_spatial"
    suite = adapter.benchmark.get_benchmark(suite_name)()
    row = (a.slot + int(a.arm == "row")) % 10
    seed = 77 if a.arm == "smoke" else (3000 if a.arm == "seed" else 1000) + a.slot
    env = adapter.LiberoEnv(
        task_suite=suite,
        task_id=a.task,
        task_suite_name=suite_name,
        init_states=True,
        episode_index=row,
        n_envs=10,
        hard_reset=True,
    )
    try:
        assert env.num_steps_wait == 10 and env.init_state_id == row and len(env._init_states) == 50
        initial = env._init_states[row].copy()
        obs, info = env.reset(seed=seed)
        assert env.init_state_id == row + 10
        inner = env._env.env
        state = inner.sim.get_state().flatten().copy()
        assert state.shape == initial.shape and np.isfinite(state).all()
        assert initial.tobytes() == env._init_states[row].tobytes()
        rgb = obs["pixels"]["image"].copy()
        wrist = obs["pixels"]["image2"].copy()
        assert all(x.shape == (256, 256, 3) and x.dtype == np.uint8 for x in (rgb, wrist))
        meta = dict(
            task=a.task,
            slot=a.slot,
            arm=a.arm,
            row=row,
            seed=seed,
            spec=sha(Path(env._task_bddl_file).read_bytes()),
            source=source,
            fixtures=placements(inner),
        )
        tmp = a.record.with_suffix(".tmp")
        with tmp.open("xb") as f:
            np.savez_compressed(
                f,
                meta=np.asarray(json.dumps(meta, sort_keys=True)),
                initial=initial,
                state=state,
                rgb=rgb,
                wrist=wrist,
            )
        tmp.replace(a.record)
        print("verified", a.task, a.slot, a.arm, row, seed, len(meta["fixtures"]), rgb.shape)
    finally:
        env.close()


if __name__ == "__main__":
    main()
