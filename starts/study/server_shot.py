"""Exercise the upstream server's make_env and reset. No transport, no clients."""

from pathlib import Path
import os
import sys
import argparse

base = Path(__file__).resolve().parent
os.environ["MUJOCO_GL"] = "glfw"
os.environ["PYOPENGL_PLATFORM"] = "darwin"
os.environ["LIBERO_TYPE"] = "pro"
os.environ["LIBERO_CONFIG_PATH"] = os.path.abspath(
    os.environ.get("OUR_CONFIG", "config-test")
)
os.makedirs(os.environ["LIBERO_CONFIG_PATH"], exist_ok=True)
sys.path[:0] = [str(base / n) for n in ("rpent", "rle", "rpem", "rlebas")]


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("suite")
    cli.add_argument("task", type=int)
    cli.add_argument("seed", type=int)
    cli.add_argument("out")
    a = cli.parse_args()
    from components.sim.libero import env_server as srv
    from rlinf.envs.sim.libero.utils import benchmark as bm
    import numpy as np

    print("suite", bm.get_benchmark(a.suite)().get_task(a.task), flush=True)
    env = srv.make_env(a.task, a.seed, a.suite)
    try:
        print("have env", flush=True)
        obs, metadata = env.reset()
        print("obs", list(obs), "raw", list(env.current_raw_obs[0].keys()), flush=True)
        out = {}
        for k in (
            "agentview_image",
            "agentview_depth",
            "robot0_eye_in_hand_image",
            "robot0_eye_in_hand_depth",
        ):
            v = env.current_raw_obs[0][k]
            print(k, v.shape, v.dtype, flush=True)
            out[k] = v
        for k in ("main_images", "wrist_images"):
            out[k] = np.asarray(obs[k])
        out["trial"] = np.asarray(env.trial_ids)
        out["task"] = np.asarray(env.task_ids)
        np.savez_compressed(a.out, **out)
    finally:
        env.close()


if __name__ == "__main__":
    main()
