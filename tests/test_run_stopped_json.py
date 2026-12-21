"""`digline run --json` for a run that stopped before it was written.
(ADR 0087 §5)

Until then a run stopped by a ceiling exited 2 with stdout empty, under
`--json` too, and its cause was a sentence on stderr. Each stop here is made
by a real `digline run` in a real process, with a target that is a function:
no provider and no model is called. The exit codes are the ones the command
gave before, and the stderr sentence is still there; what is new is the
document, and that its `journal` is the key `unfinished_runs` reads.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from digline.host import unfinished_runs
from digline.store import FileResultStore

TENANT = "acme"
NAME = "stops"
EXIT_UNJUDGED = 2
EXIT_USAGE = 64

SUITE_PY = """\
import os
import time
from pathlib import Path

from digline.core import Contains, RefusedError
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="stops",
    assertions=[Contains(needle="yes")],
    cases=[Case(id="c1"), Case(id="c2"), Case(id="c3")],
)


class Target:
    def preflight(self, cases):
        if os.environ.get("REFUSE"):
            raise RefusedError("the target refuses before its first call")

    def __call__(self, case):
        if os.environ.get("DIE_AT") == case.id:
            raise SystemExit(9)
        wait_for = os.environ.get("WAIT_FOR")
        if wait_for and case.id == "c2":
            Path(wait_for).write_text("waiting", encoding="utf-8")
            time.sleep(60)
        return Response(output="yes", cost_usd=0.02)


target = Target()
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "suite_stops.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def _env(**extra: str) -> dict[str, str]:
    env = dict(os.environ)
    for name in ("REFUSE", "DIE_AT", "WAIT_FOR"):
        env.pop(name, None)
    env.update(extra)
    return env


def run(root: Path, *args: str, **extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "digline.cli",
            "run",
            "--suite",
            "suite_stops.py",
            "--json",
            *args,
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=_env(**extra),
    )


def journal_of(root: Path) -> tuple[str, int] | None:
    """The one unfinished run's key and cases, as `unfinished_runs` reads it."""
    rows = unfinished_runs(FileResultStore(root), TENANT, NAME)
    if not rows:
        return None
    (row,) = rows
    return row.key, row.cases_journalled


def test_a_run_stopped_by_its_ceiling_says_so_and_names_its_journal(
    repo: Path,
) -> None:
    done = run(repo, "--max-cost", "0.03")
    assert done.returncode == EXIT_UNJUDGED, done.stderr
    assert "finish it with" in done.stderr
    stopped = json.loads(done.stdout)
    assert stopped["reason"] == "max_cost"
    assert (stopped["tenant"], stopped["suite"]) == (TENANT, NAME)
    assert (stopped["spent_usd"], stopped["ceiling_usd"]) == (0.04, 0.03)
    assert stopped["series"] is None and stopped["refusal"] is None
    assert journal_of(repo) == (stopped["journal"], stopped["cases_journalled"])
    assert stopped["journal"] == stopped["run"]
    assert stopped["cases_journalled"] == 2

    # The key it names is the one `--resume` finishes, as a run document.
    finished = run(repo, "--resume", stopped["journal"])
    assert finished.returncode == 0, finished.stderr
    assert json.loads(finished.stdout)["key"] == stopped["run"]


def test_a_series_ceiling_mid_run_and_a_series_already_spent(repo: Path) -> None:
    first = run(repo, "--series", "s")
    assert first.returncode == 0, first.stderr

    remainder = run(repo, "--series", "s", "--max-cost-series", "0.08")
    assert remainder.returncode == EXIT_UNJUDGED, remainder.stderr
    stopped = json.loads(remainder.stdout)
    assert (stopped["reason"], stopped["series"]) == ("series_ceiling", "s")
    assert stopped["ceiling_usd"] == pytest.approx(0.02)
    assert journal_of(repo) == (stopped["journal"], stopped["cases_journalled"])

    spent = run(repo, "--series", "s", "--max-cost-series", "0.05")
    assert spent.returncode == EXIT_USAGE, spent.stderr
    refused = json.loads(spent.stdout)
    assert (refused["reason"], refused["series"]) == ("series_ceiling", "s")
    # The run that finished and the one the ceiling stopped. (ADR 0085 §3)
    assert (refused["spent_usd"], refused["ceiling_usd"]) == (
        pytest.approx(0.06 + stopped["spent_usd"]),
        0.05,
    )
    # Refused before the first call: it opened no journal of its own.
    assert refused["journal"] is None and refused["cases_journalled"] is None


def test_a_refusal_inside_the_run_names_its_type_not_its_sentence(
    repo: Path,
) -> None:
    done = run(repo, REFUSE="1")
    assert done.returncode == EXIT_USAGE, done.stderr
    assert "the target refuses before its first call" in done.stderr
    stopped = json.loads(done.stdout)
    assert (stopped["reason"], stopped["refusal"]) == ("refused", "RefusedError")
    assert "refuses" not in done.stdout
    # Whatever journal the refusal left, the document names the same one.
    found = journal_of(repo)
    assert (stopped["journal"], stopped["cases_journalled"]) == (
        (None, None) if found is None else found
    )


def test_code_that_ends_the_process_is_an_interruption(repo: Path) -> None:
    done = run(repo, DIE_AT="c2")
    assert done.returncode == EXIT_USAGE, done.stderr
    stopped = json.loads(done.stdout)
    assert stopped["reason"] == "interrupted"
    assert journal_of(repo) == (stopped["journal"], 1)


def test_ctrl_c_is_an_interruption_and_keeps_its_exit(repo: Path) -> None:
    waiting = repo / "waiting"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "digline.cli",
            "run",
            "--suite",
            "suite_stops.py",
            "--json",
        ],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=_env(WAIT_FOR=str(waiting)),
    )
    deadline = time.monotonic() + 60
    while not waiting.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    process.send_signal(signal.SIGINT)
    out, err = process.communicate(timeout=60)
    assert process.returncode != 0, err
    stopped = json.loads(out)
    assert stopped["reason"] == "interrupted"
    assert journal_of(repo) == (stopped["journal"], 1)
