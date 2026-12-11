"""A slow `suite.py`, said by a command that does not call the target.

Every command that reads a suite imports it, and whatever its top level builds,
every command builds. Only its author can move that to the target's first
call. A command that does not call the target says so on standard error when
the import took longer than `SLOW_IMPORT_SECONDS`, naming the module, the
duration and the page; `run`, which calls the target, does not; and the line
is never in a document. (ADR 0071 §4, as ruled 2026-12-03)

The suites here sleep at import. The threshold is lowered for the ones that
must cross it, so the suite does not wait five seconds per test: what is held
is the comparison, not the number, which has a test of its own.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from digline.cli.main import main
from digline.host import load_suite, load_target, slow_import_notes
from digline.host import loader as loader_module

SUITE = """\
import time

from digline.core import Contains
from digline.run import Case, Response, Suite

time.sleep({sleep})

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

SLOW_TARGET = """\
import time

from digline.run import Response

time.sleep(0.2)


def target(case):
    return Response(output="Rome", cost_usd=0.001)
"""

SAID = "suite.py took "
WHY = "and this command never calls the target; build it on first call"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def _suite(root: Path, sleep: float) -> None:
    (root / "suite.py").write_text(SUITE.format(sleep=sleep), encoding="utf-8")


def _lower(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(loader_module, "SLOW_IMPORT_SECONDS", 0.05)


def test_the_threshold_is_the_one_the_record_states() -> None:
    assert loader_module.SLOW_IMPORT_SECONDS == 5.0


def test_over_the_threshold_a_command_that_does_not_call_the_target_says_it(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _suite(project, 0.2)
    _lower(monkeypatch)
    assert main(["list", "--suite", "suite.py"]) == 0
    err = capsys.readouterr().err
    assert SAID in err and WHY in err, err
    assert (
        "https://digline.dev/product/api/"
        "#suitepy-runs-whenever-a-command-reads-the-suite"
    ) in err


def test_under_the_threshold_nothing_is_said(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _suite(project, 0)
    assert main(["list", "--suite", "suite.py"]) == 0
    assert SAID not in capsys.readouterr().err


def test_run_calls_the_target_and_says_nothing(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _suite(project, 0.2)
    _lower(monkeypatch)
    assert main(["run", "--suite", "suite.py"]) == 0
    assert SAID not in capsys.readouterr().err


def test_run_check_calls_no_target_and_says_it(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`run --check` stops before the first call, so it is a command that
    does not call the target, and says so as they do. (#1174)"""
    _suite(project, 0.2)
    _lower(monkeypatch)
    assert main(["run", "--suite", "suite.py", "--check"]) == 0
    err = capsys.readouterr().err
    assert SAID in err
    assert WHY in err


def test_the_json_document_never_carries_it(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _suite(project, 0.2)
    _lower(monkeypatch)
    assert main(["where", "--tenant", "acme", "--suite", "suite.py", "--json"]) == 0
    out, err = capsys.readouterr()
    assert SAID not in out
    json.loads(out)
    # On standard error, where a person reads it, and nowhere a program does.
    assert SAID in err


def test_the_module_target_names_is_timed_too(
    project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _suite(project, 0)
    (project / "slow_target.py").write_text(SLOW_TARGET, encoding="utf-8")
    _lower(monkeypatch)
    _suite_obj, loaded = load_suite("suite.py", root=project)
    load_target("slow_target.py:target", loaded, "suite.py")
    notes = slow_import_notes()
    assert any(note.startswith("slow_target.py took ") for note in notes), notes
    # Read once: a second reading says nothing again.
    assert slow_import_notes() == ()
