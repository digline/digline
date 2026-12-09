"""A reference of 26 cases against a run of 38: the aggregates are not a
movement. (ADR 0012 §3, amended 2026-11-30)

Found on a hand-written agent with a suite of its own: twelve cases were
added after the reference was promoted, an accuracy split by group fell from
1.0 to 0.84 over the larger set, and `compare` said *2 checks got worse* and
exited 1. Two scores over different case sets are not the same measurement.

*From 1.7* they are compared on the cases both runs judged, and the line says
that figure, both whole runs and what moved the count: on the 26 the
reference holds, accuracy did not move, so the run exits 0 and says so.
(ADR 0078)
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from digline.cli import EXIT_OK

SUITE = """
import os
from digline.core import Accuracy, Contains
from digline.run import Case, Response, Suite

COUNT = int(os.environ["COUNT"])

suite = Suite(
    tenant="acme", environment="dev", name="agent",
    assertions=[Contains(needle="ok")],
    run_assertions=[
        Accuracy(over="contains", threshold=0.5, tolerance=0.0, by_group=True)
    ],
    cases=[
        Case(id=f"c{i:02d}", label="positive",
             group="refunds" if i % 2 else "orders")
        for i in range(COUNT)
    ],
)


def target(case):
    # The twelve cases added after the reference: half of them fail.
    n = int(case.id[1:])
    return Response(output="no" if n >= 26 and n % 2 == 0 else "ok")
"""


def with_cases(root: Path, count: int, *args: str) -> subprocess.CompletedProcess[str]:
    """`digline` with the suite's case count in the environment."""
    return subprocess.run(
        [sys.executable, "-m", "digline.cli", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "COUNT": str(count)},
    )


def test_twelve_cases_added_are_not_a_regression(tmp_path: Path) -> None:
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    first = with_cases(tmp_path, 26, "run", "--suite", "suite.py")
    assert first.returncode == EXIT_OK, first.stderr
    promoted = with_cases(
        tmp_path,
        26,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--replacing",
        "none",
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr
    grown = with_cases(tmp_path, 38, "run", "--suite", "suite.py")
    assert grown.returncode == EXIT_OK, grown.stderr
    done = with_cases(tmp_path, 38, "compare", "--suite", "suite.py", "--run", "latest")
    out = done.stdout
    assert done.returncode == EXIT_OK, out
    assert out.startswith("Nothing got worse compared with the reference."), out
    assert (
        "whole run · accuracy · On the 26 cases both runs judged: 1.000000 → "
        "1.000000 (whole runs: 1.000000 over 26 → 0.842105 over 38). Cases: 12 "
        "added, 0 removed, 0 not judged in this run, 0 not judged in the "
        "reference."
    ) in out
    assert (
        "accuracy[group=orders] · On the 13 cases both runs judged: 1.000000 → "
        "1.000000 (whole runs: 1.000000 over 13 → 0.684211 over 19). Cases: 6 "
        "added"
    ) in out
    # Nothing ties the fall to the code: no fingerprint, no commit, no module.
    assert "commit" not in out and "fingerprint" not in out


def test_the_control_the_same_cases_compare_as_before(tmp_path: Path) -> None:
    """26 against 26, one case made to fail: a movement, and a regression."""
    (tmp_path / "suite.py").write_text(
        SUITE.replace("n >= 26 and n % 2 == 0", "n == 0 and COUNT == 99"),
        encoding="utf-8",
    )
    assert with_cases(tmp_path, 26, "run", "--suite", "suite.py").returncode == 0
    with_cases(
        tmp_path,
        26,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--replacing",
        "none",
    )
    (tmp_path / "suite.py").write_text(
        SUITE.replace("n >= 26 and n % 2 == 0", "n == 0"), encoding="utf-8"
    )
    assert with_cases(tmp_path, 26, "run", "--suite", "suite.py").returncode == 0
    done = with_cases(tmp_path, 26, "compare", "--suite", "suite.py", "--run", "latest")
    assert done.returncode == 1, done.stdout
    assert "Measured over" not in done.stdout
