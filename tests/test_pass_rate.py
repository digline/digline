"""`PassRate`: the share of counted cases where the check `over` names passed,
with no label.

Until it existed, a pass rate was written as `Accuracy` over cases all marked
`positive`, a label nobody meant, on a hand-written agent with a suite of its
own. A case that could not be judged is counted as not passed, where
`Accuracy` leaves it out; the count is written as `considered`, so a suite that
grew reads as not a movement (ADR 0012 §3, amended 2026-11-30).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from digline.core import (
    Accuracy,
    CaseOutcome,
    Contains,
    Disclosure,
    PassRate,
    Run,
    Score,
    Verdict,
    compare,
    denominator,
)
from digline.host import load_toml_suite
from digline.report import render_html
from digline.report.render import denominator_sentence as counted_sentence
from digline.report.text import Locale
from digline.run import Case, Response, Suite, execute
from digline.wire import run_document

CREATED = "2026-01-01T00:00:00+00:00"


def suite(
    cases: list[Case], *, threshold: float = 0.9, by_group: bool = False
) -> Suite:
    return Suite(
        tenant="acme",
        environment="test",
        name="agent",
        assertions=[Contains(needle="done", name="finished")],
        run_assertions=[
            PassRate(
                over="finished", threshold=threshold, tolerance=0.0, by_group=by_group
            )
        ],
        cases=cases,
    )


def ran(
    passing: int,
    failing: int,
    *,
    errored: int = 0,
    created_at: str = CREATED,
    threshold: float = 0.9,
    extra: list[Case] | None = None,
    by_group: bool = False,
) -> Run:
    """A run of `passing + failing + errored` cases, none labelled: each
    passes, fails, or has its target raise."""
    cases = (
        [Case(id=f"p{i}", vars={"say": "done"}) for i in range(passing)]
        + [Case(id=f"f{i}", vars={"say": "not yet"}) for i in range(failing)]
        + [Case(id=f"e{i}", vars={"say": "raise"}) for i in range(errored)]
        + (extra or [])
    )

    def target(case: Case) -> Response:
        said = str(case.vars["say"])
        if said == "raise":
            raise TimeoutError("the agent did not answer")
        return Response(output=said)

    return execute(
        suite(cases, threshold=threshold, by_group=by_group),
        target,
        created_at=created_at,
    )


def rate(run: Run, name: str = "pass_rate") -> Verdict:
    [verdict] = [v for v in run.aggregate if v.score.name == name]
    return verdict


def test_nine_of_ten_passes_at_point_nine() -> None:
    verdict = rate(ran(9, 1))
    assert verdict.status == "pass"
    assert verdict.score.score == 0.9
    assert verdict.reason == "pass_rate 0.900000 = 9/10 (10 counted, 0 suspended)"
    assert verdict.score.metadata["considered"] == 10
    assert verdict.score.metadata["passed"] == 9


def test_eight_of_ten_does_not() -> None:
    verdict = rate(ran(8, 2))
    assert verdict.status == "fail"
    assert verdict.score.score == 0.8


def test_no_label_is_needed_where_accuracy_needs_one() -> None:
    """The cases above carry no label, and `Suite` accepted them. The same
    cases under `Accuracy` are refused: that is the label a pass rate no
    longer needs."""
    unlabelled = [Case(id="a", vars={"say": "done"})]
    assert suite(unlabelled).cases
    with pytest.raises(Exception, match="label"):
        Suite(
            tenant="acme",
            environment="test",
            name="agent",
            assertions=[Contains(needle="done", name="finished")],
            run_assertions=[Accuracy(over="finished", threshold=0.9, tolerance=0.0)],
            cases=unlabelled,
        )


def test_a_case_that_could_not_be_judged_counts_as_not_passed() -> None:
    """9 passed and 1 errored is 9 of 10, not 9 of 9: an error did not pass,
    and the reason and the report say it was counted."""
    verdict = rate(ran(9, 0, errored=1))
    assert verdict.score.score == 0.9
    assert verdict.score.metadata["considered"] == 10
    assert verdict.score.metadata["not_passed"] == 1
    assert verdict.score.metadata["errored_counted"] == 1
    assert verdict.reason == (
        "pass_rate 0.900000 = 9/10 (10 counted, 0 suspended, "
        "1 could not be judged and counts as not passed)"
    )
    counted = denominator(verdict)
    assert counted is not None
    assert counted_sentence(counted, locale="en", whole=False) == (
        "1 could not be judged and counts as not passed."
    )
    assert counted_sentence(counted, locale="it", whole=True) == (
        "Contati tutti i 10 casi. 1 non giudicabile, contato come non passato."
    )


def test_two_that_could_not_be_judged_are_said_as_two() -> None:
    verdict = rate(ran(8, 0, errored=2))
    assert verdict.score.score == 0.8
    assert "2 could not be judged and count as not passed" in verdict.reason
    counted = denominator(verdict)
    assert counted is not None
    assert counted_sentence(counted, locale="en", whole=False) == (
        "2 could not be judged and count as not passed."
    )


def test_suspended_cases_are_left_out_as_for_accuracy() -> None:
    run = ran(9, 1, extra=[Case(id="s", vars={"say": "not yet"}, suspended="t-1")])
    verdict = rate(run)
    assert verdict.score.score == 0.9
    assert verdict.score.metadata["considered"] == 10
    assert verdict.score.metadata["suspended_excluded"] == 1


def test_canaries_calibration_and_reviewed_answers_are_left_out() -> None:
    """As `build_matrix` leaves them out of `Accuracy`: counted beside the
    figure, never in it."""

    def outcome(case_id: str, status: str, **kind: bool) -> CaseOutcome:
        return CaseOutcome(
            case_id=case_id,
            label=None,
            verdict=Verdict(
                score=Score(name="finished", score=1.0 if status == "pass" else 0.0),
                threshold=1.0,
                tolerance=0.0,
                status=status,  # type: ignore[arg-type]
                reason="judged",
                assertion_id="finished-1",
            ),
            **kind,
        )

    outcomes = [outcome(f"p{i}", "pass") for i in range(9)] + [
        outcome("f", "fail"),
        outcome("canary", "fail", canary=True),
        outcome("cal", "fail", calibration=True),
        outcome("rev", "fail", reviewed=True),
    ]
    verdict = PassRate(over="finished", threshold=0.9, tolerance=0.0)(outcomes)
    assert verdict.score.score == 0.9
    meta = verdict.score.metadata
    assert (meta["considered"], meta["canary_excluded"]) == (10, 1)
    assert (meta["calibration_excluded"], meta["reviewed_excluded"]) == (1, 1)
    assert verdict.reason == (
        "pass_rate 0.900000 = 9/10 (10 counted, 0 suspended, 1 canary, "
        "1 calibration, 1 reviewed)"
    )


def test_every_case_left_out_is_an_error_not_a_perfect_score() -> None:
    verdict = PassRate(over="finished", threshold=0.9, tolerance=0.0)(
        [CaseOutcome(case_id="s", label=None, verdict=None)]
    )
    assert verdict.status == "error"
    assert verdict.score.score is None


def test_by_group_puts_each_group_beside_the_whole_run() -> None:
    cases = [
        Case(id="a1", vars={"say": "done"}, group="orders"),
        Case(id="a2", vars={"say": "not yet"}, group="orders"),
        Case(id="b1", vars={"say": "done"}, group="refunds"),
    ]
    run = execute(
        suite(cases, threshold=0.5, by_group=True),
        lambda case: Response(output=str(case.vars["say"])),
        created_at=CREATED,
    )
    assert {v.score.name: v.score.score for v in run.aggregate} == {
        "pass_rate": pytest.approx(2 / 3, abs=1e-6),  # pyright: ignore[reportUnknownMemberType]
        "pass_rate[group=orders]": 0.5,
        "pass_rate[group=refunds]": 1.0,
    }
    assert rate(run).score.metadata["considered"] == 3


def test_a_suite_that_grew_is_not_a_movement() -> None:
    """Measured over 12 cases here and 10 in the reference: not a movement,
    and nothing got worse. (ADR 0012 §3, A30) *From 1.7* compared on the ten
    cases both runs judged, where the rate did not move. (ADR 0078)"""
    reference = ran(10, 0, threshold=0.8)
    grown = ran(10, 2, created_at="2026-01-02T00:00:00+00:00", threshold=0.8)
    comparison = compare(grown, reference)
    [delta] = [d for d in comparison.deltas if d.assertion == "pass_rate"]
    assert delta.denominator_moved is True
    # The arithmetic's direction is kept on the row, and counted nowhere.
    assert comparison.counts.get("regressed", 0) == 0
    assert delta.outcome == "unchanged"
    assert delta.common is not None
    assert (delta.common.cases, delta.common.score_before, delta.common.score_now) == (
        10,
        1.0,
        1.0,
    )
    assert "(whole runs: 1.000000 over 10 -> 0.833333 over 12)" in delta.reason


def test_the_json_carries_it_as_an_aggregate() -> None:
    document = run_document(ran(9, 1), Disclosure())
    text = json.dumps(document)
    assert '"pass_rate"' in text
    assert '"score": 0.9' in text


def test_the_report_names_it_in_both_locales() -> None:
    reference = ran(9, 1)
    run = ran(9, 0, errored=1, created_at="2026-01-02T00:00:00+00:00")
    comparison = compare(run, reference)
    said_in: dict[Locale, str] = {
        "en": "1 could not be judged and counts as not passed.",
        "it": "1 non giudicabile, contato come non passato.",
    }
    for locale, said in said_in.items():
        page = render_html(comparison, run, reference, locale=locale, declared=None)
        assert said in page, locale


def test_a_toml_suite_declares_it_by_its_token(tmp_path: Path) -> None:
    """`type = "pass_rate"`, with cases that carry no label."""
    (tmp_path / "cases.json").write_text(
        json.dumps([{"id": "a"}, {"id": "b"}]), encoding="utf-8"
    )
    (tmp_path / "suite.toml").write_text(
        """
