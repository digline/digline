"""The target's answers: recorded where the suite asks, and nowhere else.

The two halves of ADR 0015 are tested in the two places they live. What the
document may hold is here; what may **leave** is in `tests/test_wire_boundary.py`
and `tests/test_redaction.py`, where every other boundary is held — this file
would be the wrong place to prove a negative about a surface it does not import.

The replay half is here too, because a re-judge is a *measurement* question
before it is a boundary one: the whole of §6 is refusing to produce a weaker
measurement wearing the declared suite's name.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from tests._helpers import as_written_before_26, baseline_in, cli, run_key
from tests._tags import archived_source

from digline.core import (
    MAX_RECORDED_CHARS,
    Before,
    CaseResult,
    Contains,
    MaxSteps,
    Message,
    Never,
    RecordedResponse,
    RecordedToolCall,
    Run,
    Subsequence,
    ToolCalledWith,
    ToolsCalled,
    record_output,
    redact,
    restore_output,
    run_from_json,
    run_to_json,
    without_responses,
)
from digline.core.run import SCHEMA_VERSION, steps_as_reported
from digline.report import headline, render_html
from digline.run import (
    Case,
    Replay,
    ReplayError,
    Response,
    Suite,
    Target,
    execute,
    planned_calls,
    rejudge,
)
from digline.store import FileResultStore, ReplayedRunError
from digline.targets import Completion

CREATED = "2026-01-01T00:00:00+00:00"
LATER = "2026-01-02T00:00:00+00:00"


def answering(text: str = "The capital is Rome.") -> Target:
    def target(case: Case) -> Response:
        return Response(
            output=text, input=f"capital of {case.id}?", cost_usd=0.01, latency_ms=12.0
        )

    return target


def suite(**extra: object) -> Suite:
    declared: dict[str, object] = {
        "tenant": "acme",
        "environment": "staging",
        "name": "qa",
        "assertions": [Contains(needle="Rome")],
        "cases": [Case(id="one"), Case(id="two")],
    }
    declared.update(extra)
    return Suite(**declared)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- #
# Opt-in, and what the default costs: nothing
# --------------------------------------------------------------------------- #


def test_nothing_is_recorded_unless_the_suite_asks() -> None:
    run = execute(suite(), answering(), created_at=CREATED)
    assert all(case.responses == () for case in run.results)
    assert "responses" not in run_to_json(run)


def test_the_default_produces_the_document_it_produced_before() -> None:
    """The promise every opt-in feature in this codebase has had to make: a
    suite that does not ask sees the same bytes, key for key."""
    plain = json.loads(run_to_json(execute(suite(), answering(), created_at=CREATED)))
    recording = json.loads(
        run_to_json(
            execute(suite(record_responses=True), answering(), created_at=CREATED)
        )
    )
    for case in recording["results"]:
        del case["responses"]
    # Two executions: how long each took is not the same. (ADR 0088 §4)
    assert plain.pop("duration").keys() == recording.pop("duration").keys()
    assert plain == recording


def test_one_entry_per_sample_in_the_order_produced() -> None:
    answers = iter(["Rome first", "Rome second", "Rome third"])

    def target(case: Case) -> Response:
        return Response(output=next(answers), input="capital?")

    run = execute(
        suite(
            record_responses=True, samples=3, min_agreement="2/3", cases=[Case("one")]
        ),
        target,
        created_at=CREATED,
    )
    recorded = [r.output for r in run.results[0].responses]
    assert recorded == ["Rome first", "Rome second", "Rome third"]


def test_the_question_is_recorded_beside_the_answer() -> None:
    """Not an extra: the prompt is rendered inside the target, so a stored
    answer with no stored question cannot be re-judged by any assertion that
    reads the input — which is most of the ones that call a model."""
    run = execute(suite(record_responses=True), answering(), created_at=CREATED)
    first = run.results[0].responses[0]
    assert first.input == "capital of one?"
    assert first.cost_usd == 0.01
    assert first.latency_ms == 12.0


def test_a_suspended_case_records_nothing_and_may_not_claim_to() -> None:
    run = execute(
        suite(
            record_responses=True,
            cases=[Case("one"), Case("two", suspended="the API is down")],
        ),
        answering(),
        created_at=CREATED,
    )
    assert run.results[1].responses == ()
    with pytest.raises(ValueError, match="never called"):
        CaseResult(
            "two",
            suspended="the API is down",
            responses=(RecordedResponse(output="x", kind="text"),),
        )


def test_recording_does_not_move_the_config_hash() -> None:
    """A recording decision changes no score, pairs no verdict differently and
    moves no bar — and `disclosure` has never been in the fingerprint either.
    A baseline promoted before the flag was set is still the reference after."""
    assert suite().config_hash() == suite(record_responses=True).config_hash()


# --------------------------------------------------------------------------- #
# Whole or nothing
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("field", ["output", "input"])
def test_over_the_ceiling_records_neither_field(field: str) -> None:
    big = "x" * (MAX_RECORDED_CHARS + 1)

    def target(case: Case) -> Response:
        return Response(
            output=big if field == "output" else "Rome",
            input=big if field == "input" else "capital?",
            cost_usd=0.02,
        )

    run = execute(
        suite(record_responses=True, cases=[Case("one")]), target, created_at=CREATED
    )
    only = run.results[0].responses[0]
    assert only.oversize
    assert only.output is None and only.input is None
    # The measurements stay: they are not what the ceiling is about.
    assert only.cost_usd == 0.02


def test_exactly_at_the_ceiling_is_recorded() -> None:
    text = "x" * MAX_RECORDED_CHARS

    def target(case: Case) -> Response:
        return Response(output=text, input="capital?")

    run = execute(
        suite(record_responses=True, cases=[Case("one")]), target, created_at=CREATED
    )
    assert run.results[0].responses[0].output == text


def test_the_two_absences_are_different_facts() -> None:
    with pytest.raises(ValueError, match="both withheld and oversize"):
        RecordedResponse(withheld=True, oversize=True)
    with pytest.raises(ValueError, match="carries text"):
        RecordedResponse(oversize=True, output="half of it")
    with pytest.raises(ValueError, match="carries no output"):
        RecordedResponse(kind="text")


# --------------------------------------------------------------------------- #
# Every branch of Output survives the round trip
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "output",
    [
        "plain text",
        {"score": 3, "why": "because"},
        [Message(role="user", content="hi"), Message(role="assistant", content="ho")],
    ],
)
def test_an_answer_comes_back_as_what_it_was(output: object) -> None:
    text, kind = record_output(output)  # type: ignore[arg-type]
    restored = restore_output(text, kind)
    if kind == "conversation":
        assert list(restored) == list(output)  # type: ignore[arg-type]
    else:
        assert restored == output


def test_the_kind_is_recorded_because_the_text_cannot_say() -> None:
    """`"[]"` is a structured answer, a conversation with no turns, or a model
    that replied with two brackets."""
    assert record_output([])[1] == "conversation"
    assert record_output("[]")[1] == "text"


# --------------------------------------------------------------------------- #
# It never travels, and it never reaches a committed file
# --------------------------------------------------------------------------- #


def test_redaction_keeps_the_count_and_nothing_else() -> None:
    run = execute(
        suite(record_responses=True), answering("Mario Rossi"), created_at=CREATED
    )
    hidden = redact(run)
    assert [len(c.responses) for c in hidden.results] == [1, 1]
    assert all(r.withheld for c in hidden.results for r in c.responses)
    assert "Mario Rossi" not in run_to_json(hidden)


def test_a_document_cannot_claim_a_perimeter_it_does_not_keep() -> None:
    """Verified rather than believed, like every other claim in the document."""
    with pytest.raises(ValueError, match="recorded answer from the target"):
        Run(
            tenant="acme",
            environment="staging",
            suite="qa",
            config_hash="h",
            created_at=CREATED,
            results=(
                CaseResult(
                    "one", responses=(RecordedResponse(output="Rome", kind="text"),)
                ),
            ),
            redacted=True,
        )


def test_promotion_writes_a_reference_without_the_answers(tmp_path: Path) -> None:
    """`baselines/` is committed. Promoting a recorded run would put the model's
    answers into git as a side effect of the most routine action there is."""
    store = FileResultStore(tmp_path)
    declared = suite(record_responses=True)
    run = execute(declared, answering("Mario Rossi lives in Rome"), created_at=CREATED)
    ref = store.write_run(run)

    promoted = store.promote_baseline(
        ref,
        declared.config_hash(),
        expected_baseline=None,
        promoted_at="2026-01-02T09:00:00+00:00",
        declared=None,
    )
    assert all(case.responses == () for case in promoted.results)
    text = store.baseline_path("acme", "qa").read_text(encoding="utf-8")
    assert "Mario Rossi" not in text
    # And the run itself still has them: the strip is promotion's, not the
    # store's in general.
    assert "Mario Rossi" in store.run_path(ref).read_text(encoding="utf-8")


def test_without_responses_leaves_an_unrecorded_run_alone() -> None:
    run = execute(suite(), answering(), created_at=CREATED)
    assert without_responses(run) is run


# --------------------------------------------------------------------------- #
# The replay, and the four refusals
# --------------------------------------------------------------------------- #


def recorded_run() -> tuple[Suite, Run]:
    declared = suite(record_responses=True)
    return declared, execute(declared, answering(), created_at=CREATED)


def test_a_replay_scores_exactly_what_the_run_scored() -> None:
    """The test that makes the replay faithful rather than approximately so."""
    declared, source = recorded_run()
    again = rejudge(declared, source, key="src-key", created_at=LATER)
    assert [v.score.score for c in again.results for v in c.verdicts] == [
        v.score.score for c in source.results for v in c.verdicts
    ]
    assert again.rejudged_from == "src-key"


def test_a_moved_bar_flips_the_verdict_without_asking_the_target() -> None:
    """And this is the feature: same answers, different rules, no spend."""
    _, source = recorded_run()
    stricter = suite(
        record_responses=True,
        assertions=[Contains(needle="Paris")],
    )
    again = rejudge(stricter, source, key="src-key", created_at=LATER)
    assert all(v.status == "fail" for c in again.results for v in c.verdicts)


def test_the_replay_carries_what_produced_the_answers() -> None:
    declared, source = recorded_run()
    source = Run(
        tenant=source.tenant,
        environment=source.environment,
        suite=source.suite,
        config_hash=source.config_hash,
        created_at=source.created_at,
        results=source.results,
        artifacts={
            "prompt.md": __import__("digline").core.Artifact(sha="abc", text="p")
        },
    )
    again = rejudge(declared, source, key="src-key", created_at=LATER)
    assert again.artifacts["prompt.md"].sha == "abc"
    assert again.created_at == LATER


def test_a_replay_records_its_own_answers_again() -> None:
    """So the run it produces is itself a run, re-judgeable like any other."""
    declared, source = recorded_run()
    again = rejudge(declared, source, key="src-key", created_at=LATER)
    assert again.results[0].responses[0].output == "The capital is Rome."


def test_it_refuses_a_run_that_recorded_nothing() -> None:
    source = execute(suite(), answering(), created_at=CREATED)
    with pytest.raises(ReplayError, match="record_responses"):
        Replay(suite(record_responses=True), source)


def test_it_refuses_a_case_that_was_not_in_the_stored_run() -> None:
    _, source = recorded_run()
    grown = suite(
        record_responses=True, cases=[Case("one"), Case("two"), Case("three")]
    )
    with pytest.raises(ReplayError, match="'three' has no recorded answer"):
        Replay(grown, source)


def test_it_refuses_a_different_sample_count() -> None:
    _, source = recorded_run()
    sampled = suite(record_responses=True, samples=3, min_agreement="2/3")
    with pytest.raises(ReplayError, match="recorded 1 answer"):
        Replay(sampled, source)


def test_it_refuses_a_withheld_answer() -> None:
    declared, source = recorded_run()
    with pytest.raises(ReplayError, match="withheld at a boundary"):
        Replay(declared, redact(source))


def test_it_refuses_an_oversize_answer() -> None:
    declared, source = recorded_run()
    holed = Run(
        tenant=source.tenant,
        environment=source.environment,
        suite=source.suite,
        config_hash=source.config_hash,
        created_at=source.created_at,
        results=tuple(
            CaseResult(
                case.case_id,
                case.verdicts,
                responses=(RecordedResponse(oversize=True),),
            )
            for case in source.results
        ),
    )
    with pytest.raises(ReplayError, match="over the size ceiling"):
        Replay(declared, holed)


# --------------------------------------------------------------------------- #
# The trajectory: the half of a replay that did not exist (ADR 0018 §4)
# --------------------------------------------------------------------------- #


def dispatching() -> Target:
    """A target that reports what it called on the way to its answer."""

    def target(case: Case) -> Response:
        return Response(
            output="Refunded 4.90 EUR.",
            input=f"refund {case.id}?",
            cost_usd=0.01,
            latency_ms=12.0,
            metadata={
                "tools": ["lookup", "refund"],
                "tool_calls": [
                    {
                        "tool": "lookup",
                        "arguments": {"order_id": "4711"},
                        "result": "shipping 4.90",
                        "status": "success",
                    },
                    {
                        "tool": "refund",
                        "arguments": {"order_id": "4711", "amount_eur": 4.90},
                        "result": "refunded",
                        "status": "success",
                    },
                ],
            },
        )

    return target


def trajectory_suite(**extra: object) -> Suite:
    declared: dict[str, object] = {
        "record_responses": True,
        "assertions": [
            ToolsCalled(expected=["lookup", "refund"]),
            ToolCalledWith(tool="lookup", arguments={"order_id": "4711"}),
        ],
    }
    declared.update(extra)
    return suite(**declared)


def test_a_replayed_trajectory_scores_exactly_what_the_run_scored() -> None:
    """The gate that silently was not one, closed.

    Before ADR 0018 this was not a weaker measurement, it was **no** measurement:
    `Replay` rebuilt a `Response` with no metadata, so every trajectory check
    took its *nobody reported* branch and errored. A declared gate became a row
    nobody gated on, which is the exact failure ADR 0015 §1 made the budgets
    ride the record to avoid.
    """
    declared = trajectory_suite()
    source = execute(declared, dispatching(), created_at=CREATED)
    assert all(v.status == "pass" for case in source.results for v in case.verdicts), [
        v.reason for case in source.results for v in case.verdicts
    ]

    again = rejudge(declared, source, key="src-key", created_at=LATER)
    assert [v.status for c in again.results for v in c.verdicts] == [
        v.status for c in source.results for v in c.verdicts
    ]
    assert all(v.status != "error" for c in again.results for v in c.verdicts)


def test_a_moved_argument_flips_the_replay_without_asking_the_target() -> None:
    """And this is the feature, for arguments as much as for thresholds: the
    calls are fixed, the declaration moves, and nothing is paid."""
    source = execute(trajectory_suite(), dispatching(), created_at=CREATED)
    stricter = trajectory_suite(
        assertions=[ToolCalledWith(tool="lookup", arguments={"order_id": "9999"})]
    )
    again = rejudge(stricter, source, key="src-key", created_at=LATER)
    verdicts = [v for c in again.results for v in c.verdicts]
    assert all(v.status == "fail" for v in verdicts), [v.reason for v in verdicts]
    # Failed, not errored: the trajectory was there to be read and did not match.
    assert all(v.score.metadata["arguments_matched"] == 0 for v in verdicts)


def test_it_refuses_a_suite_that_judges_a_trajectory_the_run_did_not_record() -> None:
    """The fifth refusal, and it is a refusal rather than an errored check on
    purpose: an errored check *is* the defect this record was written to close,
    so a replay that produced one quietly would be the same gate-that-is-not-a-
    gate wearing a different hat. (ADR 0018 §4)"""
    source = execute(suite(record_responses=True), answering(), created_at=CREATED)
    with pytest.raises(ReplayError, match="reported no trajectory"):
        Replay(trajectory_suite(), source)


def test_a_target_that_reports_no_trajectory_records_none() -> None:
    """Absent rather than empty, so a suite whose target says nothing about
    tools writes the bytes it wrote before this field existed.

    `None` and not `()`: a plain-function target said nothing about tools, which
    is a different fact from an agent reporting that it called none — and the
    replay is the reader that needs them apart. (0.12.1)
    """
    source = execute(suite(record_responses=True), answering(), created_at=CREATED)
    assert all(r.tool_calls is None for c in source.results for r in c.responses)
    assert "tool_calls" not in run_to_json(source)


def test_a_target_that_reports_zero_calls_records_an_empty_trajectory() -> None:
    """The other half, and the defect 0.12.1 closed: an agent that answered
    without calling anything **measured** something, so it records `[]` and
    re-judges to the verdict it was measured with — where 0.12.0 collapsed it
    into *nobody reported* and refused the replay outright."""

    def reported_none(case: Case) -> Response:
        return Response(
            output="The capital is Rome.",
            input="capital?",
            metadata={"tools": [], "tool_calls": []},
        )

    declared = suite(record_responses=True, assertions=[ToolsCalled(expected=["x"])])
    source = execute(declared, reported_none, created_at=CREATED)
    assert all(r.tool_calls == () for c in source.results for r in c.responses)
    assert [v.status for c in source.results for v in c.verdicts] == ["fail", "fail"]

    again = rejudge(declared, source, key="src-key", created_at=LATER)
    assert [v.status for c in again.results for v in c.verdicts] == ["fail", "fail"]


def test_promotion_strips_the_trajectory_with_the_answers() -> None:
    """One rule, not two: the trajectory rides `RecordedResponse`, so the
    committed reference loses it for the reason it loses the answer."""
    source = execute(trajectory_suite(), dispatching(), created_at=CREATED)
    assert any(r.tool_calls for c in source.results for r in c.responses)
    reference = without_responses(source)
    assert all(c.responses == () for c in reference.results)
    assert "4711" not in run_to_json(reference)


def test_redaction_keeps_the_count_and_drops_every_argument() -> None:
    source = execute(trajectory_suite(), dispatching(), created_at=CREATED)
    hidden = redact(source)
    kept = [r for c in hidden.results for r in c.responses]
    assert kept and all(r.withheld and r.tool_calls is None for r in kept)
    assert "4711" not in run_to_json(hidden)


def _trajectory_document(calls: object) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tenant": "acme",
        "environment": "staging",
        "redacted": False,
        "projected": False,
        "suite": "qa",
        "config_hash": "h",
        "created_at": CREATED,
        "git_commit": None,
        "metadata": {},
        "aggregate": [],
        "artifacts": {},
        "target_config": {},
        "judge_config": {},
        "results": [
            {
                "case_id": "one",
                "suspended": False,
                "verdicts": [],
                "responses": [{"output": "x", "kind": "text", "tool_calls": calls}],
            }
        ],
    }


def a_document(calls: object) -> dict[str, Any]:
    """A minimal run whose one recorded response carries `calls`."""
    return _trajectory_document(calls)


@pytest.mark.parametrize("calls", [["lookup"], [5], [None], [[]]], ids=str)
def test_a_corrupt_trajectory_element_is_refused_by_name(calls: object) -> None:
    """A named refusal, not a traceback.

    `tool_calls` holding anything but mappings reached `_required` and raised
    `AttributeError`, which is not a `ValueError` and so escaped the CLI's
    handlers — a user met a stack trace where every sibling field answers in a
    sentence. The *writer* refused these same shapes by name all along; the
    reader does now too. (0.12.1, from the release delta-pass)

    The two *container* shapes this case used to carry — a bare string and a
    bare mapping — moved to the test below when 0.16.0 checked the container
    too: they are refused by a sentence about the container, which is what they
    are wrong about. (0.15.0 delta-pass §3)
    """
    with pytest.raises(ValueError, match="expected a mapping with a 'tool' in it"):
        run_from_json(json.dumps(a_document(calls)))


@pytest.mark.parametrize("calls", ["lookup", {"tool": "lookup"}, 5, 1.5, True], ids=str)
def test_a_trajectory_that_is_not_a_list_is_refused_by_name(calls: object) -> None:
    """The container, which 0.12.1 left unchecked while it checked the elements.

    A scalar reached the `for` loop and raised a bare `TypeError` — not a
    `ValueError`, so in none of the CLI's handler lists. `digline migrate`
    aborted the whole run instead of printing `refused <file>: <reason>` for
    that one file, and `digline view` unwound into `socketserver`: a traceback
    on the terminal and **no response at all** in the browser.

    A string is in the list because it is the shape that would otherwise be
    *walked*: iterating `"lookup"` yields characters, so the reader would have
    answered with six refusals about the letters of a tool name.
    (0.15.0 delta-pass §3)
    """
    with pytest.raises(ValueError, match="not a list of calls"):
        run_from_json(json.dumps(a_document(calls)))


def test_a_null_trajectory_is_refused_rather_than_read_as_silence() -> None:
    """Absent is `None` — the target said nothing about tools — and `[]` is
    `()`, the target saying it called none. A null is a third spelling no writer
    produces, and reading it as the first would let a forged document claim the
    target was never asked."""
    with pytest.raises(ValueError, match="'tool_calls' is null"):
        run_from_json(json.dumps(a_document(None)))


@pytest.mark.parametrize("key", ["status", "result_absence"])
def test_a_null_where_absence_already_means_something_is_refused(key: str) -> None:
    """`.get()` collapsed absent with null, and the two say different things.

    An omitted `status` means **success** — the writer's convention, since
    writing it on every call would repeat the ordinary case. So `"status": null`
    was read as success: a forged vacuity in the one field this record calls the
    one a fake cannot forge into vacuity. `tool_absence`, on the same line of
    the same function, was already refused by name — the asymmetry was the
    finding.

    The same collapse bit again two days later on `"usage": null`, caught while
    building 0.16.0. One family, closed the same way: `in` decides whether the
    key is there. (0.15.0 delta-pass §3)
    """
    with pytest.raises(ValueError, match=f"{key!r} is null"):
        run_from_json(json.dumps(a_document([{"tool": "lookup", key: None}])))


def test_an_omitted_status_still_means_success() -> None:
    """The other half: the fix must refuse the null without disturbing the
    convention the writer depends on."""
    run = run_from_json(json.dumps(a_document([{"tool": "lookup"}])))
    call = run.results[0].responses[0].tool_calls
    assert call is not None
    assert call[0].status == "success"
    assert call[0].result_absence is None


# --------------------------------------------------------------------------- #
# The replay is the same measurement, held on the answers that disagree
# --------------------------------------------------------------------------- #
#
# ADR 0018 promises it three times: `tools` is rebuilt "so that `ToolsCalled`
# re-judges identically" (§4), "a replayed `ToolsCalled` judges what the live
# one judged", and "the replay is the same measurement … the same scores case
# for case". The tests above hold it on answers whose two lists agree, where it
# cannot fail. These hold it where it can: a trajectory assertion reads
# `Response.metadata`, which is not persisted, so whatever the replay rebuilds
# instead is the thing under test. Covered: `ToolsCalled` and `ToolCalledWith`,
# the two shipped assertions that read it. Every other shipped assertion reads
# the answer, the question, the case or the cost and latency, which the
# document records as they were.
#
# A pair that diverges today is an `xfail(strict=True)` naming the defect, so
# the repair turns it into a pass and the marker has to come off with it.


def live_then_replayed(
    reported: Mapping[str, object], check: object
) -> tuple[list[tuple[str, float | None]], list[tuple[str, float | None]]]:
    """Each verdict's status and score, measured live and re-judged from the
    document — written and read back, so the replay sees what a store keeps."""

    def target(case: Case) -> Response:
        return Response(output="Done.", input=f"do {case.id}", metadata=reported)

    declared = suite(record_responses=True, assertions=[check])
    source = execute(declared, target, created_at=CREATED)
    stored = run_from_json(run_to_json(source))
    again = rejudge(declared, stored, key="src-key", created_at=LATER)

    def verdicts(run: Run) -> list[tuple[str, float | None]]:
        return [(v.status, v.score.score) for c in run.results for v in c.verdicts]

    return verdicts(source), verdicts(again)


def _calls(*names: str | None, arguments: object = None) -> list[dict[str, object]]:
    return [{"tool": name, "arguments": arguments} for name in names]


def _agent(last_finish: str = "end_turn") -> dict[str, object]:
    """Three calls to a model: a lookup, then a policy check and a refund in
    one reply, then an answer. Reported as steps and as calls, which agree."""
    turns = [("tool_use", _calls("lookup")), ("tool_use", _calls("policy", "refund"))]
    turns.append((last_finish, []))
    calls = [call for _, made in turns for call in made]
    return {
        "tools": [call["tool"] for call in calls],
        "tool_calls": calls,
        "steps": steps_as_reported(turns),
        "finish": last_finish,
    }


@pytest.mark.parametrize(
    ("reported", "check"),
    [
        pytest.param(
            {"tools": ["lookup", "refund"], "tool_calls": _calls("lookup", "refund")},
            ToolsCalled(expected=["lookup", "refund"]),
            id="tools-agreeing-pass",
        ),
        pytest.param(
            {"tools": ["lookup", "refund"], "tool_calls": _calls("lookup", "refund")},
            ToolsCalled(expected=["refund"]),
            id="tools-agreeing-fail",
        ),
        pytest.param(
            {"tools": [], "tool_calls": []},
            ToolsCalled(expected=["lookup"]),
            id="tools-zero-calls",
        ),
        pytest.param(
            {"tools": [None], "tool_calls": _calls(None)},
            ToolsCalled(expected=["lookup"]),
            id="tools-unnamed-call",
        ),
        pytest.param(
            # The shipped plugin's own record, built with the shipped code: a
            # reply that stopped on `tool_use` with no call in it.
            Completion(
                text="", usage=None, finish="tool_use", tools=(), tool_calls=()
            ).as_metadata(),
            ToolsCalled(expected=["lookup"]),
            id="tools-finish-tool-use-no-calls",
        ),
        pytest.param(
            {"tools": ["lookup", "refund"], "tool_calls": _calls("refund", "lookup")},
            ToolsCalled(expected=["lookup", "refund"]),
            id="tools-and-calls-disagree",
        ),
        pytest.param(
            {"tools": ["lookup"], "tool_calls": _calls("lookup", arguments={"id": 7})},
            ToolCalledWith(tool="lookup", arguments={"id": 7}),
            id="arguments-mapping",
        ),
        pytest.param(
            {
                "tools": ["lookup"],
                "tool_calls": _calls("lookup", arguments='{"id": 7}'),
            },
            ToolCalledWith(tool="lookup", arguments={"id": 7}),
            id="arguments-json-text",
        ),
        pytest.param(
            {"tools": ["lookup"], "tool_calls": _calls("lookup", arguments="{id: 7")},
            ToolCalledWith(tool="lookup", arguments={"id": 7}),
            id="arguments-not-decodable",
        ),
        # An agent of three calls, reported as steps beside its calls, judged
        # live and re-judged from schema 23's `steps`. (ADR 0060 §5)
        pytest.param(
            _agent(),
            MaxSteps(limit=3, count="model"),
            id="steps-max-model-within",
        ),
        pytest.param(
            _agent(),
            MaxSteps(limit=2, count="model"),
            id="steps-max-model-over",
        ),
        pytest.param(
            _agent(),
            MaxSteps(limit=2, count="tool"),
            id="steps-max-tool-over",
        ),
        pytest.param(
            _agent(),
            Subsequence(tools=["lookup", "refund"]),
            id="steps-subsequence",
        ),
        pytest.param(
            _agent(),
            Before(first="refund", then="lookup"),
            id="steps-before-fails",
        ),
        pytest.param(
            _agent(),
            Never(tool="policy"),
            id="steps-never-fails",
        ),
        pytest.param(
            # The reply contradicts itself on a step: an error live, and the
            # same error replayed, not a verdict.
            _agent(last_finish="tool_use"),
            MaxSteps(limit=9, count="model"),
            id="steps-tool-use-with-no-tool-step",
        ),
        # A declared `datetime` stood here, `arguments-collapse-to-type-name`:
        # `canonical` wrote both sides as "<datetime>", and live and replayed
        # both passed on two different dates. That was a different defect from
        # this test's, and a symmetric one, which a comparison of two runs
        # cannot see. It cannot be declared any more: `ToolCalledWith` refuses
        # it when it is built, held in `tests/test_collapsing_arguments.py`.
        # (ADR 0018 §5, noted 2026-11-04)
    ],
)
def test_a_replay_judges_what_the_live_run_judged(
    reported: Mapping[str, object], check: object
) -> None:
    live, replayed = live_then_replayed(reported, check)
    assert replayed == live


def test_names_reported_without_calls_replay_for_the_check_that_reads_names() -> None:
    """`tools` with no `tool_calls`. Until schema 23 the replay refused it,
    because nothing recorded the names; from 23 `tools` is recorded, and
    `ToolsCalled` re-judges it to the verdict the live run gave. (ADR 0057)"""
    live, replayed = live_then_replayed(
        {"tools": ["lookup"]}, ToolsCalled(expected=["lookup"])
    )
    assert live == replayed == [("pass", 1.0), ("pass", 1.0)]


def test_names_reported_without_calls_are_refused_for_the_check_that_reads_calls() -> (
    None
):
    """The same recording for `ToolCalledWith`, which reads the arguments only
    `tool_calls` carries: there is nothing for the replay to hand back. The
    claim is not equality: it is that the replay says so, and names the check
    it would otherwise have errored. The refusal stays for this check alone.
    (ADR 0057)"""

    def target(case: Case) -> Response:
        return Response(output="Done.", metadata={"tools": ["lookup"]})

    declared = suite(
        record_responses=True,
        assertions=[ToolCalledWith(tool="lookup", arguments={"id": 7})],
    )
    source = execute(declared, target, created_at=CREATED)
    stored = run_from_json(run_to_json(source))
    with pytest.raises(ReplayError, match="reported no trajectory.*'tool_called_with'"):
        rejudge(declared, stored, key="src-key", created_at=LATER)


# --------------------------------------------------------------------------- #
# What a provider does not report (ADR 0018 §1, amended 2026-09-15)
# --------------------------------------------------------------------------- #


def asking() -> Target:
    """A target shaped like a provider plugin: the model asked for a tool and
    the reply ends there, so neither its status nor its result is known."""

    def target(case: Case) -> Response:
        return Response(
            output="Let me look that up.",
            input=f"refund {case.id}?",
            metadata={
                "tools": ["lookup"],
                "tool_calls": [
                    {
                        "tool": "lookup",
                        "arguments": {"order_id": "4711"},
                        "result": None,
                        "status": "not_reported",
                        "result_absence": "not_reported",
                    }
                ],
            },
        )

    return target


def recorded_calls(source: Run) -> list[dict[str, Any]]:
    document = json.loads(run_to_json(source))
    return [
        call
        for case in document["results"]
        for response in case["responses"]
        for call in response["tool_calls"]
    ]


def test_a_status_nobody_reported_is_written_as_such_and_never_as_success() -> None:
    """`success` is what an absent `status` says, so `not_reported` has to be
    written — and read back as itself."""
    source = execute(
        trajectory_suite(
            assertions=[ToolCalledWith(tool="lookup", arguments={"order_id": "4711"})]
        ),
        asking(),
        created_at=CREATED,
    )
    calls = recorded_calls(source)
    assert calls and all(
        call["status"] == "not_reported" and call["result_absence"] == "not_reported"
        for call in calls
    )
    back = run_from_json(run_to_json(source))
    assert all(
        call.status == "not_reported" and call.result_absence == "not_reported"
        for case in back.results
        for response in case.responses
        for call in response.tool_calls or ()
    )


def test_what_is_recorded_stays_assertable_when_the_status_was_not_reported() -> None:
    """The tool and its arguments are recorded, so they are judged — measured
    and replayed alike. Only a status or a result nobody reported may not be."""
    declared = trajectory_suite(
        assertions=[
            ToolsCalled(expected=["lookup"]),
            ToolCalledWith(tool="lookup", arguments={"order_id": "4711"}),
        ]
    )
    source = execute(declared, asking(), created_at=CREATED)
    assert all(v.status == "pass" for c in source.results for v in c.verdicts), [
        v.reason for c in source.results for v in c.verdicts
    ]
    again = rejudge(declared, source, key="src-key", created_at=LATER)
    assert all(v.status == "pass" for c in again.results for v in c.verdicts)


def test_a_plain_target_that_leaves_status_out_still_records_success() -> None:
    """Its 0.12.0 contract, unchanged: reinterpreting the default would rewrite
    every trajectory such a target has reported."""

    def ran_it(case: Case) -> Response:
        return Response(
            output="Refunded.",
            input="refund?",
            metadata={"tools": ["refund"], "tool_calls": [{"tool": "refund"}]},
        )

    source = execute(
        suite(record_responses=True, assertions=[ToolsCalled(expected=["refund"])]),
        ran_it,
        created_at=CREATED,
    )
    assert all("status" not in call for call in recorded_calls(source))
    back = run_from_json(run_to_json(source))
    assert {
        call.status
        for case in back.results
        for response in case.responses
        for call in response.tool_calls or ()
    } == {"success"}


def test_a_result_and_its_declared_absence_are_refused_together() -> None:
    with pytest.raises(ValueError, match="cannot be told both"):
        RecordedToolCall(tool="search", result="pages", result_absence="not_recorded")


def test_this_reader_reads_a_0_12_trajectory_unchanged() -> None:
    """The first direction: every document 0.12 wrote means what it meant — an
    absent status is `success`, and an absent `result_absence` is nothing."""
    document = json.loads(
        run_to_json(execute(trajectory_suite(), dispatching(), created_at=CREATED))
    )
    for case in document["results"]:
        for response in case["responses"]:
            response["tool_calls"] = [
                {"tool": "lookup", "arguments": '{"order_id":"4711"}', "result": "ok"},
                {"tool": "refund", "status": "error"},
            ]
    back = run_from_json(json.dumps(document))
    calls = [
        call
        for case in back.results
        for response in case.responses
        for call in response.tool_calls or ()
    ]
    assert {(c.tool, c.status, c.result_absence) for c in calls} == {
        ("lookup", "success", None),
        ("refund", "error", None),
    }


def test_a_0_12_reader_refuses_not_reported_by_name(tmp_path: Path) -> None:
    """The second direction, and the load-bearing one: no schema bump carries
    `not_reported`, so what keeps an old reader from reading it as success is
    that 0.12.1 refuses the value by name. Run against 0.12.1's own source, taken
    from its tag; skipped where the tags are absent — CI checks out shallow —
    as `test_example_caps.py` skips its own check against the history."""
    archived_source("v0.12.1", tmp_path / "old")

    # Written at schema 11, which is what every release from 0.12.1 to 0.13.3
    # wrote a `not_reported` call into. A document at 12 is refused by 0.12.1
    # on its version before the value is ever read, which is true and is not
    # the property under test. (ADR 0024 §9)
    written = json.loads(
        run_to_json(execute(trajectory_suite(), asking(), created_at=CREATED))
    )
    written = as_written_before_26(written)
    written["schema_version"] = 11
    document = tmp_path / "run.json"
    document.write_text(json.dumps(written), encoding="utf-8")
    read = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            "import sys, digline.core as c; print(c.__file__); "
            "c.run_from_json(open(sys.argv[1], encoding='utf-8').read())",
            str(document),
        ],
        env={**os.environ, "PYTHONPATH": str(tmp_path / "old" / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    # Proof the old source is what ran, not this checkout's editable install.
    assert read.stdout.startswith(str(tmp_path / "old")), read.stdout
    assert read.returncode != 0
    assert (
        "RecordedToolCall.status must be 'success' or 'error', got 'not_reported'"
        in read.stderr
    ), read.stderr


def test_it_refuses_to_cross_a_perimeter() -> None:
    _, source = recorded_run()
    other = suite(record_responses=True, tenant="other-customer")
    with pytest.raises(ReplayError, match="perimeter"):
        Replay(other, source)


def test_a_replay_may_not_become_the_baseline(tmp_path: Path) -> None:
    """The fourth condition on promotion: the answers must have been measured.

    A replay has zero target variance, so its interval is the judge's wobble
    alone — promoted, every ordinary movement of the target would then read as
    beyond the noise.
    """
    store = FileResultStore(tmp_path)
    declared, source = recorded_run()
    again = rejudge(declared, source, key="src-key", created_at=LATER)
    ref = store.write_run(again)
    with pytest.raises(ReplayedRunError, match="not from the target"):
        store.promote_baseline(
            ref,
            declared.config_hash(),
            expected_baseline=None,
            promoted_at="2026-01-02T09:00:00+00:00",
            declared=None,
        )


def test_the_announced_cost_says_the_target_is_not_called() -> None:
    plan = planned_calls(suite(record_responses=True))
    assert "no call to the target" in plan.sentence(replayed=True)
    assert "to the target" in plan.sentence()
    assert "no call" not in plan.sentence()


# --------------------------------------------------------------------------- #
# The whole cycle, through the CLI
# --------------------------------------------------------------------------- #


def test_rejudge_writes_a_run_that_declares_its_source(repo: Path) -> None:
    source = repo / "suite_qa.py"
    source.write_text(
        source.read_text(encoding="utf-8").replace(
            'disclosure=Disclosure(run_metadata=frozenset({"model"})),',
            'disclosure=Disclosure(run_metadata=frozenset({"model"})),\n'
            "    record_responses=True,",
        ),
        encoding="utf-8",
    )
    key = run_key(repo)

    done = cli(repo, "rejudge", "--suite", "suite_qa.py", "--run", key)
    assert done.returncode == 0, done.stderr
    assert "no call to the target" in done.stderr
    replayed = done.stdout.strip()

    stored = json.loads(
        (
            repo / ".digline" / "acme-bank" / "runs" / "qa" / f"{replayed}.json"
        ).read_text(encoding="utf-8")
    )
    assert stored["rejudged_from"] == key
    assert stored["results"][0]["responses"][0]["output"] == "The capital is Rome."

    refused = cli(
        repo,
        "promote",
        "--replacing",
        baseline_in(repo),
        "--suite",
        "suite_qa.py",
        "--run",
        replayed,
    )
    assert refused.returncode != 0
    assert "ReplayedRunError" in refused.stderr


def test_rejudge_refuses_a_run_with_no_answers_in_it(repo: Path) -> None:
    key = run_key(repo)
    done = cli(repo, "rejudge", "--suite", "suite_qa.py", "--run", key)
    assert done.returncode != 0
    assert "record_responses" in done.stderr


def test_the_report_says_the_answers_were_replayed(repo: Path) -> None:
    declared, source = recorded_run()
    again = rejudge(declared, source, key="src-key", created_at=LATER)

    head = headline(
        __import__("digline").core.compare(again, source),
        again,
        source,
        locale="en",
        declared=None,
    )
    assert head.rejudged
    assert "replayed from a stored run" in head.sentence
    document = render_html(
        __import__("digline").core.compare(again, source),
        again,
        source,
        locale="en",
        declared=None,
    )
    assert "src-key" in document
