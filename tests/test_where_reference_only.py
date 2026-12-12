"""`digline where` in a clone that holds a reference and no run. (#1175)

`runs/` is ignored by git and `baselines/` is committed, so a fresh clone, or
a CI runner, holds the reference of a suite that has run somewhere and no run
of it. `where` said *Nothing recorded yet … this suite has never run* there,
and sent the reader to start recording. It now names the reference and the
two roads from it: `digline reference`, and `digline run` then `digline
compare`.

The clone is made the way a clone is: a real run, a real promotion, and then
`runs/` gone, as git would leave it. No document is written by hand, except
the one test that takes the promotion's time out of the reference, which is
how a reference from before promotions were stamped reads.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from tests._helpers import cli
from tests.test_where import (
    EARLY,
    TENANT,
    promote,
    read,
    record,
    run,
    write_suite,
)

from digline.cli import EXIT_OK
from digline.cli.recorder_pages import where_page
from digline.core.run import key_of
from digline.store.file_store import FileResultStore
from digline.wire.where import where_command, where_said


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    """A suite that ran and was promoted, with `runs/` taken away."""
    write_suite(tmp_path)
    run(tmp_path)
    promote(tmp_path)
    shutil.rmtree(FileResultStore(tmp_path).tenant_dir(TENANT) / "runs")
    return tmp_path


def _reference_key(root: Path) -> tuple[str, str]:
    reference = FileResultStore(root).read_baseline(TENANT, "triage")
    assert reference is not None
    return key_of(reference.created_at, reference.config_hash), reference.promoted_at


def test_a_clone_with_its_reference_names_it(clone: Path) -> None:
    """Mutation: dropping the `reference_only` branch in `where` reads
    `nothing_recorded` here."""
    found = read(clone)
    key, promoted_at = _reference_key(clone)
    assert promoted_at
    assert found.state == "reference_only"
    assert found.suite == "triage"
    assert found.reference == (key, promoted_at)
    said = where_said(found, suite_named=True, locale="en")
    assert f"The reference is {key}, promoted at {promoted_at}." in said
    assert "digline reference" in said
    assert "digline run, then digline compare" in said
    assert "never run" not in said
    assert where_command(found, "suites/suite.py", []) == [
        "digline",
        "reference",
        "--suite",
        "suites/suite.py",
    ]


def test_the_command_line_and_its_json_say_it(clone: Path) -> None:
    """The state, the reference and the next step, printed and for a program;
    the exit stays 0, as every reading of `where` does."""
    key, promoted_at = _reference_key(clone)
    printed = cli(clone, "where", "--tenant", TENANT, "--suite", "suites/suite.py")
    assert printed.returncode == EXIT_OK, printed.stderr
    assert "A reference, and no run here" in printed.stdout
    assert key in printed.stdout
    assert "digline reference --suite suites/suite.py" in printed.stdout
    assert "Nothing recorded yet" not in printed.stdout

    done = cli(
        clone, "where", "--tenant", TENANT, "--suite", "suites/suite.py", "--json"
    )
    assert done.returncode == EXIT_OK, done.stderr
    document = json.loads(done.stdout)
    assert document["state"] == "reference_only"
    assert document["reference"] == {"key": key, "promoted_at": promoted_at}
    assert document["next"]["command"] == "digline reference --suite suites/suite.py"


def test_the_page_says_the_same(clone: Path) -> None:
    key, promoted_at = _reference_key(clone)
    shown = where_page(
        read(clone),
        suite="triage",
        suite_arg="suites/suite.py",
        root=[],
        locale="en",
        writes=None,
    )
    assert "<h1>A reference, and no run here</h1>" in shown
    assert f"The reference is {key}, promoted at {promoted_at}." in shown
    assert '<pre class="snippet">digline reference --suite suites/suite.py</pre>' in (
        shown
    )
    # Nothing of the recorder's first page: the reader is past recording.
    assert "Recording, in the language of the application" not in shown


def test_a_reference_with_no_time_of_promotion_says_so(clone: Path) -> None:
    """A reference from before promotions were stamped records no time: the
    sentence says the document records none, and no date is written in."""
    path = FileResultStore(clone).baseline_path(TENANT, "triage")
    document = json.loads(path.read_text(encoding="utf-8"))
    document.pop("promoted_at")
    document.pop("digline_version", None)
    path.write_text(json.dumps(document), encoding="utf-8")
    found = read(clone)
    assert found.state == "reference_only"
    assert found.reference is not None and found.reference[1] is None
    said = where_said(found, suite_named=True, locale="en")
    assert "its document records no time of promotion" in said
    done = cli(
        clone, "where", "--tenant", TENANT, "--suite", "suites/suite.py", "--json"
    )
    assert json.loads(done.stdout)["reference"]["promoted_at"] is None


def test_the_controls_where_the_state_does_not_hold(tmp_path: Path) -> None:
    """No reference: still *Nothing recorded yet*. No suite named: still the
    tenant's *Nothing recorded yet*, since which reference is not known.
    Recordings beside the reference: the recordings' state, as before."""
    write_suite(tmp_path)
    assert read(tmp_path).state == "nothing_recorded"
    run(tmp_path)
    promote(tmp_path)
    shutil.rmtree(FileResultStore(tmp_path).tenant_dir(TENANT) / "runs")
    assert read(tmp_path).state == "reference_only"
    assert read(tmp_path, with_suite=False).state == "nothing_recorded"
    record(tmp_path, *EARLY)
    assert read(tmp_path).state not in ("reference_only", "nothing_recorded")
    done = cli(
        tmp_path, "where", "--tenant", TENANT, "--suite", "suites/suite.py", "--json"
    )
    assert "reference" not in json.loads(done.stdout)
