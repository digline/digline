"""Schema 26 and journal format 4, the train of ADR 0080, held whole.

What a single passenger's file cannot hold: the step from 25 on a real
document, a migration run twice, and the two old readers refusing the new
formats on their version. Each passenger's own behaviour is held in its own
file.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from tests._tags import archived_source

from digline.core import Contains, Precision
from digline.core.run import SCHEMA_VERSION, run_to_dict, run_to_json
from digline.host import measure, prepare
from digline.run import Case, Response, Suite, execute
from digline.store import JOURNAL_VERSION, FileResultStore, journal_key
from digline.store.migrate import NonAdditiveError, migrate_file, upgrade_document

CREATED = "2026-12-09T00:00:00+00:00"


def a_suite(**extra: Any) -> Suite:
    """Two per-case checks, one with no tolerance written and one with a
    tolerance of 0.05, and an aggregate with a tolerance of 0."""
    declared: dict[str, Any] = {
        "tenant": "acme",
        "environment": "dev",
        "name": "qa",
        "assertions": [
            Contains(needle="ok"),
            Contains(needle="o", name="has_o", tolerance=0.05),
        ],
        "run_assertions": [Precision(over="contains", threshold=0.5, tolerance=0.0)],
        "cases": [Case(id="one", label="positive"), Case(id="two", label="negative")],
        **extra,
    }
    return Suite(**declared)


def answering(case: Case) -> Response:
    return Response(output="ok")


def tolerances(document: dict[str, Any]) -> list[object]:
    """Each per-case verdict's tolerance, or `"absent"`, in order."""
    return [
        verdict.get("tolerance", "absent")
        for case in document["results"]
        for verdict in case["verdicts"]
    ]


def at_twenty_five() -> dict[str, Any]:
    """A run this tree writes, stamped 25: until #1062 the writer still writes
    every tolerance, which is what a schema-25 document holds."""
    document = run_to_dict(execute(a_suite(), answering, created_at=CREATED))
    return {**document, "schema_version": 25}


# --------------------------------------------------------------------------- #
# The step from 25, on a document every reader of 25 accepted
# --------------------------------------------------------------------------- #


def test_the_step_removes_a_zero_and_keeps_every_other_tolerance() -> None:
    """A `0` is removed, a declared `0.05` is kept as written, and an
    aggregate's `0` is outside the step's path and kept: an aggregate's
    tolerance is mandatory (ADR 0080 §2)."""
    before = at_twenty_five()
    assert 0 in tolerances(before) and 0.05 in tolerances(before)
    after = upgrade_document(before)
    assert after["schema_version"] == SCHEMA_VERSION == 26
    assert tolerances(after) == [
        "absent" if tolerance == 0 else tolerance for tolerance in tolerances(before)
    ]
    assert [a["tolerance"] for a in after["aggregate"]] == [0]


def test_the_step_refuses_a_verdict_with_no_tolerance_and_leaves_it_as_it_was() -> None:
    """No digline before 26 wrote a verdict without one, so removing or keeping
    a key that is not there would be a guess. The input is not modified."""
    before = at_twenty_five()
    del before["results"][1]["verdicts"][0]["tolerance"]
    kept = json.dumps(before, sort_keys=True)
    with pytest.raises(NonAdditiveError, match="with no `tolerance`"):
        upgrade_document(before)
    assert json.dumps(before, sort_keys=True) == kept


def test_a_migrated_file_reads_and_a_second_migration_writes_nothing(
    tmp_path: Path,
) -> None:
    """Idempotent: a document already at 26 is reported current and its bytes
    do not move."""
    path = tmp_path / "run.json"
    path.write_text(json.dumps(at_twenty_five()), encoding="utf-8")
    assert migrate_file(path) == 25
    first = path.read_bytes()
    assert json.loads(first)["schema_version"] == 26
    assert migrate_file(path) is None
    assert path.read_bytes() == first


