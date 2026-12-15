"""Puck push. Original, deliberately small MuJoCo fixture. No trained policy or downloaded assets."""

from __future__ import annotations
import argparse
import hashlib
import json
from math import cos, sin, pi, dist
from pathlib import Path
import subprocess

import mujoco as mj
import numpy as np

DT, STEPS, FPS = 0.002, 1300, 25
WIDTH, HEIGHT = 512, 320
TARGET, RADIUS = 0.194, 0.026
TRACKS = (0.012, -0.056, 0.066, -0.017)
OFFSETS = {"A": (0, 0.032, 0.003, -0.030), "B": (0.029, -0.006, 0, 0.031)}


def v(*a):
    return " ".join(f"{x:.7f}" for x in a)


def scene(y):
    """Two actuated slide joints, a free cylinder and geometric decoration."""
    art = []

    def obj(kind, pos, size, mat):
        art.append(
            f'<geom type="{kind}" pos="{v(*pos)}" size="{v(*size)}" material="{mat}" class="art"/>'
        )

    def box(pos, size, mat):
        obj("box", pos, size, mat)

    def cyl(pos, r, w, mat):
        obj("cylinder", pos, (r, w), mat)

    def line(ax, ay, bx, by, z, r, mat):
        art.append(
            f'<geom type="capsule" fromto="{v(ax, ay, z, bx, by, z)}" size="{r}" material="{mat}" class="art"/>'
        )

    def take():
        text = "\n".join(art)
        art.clear()
        return text

    colors = {
        "floor": ".053 .102 .14",
        "trim": ".065 .092 .114",
        "slate": ".28 .34 .36",
        "field": ".14 .22 .265",
        "rule": ".38 .50 .54",
        "mint": ".2 .90 .69",
        "accent": ".59 1 .83",
        "inset": ".065 .4 .37",
        "warm": ".99 .29 .045",
        "amber": "1 .54 .10",
        "shell": ".9 .95 .95",
        "chrome": ".50 .64 .71",
        "cap": ".15 .18 .22",
    }
    mats = "\n".join(
        f'<material name="{k}" rgba="{rgb} 1" specular="{0.55 if k == "chrome" else 0.12}" shininess=".27"/>'
        for k, rgb in colors.items()
    )
    box((0, 0, -0.097), (3.2, 2.5, 0.056), "floor")
    box((0, 0, -0.025), (0.38, 0.229, 0.015), "trim")
    box((0, 0, -0.014), (0.372, 0.221, 0.01), "slate")
    for side in (-1, 1):
        for end in (-1, 1):
            x0, y0 = end * 0.345, side * 0.197
            cyl((x0, y0, 0.00025), 0.008, 0.001, "trim")
            cyl((x0, y0, 0.00175), 0.005, 0.001, "chrome")
            line(
                x0 - 0.002, y0 - 0.0015, x0 + 0.002, y0 + 0.0015, 0.0028, 0.0008, "trim"
            )
        line(-0.303, side * 0.199, 0.302, side * 0.199, 0, 0.00068, "rule")
        for i in range(-15, 16):
            line(
                i * 0.02,
                side * 0.198,
                i * 0.02,
                side * (0.184 if i % 5 == 0 else 0.192),
                0,
                0.00068,
                "rule",
            )
    for i in range(11):
        line(-0.153 + i * 0.026, y, -0.142 + i * 0.026, y, 0.00015, 0.0014, "rule")
    for dx, dy in [(-1, 0), (0, 1), (1, 0), (0, -1)]:
        line(
            TARGET + 0.073 * dx,
            y + 0.073 * dy,
            TARGET + 0.062 * dx,
            y + 0.062 * dy,
            0.0001,
            0.0011,
            "mint",
        )
    for j, (r, mat) in enumerate(
        [(0.054, "mint"), (0.048, "field"), (RADIUS, "inset")]
    ):
        cyl((TARGET, y, 0.00014 + j * 0.00022), r, 0.0001, mat)
    for i in range(12):
        a = pi * i / 6
        line(
            TARGET + 0.051 * cos(a),
            y + 0.051 * sin(a),
            TARGET + 0.056 * cos(a),
            y + 0.056 * sin(a),
            0.00015,
            0.00078,
            "mint",
        )
    for a in (0, pi / 2):
        line(
            TARGET - 0.007 * cos(a),
            y - 0.007 * sin(a),
            TARGET + 0.007 * cos(a),
            y + 0.007 * sin(a),
            0.00085,
            0.001,
            "accent",
        )
    base = take()
    cyl((0, 0, 0.0118), 0.0353, 0.00165, "amber")
    cyl((0, 0, 0.0145), 0.031, 0.00075, "amber")
    cyl((0, 0, 0.0155), 0.025, 0.0004, "warm")
    cyl((0, 0, 0.016), 0.005, 0.0004, "shell")
    line(0.013, 0, 0.02, 0, 0.0156, 0.00145, "shell")
    disk = take()
    box((-0.022, 0, 0.006), (0.014, 0.021, 0.019), "shell")
    box((-0.019, 0, 0.0251), (0.002, 0.021, 0.00055), "mint")
    box((-0.059, 0, 0.003), (0.025, 0.013, 0.013), "cap")
    box((-0.077, 0, 0.006), (0.006, 0.019, 0.017), "chrome")
    for s in (-1, 1):
        line(-0.09, s * 0.011, -0.63, s * 0.011, 0.004, 0.008, "chrome")
        cyl((-0.03, s * 0.013, 0.0251), 0.004, 0.001, "cap")
    return f"""<mujoco model="Pinpoint">
  <compiler angle="degree" inertiafromgeom="false"/>
  <option timestep="{DT}" integrator="implicitfast" cone="elliptic" iterations="60"/>
  <visual>
    <global offwidth="{2 * WIDTH}" offheight="{2 * HEIGHT}"/>
    <quality shadowsize="2048" offsamples="4"/>
    <map shadowclip="2" shadowscale="1.3" znear="0.001" zfar="15"/>
    <headlight ambient=".43 .45 .48" diffuse=".35 .36 .40" specular=".1 .1 .1"/>
  </visual>
  <asset>{mats}</asset>
  <default>
    <geom solref=".005 1" solimp=".93 .98 .002" friction=".48 .007 .0001" condim="4"/>
    <default class="art"><geom contype="0" conaffinity="0" group="2"/></default>
  </default>
  <worldbody>
    <camera name="bench" pos="0 -.54 1.01" xyaxes="1 0 0 0 1 .54" fovy="25.3"/>
    <light pos="-.24 -.3 1.16" dir=".36 .42 -1" directional="true" diffuse=".67 .61 .53" specular=".45 .45 .4" castshadow="true"/>
    <light pos=".2 .68 1.05" dir="-.12 -.9 -1" directional="true" diffuse=".25 .29 .38" specular=".12 .12 .15" castshadow="false"/>
    <geom type="box" size=".363 .213 .004" pos="0 0 -.004" material="field"/>
    {base}
    <body name="disk" pos="{v(-0.158, y, 0.0142)}">
      <inertial pos="0 0 0" mass=".082" diaginertia=".0000305 .0000305 .00005"/>
      <freejoint/>
      <geom type="cylinder" size=".035 .014" material="warm"/>
      {disk}
    </body>
    <body name="ram" pos="{v(-0.26, y, 0.021)}">
      <inertial pos="0 0 0" mass=".5" diaginertia=".002 .002 .002"/>
      <joint name="advance" type="slide" axis="1 0 0" damping="3"/>
      <joint name="side" type="slide" axis="0 1 0" damping="3"/>
      <geom type="box" pos="-.005 0 0" size=".005 .017 .016" material="cap" friction=".32 .005 .0001"/>
      {take()}
    </body>
  </worldbody>
  <actuator>
    <position joint="advance" kp="5000" kv="100"/>
    <position joint="side" kp="5000" kv="100"/>
  </actuator>
</mujoco>"""


