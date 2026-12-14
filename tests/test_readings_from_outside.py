"""Three readings for a program that reads a store, held on stores that a real
`digline run` wrote.

- **The declaration** in clear, held against runs a projection served:
  `Declared`, `Declared.of` and `project_declared`, through `one_table`.
- **`diffed`**: what `digline diff` prints, line by line, and the refusals it
  exits 64 with, for a partial measurement beside a run of the suite.
- **`unfinished_runs`**: each run that was started and never written, with
  the process that opened its newest leg and what this process can tell of it.

The command line runs in a real process, as `test_partial_measurement.py`
drives it, with a target that is a function: no provider and no model is
called. A run is killed by the target itself (`DIE_AT`), and held open by a
target that waits for a file (`WAIT_FOR`).
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from tests.test_projection import Table

from digline.core import Declared, Run, project_declared, project_served
from digline.host import (
    REFUSALS,
    UsageError,
    diffed,
    load_suite,
    one_table,
    unfinished_runs,
)
from digline.store import FileResultStore, RunRef
from digline.wire import EXIT_OK, EXIT_UNJUDGED, run_exit_code

TENANT = "acme"
NAME = "outside"
EXIT_USAGE = 64

SUITE_PY = """\
import os
import time
from pathlib import Path

from digline.core import Contains, PassRate
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="outside",
    assertions=[Contains(needle="yes")],
    run_assertions=[PassRate(over="contains", threshold=0.5, tolerance=0)],
    cases=[
        Case(id="c1"),
        Case(id="c2"),
        Case(id="c3"),
        Case(id="watch", canary=True),
    ],
    samples=3,
    min_agreement="2/3",
    record_responses=True,
)


def target(case):
    if os.environ.get("DIE_AT") == case.id:
        raise SystemExit(9)
    wait_for = os.environ.get("WAIT_FOR")
    if wait_for and case.id == "c2":
        deadline = time.monotonic() + 60
        while not Path(wait_for).exists() and time.monotonic() < deadline:
            time.sleep(0.05)
    return Response(output="yes", cost_usd=0.01)
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "suite_out.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def _env(**extra: str) -> dict[str, str]:
    env = dict(os.environ)
    env.pop("DIE_AT", None)
    env.pop("WAIT_FOR", None)
    env.update(extra)
    return env


def cli(root: Path, *args: str, **extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "digline.cli", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=_env(**extra),
    )


def run(root: Path, *args: str) -> str:
    done = cli(root, "run", "--suite", "suite_out.py", *args)
    assert done.returncode in (EXIT_OK, EXIT_UNJUDGED), done.stderr
    return done.stdout.strip()


def stored(root: Path, key: str) -> Run:
    return FileResultStore(root).read_run(RunRef(tenant=TENANT, suite=NAME, key=key))


# --------------------------------------------------------------------------- #
# The declaration in clear, held against projected runs
# --------------------------------------------------------------------------- #


def test_a_declaration_in_clear_reads_a_projected_run_through_one_table(
    repo: Path,
) -> None:
    """The exit code of a projected run equals the run's in clear when the
    declaration goes through the table the run went through. The control: the
    declaration left in clear reads every case as undeclared, and the run as
    one that judged nothing."""
    key = run(repo)
    clear = stored(repo, key)
    suite, _ = load_suite(str(repo / "suite_out.py"), root=repo)
    declared = suite.declared().of(clear)
    assert declared == Declared(
        subject=frozenset({"c1", "c2", "c3"}), watching=frozenset({"watch"})
    )

    table = one_table(Table(), where="reading")
    shown = project_served(clear, table)
    projected = project_declared(declared, table)

    assert run_exit_code(clear, declared=declared) == EXIT_OK
    assert run_exit_code(shown, declared=projected) == EXIT_OK
    assert projected.every == {result.case_id for result in shown.results}
    # The control: the same projected run, the declaration left in clear.
    assert run_exit_code(shown, declared=declared) == EXIT_UNJUDGED


def test_a_partial_measurement_is_read_against_the_cases_it_chose(
    repo: Path,
) -> None:
    """`of` narrows the declaration to the selection, before or after the
    projection: the same tokens either way, through one table."""
    key = run(repo, "--case", "c1", "--case", "watch")
    clear = stored(repo, key)
    suite, _ = load_suite(str(repo / "suite_out.py"), root=repo)
    chosen = suite.declared().of(clear)
    assert chosen == Declared(subject=frozenset({"c1"}), watching=frozenset({"watch"}))

    table = one_table(Table(), where="reading")
    shown = project_served(clear, table)
    before = project_declared(chosen, table)
    after = project_declared(suite.declared(), table).of(shown)
    assert before == after
    assert run_exit_code(shown, declared=before) == run_exit_code(
        clear, declared=chosen
    )


# --------------------------------------------------------------------------- #
# diffed: what `digline diff` prints, and what it refuses
# --------------------------------------------------------------------------- #


