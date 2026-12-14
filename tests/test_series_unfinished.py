"""`Series.unfinished` counts the runs `unfinished_runs` returns, and no more.

It counted every journal `pending` returns, a journal whose run file was
already written included: a process killed between writing the run and
removing its journal left a run that finished counted as one that did not.
A run that was written is not unfinished. (ADR 0087, "Not decided", closed
2026-12-14)

Each store here is written by a real `digline run`, with a target that is a
function: no provider and no model is called.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from digline.host import series_spent, unfinished_runs
from digline.store import FileResultStore

SUITE_PY = """\
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="counted",
    assertions=[Contains(needle="yes")],
    cases=[Case(id="c1"), Case(id="c2"), Case(id="c3")],
)


def target(case):
    return Response(output="yes", cost_usd=0.02)
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "suite_counted.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "digline.cli",
            "run",
            "--suite",
            "suite_counted.py",
            "--series",
            "s",
            "--json",
            *args,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=dict(os.environ),
    )


def counted(root: Path) -> tuple[int, int]:
    """`Series.unfinished`, and how many rows `unfinished_runs` returns."""
    store = FileResultStore(root)
    return (
        series_spent(store, "acme", "counted", "s").unfinished,
        len(unfinished_runs(store, "acme", "counted")),
    )


def test_a_written_runs_journal_is_not_an_unfinished_run(repo: Path) -> None:
    """Killed between writing the run and removing its journal: the run is
    finished, and neither count names it."""
    stopped = run(repo, "--max-cost", "0.03")
    assert stopped.returncode == 2, stopped.stderr
    pending = repo / ".digline" / "acme" / "runs" / "counted" / ".pending"
    assert counted(repo) == (1, 1)

    kept = repo / "legs"
    shutil.copytree(pending, kept)
    finished = run(repo, "--resume", json.loads(stopped.stdout)["journal"])
    assert finished.returncode == 0, finished.stderr
    shutil.copytree(kept, pending, dirs_exist_ok=True)
    # The journal is back, beside the run file it was for.
    assert any(pending.iterdir())
    assert len(FileResultStore(repo).pending("acme", "counted")) == 1

    assert counted(repo) == (0, 0)
    assert series_spent(FileResultStore(repo), "acme", "counted", "s").runs == 1


def test_a_run_that_was_never_written_is_still_counted(repo: Path) -> None:
    """The control: the count still sees a run that did not finish, beside
    one that did."""
    assert run(repo).returncode == 0
    stopped = run(repo, "--max-cost", "0.03")
    assert stopped.returncode == 2, stopped.stderr
    assert counted(repo) == (1, 1)
