"""Same Start?  Offline reset checks. Python 3.10+, no dependency for diff or banks.

The reader deliberately accepts a small unquoted ASCII CSV dialect. The optional
capture functions use NumPy. They store hashes and fixture transforms, no frames.
"""

from __future__ import annotations
import argparse
import csv
import hashlib
import math
from pathlib import Path
import re
import stat
import sys
import io

VERSION = "1"
KEY = ("suite", "task", "seed", "repeat")
STREAMS = ("spec", "initial", "state", "rgb", "depth", "wrist", "wrist_depth")
FIELDS = KEY + ("row",) + STREAMS + ("poses_v1",)
HEAD = ",".join(FIELDS)
PLAN = ",".join(KEY)
UNKNOWN = "?"
EMPTY = "none"
MAX_ROWS = 4096
MAX_BYTES = 8 * 1024 * 1024
MAX_FIXTURES = 64
TOL = 1e-6
BANK_SHA = "6a916562f4485a9c6a6656ee881dc60bcad1c1651e60376349e91252cef38e3f"
SHA = re.compile("[a-f0-9]{64}")
SUITE = re.compile("[a-z][a-z0-9_]{0,63}")
INT = re.compile("(?:0|[1-9][0-9]{0,9})")
REAL = re.compile(r"-?(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,24})?(?:e[+-]?[0-9]{1,3})?")


def validate(test, explanation):
    if not test:
        raise ValueError(explanation)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def token(value):
    validate(
        isinstance(value, int)
        and not isinstance(value, bool)
        and 0 <= value <= 2147483647,
        "expected a non-negative 32-bit integer",
    )
    return str(value)


def number(s):
    validate(INT.fullmatch(s) and int(s) <= 2147483647, "invalid integer")
    return int(s)


def parse_key(parts):
    suite, task, seed, repeat = parts[:4]
    validate(SUITE.fullmatch(suite), "invalid suite")
    return suite, number(task), number(seed), number(repeat)


def poses(txt):
    if txt == UNKNOWN:
        return None
    if txt == EMPTY:
        return {}
    parts = txt.split("|")
    validate(len(parts) <= MAX_FIXTURES, "too many fixtures")
    out = {}
    for part in parts:
        tokens = part.split("/")
        validate(
            len(tokens) == 8 and re.fullmatch("[0-9a-f]{32}", tokens[0]),
            "invalid pose identifier",
        )
        name = tokens[0]
        validate(name not in out, "duplicate fixture")
        validate(
            all(REAL.fullmatch(v) for v in tokens[1:]), "invalid number in fixture"
        )
        values = [float(s) for s in tokens[1:]]
        validate(
            all(math.isfinite(x) and abs(x) <= 1e6 for x in values),
            "fixture value out of range",
        )
        norm = math.sqrt(sum(v * v for v in values[3:]))
        validate(abs(norm - 1) <= 1e-5, "expected a unit quaternion")
        out[name] = values[:3] + [q / norm for q in values[3:]]
    return out


def event(parts):
    values = dict(zip(FIELDS, parts, strict=True))
    if values["row"] != UNKNOWN:
        number(values["row"])
    for k in STREAMS:
        validate(values[k] == UNKNOWN or SHA.fullmatch(values[k]), "invalid digest")
    values["poses_v1"] = poses(values["poses_v1"])
    return values


def loads(text, *, plan=False):
    """Return {key: fields}. Duplicate keys never overwrite an earlier row."""
    validate(
        len(text) + 2 * text.startswith("\ufeff") <= MAX_BYTES, "expected bounded data"
    )
    text = text.removeprefix("\ufeff").replace("\r\n", "\n")
    validate(not re.search(r"[^\x20-\x7e\n]", text), "expected bounded ASCII data")
    lines = text.removesuffix("\n").split("\n")
    validate(lines[0] == (PLAN if plan else HEAD), "unexpected header")
    validate(2 <= len(lines) <= MAX_ROWS + 1, "expected 1 to 4096 records")
    out = {}
    for lineno, line in enumerate(lines[1:], start=2):
        try:
            validate(len(line) <= 20000, "overlong row")
            fields = line.split(",")
            validate(
                len(fields) == (len(KEY) if plan else len(FIELDS)),
                "wrong number of columns",
            )
            key = parse_key(fields)
            validate(key not in out, "duplicate key, use distinct repeat numbers")
            out[key] = None if plan else event(fields)
        except ValueError as e:
            raise ValueError(f"line {lineno}: {e}") from e
    return out


def regular(path, limit=MAX_BYTES):
    path = Path(path)
    validate(
        not path.is_symlink() and stat.S_ISREG(path.stat().st_mode),
        "expected a regular file",
    )
    with path.open("rb") as f:
        data = f.read(limit + 1)
    validate(len(data) <= limit, "input file too large")
    return data


def read(path, *, plan=False):
    return loads(regular(path).decode("utf-8"), plan=plan)


