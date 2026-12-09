"""ADR 0078: an aggregate whose count moved, recounted on the cases both runs
judged.

The test plan of the record, one test or a few per line of it: a grown suite
gives the common figure and its control gives the same number; a case not
judged on one side is said as not judged, never as added; a grouped aggregate
counts its group alone; a check of the suite's own is said and not computed;
a reference written before schema 26 says it records no labels and exits as
before; the flip from `pass` to `fail` still exits 1, a regression on the
common cases exits 1 and an unchanged one exits 0; under projection the groups
are tokens and the labels and `over` are in clear; and each of the five
formulas gives its own number on the common cases, so a mutation of any one
of them is caught here (CONTRIBUTING.md, *A test is not believed until a
mutation makes it fail*).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, cast

from digline.core import (
    F1,
    Accuracy,
    AssertionDelta,
    Comparison,
    Contains,
    PassRate,
    Precision,
    Recall,
    Run,
    case_from_dict,
    case_to_dict,
    compare,
    project,
)
from digline.core.run import CaseProgress, run_to_json
from digline.report import headline
from digline.report.explain import explain_text, facts
from digline.report.render import check_line, summary_lines
from digline.report.text import Locale
from digline.run import Case, Response, Suite, Target, execute
from digline.wire import EXIT_OK, EXIT_WORSE, compare_json, exit_code, explain_json
from test_projection import Table

BEFORE = "2026-12-01T00:00:00+00:00"
NOW = "2026-12-09T00:00:00+00:00"

#: The cases whose answer fails the check. Every other answer passes.
type Failing = frozenset[str]


def suite(cases: Sequence[Case], *aggregates: object, needle: str = "ok") -> Suite:
    return Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains(needle=needle)],
        run_assertions=list(aggregates)  # pyright: ignore[reportArgumentType]
        or [Accuracy(over="contains", threshold=0.5, tolerance=0)],
        cases=list(cases),
    )


def answering(failing: Failing, raising: Failing = frozenset()) -> Target:
    def answer(case: Case) -> Response:
        if case.id in raising:
            raise RuntimeError("the endpoint fell over")
        return Response(output="no" if case.id in failing else "ok")

    return answer


def marked(*ids: str, label: str = "positive", group: str | None = None) -> list[Case]:
    return [Case(id=i, label=label, group=group) for i in ids]  # pyright: ignore[reportArgumentType]


def run_of(
    cases: Sequence[Case],
    failing: Failing = frozenset(),
    *aggregates: object,
    created_at: str = NOW,
    raising: Failing = frozenset(),
    needle: str = "ok",
) -> Run:
    return execute(
        suite(cases, *aggregates, needle=needle),
        answering(failing, raising),
        created_at=created_at,
    )


def aggregate_delta(comparison: Comparison, name: str) -> AssertionDelta:
    (delta,) = [
        d for d in comparison.deltas if d.scope == "run" and d.assertion == name
    ]
    return delta


def rows(document: Mapping[str, object], key: str) -> list[dict[str, Any]]:
    """A list of objects out of a `--json` document, typed for the reader."""
    return cast(list[dict[str, Any]], document[key])


def exit_of(run: Run, reference: Run) -> int:
    comparison = compare(run, reference)
    return exit_code(headline(comparison, run, reference, locale="en", declared=None))


def said(delta: AssertionDelta, locale: Locale = "en") -> str:
    return check_line(delta, locale=locale)


FOUR = marked("a", "b") + marked("c", "d", label="negative")
GROWN = [*FOUR, *marked("e", "f")]
REFERENCE = run_of(FOUR, created_at=BEFORE)


def isolated(failing: Failing) -> Run:
    """The grown run with its per-case check written `"k"` rather than `"ok"`:
    the same answers pass and fail as before, and the check's identity moves,
    so its per-case deltas read `new` and `missing` and no flip of a case
    exits 1. The aggregate still pairs, and is the only thing that can. The
    checks that read `missing` exit 2 of their own, so a test on this run
    holds *not 1* where it would hold *0*."""
    return run_of(GROWN, failing, needle="k")


# --------------------------------------------------------------------------- #
# A grown suite
# --------------------------------------------------------------------------- #


def test_a_grown_suite_is_compared_on_the_cases_both_runs_judged() -> None:
    """Four cases in the reference, all agreeing; six in the run, `a` and the
    two added failing. Accuracy over the whole runs is 1.0 over 4 against 0.5
    over 6; on the four both judged it is 1.0 against 0.75."""
    run = run_of(GROWN, frozenset({"a", "e", "f"}))
    delta = aggregate_delta(compare(run, REFERENCE), "accuracy")
    assert delta.denominator_moved
    assert delta.common is not None
    assert (delta.common.cases, delta.common.score_before, delta.common.score_now) == (
        4,
        1.0,
        0.75,
    )
    assert delta.outcome == "regressed"
    assert not delta.incomparable


def test_the_control_without_the_added_cases_gives_the_same_number() -> None:
    """The same run without the two added cases counts what the reference
    counted, so nothing is recounted, and its whole-run figure is the common
    figure above."""
    grown = aggregate_delta(
        compare(run_of(GROWN, frozenset({"a", "e", "f"})), REFERENCE), "accuracy"
    )
    same = aggregate_delta(
        compare(run_of(FOUR, frozenset({"a"})), REFERENCE), "accuracy"
    )
    assert grown.common is not None and same.common is None
    assert same.current is not None
    assert same.current.score.score == grown.common.score_now


def test_the_line_says_both_figures_and_the_causes() -> None:
    run = run_of(GROWN, frozenset({"a", "e", "f"}))
    comparison = compare(run, REFERENCE)
    (line,) = [
        line
        for line in summary_lines(comparison, run, REFERENCE, locale="en")
        if "accuracy" in line
    ]
    assert (
        "On the 4 cases both runs judged: 1.000000 → 0.750000 (whole runs: "
        "1.000000 over 4 → 0.500000 over 6)."
    ) in line
    assert (
        "Cases: 2 added, 0 removed, 0 not judged in this run, 0 not judged in "
        "the reference."
    ) in line
    reading = "\n".join(explain_text(facts(run, comparison), locale="en"))
    assert "accuracy, on the 4 cases both runs judged: 1.000000 → 0.750000" in reading
    assert "2 added, 0 removed" in reading
    italian = "\n".join(summary_lines(comparison, run, REFERENCE, locale="it"))
    assert "Sui 4 casi giudicati da entrambe le esecuzioni" in italian
    assert "2 aggiunti, 0 tolti" in italian


def test_the_wire_carries_common_and_the_outcome_decided_on_it() -> None:
    run = run_of(GROWN, frozenset({"a", "e", "f"}))
    comparison = compare(run, REFERENCE)
    document = compare_json(
        comparison,
        headline(comparison, run, REFERENCE, locale="en", declared=None),
        baseline=REFERENCE,
        full=True,
        run=run,
    )
    deltas = [d for d in rows(document, "deltas") if d["scope"] == "run"]
    (row,) = deltas
    assert row["outcome"] == "regressed"
    assert row["denominator_moved"] is True
    assert row["common"] == {"cases": 4, "score_now": 0.75, "score_before": 1.0}
    plain = compare_json(
        compare(REFERENCE, REFERENCE),
        headline(
            compare(REFERENCE, REFERENCE),
            REFERENCE,
            REFERENCE,
            locale="en",
            declared=None,
        ),
        baseline=REFERENCE,
        full=True,
    )
    assert all(d["common"] is None for d in rows(plain, "deltas"))
    reading = explain_json(
        facts(run, comparison),
        reading="compare",
        exit_code=EXIT_WORSE,
        run=run,
        baseline=REFERENCE,
    )
    (check,) = [
        f
        for f in rows(reading, "facts")
        if f.get("about") == "check" and f.get("assertion") == "accuracy"
    ]
    assert check["common"] == {"cases": 4, "score_now": 0.75, "score_before": 1.0}


# --------------------------------------------------------------------------- #
# Not judged is said as not judged
# --------------------------------------------------------------------------- #


def test_a_case_not_judged_is_said_as_not_judged_and_never_as_added() -> None:
    """The same four cases, `b`'s target raising in the run: the count moves
    by a case not judged, and the common cases are the three left."""
    run = run_of(FOUR, raising=frozenset({"b"}))
    delta = aggregate_delta(compare(run, REFERENCE), "accuracy")
    assert delta.causes is not None
    assert (
        delta.causes.added,
        delta.causes.removed,
        delta.causes.errored_now,
        delta.causes.errored_before,
    ) == (0, 0, 1, 0)
    assert delta.common is not None and delta.common.cases == 3
    assert delta.outcome == "unchanged"
    assert "0 added, 0 removed, 1 not judged in this run" in said(delta)


# --------------------------------------------------------------------------- #
# A grouped aggregate
# --------------------------------------------------------------------------- #


def test_a_grouped_aggregate_counts_its_group_alone() -> None:
    """Groups `x` and `y`, two cases each, a third added to `y`. Both `x`
    cases fail in the run, and `y1`. Over `y`'s two common cases accuracy is
    0.5; over all four it would be 0.25, which is what the whole run's figure
    reads on its common cases."""
    grouped = Accuracy(over="contains", threshold=0.1, tolerance=0, by_group=True)
    before_cases = [*marked("x1", "x2", group="x"), *marked("y1", "y2", group="y")]
    after_cases = [*before_cases, *marked("y3", group="y")]
    reference = run_of(before_cases, frozenset(), grouped, created_at=BEFORE)
    run = run_of(after_cases, frozenset({"x1", "x2", "y1"}), grouped)
    comparison = compare(run, reference)
    y = aggregate_delta(comparison, "accuracy[group=y]")
    assert y.common is not None
    assert (y.common.cases, y.common.score_now) == (2, 0.5)
    assert y.causes is not None and y.causes.added == 1
    whole = aggregate_delta(comparison, "accuracy")
    assert whole.common is not None
    assert (whole.common.cases, whole.common.score_now) == (4, 0.25)
    # `x` counted the same two cases on both sides, so nothing is recounted.
    x = aggregate_delta(comparison, "accuracy[group=x]")
    assert x.common is None and x.causes is None


# --------------------------------------------------------------------------- #
# A check of the suite's own, and a reference before 26
# --------------------------------------------------------------------------- #


@dataclass(frozen=True, slots=True)
class OwnAccuracy(Accuracy):
    """The suite's own aggregate: its class is not one digline ships, so its
    verdict records no `check_type` and nothing recounts it."""

    name: str = "own_accuracy"


def test_a_check_of_the_suites_own_is_said_and_not_computed() -> None:
    own = OwnAccuracy(over="contains", threshold=0.5, tolerance=0)
    reference = run_of(FOUR, frozenset(), own, created_at=BEFORE)
    run = run_of(GROWN, frozenset({"a", "e", "f"}), own, needle="k")
    delta = aggregate_delta(compare(run, reference), "own_accuracy")
    assert delta.common is None
    assert delta.uncounted == "own"
    assert delta.outcome == "not_compared"
    assert "is said, not computed" in said(delta)
    assert exit_of(run, reference) != EXIT_WORSE


def written_before_26(run: Run) -> Run:
    """`run` as a document before schema 26 holds it: no label, no group and
    no `over`, which is what `migrate` leaves them, *not recorded*."""
    return replace(
        run,
        results=tuple(replace(c, label=None, group=None) for c in run.results),
        aggregate=tuple(replace(v, over=None) for v in run.aggregate),
    )


def test_a_reference_before_26_records_no_labels_and_exits_as_before() -> None:
    reference = written_before_26(REFERENCE)
    run = isolated(frozenset({"a", "e", "f"}))
    delta = aggregate_delta(compare(run, reference), "accuracy")
    assert delta.common is None
    assert delta.uncounted == "unlabelled_reference"
    assert delta.outcome == "not_compared"
    assert delta.incomparable
    assert "The reference records no labels" in said(delta)
    # Today's exit: a moved count compared nothing, and does not exit 1.
    assert exit_of(run, reference) != EXIT_WORSE
    # With the labels recorded, the same pair exits 1 on the common cases.
    assert exit_of(run, REFERENCE) == EXIT_WORSE


# --------------------------------------------------------------------------- #
# Exit codes
# --------------------------------------------------------------------------- #


def test_a_regression_on_the_common_cases_exits_1() -> None:
    run = isolated(frozenset({"a", "e", "f"}))
    comparison = compare(run, REFERENCE)
    assert [d.assertion for d in comparison.regressed] == ["accuracy"]
    assert exit_of(run, REFERENCE) == EXIT_WORSE


def test_unchanged_on_the_common_cases_exits_0() -> None:
    """The four agree on both sides; the two added cases fail, which takes the
    whole run to 0.666667 over 6, above the bar of 0.5."""
    run = run_of(GROWN, frozenset({"e", "f"}))
    delta = aggregate_delta(compare(run, REFERENCE), "accuracy")
    assert delta.outcome == "unchanged"
    assert delta.common is not None and delta.common.score_now == 1.0
    assert exit_of(run, REFERENCE) == EXIT_OK


def test_a_flip_from_pass_to_fail_still_exits_1_and_says_both_figures() -> None:
    """A bar of 0.8: the whole run reads 0.666667 and fails where the reference
    passed, while the common cases did not move. The flip keeps its rule."""
    bar = Accuracy(over="contains", threshold=0.8, tolerance=0)
    reference = run_of(FOUR, frozenset(), bar, created_at=BEFORE)
    run = run_of(GROWN, frozenset({"e", "f"}), bar)
    comparison = compare(run, reference)
    delta = aggregate_delta(comparison, "accuracy")
    assert delta.outcome == "regressed"
    assert delta.common is not None and delta.common.score_now == 1.0
    assert exit_of(run, reference) == EXIT_WORSE
    (line,) = [
        line
        for line in summary_lines(comparison, run, reference, locale="en")
        if "accuracy" in line
    ]
    assert "Went from passing to failing" in line
    assert "On the 4 cases both runs judged: 1.000000 → 1.000000" in line


# --------------------------------------------------------------------------- #
# The documents: run, journal, projection
# --------------------------------------------------------------------------- #


def test_the_driver_records_the_marks_before_the_journal_has_the_case() -> None:
    handed: list[CaseProgress] = []
    cases = [*marked("a", group="x"), *marked("c", label="negative")]
    execute(suite(cases), answering(frozenset()), created_at=NOW, on_case=handed.append)
    assert [(p.result.label, p.result.group) for p in handed] == [
        ("positive", "x"),
        ("negative", None),
    ]
    written = case_to_dict(handed[0].result, redacted=False)
    assert (written["label"], written["group"]) == ("positive", "x")
    assert "group" not in case_to_dict(handed[1].result, redacted=False)
    assert case_from_dict(written, redacted=False) == handed[0].result


def test_under_projection_groups_are_tokens_and_labels_and_over_are_in_clear() -> None:
    run = replace(run_of([*marked("a", group="rossi-accounts")]), promoted_at=NOW)
    table = Table()
    document = json.loads(run_to_json(project(run, table)))
    (case,) = document["results"]
    assert case["label"] == "positive"
    assert case["group"] == table.token("group", "rossi-accounts")
    (aggregate,) = document["aggregate"]
    assert aggregate["over"] == run.aggregate[0].over
    assert aggregate["over"] == run.results[0].verdicts[0].assertion_id


# --------------------------------------------------------------------------- #
# The five formulas, each on the common cases
# --------------------------------------------------------------------------- #

#: Seven cases both runs judge: four marked positive, three negative. In the
#: run `p4`, `n1` and `n2` fail, so TP 3, FN 1, FP 2, TN 1; in the reference
#: every case agrees. An eighth case, added to the run, moves every count.
SEVEN = marked("p1", "p2", "p3", "p4") + marked("n1", "n2", "n3", label="negative")
FIVE = (
    Precision(over="contains", threshold=0.1, tolerance=0),
    Recall(over="contains", threshold=0.1, tolerance=0),
    Accuracy(over="contains", threshold=0.1, tolerance=0),
    F1(over="contains", threshold=0.1, tolerance=0),
    PassRate(over="contains", threshold=0.1, tolerance=0),
)


def test_each_of_the_five_formulas_gives_its_own_number_on_the_common_cases() -> None:
    """precision 3/5, recall 3/4, accuracy 4/7, f1 6/9 and pass rate 4/7, each
    over the seven common cases and never over the eight the run holds.
    Mutating any formula in `digline.core.aggregate` turns its row red."""
    reference = run_of(SEVEN, frozenset(), *FIVE, created_at=BEFORE)
    run = run_of([*SEVEN, *marked("extra")], frozenset({"p4", "n1", "n2"}), *FIVE)
    comparison = compare(run, reference)
    recounted = {
        name: aggregate_delta(comparison, name).common
        for name in ("precision", "recall", "accuracy", "f1", "pass_rate")
    }
    assert {
        name: None if common is None else (common.cases, common.score_now)
        for name, common in recounted.items()
    } == {
        "precision": (7, 0.6),
        "recall": (7, 0.75),
        "accuracy": (7, 0.571429),
        "f1": (7, 0.666667),
        "pass_rate": (7, 0.571429),
    }
    assert all(
        common is not None and common.score_before == 1.0
        for common in recounted.values()
    )
