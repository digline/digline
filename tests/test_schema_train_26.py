"""Schema 26 and journal format 4, the train of ADR 0080, held whole.

What a single passenger's file cannot hold: the step from 25 on a real
document, a migration run twice, and the two old readers refusing the new
formats on their version. Each passenger's own behaviour is held in its own
file.
"""

from __future__ import annotations

import copy
import itertools
import json
import os
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest
from tests._tags import archived_source

from digline.core import (
    Contains,
    JudgeReply,
    LlmRubric,
    Precision,
    Run,
    compare,
)
from digline.core.run import SCHEMA_VERSION, run_from_dict, run_to_dict, run_to_json
from digline.host import measure, prepare
from digline.report import headline, render_html, render_run_html
from digline.report.explain import explain_text, facts
from digline.run import Case, Response, Suite, execute
from digline.store import JOURNAL_VERSION, FileResultStore, journal_key
from digline.store.migrate import NonAdditiveError, migrate_file, upgrade_document
from digline.wire import compare_json, explain_json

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


def as_twenty_five(document: dict[str, Any]) -> dict[str, Any]:
    """`document` as a digline at 25 wrote it: stamped 25, and a per-case
    tolerance of `0` written wherever none was declared, because before 26 every
    verdict wrote one (#1062)."""
    older = copy.deepcopy(document)
    for case in older["results"]:
        for verdict in case["verdicts"]:
            verdict.setdefault("tolerance", 0)
    return {**older, "schema_version": 25}


def at_twenty_five() -> dict[str, Any]:
    return as_twenty_five(
        run_to_dict(execute(a_suite(), answering, created_at=CREATED))
    )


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


def test_a_suite_that_uses_nothing_new_writes_none_of_the_trains_keys() -> None:
    """A suite that uses no new feature, run with no sample in error, writes a
    run whose new keys are all absent: absent is *not recorded* for every
    passenger (ADR 0080 §5, §8). With no aggregate, no mark and no group,
    which are what `over`, `label` and `group` record (§8, as noted
    2026-12-09)."""
    plain = a_suite(run_assertions=[], cases=[Case(id="one"), Case(id="two")])
    document = run_to_dict(execute(plain, answering, created_at=CREATED))
    text = run_to_json(execute(plain, answering, created_at=CREATED))
    assert "partial" not in document
    assert "timings" not in text
    assert "errored_at" not in text
    assert '"over"' not in text
    for case in cast(list[dict[str, object]], document["results"]):
        assert "label" not in case and "group" not in case


def test_a_suite_with_an_aggregate_and_marks_records_them() -> None:
    """The control of the test above: what a suite already declares is
    recorded, the marks on its cases and the check each aggregate counted,
    with no new feature asked for (ADR 0078 §1)."""
    run = execute(a_suite(), answering, created_at=CREATED)
    document = run_to_dict(run)
    cases = cast(list[dict[str, object]], document["results"])
    assert [c.get("label") for c in cases] == ["positive", "negative"]
    assert all("group" not in c for c in cases)
    (aggregate,) = cast(list[dict[str, object]], document["aggregate"])
    contains = next(
        v.assertion_id for v in run.results[0].verdicts if v.score.name == "contains"
    )
    assert aggregate["over"] == contains


# --------------------------------------------------------------------------- #
# A migrated document reads as before: report, explain and compare, byte for
# byte (ADR 0080 §8)
# --------------------------------------------------------------------------- #

TORN: Iterator[float] = itertools.cycle([1.0, 0.0, 1.0])


def judge(prompt: str) -> JudgeReply:
    """`torn` splits its samples, `close` sits 0.02 over the threshold, `firm`
    is far above it: the cases `uncertain` reads."""
    if "torn" in prompt:
        return JudgeReply(score=next(TORN), reason="it depends")
    if "close" in prompt:
        return JudgeReply(score=0.52, reason="barely")
    return JudgeReply(score=1.0, reason="clearly")