def differences(a, b):
    """Separate protocol, spatial, perceptual, exact state and missing evidence."""
    flags = []
    position = angle = None
    seen_change = unknown = False
    for k in ("row", *STREAMS):
        if a[k] == UNKNOWN or b[k] == UNKNOWN:
            if a[k] != b[k] or k in ("row", "spec", "initial", "state", "rgb"):
                unknown = True
                flags.append(k + "_missing")
        elif a[k] != b[k]:
            flags.append(k)
            if k != "state":
                seen_change = True
    pa = a["poses_v1"]
    pb = b["poses_v1"]
    if pa is None or pb is None:
        flags.append("poses_missing")
        unknown = True
    elif pa.keys() != pb.keys():
        flags.append("bodies")
        seen_change = True
    elif pa:
        position = angle = 0.0
        for name, x in pa.items():
            y = pb[name]
            distance = math.sqrt(sum((u - v) ** 2 for u, v in zip(x[:3], y[:3])))
            la = sum((u - v) ** 2 for u, v in zip(x[3:], y[3:]))
            lb = sum((u + v) ** 2 for u, v in zip(x[3:], y[3:]))
            delta = 4 * math.asin(min(1, math.sqrt(min(la, lb)) / 2))
            position = max(position, distance)
            angle = max(angle, delta)
        if position > TOL:
            flags.append("position")
            seen_change = True
        if angle > TOL:
            flags.append("rotation")
            seen_change = True
    state = (
        "changed"
        if seen_change
        else "unknown"
        if unknown
        else "state_only"
        if "state" in flags
        else "match"
    )
    return state, flags, position, angle


def compare(left, right, plan=None):
    """Emit every planned or observed key, including absent and unexpected keys."""
    keys = set(left) | set(right)
    if plan is not None:
        keys.update(plan)
    rows = []
    for key in sorted(keys):
        status = "unknown"
        flags = []
        pos = angle = None
        if key not in left:
            flags.append("no_left")
        if key not in right:
            flags.append("no_right")
        if not flags:
            status, flags, pos, angle = differences(left[key], right[key])
        if plan is not None and key not in plan:
            flags.append("extra")
            if status != "changed":
                status = "unknown"
        rows.append(
            dict(
                zip(KEY, key, strict=True),
                status=status,
                flags="|".join(flags),
                max_mm=("" if pos is None else f"{pos * 1000:.9g}"),
                max_deg=("" if angle is None else f"{math.degrees(angle):.9g}"),
            )
        )
    return rows


def array_hash(x):
    """Hash shape, canonical little-endian dtype and numeric values in C order."""
    import numpy as np

    a = np.asarray(x)
    validate(
        0 < a.ndim <= 4
        and a.size > 0
        and a.dtype.kind in "fiu"
        and a.dtype.itemsize <= 8
        and np.isfinite(a).all(),
        "invalid array",
    )
    a = np.ascontiguousarray(a, dtype=a.dtype.newbyteorder("<"))
    info = f"{a.dtype.str}:{'x'.join(map(str, a.shape))}:"
    h = hashlib.sha256(info.encode("ascii"))
    h.update(memoryview(a).cast("B"))
    return h.hexdigest()


def encoded_poses(placements):
    """Map stable fixture names to 3 position + 4 scalar-first quaternion entries."""
    if placements is None:
        return UNKNOWN
    validate(
        isinstance(placements, dict) and len(placements) <= MAX_FIXTURES,
        "expected a fixture mapping",
    )
    if not placements:
        return EMPTY
    parts = []
    for name, pose in placements.items():
        validate(isinstance(name, str) and 0 < len(name) <= 256, "invalid name")
        key = digest(name.encode("utf-8"))[:32]
        validate(len(pose) == 7, "expected a position and a wxyz quaternion")
        parts.append("/".join([key, *[repr(float(x)) for x in pose]]))
    value = "|".join(sorted(parts))
    poses(value)
    return value


def opening(
    *,
    suite,
    task,
    seed,
    repeat=0,
    row=None,
    spec=None,
    initial=None,
    state=None,
    rgb=None,
    depth=None,
    wrist=None,
    wrist_depth=None,
    fixtures=None,
):
    """Return a single CSV record. Supply actual arrays and *bytes* of the task definition."""
    validate(isinstance(suite, str) and SUITE.fullmatch(suite), "invalid suite ID")
    validate(
        spec is None or isinstance(spec, bytes) and len(spec) > 0,
        "spec must be the definition bytes",
    )
    parts = [
        suite,
        token(task),
        token(seed),
        token(repeat),
        UNKNOWN if row is None else token(row),
        UNKNOWN if spec is None else digest(spec),
    ]
    parts.extend(
        UNKNOWN if a is None else array_hash(a)
        for a in (initial, state, rgb, depth, wrist, wrist_depth)
    )
    parts.append(encoded_poses(fixtures))
    record = ",".join(parts)
    loads(HEAD + "\n" + record)
    return record