def test_nothing_the_train_adds_is_written_yet() -> None:
    """Commit 1 of the train moves the numbers and writes no new key: absent is
    *not recorded* for every passenger (ADR 0080 §5)."""
    document = run_to_dict(execute(a_suite(), answering, created_at=CREATED))
    text = run_to_json(execute(a_suite(), answering, created_at=CREATED))
    assert "partial" not in document
    assert "timings" not in text
    assert "errored_at" not in text
    assert '"over"' not in text
    for case in document["results"]:
        assert "label" not in case and "group" not in case


# --------------------------------------------------------------------------- #
# The old readers, from their tags: refused on the version, never on a word
# --------------------------------------------------------------------------- #


def run_old(source: Path, code: str, *args: str) -> subprocess.CompletedProcess[str]:
    read = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            "import digline; print(digline.__file__); " + code,
            *args,
        ],
        env={**os.environ, "PYTHONPATH": str(source)},
        capture_output=True,
        text=True,
        check=False,
    )
    # Proof the old source is what ran, not this checkout's editable install.
    assert read.stdout.startswith(str(source)), read.stdout + read.stderr
    return read


class Dying:
    """Answers, and is killed at the chosen call."""

    def __init__(self, die_at: int) -> None:
        self.calls = 0
        self.die_at = die_at
        self.config = {"provider": "fake", "model": "m-1"}

    def __call__(self, case: Case) -> Response:
        self.calls += 1
        if self.calls == self.die_at:
            raise SystemExit(9)
        return answering(case)


@pytest.mark.parametrize("tag", ["v1.5.3", "v1.6.1"])
def test_an_old_reader_refuses_a_run_at_26_on_its_version(
    tag: str, tmp_path: Path
) -> None:
    source = archived_source(tag, tmp_path / "old")
    document = tmp_path / "run.json"
    document.write_text(
        run_to_json(execute(a_suite(), answering, created_at=CREATED)), encoding="utf-8"
    )
    read = run_old(
        source,
        "import sys, digline.core as c; "
        "c.run_from_json(open(sys.argv[1], encoding='utf-8').read())",
        str(document),
    )
    assert read.returncode != 0
    # Both releases wrote 25 (`RELEASED` in tests/test_example_caps.py).
    assert f"schema_version {SCHEMA_VERSION} is not supported (expected 25)" in (
        read.stderr
    ), read.stderr


@pytest.mark.parametrize("tag", ["v1.5.3", "v1.6.1"])
def test_an_old_reader_refuses_a_journal_at_4_on_its_version(
    tag: str, tmp_path: Path
) -> None:
    """A journal is a work file and nothing migrates it: a reader at 3 refuses
    a leg at 4 by name, and hands over none of its cases."""
    source = archived_source(tag, tmp_path / "old")
    declared = a_suite(
        cases=[
            Case(id="one", label="positive"),
            Case(id="two", label="negative"),
            Case(id="three", label="positive"),
        ]
    )
    target = Dying(die_at=2)
    store = FileResultStore(tmp_path)
    prepared = prepare(
        declared, target, now=CREATED, git_commit="deadbeef", artifacts={}
    )
    with pytest.raises(SystemExit):
        measure(declared, target, store=store, prepared=prepared, marker_root=None)  # pyright: ignore[reportArgumentType]
    key = journal_key(prepared.header)
    (here,) = store.pending("acme", "qa")
    assert here.key == key and not here.refusal, here.refusal
    read = run_old(
        source,
        "import sys; from digline.store import FileResultStore; "
        "(p,) = FileResultStore(sys.argv[1]).pending('acme', 'qa'); "
        "print('REFUSAL:', p.refusal); print('DONE:', len(p.done))",
        str(tmp_path),
    )
    assert read.returncode == 0, read.stderr
    assert (
        f"was written in journal format {JOURNAL_VERSION} and this digline reads 3"
        in read.stdout
    ), read.stdout
    assert "DONE: 0" in read.stdout, read.stdout


def test_the_two_formats_moved_together_and_for_their_own_reasons() -> None:
    """The pair this file is about. Read beside `JOURNAL_VERSION`'s comment in
    `src/digline/store/protocol.py`, which says why the journal moved."""
    assert (SCHEMA_VERSION, JOURNAL_VERSION) == (26, 4)