[suite]
tenant = "acme"
environment = "test"
name = "agent"
cases = "cases.json"

[target]
type = "http"
url = "http://127.0.0.1:9/answer"
output_path = "answer"

  [target.body]
  question = "case.id"

[[assertions]]
type = "contains"
needle = "done"
name = "finished"

[[assertions]]
type = "pass_rate"
over = "finished"
threshold = "9/10"
tolerance = 0.0
by_group = true
""",
        encoding="utf-8",
    )
    loaded, _ = load_toml_suite(tmp_path / "suite.toml")
    [declared] = loaded.run_assertions
    assert isinstance(declared, PassRate)
    assert declared.threshold == 0.9


def test_the_line_docs_api_quotes_is_the_one_printed() -> None:
    """`docs/api.md`, *A pass rate*: eight passing, one failing, one an
    error, and an eleventh suspended."""
    run = ran(
        8,
        1,
        errored=1,
        extra=[Case(id="s", vars={"say": "done"}, suspended="ticket 1")],
    )
    line = (
        "pass_rate 0.800000 = 8/10 (10 counted, 1 suspended, "
        "1 could not be judged and counts as not passed)"
    )
    assert rate(run).reason == line
    page = (Path(__file__).parents[1] / "docs" / "api.md").read_text(encoding="utf-8")
    assert line in page
