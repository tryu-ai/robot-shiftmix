"""Numeric PushT physics at the published *controlled* starts, no human input."""

import math
import numpy as np
import gym_pusht  # noqa: F401
import gymnasium as gym

THETA = math.pi / 4


def environment():
    e = gym.make(
        "gym_pusht/PushT-v0", obs_type="state", render_mode="rgb_array"
    ).unwrapped
    if e.success_threshold != 0.95 or e.control_hz != 10:
        raise ValueError("environment changed")
    return e


def xy(seed):
    return np.array([327.0, 185.0]) + np.random.RandomState(seed).uniform(-15, 15, 2)


def begin(e, p, *, legacy=False, shift=(0.0, 0.0)):
    # This benchmark was collected using the non-legacy reset convention.
    # gym-pusht assigns position before angle. Turn the initial origin around
    # the local center of mass in the opposite direction of that displacement.
    bx, by = 185.0 + shift[0], 327.0 + shift[1]
    x, y = bx, by
    if not legacy:
        x -= 45 * math.sin(THETA)
        y -= 45 * (1 - math.cos(THETA))
    s, _ = e.reset(options={"reset_to_state": [float(p[0]), float(p[1]), x, y, THETA]})
    if not legacy:
        np.testing.assert_allclose(s, [*p, bx, by, THETA], rtol=0, atol=1e-9)
    return s
