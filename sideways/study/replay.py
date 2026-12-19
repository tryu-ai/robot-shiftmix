"""Cross-check all raw actions in the installed dynamics before any learning."""

import json
from pathlib import Path
import sys

import numpy as np
import source
from tabletop import environment, begin, xy


def check(z):
    e = environment()
    a = begin(e, xy(0), legacy=True).tolist()
    b = begin(e, xy(0)).tolist()
    goal = e.get_goal_pose_body(e.goal_pose)
    np.testing.assert_allclose(
        [*goal.position, goal.angle], [256.0, 256.0, np.pi / 4], rtol=0, atol=1e-10
    )
    steps = z["episode_ends"]
    samples = []
    for i, (lo, hi) in enumerate(zip(np.r_[0, steps[:-1]], steps, strict=True)):
        p = xy(i)
        s = begin(e, p)
        poses = []
        m = 0.0
        first = None
        for j, u in enumerate(z["action"][lo:hi].astype(float)):
            poses.append(s)
            s, _, done, _, info = e.step(u)
            m = max(float(info["coverage"]), m)
            if done and first is None:
                first = j + 1
        actual = z["state"][lo:hi].astype(float)
        agent = actual[:, :2] - actual[:, 2:4]
        # signed distance to the diagonal through block and goal (image coords)
        cross = agent.sum(axis=1) / np.sqrt(2)
        peak = float(cross[np.argmax(abs(cross))])
        error = np.abs(np.array(poses) - actual)
        samples.append(
            dict(
                id=i,
                N=int(hi - lo),
                mode=int(z["episode_modes"][i]),
                peak=round(peak, 5),
                max_start=float(error[0].max()),
                max_xy=float(error[:, :4].max()),
                max_angle=float(error[:, 4].max()),
                start=poses[0].tolist(),
                final_coverage=float(info["coverage"]),
                first_success=first,
                peak_coverage=m,
            )
        )
    e.close()
    return dict(
        legacy=a,
        matched=b,
        input_rows=len(z["state"]),
        recorded_values=np.unique(z["episode_coverages"]).tolist(),
        matching_side=sum(int(t["peak"] > 0) == t["mode"] for t in samples),
        on_last=sum(t["first_success"] == t["N"] for t in samples),
        ever=sum(t["first_success"] is not None for t in samples),
        maxima={
            k: max(t[k] for t in samples) for k in ("max_xy", "max_start", "max_angle")
        },
        episodes=samples,
    )


if __name__ == "__main__":
    print(
        json.dumps(
            check(source.load(Path(sys.argv[1]))),
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
    )
