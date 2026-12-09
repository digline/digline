"""Named timings inside a sample: what a target reports, what a run keeps,
and what a reading says. (ADR 0077)

The test plan of ADR 0077, line by line. Every number is a target's own: no
clock is read, so every figure is exact.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from tests.test_journal import launch, legs, records
from tests.test_projection import Table

from digline.core import (
    CaseProgress,
    RefusedError,
    Run,
    TimingSummary,
    compare,
    diff,
    project,
    run_from_json,
    run_to_json,
    without_responses,
)
from digline.core.assertions import Contains, LatencyBudget
from digline.core.sampling import budget_exceedances
from digline.host import measure
from digline.report import headline
from digline.report.timings import (
    compare_timing_lines,
    diff_timing_lines,
    run_timing_lines,
)
from digline.run import Case, Response, Suite, execute, rejudge
from digline.run.replay import Replay
from digline.store import FileResultStore, journal_key
from digline.wire.contract import exit_code

TENANT = "acme"
#: The suite name `tests.test_journal`'s helpers look for.
SUITE = "demo"
NOW = "2026-12-09T10:00:00.000000+00:00"
LATER = "2026-12-09T11:00:00.000000+00:00"

#: `LatencyBudget(max_ms=1000, tolerance=0.1).identity`, read at `main`
#: `9b0ebf99da3ffef7635340c094129968c4e7e69e`, before `timing` existed.
IDENTITY_BEFORE_TIMING = "70a23d3dc0443d79"


def a_suite(
    *,
    timings: Sequence[str] = ("decision",),
    cases: int = 2,
    samples: int = 1,
    checks: Sequence[object] = (),
    **extra: object,
) -> Suite:
    return Suite(
        tenant=TENANT,
        environment="staging",
        name=SUITE,
        assertions=[Contains(needle="yes"), *checks],  # pyright: ignore[reportArgumentType]
        cases=[Case(id=f"c{n}") for n in range(1, cases + 1)],
        samples=samples,
        min_agreement=None if samples == 1 else f"1/{samples}",
        timings=timings,
        **extra,  # pyright: ignore[reportArgumentType]
    )


class Reporting:
    """A target that answers and reports, call by call, the timings it is
    handed: `None` in the list is an answer that reports no timing at all."""

    def __init__(self, reports: Sequence[Mapping[str, object] | None]) -> None:
        self.reports = list(reports)
        self.calls = 0

    def __call__(self, case: Case) -> Response:
        report = self.reports[self.calls % len(self.reports)]
        self.calls += 1
        metadata: dict[str, object] = {} if report is None else {"timings": report}
        return Response(output="yes", input=f"ask {case.id}", metadata=metadata)


# --------------------------------------------------------------------------- #
# What a target reports, and what a check reads
# --------------------------------------------------------------------------- #


def test_a_reported_timing_reaches_a_check_live_and_in_a_replay() -> None:
    budget = LatencyBudget(max_ms=1000, tolerance=0.1, timing="decision")
    suite = a_suite(checks=[budget], record_responses=True)
    run = execute(suite, Reporting([{"decision": 812.0}]), created_at=NOW)
    live = [
        v for case in run.results for v in case.verdicts if v.score.name == budget.name
    ]
    assert [v.score.metadata["latency_ms"] for v in live] == [812.0, 812.0]

    again = rejudge(suite, run, key="k", created_at=LATER)
    replayed = [
        v
        for case in again.results
        for v in case.verdicts
        if v.score.name == budget.name
    ]
    assert [v.score.metadata["latency_ms"] for v in replayed] == [812.0, 812.0]


def test_a_timing_nobody_reported_is_absent_from_a_replay() -> None:
    suite = a_suite(record_responses=True)
    run = execute(suite, Reporting([None]), created_at=NOW)
    assert run.results[0].responses[0].timings is None
    replayed = Replay(suite, run)(suite.cases[0])
    assert "timings" not in replayed.metadata
    # The control: reported, it is handed back as recorded.
    reported = execute(suite, Reporting([{"decision": 5.0}]), created_at=NOW)
    assert Replay(suite, reported)(suite.cases[0]).metadata["timings"] == {
        "decision": 5.0
    }


@pytest.mark.parametrize(
    "report",
    [
        {"decision": -1.0},
        {"decision": float("nan")},
        {"decision": "fast"},
        {"decision": True},
        ["decision"],
        {"": 3.0},
    ],
)
def test_a_malformed_timing_is_refused_naming_the_key(report: object) -> None:
    with pytest.raises(RefusedError, match="'timings'"):
        execute(a_suite(), Reporting([report]), created_at=NOW)  # pyright: ignore[reportArgumentType]


def test_a_name_the_suite_does_not_declare_stays_on_the_answer_and_is_said_once() -> (
    None
):
    said: list[str] = []
    run = execute(
        a_suite(cases=3, record_responses=True),
        Reporting([{"decision": 10.0, "customer-42": 3.0}]),
        created_at=NOW,
        on_undeclared_timing=said.append,
    )
    assert said == ["customer-42"]
    assert run.timings is not None and set(run.timings) == {"decision"}
    assert run.results[0].responses[0].timings == {"decision": 10.0, "customer-42": 3.0}
    # The control: declared, it is summarised and nothing is said.
    quiet: list[str] = []
    declared = execute(
        a_suite(timings=("decision", "customer-42")),
        Reporting([{"decision": 10.0, "customer-42": 3.0}]),
        created_at=NOW,
        on_undeclared_timing=quiet.append,
    )
    assert quiet == []
    assert declared.timings is not None and set(declared.timings) == {
        "decision",
        "customer-42",
    }


# --------------------------------------------------------------------------- #
# The summary on the run
# --------------------------------------------------------------------------- #


def test_the_summary_counts_the_answers_that_reported_a_name_and_no_other() -> None:
    """The mixed case first: `think` is reported by some answers and not by
    others, so its `samples` says so."""
    reports: list[Mapping[str, object] | None] = [
        {"decision": 100.0, "think": 7.0},
        {"decision": 300.0},
        {"decision": 200.0, "think": 9.0},
        None,
    ]
    run = execute(
        a_suite(timings=("decision", "think"), cases=2, samples=2),
        Reporting(reports),
        created_at=NOW,
    )
    assert run.timings == {
        "decision": TimingSummary(samples=3, median_ms=200.0, max_ms=300.0),
        "think": TimingSummary(samples=2, median_ms=8.0, max_ms=9.0),
    }


def test_the_worst_is_the_worst_and_not_a_mean() -> None:
    """A mutation of `max_ms` into the mean is red here, where only one call
    moves: the median holds, the worst does not."""
    run = execute(
        a_suite(cases=3),
        Reporting([{"decision": 100.0}, {"decision": 100.0}, {"decision": 1300.0}]),
        created_at=NOW,
    )
    assert run.timings == {
        "decision": TimingSummary(samples=3, median_ms=100.0, max_ms=1300.0)
    }


def test_a_suite_that_declares_no_timing_records_none() -> None:
    run = execute(a_suite(timings=()), Reporting([{"decision": 100.0}]), created_at=NOW)
    assert run.timings is None
    assert "timings" not in json.loads(run_to_json(run))


def test_the_summary_round_trips_and_is_kept_by_promote(tmp_path: Path) -> None:
    run = execute(
        a_suite(record_responses=True), Reporting([{"decision": 40.0}]), created_at=NOW
    )
    assert run_from_json(run_to_json(run)) == run
    assert without_responses(run).timings == run.timings
    store = FileResultStore(tmp_path)
    ref = store.write_run(run)
    store.promote_baseline(
        ref, run.config_hash, expected_baseline=None, promoted_at=LATER, declared=None
    )
    # Read back from the file the promotion wrote, not the value it returned.
    reference = store.read_baseline(TENANT, SUITE)
    assert reference is not None
    assert reference.timings == run.timings
    assert all(not case.responses for case in reference.results)


def test_a_resumed_run_summarises_every_leg_without_recording_answers(
    tmp_path: Path,
) -> None:
    class Dying(Reporting):
        def __init__(self, die_at: int | None) -> None:
            super().__init__(
                [{"decision": 10.0}, {"decision": 30.0}, {"decision": 20.0}]
            )
            self.die_at = die_at

        def __call__(self, case: Case) -> Response:
            if self.die_at is not None and self.calls + 1 == self.die_at:
                raise SystemExit(9)
            return super().__call__(case)

    suite = a_suite(cases=3)
    assert not suite.record_responses
    whole = tmp_path / "whole"
    store, prepared = launch(whole, suite, Dying(None))
    uninterrupted = measure(
        suite, Dying(None), store=store, prepared=prepared, marker_root=None
    )  # pyright: ignore[reportArgumentType]

    broken = tmp_path / "broken"
    store, prepared = launch(broken, suite, Dying(3))
    with pytest.raises(SystemExit):
        measure(suite, Dying(3), store=store, prepared=prepared, marker_root=None)  # pyright: ignore[reportArgumentType]
    key = journal_key(prepared.header)
    (leg,) = legs(broken, key)
    journalled = [r["timings"] for r in records(leg) if r["kind"] == "case"]
    assert journalled == [[{"decision": 10.0}], [{"decision": 30.0}]]

    # The third call of the second leg is the one the kill took.
    second = Dying(None)
    second.calls = 2
    store, prepared = launch(broken, suite, second, now=LATER, resume_key=key)
    resumed = measure(suite, second, store=store, prepared=prepared, marker_root=None)  # pyright: ignore[reportArgumentType]
    assert resumed.run.timings == uninterrupted.run.timings
    assert resumed.run.timings == {
        "decision": TimingSummary(samples=3, median_ms=20.0, max_ms=30.0)
    }


def test_the_driver_hands_the_journal_the_declared_timings_alone() -> None:
    handed: list[CaseProgress] = []
    execute(
        a_suite(cases=1),
        Reporting([{"decision": 1.0, "secret": 2.0}]),
        created_at=NOW,
        on_case=handed.append,
    )
    assert [p.timings for p in handed] == [({"decision": 1.0},)]


# --------------------------------------------------------------------------- #
# LatencyBudget(timing=…)
# --------------------------------------------------------------------------- #


def test_a_budget_on_a_timing_a_sample_did_not_report_errors() -> None:
    budget = LatencyBudget(max_ms=1000, tolerance=0.1, timing="decision")
    run = execute(a_suite(checks=[budget]), Reporting([{"other": 1.0}]), created_at=NOW)
    errored = [
        v for case in run.results for v in case.verdicts if v.score.name == budget.name
    ]
    assert [v.status for v in errored] == ["error", "error"]
    assert "no timing named 'decision'" in errored[0].reason
    # The control: reported, it is judged.
    judged = execute(
        a_suite(checks=[budget]), Reporting([{"decision": 1.0}]), created_at=NOW
    )
    assert {
        v.status
        for c in judged.results
        for v in c.verdicts
        if v.score.name == budget.name
    } == {"pass"}


def test_the_floor_and_the_calls_over_the_cap_come_from_the_budgets_samples() -> None:
    budget = LatencyBudget(max_ms=1000, tolerance=0.1, timing="decision")
    run = execute(
        a_suite(cases=1, samples=3, checks=[budget]),
        Reporting([{"decision": 500.0}, {"decision": 1500.0}, {"decision": 700.0}]),
        created_at=NOW,
    )
    (verdict,) = [v for v in run.results[0].verdicts if v.score.name == budget.name]
    assert budget_exceedances(verdict) == (1, 3, 1500.0, False)
    assert len(verdict.score.samples) == 3
    assert "decision" not in json.dumps(verdict.score.metadata)


def test_a_budget_without_timing_keeps_its_identity() -> None:
    plain = LatencyBudget(max_ms=1000, tolerance=0.1)
    assert plain.identity == IDENTITY_BEFORE_TIMING
    assert LatencyBudget(max_ms=1000, tolerance=0.1, timing="decision").identity != (
        IDENTITY_BEFORE_TIMING
    )


def test_a_budget_refuses_an_empty_timing_name() -> None:
    with pytest.raises(RefusedError):
        LatencyBudget(max_ms=1000, tolerance=0.1, timing="")


# --------------------------------------------------------------------------- #
# What a reading says
# --------------------------------------------------------------------------- #


def _pair(now_ms: float, before_ms: float) -> tuple[Run, Run]:
    run = execute(a_suite(), Reporting([{"decision": now_ms}]), created_at=LATER)
    reference = execute(a_suite(), Reporting([{"decision": before_ms}]), created_at=NOW)
    return run, reference


def test_compare_prints_the_line_and_its_exit_code_does_not_move() -> None:
    run, reference = _pair(930.0, 812.0)
    comparison = compare(run, reference)
    assert compare_timing_lines(comparison, locale="en") == (
        "decision: median 812.0 ms → 930.0 ms, worst 812.0 → 930.0 ms "
        "(2 and 2 samples)",
    )
    head = headline(comparison, run, reference, locale="en", declared=None)
    untimed = compare(replace(run, timings=None), replace(reference, timings=None))
    assert exit_code(head) == exit_code(
        headline(untimed, run, reference, locale="en", declared=None)
    )
    assert exit_code(head) == 0


def test_the_line_in_italian() -> None:
    run, reference = _pair(930.0, 812.0)
    assert compare_timing_lines(compare(run, reference), locale="it") == (
        "decision: mediana 812.0 ms → 930.0 ms, peggiore 812.0 → 930.0 ms "
        "(2 e 2 campioni)",
    )


def test_a_reference_before_schema_26_records_no_timings() -> None:
    run, reference = _pair(930.0, 812.0)
    older = json.loads(run_to_json(reference))
    del older["timings"]
    read = run_from_json(json.dumps(older))
    assert read.timings is None
    assert compare_timing_lines(compare(run, read), locale="en") == (
        "decision: median 930.0 ms, worst 930.0 ms (2 samples), in this run alone",
        "the reference records no timings",
    )


def test_a_run_that_records_no_timings_prints_no_line() -> None:
    run, reference = _pair(930.0, 812.0)
    assert (
        compare_timing_lines(
            compare(replace(run, timings=None), reference), locale="en"
        )
        == ()
    )


def test_diff_prints_the_same_line_from_both_runs() -> None:
    left, right = _pair(812.0, 930.0)
    assert diff_timing_lines(diff(right, left), labels=("A", "B"), locale="en") == (
        "decision: median 930.0 ms → 812.0 ms, worst 930.0 → 812.0 ms "
        "(2 and 2 samples)",
    )


def test_report_and_explain_read_the_runs_summary() -> None:
    run, _ = _pair(930.0, 812.0)
    assert run_timing_lines(run, locale="en") == (
        "decision: median 930.0 ms, worst 930.0 ms (2 samples)",
    )
    assert run_timing_lines(run, locale="it") == (
        "decision: mediana 930.0 ms, peggiore 930.0 ms (2 campioni)",
    )


def test_under_projection_the_names_are_tokens_and_the_numbers_in_clear() -> None:
    run, _ = _pair(930.0, 812.0)
    table = Table()
    document = json.loads(run_to_json(project(replace(run, promoted_at=LATER), table)))
    assert document["timings"] == {
        table.token("timing", "decision"): {
            "samples": 2,
            "median_ms": 930.0,
            "max_ms": 930.0,
        }
    }
