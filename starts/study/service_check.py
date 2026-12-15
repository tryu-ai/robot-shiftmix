"""Follow-up. Calls the simulator factory in the pinned RPent checkout. No network service."""

import io
import csv
import zipfile
from pathlib import Path
import hashlib

import numpy as np
from probe import ArraysOnly, SUITES


def inspect_for_known_pins(p):
    if p.stat().st_size > 4_000_000:
        raise ValueError("unexpected compressed size")
    with zipfile.ZipFile(p) as z:
        (f,) = [i for i in z.infolist() if i.filename.endswith("/data.pkl")]
        if f.file_size > 4_000_000:
            raise ValueError("unexpected size")
        data = ArraysOnly(io.BytesIO(z.read(f))).load()
    if (
        type(data) is not np.ndarray
        or data.dtype != np.float64
        or data.ndim not in (1, 2)
        or not np.isfinite(data).all()
    ):
        raise ValueError("unexpected data")
    return data


def inventory():
    from components.sim.libero import env_server as srv
    from rlinf.envs.sim.libero.utils import benchmark as bm

    root = Path.cwd() / "rpem/liberopro/liberopro"
    assert Path(bm.get_libero_path("benchmark_root")).resolve() == root
    records = []
    for family in SUITES:
        for variation in ("task", "swap", "lan", "object"):
            name = family.replace("_swap", "_" + variation)
            suite = bm.get_benchmark(name)()
            assert suite.n_tasks == 10
            for i in range(suite.n_tasks):
                t = suite.get_task(i)
                assert t.problem_folder == name
                bank = root / "init_files" / name / t.init_states_file
                spec = root / "bddl_files" / name / t.bddl_file
                d = inspect_for_known_pins(bank)
                raw = suite.get_task_init_states(i)
                assert not (
                    d.shape != raw.shape
                    or d.dtype != raw.dtype
                    or d.tobytes() != raw.tobytes()
                )
                status = "states_read"
                if len(d) == 0:
                    try:
                        env = srv.make_env(i, 4, name)
                    except ValueError as e:
                        if str(e) != f"Suite {name!r}, task {i} has no initial states":
                            raise
                        status = "empty_rejected"
                    else:
                        env.close()
                        raise ValueError("Expected an empty bank error")
                records.append(
                    dict(
                        suite=name,
                        task=i,
                        states=len(d),
                        unique_rows=len(set(q.tobytes() for q in d)),
                        file=bank.name,
                        spec=spec.name,
                        bank_sha256=hashlib.sha256(bank.read_bytes()).hexdigest(),
                        spec_sha256=hashlib.sha256(spec.read_bytes()).hexdigest(),
                        status=status,
                    )
                )
    with Path("banks.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, records[0], lineterminator="\n")
        w.writeheader()
        w.writerows(records)
    print(
        "cases",
        len(records),
        "empty",
        [(r["suite"], r["task"]) for r in records if r["status"] == "empty_rejected"],
    )


if __name__ == "__main__":
    import server_shot  # noqa: F401 -- pin paths and select the simulator variant
    inventory()
