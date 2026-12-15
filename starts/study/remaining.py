"""Explore the remaining 28 tasks of the same four position-swap suites."""

from panel import collect, product, SUITES, Path
import argparse


def remaining():
    for suite, task, seed in product(SUITES, (0, 2, 3, 5, 6, 8, 9), (4, 5)):
        for mode, trial in (("A", 1), ("B", 1), ("B", 2), ("A", 2)):
            yield [suite, str(task), str(seed), mode, str(trial)]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("checkout", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--workers", type=int, default=1, choices=(1, 2, 3, 4))
    a = cli.parse_args()
    collect(a.checkout, a.out, a.workers, list(remaining()))
