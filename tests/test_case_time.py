"""The target's time for each case, on the surfaces: read from the recorded
answers, said as *not recorded* where there are none, and the judge's time
said as recorded nowhere.

Every number is a target's own: no clock is read, so every figure is exact.
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from typing import cast

import pytest

from digline.core import Run, redact, run_from_json, run_to_json
from digline.core.assertions import Contains
from digline.report import render_run_html
from digline.report.timings import case_time_lines
from digline.run import Case, Response, Suite, execute
from digline.wire.contract import (
    _SHAPES,  # pyright: ignore[reportPrivateUsage]
    _lines,  # pyright: ignore[reportPrivateUsage]
)
from digline.wire.explain import explain_json
from digline.wire.run import run_json

NOW = "2026-12-14T10:00:00.000000+00:00"

#: What the section says where no case recorded an answer.
NONE_EN = (
    "Not recorded: this document carries no recorded answers. A run of a "
    "suite that sets record_responses keeps the target's time with each "
    "answer, in that run's own document and in no other."
)
JUDGE_EN = "The judge's time is not recorded: no document carries it."


class Timed:
    """A target that answers `yes` and reports, call by call, the latency it
    is handed: `None` in the list is an answer that carries no time."""

    def __init__(self, latencies: Sequence[float | None]) -> None:
        self._latencies = list(latencies)

    def __call__(self, case: Case) -> Response:
        return Response(output="yes", latency_ms=self._latencies.pop(0))


def _run(
    latencies: Sequence[float | None],
    *,
    cases: int = 1,
    samples: int = 1,
    record: bool = True,
) -> Run:
    suite = Suite(
        tenant="acme",
        environment="staging",
        name="demo",
        assertions=[Contains(needle="yes")],
        cases=[Case(id=f"c{n}") for n in range(1, cases + 1)],
        samples=samples,
        min_agreement=None if samples == 1 else f"1/{samples}",
        record_responses=record,
    )
    return execute(suite, Timed(latencies), created_at=NOW)


def test_the_two_keys_are_in_the_contract() -> None:
    """`case_latency` on `run` and on `explain`, and its one shape, are in
    the derived contract: added keys, so no bump."""
    lines = _lines(_SHAPES)
    assert "explain.case_latency: [<case_latency>]|null" in lines
    assert "run.case_latency?: [<case_latency>]" in lines
    assert "case_latency.case_id: string" in lines
    assert "case_latency.target: <timing>|null" in lines


def test_the_median_and_the_worst_are_not_swapped() -> None:
    """Three answers at 10, 20 and 90 ms: the median is 20 and the worst 90,
    in the line, in `--json` and in the column of the answers."""
    run = _run([10.0, 90.0, 20.0], samples=3)
    assert case_time_lines(run, locale="en") == (
        "c1: median 20.0 ms, worst 90.0 ms (3 samples)",
        JUDGE_EN,
    )
    timed = run_json_document(run)
    assert timed == [
        {"case_id": "c1", "target": {"samples": 3, "median_ms": 20.0, "max_ms": 90.0}}
    ]
    page = render_run_html(run, locale="en")
    assert "<td>90.0</td>" in page
    assert "<td>10.0</td>" in page


def test_a_case_with_no_recorded_time_says_not_recorded() -> None:
    """Two cases, one whose answer carries a time and one whose does not: the
    second is named as not recorded, never as zero, and is `null` in
    `--json`."""
    run = _run([42.0, None], cases=2)
    assert case_time_lines(run, locale="en") == (
        "c1: median 42.0 ms, worst 42.0 ms (1 samples)",
        "c2: not recorded, no answer of it carries a time",
        JUDGE_EN,
    )
    assert run_json_document(run)[1] == {"case_id": "c2", "target": None}
    page = render_run_html(run, locale="en")
    assert "<td>not recorded</td>" in page


@pytest.mark.parametrize(
    "odd", [-5.0, math.nan, math.inf], ids=["negative", "nan", "infinite"]
)
def test_a_time_that_is_not_a_finite_non_negative_number_is_not_recorded(
    odd: float,
) -> None:
    """A target's clock can step back and a division can give NaN. Such a
    time is not recorded: it is left out, a case whose every time was left
    out reads as not recorded, and no surface raises. The mixed case is the
    second: one answer of two carries it, and the summary is the other's.
    The run's document stays JSON, and a run that holds a negative time, which
    1.8.0 wrote and read, is read the same way. (P-1902)"""
    # Whichever order the four calls are made in, c1's two answers and one of
    # c2's carry the odd time.
    run = _run([odd, odd, odd, 12.0], cases=2, samples=2)
    assert case_time_lines(run, locale="en") == (
        "c1: not recorded, no answer of it carries a time",
        "c2: median 12.0 ms, worst 12.0 ms (1 samples)",
        JUDGE_EN,
    )
    assert run_json_document(run) == [
        {"case_id": "c1", "target": None},
        {"case_id": "c2", "target": {"samples": 1, "median_ms": 12.0, "max_ms": 12.0}},
    ]
    render_run_html(run, locale="en")
    written = run_to_json(run)
    json.loads(written, parse_constant=_refused)
    read = run_from_json(written)
    assert explain_json((), reading="run", exit_code=0, run=read)["case_latency"] == [
        {"case_id": "c1", "target": None},
        {"case_id": "c2", "target": {"samples": 1, "median_ms": 12.0, "max_ms": 12.0}},
    ]
    render_run_html(read, locale="en")


def _refused(name: str) -> object:
    raise AssertionError(f"the run's document holds {name}, which is not JSON")


def test_a_suite_that_records_no_answer_says_how_to_record_one() -> None:
    run = _run([42.0], record=False)
    assert case_time_lines(run, locale="en") == (NONE_EN, JUDGE_EN)
    assert run_json_document(run) == [{"case_id": "c1", "target": None}]
    page = render_run_html(run, locale="en")
    assert "record_responses" in page
    assert " ms, worst" not in page


def test_a_reference_shows_no_times() -> None:
    """A reference is a redacted document: it carries no answer, so no time,
    whatever the run it was promoted from recorded."""
    run = _run([42.0, 51.0], cases=2)
    reference = run_from_json(run_to_json(redact(run)))
    assert case_time_lines(reference, locale="en") == (NONE_EN, JUDGE_EN)
    folded = explain_json((), reading="run", exit_code=0, run=reference)
    assert folded["case_latency"] == [
        {"case_id": "c1", "target": None},
        {"case_id": "c2", "target": None},
    ]
    assert " ms" not in render_run_html(reference, locale="en")


def test_under_projection_the_run_key_is_absent() -> None:
    """A time rides the recorded answers, which a projection never carries:
    the key is absent, not a list of `null`s that would misstate them."""
    from digline.run import CallPlan
    from digline.store import RunRef

    run = _run([42.0])
    ref = RunRef(tenant="acme", suite="demo", key="k")
    plan = CallPlan(cases=1, samples=1, tenant="acme")
    projected = run_json(
        ref, plan, errored_checks=0, run=run, mint=lambda kind, text: "tok"
    )
    assert "case_latency" not in projected
    assert "case_latency" in run_json(ref, plan, errored_checks=0, run=run)


def test_italian() -> None:
    run = _run([10.0, 90.0, 20.0], samples=3)
    assert case_time_lines(run, locale="it") == (
        "c1: mediana 20.0 ms, peggiore 90.0 ms (3 campioni)",
        "Il tempo del giudice non è registrato: nessun documento lo porta.",
    )


def run_json_document(run: Run) -> list[dict[str, object]]:
    from digline.run import CallPlan
    from digline.store import RunRef

    ref = RunRef(tenant="acme", suite="demo", key="k")
    plan = CallPlan(cases=len(run.results), samples=1, tenant="acme")
    rows = run_json(ref, plan, errored_checks=0, run=run)["case_latency"]
    assert isinstance(rows, list)
    return cast("list[dict[str, object]]", rows)
