"""A session that only compares says a slow suite; one that runs says nothing.

pytest-digline reads the suite and compares, and with `--digline-run` it
calls the target first. The first never calls the target, so it says a slow
import as the CLI does; the second does not. (ADR 0071)
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SUITE = """\
import time

from digline.core import Contains
from digline.host import loader
from digline.run import Case, Response, Suite

loader.SLOW_IMPORT_SECONDS = 0.05
time.sleep(0.2)

suite = Suite(
    tenant="acme",
    environment="staging",
    name="qa",
    assertions=[Contains(needle="Rome")],
    cases=[Case(id="capital-it")],
)


def target(case):
    return Response(output="Rome", cost_usd=0.001)
"""

SAID = "suite.py took "


def _pytest(root: Path, *extra: str) -> str:
    done = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            os.devnull,
            "--rootdir",
            str(root),
            "--digline-suite",
            "suite.py",
            *extra,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.stdout + done.stderr


def test_a_session_that_only_compares_says_it(tmp_path: Path) -> None:
    # The suite lowers the threshold as it loads, before the import is timed
    # to its end, so the comparison is the one a slower suite would meet.
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    out = _pytest(tmp_path)
    assert SAID in out, out


def test_a_session_that_runs_first_says_nothing(tmp_path: Path) -> None:
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    out = _pytest(tmp_path, "--digline-run")
    assert "no baseline" in out, out
    assert SAID not in out