def libero_opening(env, obs, **metadata):
    """Capture the LIBERO OffScreenRenderEnv immediately after settling.

    This reads the current state, does not reset or step the simulator and
    expects its raw observation dict. No socket or vector env is queried.
    """
    model = env.env.sim.model
    placements = {}
    for name in env.env.fixtures_dict:
        idx = env.env.obj_body_id[name]
        placements[name] = [*model.body_pos[idx], *model.body_quat[idx]]
    return opening(
        **metadata,
        fixtures=placements,
        state=env.env.sim.get_state().flatten(),
        rgb=obs["agentview_image"],
        depth=obs.get("agentview_depth"),
        wrist=obs.get("robot0_eye_in_hand_image"),
        wrist_depth=obs.get("robot0_eye_in_hand_depth"),
    )


def save(path, records):
    """Write a new manifest. Validate the complete batch before opening a file."""
    records = list(records)
    validate(
        all(isinstance(x, str) and "\n" not in x and "\r" not in x for x in records),
        "malformed record",
    )
    data = "\n".join([HEAD, *records, ""])
    loads(data)
    with Path(path).open("x", encoding="ascii", newline="") as f:
        f.write(data)


def reference():
    """The known LIBERO-PRO file catalog is data, never executable."""
    blob = regular(Path(__file__).resolve().parent / "study" / "banks.csv", 256000)
    # Normalize line endings for a checkout with autocrlf.
    blob = blob.replace(b"\r\n", b"\n")
    validate(
        digest(blob) == BANK_SHA,
        "reference changed, use the banks.csv distributed with this script",
    )
    ref = list(csv.DictReader(io.StringIO(blob.decode("ascii"))))
    validate(len(ref) == 160, "incomplete catalog")
    return ref


def resolve_root(path):
    path = Path(path).resolve(strict=True)
    for base in (path, path / "liberopro", path / "liberopro" / "liberopro"):
        if (base / "init_files").is_dir() or (base / "bddl_files").is_dir():
            validate(
                base.resolve().is_relative_to(path),
                "root points outside the provided directory",
            )
            return base.resolve()
    raise ValueError(
        "expected the LIBERO-PRO checkout or its directory with init_files and bddl_files"
    )


def check_file(root, sub, name, want):
    p = root / sub / name
    try:
        if not p.resolve().is_relative_to(root) or p.is_symlink():
            return "unreadable"
        data = regular(p, 4_000_000)
    except FileNotFoundError:
        return "missing"
    except (ValueError, OSError, RuntimeError):
        return "unreadable"
    return "known" if digest(data) == want else "different"


def inspect_banks(path, *, suite=None, task=None):
    root = resolve_root(path)
    validate(task is None or suite is not None, "--task requires --suite")
    out = []
    for r in reference():
        name = r["suite"]
        index = int(r["task"])
        if (suite is not None and suite != name) or (
            task is not None and task != index
        ):
            continue
        bank = check_file(root, Path("init_files") / name, r["file"], r["bank_sha256"])
        spec = check_file(root, Path("bddl_files") / name, r["spec"], r["spec_sha256"])
        known = bank == "known" and spec == "known"
        length = int(r["states"]) if bank == "known" else None
        status = "unknown" if not known else "empty" if length == 0 else "present"
        out.append(
            dict(
                suite=name,
                task=index,
                status=status,
                states=("" if length is None else length),
                bank=bank,
                spec=spec,
            )
        )
    validate(out, "no such task in the pinned catalog")
    return out


def emit(rows, summary=False):
    from collections import Counter

    counts = Counter(r["status"] for r in rows)
    print(
        " | ".join(f"{name} {counts[name]}" for name in sorted(counts)), file=sys.stderr
    )
    if not summary:
        output = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator="\n")
        output.writeheader()
        output.writerows(rows)
    return int(any(r["status"] not in ("present", "match") for r in rows))


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    diff = sub.add_parser("diff", help="compare two opening manifests")
    diff.add_argument("left", type=Path)
    diff.add_argument("right", type=Path)
    diff.add_argument("--plan", type=Path, help="also check keys absent from both logs")
    banks = sub.add_parser(
        "banks",
        help="match local task files to the included reference without deserializing them",
    )
    banks.add_argument("root", type=Path)
    banks.add_argument("--suite")
    banks.add_argument("--task", type=int)
    for parser in (diff, banks):
        parser.add_argument(
            "--summary", action="store_true", help="emit only a summary on stderr"
        )
    args = cli.parse_args(argv)
    try:
        if args.command == "banks":
            rows = inspect_banks(args.root, suite=args.suite, task=args.task)
        else:
            rows = compare(
                read(args.left),
                read(args.right),
                read(args.plan, plan=True) if args.plan else None,
            )
        return emit(rows, args.summary)
    except (ValueError, UnicodeError, OSError, RuntimeError) as e:
        print(
            "invalid input:",
            type(e).__name__ if isinstance(e, OSError) else str(e),
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