def smooth(t, a, b):
    x = min(1, max(0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def run(index, offset, on_frame=None):
    y = TRACKS[index]
    m = mj.MjModel.from_xml_string(scene(y))
    d = mj.MjData(m)
    mj.mj_forward(m, d)
    ren = mj.Renderer(m, height=HEIGHT * 2, width=WIDTH * 2) if on_frame else None
    trace = []
    try:
        for k in range(STEPS):
            t = k * DT
            if k % 20 == 0:
                mj.mj_forward(m, d)
                trace.append(d.body("disk").xpos[:2].copy())
                if ren:
                    ren.update_scene(d, camera="bench")
                    on_frame(ren.render())
            d.ctrl[0] = 0.419 * smooth(t, 0.28, 1.75) - 0.188 * smooth(t, 1.9, 2.36)
            d.ctrl[1] = offset * smooth(t, 0.04, 0.32)
            mj.mj_step(m, d)
    finally:
        if ren:
            ren.close()
    error = dist(trace[-1], (TARGET, y))
    return {
        "success": error <= RADIUS,
        "end_mm": round(error * 1000, 3),
        "last_frame_xy_mm": np.round(np.array(trace[-1]) * 1000, 3).tolist(),
        "last_400ms_travel_mm": round(1000 * dist(trace[-11], trace[-1]), 3),
    }


def record(clip, index, offset):
    opts = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "rgb24",
        "-video_size",
        f"{2 * WIDTH}x{2 * HEIGHT}",
        "-framerate",
        str(FPS),
        "-i",
        "pipe:0",
        "-an",
        "-map_metadata",
        "-1",
        "-vf",
        f"scale={WIDTH}:{HEIGHT}:flags=lanczos,format=yuv420p",
        "-c:v",
        "libx264",
        "-threads",
        "1",
        "-crf",
        "19",
        "-preset",
        "slow",
        "-profile:v",
        "main",
        "-movflags",
        "+faststart",
        "-g",
        "12",
        str(clip),
    ]
    clip.parent.mkdir(exist_ok=True, parents=True)
    with subprocess.Popen(opts, stdin=subprocess.PIPE) as ff:
        try:
            return_value = run(index, offset, lambda rgb: ff.stdin.write(rgb.tobytes()))
        finally:
            ff.stdin.close()
    if ff.returncode:
        raise RuntimeError("FFmpeg encoding failed")
    return_value["sha256"] = hashlib.sha256(clip.read_bytes()).hexdigest()
    return return_value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--save",
        type=Path,
        help="Write two local eval folders to a new directory. Uses FFmpeg.",
    )
    opt = p.parse_args()
    if opt.save:
        opt.save.mkdir(exist_ok=False, parents=True)
    all_runs = []
    for side, offsets in OFFSETS.items():
        tasks = []
        for i, offset in enumerate(offsets):
            path = f"videos/puck_{i}/eval_episode_0.mp4"
            result = (
                record(opt.save / side / path, i, offset)
                if opt.save
                else run(i, offset)
            )
            success = result["success"]
            assert (
                success
                == ({"A": [True, False, True, False], "B": [False, True, True, False]})[
                    side
                ][i]
            )
            assert result["last_400ms_travel_mm"] < 1
            row = dict(
                episode_ix=0, seed=41 + i, success=success, metrics={"init_state_id": i}
            )
            tasks.append(
                {
                    "task_group": "puck",
                    "task_id": i,
                    "metrics": {
                        "successes": [success],
                        "video_paths": [path],
                        "per_episode": [row],
                    },
                }
            )
            all_runs.append(
                dict(side=side, trial=i, offset_mm=round(offset * 1000), **result)
            )
            print(side, i, result["end_mm"], "mm", success, flush=True)
        if opt.save:
            report = {
                "example": "Scripted MuJoCo push. Seed is a pairing token for this deterministic fixture.",
                "per_task": tasks,
                "overall": {"n_episodes": 4, "n_success": 2, "pc_success": 50.0},
            }
            (opt.save / side / "eval_info.json").write_text(
                json.dumps(report, indent=2) + "\n", encoding="utf-8"
            )
    if opt.save:
        (opt.save / "trace.json").write_text(
            json.dumps(all_runs, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