def judged_run(created_at: str) -> Run:
    """Two judges. One declares `0.05`; the other was written `0.0` by an author
    at 25, where that said *none*: no judge could say it otherwise."""
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="support",
        assertions=[
            LlmRubric(rubric="declared?", judge=judge, threshold=0.5, tolerance=0.05),
            LlmRubric(rubric="none?", judge=judge, threshold=0.5, tolerance=0.0),
            Contains(needle="o"),
        ],
        cases=[Case(id="torn"), Case(id="close"), Case(id="firm")],
        samples=3,
        min_agreement="2/3",
    )
    return execute(
        suite,
        lambda case: Response(output=case.id, cost_usd=0.0),
        created_at=created_at,
    )


def read_at_twenty_five(run: Run) -> Run:
    """`run` as a reader at 25 took it from a file: written and read back, as a
    reading of a stored run always is, with every per-case `0` read as *none
    declared*, which is the `None` a 26 reader holds for it."""
    run = run_from_dict(json.loads(run_to_json(run)))
    return replace(
        run,
        results=tuple(
            replace(
                case,
                verdicts=tuple(
                    replace(verdict, tolerance=None)
                    if verdict.tolerance == 0
                    else verdict
                    for verdict in case.verdicts
                ),
            )
            for case in run.results
        ),
    )


def readings(run: Run, baseline: Run) -> dict[str, str]:
    """Every surface §8 names, as text: the run's report, its explain in prose
    and in JSON, and the comparison's report, explain and JSON."""
    comparison = compare(run, baseline)
    alone = facts(run)
    paired = facts(run, comparison)
    head = headline(comparison, run, baseline, locale="en", declared=None)
    return {
        "report": render_run_html(run, locale="en"),
        "explain": "\n".join(explain_text(alone, locale="en")),
        "explain --json": json.dumps(
            explain_json(alone, reading="run", exit_code=0, run=run), sort_keys=True
        ),
        "compare report": render_html(
            comparison, run, baseline, locale="en", declared=None
        ),
        "compare explain": "\n".join(explain_text(paired, locale="en")),
        "compare --json": json.dumps(
            compare_json(comparison, head, baseline=baseline, full=True, run=run),
            sort_keys=True,
        ),
    }


def migrated(run: Run, *, removing: bool) -> Run:
    """`run` written at 25 and read back at 26: through the step, or, for the
    control, stamped 26 with every `0` left where 25 wrote it."""
    older = as_twenty_five(run_to_dict(run))
    if removing:
        return run_from_dict(upgrade_document(older))
    return run_from_dict({**older, "schema_version": SCHEMA_VERSION})


def test_a_migrated_document_reads_as_it_did_at_25_byte_for_byte() -> None:
    run = judged_run("2026-12-09T01:00:00+00:00")
    baseline = judged_run("2026-12-09T00:00:00+00:00")
    before = readings(read_at_twenty_five(run), read_at_twenty_five(baseline))
    after = readings(migrated(run, removing=True), migrated(baseline, removing=True))
    assert (
        "a margin of 0.05, because the check declares no tolerance"
        in (before["explain"])
    )
    for surface, text in before.items():
        assert after[surface] == text, surface


def test_the_control_without_the_removal_moves_the_uncertain_reading() -> None:
    """The same document stamped 26 and left with its `0`s reads them as
    declared: the judge that said *none* loses its margin, and `close` is no
    longer uncertain under it. This is what the removal is for."""
    run = judged_run("2026-12-09T01:00:00+00:00")
    baseline = judged_run("2026-12-09T00:00:00+00:00")
    before = readings(read_at_twenty_five(run), read_at_twenty_five(baseline))
    kept = readings(migrated(run, removing=False), migrated(baseline, removing=False))
    assert kept["explain"] != before["explain"]
    assert "because the check declares no tolerance" in before["explain"]
    assert "because the check declares no tolerance" not in kept["explain"]
    assert kept["report"] != before["report"]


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