def test_diff_prints_what_diffed_reads_for_a_partial_beside_a_whole_run(
    repo: Path,
) -> None:
    whole = run(repo)
    partial = run(repo, "--case", "c1", "--case", "c2")
    left, right = stored(repo, whole), stored(repo, partial)

    reading = diffed(left, right, keys=(whole, partial), locale="en")

    printed = cli(repo, "diff", "--suite", "suite_out.py", whole, partial)
    assert printed.returncode == EXIT_OK, printed.stderr
    assert printed.stdout == "".join(f"{line}\n" for line in reading.lines())
    # What the reading says, and not only that the two agree: the side that
    # is a partial measurement is named in the header, and the sentence
    # counts the checks of both runs.
    assert any("is a partial measurement" in line for line in reading.header)
    assert reading.sentence in printed.stdout
    assert reading.difference.right_partial is not None
    assert reading.difference.left_partial is None

    italian = diffed(left, right, keys=(whole, partial), locale="it")
    in_italian = cli(
        repo, "diff", "--suite", "suite_out.py", "--locale", "it", whole, partial
    )
    assert in_italian.stdout == "".join(f"{line}\n" for line in italian.lines())


def test_diff_refuses_what_diffed_refuses_with_the_same_sentence(
    repo: Path,
) -> None:
    whole = run(repo)
    at_six = run(repo, "--case", "c1", "--samples", "6")
    left, right = stored(repo, whole), stored(repo, at_six)

    with pytest.raises(REFUSALS) as other_count:
        diffed(left, right, keys=(whole, at_six), locale="en")
    refused = cli(repo, "diff", "--suite", "suite_out.py", whole, at_six)
    assert refused.returncode == EXIT_USAGE
    assert str(other_count.value) in refused.stderr

    with pytest.raises(UsageError) as one_run:
        diffed(left, left, keys=(whole, whole), locale="en")
    same = cli(repo, "diff", "--suite", "suite_out.py", whole, whole)
    assert same.returncode == EXIT_USAGE
    assert str(one_run.value) in same.stderr


# --------------------------------------------------------------------------- #
# unfinished_runs: the key, the start, the process, and whether it lives
# --------------------------------------------------------------------------- #


def _journal_dir(root: Path) -> Path:
    return root / ".digline" / TENANT / "runs" / NAME / ".pending"


def _killed(repo: Path) -> int:
    """A run killed by its own target at c2: c1 is journalled, and the
    process that opened the leg has ended. Its pid."""
    process = subprocess.Popen(
        [sys.executable, "-m", "digline.cli", "run", "--suite", "suite_out.py"],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=_env(DIE_AT="c2"),
    )
    process.communicate(timeout=120)
    assert process.returncode != EXIT_OK
    return process.pid


def test_a_killed_run_is_read_with_its_key_start_and_ended_process(
    repo: Path,
) -> None:
    pid = _killed(repo)
    (row,) = unfinished_runs(FileResultStore(repo), TENANT, NAME)
    (leg,) = _journal_dir(repo).glob("*.jsonl")
    assert leg.name == f"{row.key}.1.jsonl"
    assert row.created_at is not None
    assert row.key.startswith(row.created_at[:10])
    assert (row.cases_journalled, row.legs, row.refusal) == (1, 1, "")
    assert (row.pid, row.host) == (pid, socket.gethostname())
    assert row.process == "ended"

    # The note `digline run` prints reads the same answer.
    plain = cli(repo, "run", "--suite", "suite_out.py")
    assert f"Its process, pid {pid} on this host, has ended." in plain.stderr


def test_a_run_still_going_is_read_as_running_and_then_is_gone(
    repo: Path,
) -> None:
    release = repo / "release"
    process = subprocess.Popen(
        [sys.executable, "-m", "digline.cli", "run", "--suite", "suite_out.py"],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=_env(WAIT_FOR=str(release)),
    )
    try:
        deadline = time.monotonic() + 60
        rows = unfinished_runs(FileResultStore(repo), TENANT, NAME)
        while not (rows and rows[0].cases_journalled) and time.monotonic() < deadline:
            time.sleep(0.05)
            rows = unfinished_runs(FileResultStore(repo), TENANT, NAME)
        (row,) = rows
        assert (row.pid, row.process) == (process.pid, "running")
    finally:
        release.touch()
        process.communicate(timeout=120)
    assert process.returncode == EXIT_OK
    assert unfinished_runs(FileResultStore(repo), TENANT, NAME) == ()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"host": "another-host"}, "elsewhere"),
        ({"pid": None}, "unknown"),
    ],
)
def test_a_journal_from_another_host_or_with_no_process_cannot_be_told(
    repo: Path, change: dict[str, object], expected: str
) -> None:
    """Fault injection on a journal a real run wrote: its header's host or
    pid replaced, as a journal opened on another machine, or by a digline
    that did not record one, would read."""
    _killed(repo)
    (leg,) = _journal_dir(repo).glob("*.jsonl")
    first, *rest = leg.read_text(encoding="utf-8").splitlines(keepends=True)
    header = json.loads(first)
    found = header if "pid" in header else header["header"]
    assert "pid" in found and "host" in found
    for name, value in change.items():
        if value is None:
            del found[name]
        else:
            found[name] = value
    leg.write_text(json.dumps(header) + "\n" + "".join(rest), encoding="utf-8")

    (row,) = unfinished_runs(FileResultStore(repo), TENANT, NAME)
    assert row.process == expected
    assert row.cases_journalled == 1
