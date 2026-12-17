"""ADR 0090: what a check's noise floor says about its own false alarms.

Two readings per check, read from the reference's samples and the rule in
force — the rate at which an unchanged check is reported worse past its floor,
one tail of a t with K−1 degrees of freedom, and the smallest drop the check
reports — and, for the run, the expected count: the sum of the rates. Where a
sampled check has no floor, the reading says why and states nothing.

The runs here are real: `execute` drives a suite whose target answers with a
score drawn from a declared normal noise, seeded, and a check of the suite's
own reads it back. Nothing calls a model.
"""

from __future__ import annotations

import json
import math
import random
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from itertools import product
from pathlib import Path
from statistics import stdev
from typing import ClassVar

import pytest
from tests._helpers import cli

from digline.core import (
    AssertionBase,
    CalibrationBand,
    CheckKind,
    Comparison,
    EvaluatorInputs,
    Reviewed,
    Run,
    Verdict,
    compare,
)
from digline.core.compare import (
    AssertionDelta,
    ExpectedFalseWorse,
    FalseWorse,
    RunNoise,
)
from digline.core.signed_ranks import EXACT_CASES, FEWEST_CASES, leans_above
from digline.core.student import upper_tail
from digline.core.types import at_precision
from digline.report import render_html
from digline.report.explain import facts
from digline.report.pages import compare_page
from digline.report.render import (
    expected_false_worse_sentence,
    false_alarm_lines,
    false_worse_sentence,
)
from digline.report.text import Locale
from digline.run import Case, Response, Suite, Target, execute
from digline.wire import explain_json
from digline.wire.compare import delta_json, expected_false_worse_json

CREATED = "2026-01-01T00:00:00+00:00"
LATER = "2026-01-02T00:00:00+00:00"


# --------------------------------------------------------------------------- #
# The tail of the t, against the tables
# --------------------------------------------------------------------------- #

#: One-sided critical values of Student's t at 5% and at 2.5%, as printed in
#: the standard tables (three decimals), by degrees of freedom.
TABLE: dict[int, tuple[float, float]] = {
    1: (6.314, 12.706),
    2: (2.920, 4.303),
    3: (2.353, 3.182),
    4: (2.132, 2.776),
    5: (2.015, 2.571),
    9: (1.833, 2.262),
    10: (1.812, 2.228),
    29: (1.699, 2.045),
}


@pytest.mark.parametrize("df", sorted(TABLE))
def test_the_tail_meets_the_tabulated_critical_values(df: int) -> None:
    """A table rounds t to three decimals, so the tail at the printed value is
    the nominal level to within what that rounding moves it: 5e-4 is wider
    than any of these, and narrower than the gap between 5% and 2.5%."""
    at_five, at_two_and_a_half = TABLE[df]
    assert upper_tail(at_five, df) == pytest.approx(0.05, abs=5e-4)
    assert upper_tail(at_two_and_a_half, df) == pytest.approx(0.025, abs=5e-4)


def test_the_tail_meets_its_closed_forms() -> None:
    """At one degree of freedom the t is a Cauchy, `P(T > 1) = 1/4`; at two,
    `P(T > t) = (1 - t / sqrt(t^2 + 2)) / 2`. Both exact, on each parity."""
    assert upper_tail(1.0, 1) == pytest.approx(0.25, abs=1e-15)
    for t in (0.5, 1.0, 2.0, 4.0):
        assert upper_tail(t, 2) == pytest.approx(
            (1 - t / math.sqrt(t * t + 2)) / 2, abs=1e-15
        )


def test_the_tail_gives_adr_0050s_two_figures() -> None:
    """ADR 0050's correction of 2026-10-21: at K = 5 and a width of 2, about
    5.8% with the √2 and about 11.5% without it."""
    assert round(upper_tail(2.0, 4), 4) == 0.0581
    assert round(upper_tail(2.0 / math.sqrt(2), 4), 4) == 0.1151


def test_the_tail_is_symmetric_and_bounded() -> None:
    assert upper_tail(0.0, 7) == pytest.approx(0.5, abs=1e-15)
    assert upper_tail(-2.0, 4) == pytest.approx(1 - upper_tail(2.0, 4), abs=1e-15)
    assert upper_tail(math.inf, 3) == 0.0
    assert 0.0 <= upper_tail(1e6, 40) <= 1e-12


def test_the_tail_refuses_what_has_no_tail() -> None:
    with pytest.raises(ValueError, match="degree of freedom"):
        upper_tail(1.0, 0)
    with pytest.raises(ValueError, match="NaN"):
        upper_tail(math.nan, 3)


# --------------------------------------------------------------------------- #
# Real runs, at a declared noise
# --------------------------------------------------------------------------- #


@dataclass(frozen=True, slots=True)
class ReadsScore(AssertionBase):
    """A check of the suite's own: the target's output is a number, and that
    number is the score. What a judge that answers with a score does, without
    a judge."""

    name: str = "reads"
    KIND: ClassVar[CheckKind] = "judged"
    threshold: float = 0.5
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        return self._graded(float(str(inputs.output)), "read back")


def noisy(mean: float, sd: float, seed: int) -> Target:
    """A target whose answer is `mean` plus a normal noise of `sd`, clipped to
    [0, 1], seeded: the declared noise the readings are read against."""
    rng = random.Random(seed)

    def target(case: Case) -> Response:
        value = min(1.0, max(0.0, rng.gauss(mean, sd)))
        return Response(output=f"{value:.6f}", input=case.id)

    return target


def fixed(*values: float) -> Target:
    """A target that answers `values` in turn, round and round."""
    turn = iter(values * 1000)

    def target(case: Case) -> Response:
        return Response(output=f"{next(turn):.6f}", input=case.id)

    return target


def suite(
    *,
    samples: int = 5,
    width: float | None = 2.0,
    tolerance: float | None = None,
    threshold: float = 0.5,
    cases: int = 1,
) -> Suite:
    return Suite(
        tenant="acme",
        environment="dev",
        name="noisy",
        assertions=[
            ReadsScore(
                threshold=threshold, tolerance=tolerance, floor_standard_errors=width
            )
        ],
        cases=[Case(id=f"c{i}") for i in range(cases)],
        samples=samples,
        # The lowest agreement K samples can produce: a noisy check folds into
        # a score however its samples split, which is what is read here.
        min_agreement=f"1/{samples}",
    )


def pair(
    declared: Suite,
    reference: Target,
    now: Target | None = None,
) -> tuple[Comparison, Run, Run]:
    baseline = execute(declared, reference, created_at=CREATED)
    run = execute(declared, now or reference, created_at=LATER)
    return compare(run, baseline), run, baseline


def only(comparison: Comparison) -> AssertionDelta:
    (delta,) = comparison.deltas
    return delta


def reading(comparison: Comparison) -> FalseWorse:
    found = only(comparison).false_worse
    assert found is not None
    return found


def test_the_rate_is_the_tail_at_the_width_with_k_minus_one_degrees() -> None:
    comparison, _, baseline = pair(suite(samples=5, width=2.0), noisy(0.8, 0.05, 1))
    found = reading(comparison)
    (case,) = baseline.results
    judged = case.verdicts[0].score.samples
    assert len(judged) == 5
    assert found.degrees_of_freedom == 4
    assert found.rate == at_precision(upper_tail(2.0, 4))
    assert found.rate == pytest.approx(0.0581, abs=5e-5)
    assert found.absent is None
    assert not found.bound
    assert not found.replayed


@pytest.mark.parametrize(("samples", "width"), [(3, 2.0), (10, 3.0), (20, 1.5)])
def test_the_rate_follows_k_and_the_width(samples: int, width: float) -> None:
    comparison, _, _ = pair(
        suite(samples=samples, width=width), noisy(0.8, 0.05, samples)
    )
    assert reading(comparison).rate == at_precision(upper_tail(width, samples - 1))


def test_the_smallest_drop_is_the_floor_where_the_floor_is_wider() -> None:
    comparison, _, baseline = pair(
        suite(samples=5, width=2.0, tolerance=0.001), noisy(0.8, 0.05, 2)
    )
    found = reading(comparison)
    judged = baseline.results[0].verdicts[0].score.samples
    half = 2.0 * math.sqrt(2) * at_precision(stdev(judged)) / math.sqrt(5)
    assert found.smallest_drop == at_precision(half)
    assert found.drop_from == "floor"
    delta = only(comparison)
    assert delta.baseline is not None and delta.baseline.score.score is not None
    assert delta.noise_min is not None
    # The floor the comparison judged against reaches exactly that far down.
    assert found.smallest_drop == pytest.approx(
        delta.baseline.score.score - delta.noise_min, abs=2e-6
    )


def test_a_tolerance_wider_than_the_floor_makes_the_rate_a_bound() -> None:
    """Decision b: the upper bound alone, and the smallest drop is the
    tolerance."""
    comparison, _, _ = pair(
        suite(samples=5, width=2.0, tolerance=0.3), noisy(0.8, 0.05, 3)
    )
    found = reading(comparison)
    assert found.bound
    assert found.rate == at_precision(upper_tail(2.0, 4))
    assert found.smallest_drop == 0.3
    assert found.drop_from == "tolerance"


def test_a_tolerance_narrower_than_the_floor_leaves_the_rate_exact() -> None:
    comparison, _, _ = pair(
        suite(samples=5, width=2.0, tolerance=0.0), noisy(0.8, 0.05, 3)
    )
    assert not reading(comparison).bound


def test_a_threshold_nearer_than_the_smallest_drop_is_named() -> None:
    """The reference passes at about 0.8 and the threshold sits 0.01 under
    it: a drop of more than that flips, and is reported whatever its size."""
    comparison, _, baseline = pair(
        suite(samples=5, width=2.0, threshold=0.79), fixed(0.70, 0.80, 0.90, 0.80, 0.80)
    )
    found = reading(comparison)
    score = baseline.results[0].verdicts[0].score.score
    assert score is not None
    assert found.flips_at == at_precision(score - 0.79)
    assert found.smallest_drop is not None and found.flips_at is not None
    assert found.flips_at < found.smallest_drop


def test_a_threshold_farther_than_the_smallest_drop_is_not_named() -> None:
    comparison, _, _ = pair(
        suite(samples=5, width=2.0, threshold=0.1), fixed(0.70, 0.80, 0.90, 0.80, 0.80)
    )
    assert reading(comparison).flips_at is None


def test_a_failing_reference_names_no_threshold() -> None:
    comparison, _, _ = pair(
        suite(samples=5, width=2.0, threshold=0.95), fixed(0.70, 0.80, 0.90, 0.80, 0.80)
    )
    assert reading(comparison).flips_at is None


def test_a_reference_judged_again_over_stored_answers_says_the_rate_is_higher() -> None:
    declared = suite(samples=5, width=2.0)
    baseline = execute(declared, noisy(0.8, 0.05, 4), created_at=CREATED)
    run = execute(declared, noisy(0.8, 0.05, 5), created_at=LATER)
    replayed = replace(baseline, rejudged_from="2025-12-31T00:00:00+00:00_abc")
    assert reading(compare(run, replayed)).replayed
    assert not reading(compare(run, baseline)).replayed


# --------------------------------------------------------------------------- #
# Where there is nothing to say, the reading says so
# --------------------------------------------------------------------------- #


def test_a_check_that_declares_no_floor_says_so() -> None:
    comparison, _, _ = pair(suite(width=None), noisy(0.8, 0.05, 6))
    assert reading(comparison) == FalseWorse(absent="undeclared")
    declared, _, _ = pair(suite(width=2.0), noisy(0.8, 0.05, 6))
    assert reading(declared).absent is None


def test_fewer_than_two_judged_samples_says_so() -> None:
    """Two samples asked, one of them unjudged: a standard deviation needs two."""
    declared = suite(samples=2, width=2.0)
    baseline = execute(declared, noisy(0.8, 0.05, 7), created_at=CREATED)
    (case,) = baseline.results
    verdict = case.verdicts[0]
    one = replace(
        verdict,
        score=replace(
            verdict.score,
            samples=verdict.score.samples[:1],
            sample_min=verdict.score.samples[0],
            sample_max=verdict.score.samples[0],
            score=verdict.score.samples[0],
        ),
    )
    thinned = replace(baseline, results=(replace(case, verdicts=(one,)),))
    run = execute(declared, noisy(0.8, 0.05, 8), created_at=LATER)
    assert reading(compare(run, thinned)) == FalseWorse(absent="fewer_than_two")
    assert reading(compare(run, baseline)).absent is None


def test_a_binary_check_says_so() -> None:
    comparison, _, _ = pair(suite(width=2.0), fixed(1.0, 0.0, 1.0, 1.0, 0.0))
    assert reading(comparison) == FalseWorse(absent="binary")
    control, _, _ = pair(suite(width=2.0), fixed(1.0, 0.5, 1.0, 1.0, 0.0))
    assert reading(control).absent is None


def test_tied_samples_say_so() -> None:
    comparison, _, _ = pair(suite(width=2.0), fixed(0.7))
    assert reading(comparison) == FalseWorse(absent="tied")
    control, _, _ = pair(suite(width=2.0), fixed(0.7, 0.71))
    assert reading(control).absent is None


def test_an_unsampled_check_carries_no_reading() -> None:
    comparison, _, _ = pair(suite(samples=1, width=2.0), noisy(0.8, 0.05, 9))
    assert only(comparison).false_worse is None


# --------------------------------------------------------------------------- #
# The run: the expected count is the sum of the rates shown
# --------------------------------------------------------------------------- #


def test_the_expected_count_is_the_sum_of_the_rates_shown() -> None:
    """Twelve cases, each a check with a floor, at mixed noise: the count the
    run states is the sum of the twelve rates each row states, and the lines a
    person reads say the same numbers."""
    comparison, _, _ = pair(suite(samples=5, width=2.0, cases=12), noisy(0.7, 0.08, 10))
    rates = [d.false_worse.rate for d in comparison.deltas if d.false_worse is not None]
    assert len(rates) == 12
    assert all(rate is not None for rate in rates)
    expected = comparison.expected_false_worse
    assert expected.of == 12
    assert expected.count == at_precision(
        sum(rate for rate in rates if rate is not None)
    )


def test_the_expected_count_on_the_wire_is_the_sum_of_the_rows() -> None:
    comparison, run, baseline = pair(
        suite(samples=5, width=2.0, cases=7), noisy(0.6, 0.1, 11)
    )
    rows = [delta_json(d) for d in comparison.deltas]
    shown = sum(float(row["noise_false_worse"]) for row in rows)  # type: ignore[arg-type]
    expected = comparison.expected_false_worse
    assert expected.count == at_precision(shown)
    del run, baseline


def test_checks_with_no_floor_are_left_out_of_the_count() -> None:
    declared = Suite(
        tenant="acme",
        environment="dev",
        name="noisy",
        assertions=[
            ReadsScore(name="floored", floor_standard_errors=2.0),
            ReadsScore(name="bare"),
        ],
        cases=[Case(id="c0"), Case(id="c1")],
        samples=5,
        min_agreement=0.2,
    )
    comparison, _, _ = pair(declared, noisy(0.8, 0.05, 12))
    expected = comparison.expected_false_worse
    assert expected.of == 2
    assert expected.count == at_precision(2 * at_precision(upper_tail(2.0, 4)))


def test_a_bound_among_the_rates_is_counted_as_one() -> None:
    comparison, _, _ = pair(
        suite(samples=5, width=2.0, tolerance=0.5, cases=3), noisy(0.8, 0.05, 13)
    )
    assert comparison.expected_false_worse.bounded == 3


# --------------------------------------------------------------------------- #
# The sentences: never a guarantee, in both languages
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("locale", ["en", "it"])
def test_the_rate_is_said_as_a_rough_expectation_for_one_check(locale: Locale) -> None:
    said = false_worse_sentence(
        FalseWorse(
            rate=0.0581,
            degrees_of_freedom=4,
            smallest_drop=0.031,
            drop_from="floor",
        ),
        locale=locale,
    )
    words = {
        "en": (
            "about 6 times in 100",
            "this check alone",
            "about half the time",
            "pass to fail",
        ),
        "it": (
            "circa 6 volte su 100",
            "questo controllo da solo",
            "circa metà delle volte",
            "da superato a fallito",
        ),
    }[locale]
    for word in words:
        assert word in said
    for promise in ("guarantee", "garanti", "always", "sempre", "never", "mai "):
        assert promise not in said.lower()


@pytest.mark.parametrize("locale", ["en", "it"])
def test_each_qualifier_is_said_where_it_holds(locale: Locale) -> None:
    plain = false_worse_sentence(
        FalseWorse(
            rate=0.0581, degrees_of_freedom=4, smallest_drop=0.03, drop_from="floor"
        ),
        locale=locale,
    )
    bound = false_worse_sentence(
        FalseWorse(
            rate=0.0581,
            degrees_of_freedom=4,
            bound=True,
            smallest_drop=0.3,
            drop_from="tolerance",
        ),
        locale=locale,
    )
    replayed = false_worse_sentence(
        FalseWorse(
            rate=0.0581,
            degrees_of_freedom=4,
            replayed=True,
            smallest_drop=0.03,
            drop_from="floor",
        ),
        locale=locale,
    )
    flips = false_worse_sentence(
        FalseWorse(
            rate=0.0581,
            degrees_of_freedom=4,
            smallest_drop=0.03,
            drop_from="floor",
            flips_at=0.01,
        ),
        locale=locale,
    )
    at_most = {"en": "at most", "it": "al massimo"}[locale]
    higher = {"en": "higher than this", "it": "più alto"}[locale]
    threshold = {"en": "below its threshold", "it": "sotto la sua soglia"}[locale]
    assert at_most not in plain and at_most in bound
    assert higher not in plain and higher in replayed
    assert threshold not in plain and threshold in flips


@pytest.mark.parametrize("locale", ["en", "it"])
@pytest.mark.parametrize("absent", ["undeclared", "fewer_than_two", "binary", "tied"])
def test_nothing_to_say_is_said(locale: Locale, absent: str) -> None:
    said = false_worse_sentence(FalseWorse(absent=absent), locale=locale)  # type: ignore[arg-type]
    assert {"en": "No false-alarm rate", "it": "non si dice un tasso"}[locale] in said


@pytest.mark.parametrize("locale", ["en", "it"])
def test_the_run_is_said_as_a_count_and_never_as_a_chance(locale: Locale) -> None:
    said = expected_false_worse_sentence(
        ExpectedFalseWorse(count=1.162, of=20), locale=locale
    )
    assert "1.2" in said and "20" in said
    for chance in ("at least one", "almeno uno", "probab"):
        assert chance not in said.lower()
    none = expected_false_worse_sentence(ExpectedFalseWorse(), locale=locale)
    assert {"en": "No check", "it": "Nessun controllo"}[locale] in none


def test_the_report_and_the_lines_say_the_count_and_each_check() -> None:
    comparison, run, baseline = pair(
        suite(samples=5, width=2.0, cases=3), noisy(0.8, 0.05, 14)
    )
    lines = false_alarm_lines(comparison, locale="en")
    assert len(lines) == 4
    assert lines[0].startswith(
        "In a run where nothing changed, expect about 0.17 of the 3"
    )
    html = render_html(comparison, run, baseline, locale="en", declared=None)
    assert 'class="false-alarms"' in html
    assert "How often these checks raise a false alarm" in html


def test_a_comparison_with_nothing_sampled_reads_as_it_always_did() -> None:
    comparison, run, baseline = pair(suite(samples=1, width=2.0), noisy(0.8, 0.05, 15))
    assert false_alarm_lines(comparison, locale="en") == []
    html = render_html(comparison, run, baseline, locale="en", declared=None)
    assert "false-alarms" not in html


def test_the_wire_row_carries_the_reading() -> None:
    comparison, _, _ = pair(
        suite(samples=5, width=2.0, tolerance=0.5), noisy(0.8, 0.05, 16)
    )
    row = delta_json(only(comparison))
    assert row["noise_false_worse"] == at_precision(upper_tail(2.0, 4))
    assert row["noise_degrees_of_freedom"] == 4
    assert row["noise_false_worse_bound"] is True
    assert row["noise_replayed"] is False
    assert row["smallest_reported_drop"] == 0.5
    assert row["smallest_reported_drop_from"] == "tolerance"
    assert row["false_worse_reason"] is None
    json.dumps(row)


# --------------------------------------------------------------------------- #
# The other surfaces: explain, the view's comparison page, the command
# --------------------------------------------------------------------------- #


def test_explain_json_carries_the_reading_per_check_and_the_count() -> None:
    comparison, run, _ = pair(
        suite(samples=5, width=2.0, cases=2), noisy(0.8, 0.05, 17)
    )
    reading = facts(run, comparison)
    shown = explain_json(
        reading,
        reading="comparison",
        exit_code=0,
        expected_false_worse=comparison.expected_false_worse,
    )
    # Read back through `json` as a program would, which also types it `Any`.
    document = json.loads(json.dumps(shown))
    checks = [f for f in document["facts"] if f.get("about") == "check"]
    rates = [check["noise_false_worse"] for check in checks]
    assert rates == [at_precision(upper_tail(2.0, 4))] * 2
    assert shown["expected_false_worse"] == {
        "count": comparison.expected_false_worse.count,
        "of": 2,
        "bounded": 0,
        "replayed": False,
        "run_noise": {
            "state": "not_assessable",
            "reason": "too_few_cases",
            "cases": 2,
            "varied_only_in_run": 0,
            "varied_only_in_reference": 0,
            "unequal_samples": 0,
        },
    }
    alone = explain_json(facts(run), reading="run", exit_code=0)
    assert alone["expected_false_worse"] is None


# --------------------------------------------------------------------------- #
# The run's noise against the reference's, and no reading about the judge.
# (ADR 0090 §4, as amended 2026-12-17)
# --------------------------------------------------------------------------- #

QUIET = (0.80, 0.81, 0.79, 0.80, 0.80)
LOUD = (0.70, 0.90, 0.75, 0.85, 0.80)


@pytest.mark.parametrize("count", range(FEWEST_CASES, 13))
def test_the_signed_ranks_hold_five_percent_exactly(count: int) -> None:
    """Over every way of signing the sizes, which is every run as likely as the
    others where the two sides are equally noisy: at most 5% lean above, ties
    or none. And not a rule that never speaks: all above is always seen."""
    for sizes in (
        [float(i + 1) for i in range(count)],
        [float(i // 2 + 1) for i in range(count)],
        [1.0] * count,
    ):
        leaning = sum(
            leans_above([s * g for s, g in zip(sizes, signs, strict=True)]) is True
            for signs in product((1, -1), repeat=count)
        )
        assert 0 < leaning <= 0.05 * 2**count
        assert leans_above(sizes) is True
        assert leans_above([-size for size in sizes]) is False


def test_the_signed_ranks_meet_the_tabulated_critical_values() -> None:
    """The one-sided 5% critical values of the rank sum on the losing side, as
    printed in the standard tables of Wilcoxon's signed-rank test: at 10 cases
    a sum of 10 is significant and 11 is not; at 20, 60 and 61."""
    for count, critical in ((10, 10), (20, 60)):
        for lost, significant in ((critical, True), (critical + 1, False)):
            left, below = lost, set[int]()
            for rank in range(count, 0, -1):
                if rank <= left:
                    below.add(rank)
                    left -= rank
            assert left == 0
            values = [float(-r if r in below else r) for r in range(1, count + 1)]
            assert leans_above(values) is significant


def test_equal_sizes_share_the_mean_of_their_ranks() -> None:
    """By hand. Seven sizes ranked 2, 2, 2, 4, 6, 6, 6: the 4 is lost, and 8 of
    the 128 signings lose 4 or less, 6.25%. Eight ranked 1, 3, 3, 3, 5, 6.5,
    6.5, 8: the 5 is lost, and 9 of 256 lose 5 or less, 3.5%. Ties given their
    last rank would speak in the first, and their first rank would be silent in
    the third, where 1, 1, 3, 3, 5, 5, 7, 7 is not what was ranked."""
    assert leans_above([1.0, 1.0, 1.0, -2.0, 3.0, 3.0, 3.0]) is False
    assert leans_above([1.0, 2.0, 2.0, 2.0, -3.0, 4.0, 4.0, 5.0]) is True
    assert leans_above([1.0, 1.0, 2.0, 2.0, -3.0, 3.0, 4.0, 4.0]) is True


def test_a_zero_leaves_the_test_and_four_cases_say_nothing() -> None:
    assert leans_above([1.0, 2.0, 3.0, 4.0]) is None
    assert leans_above([1.0, 2.0, 3.0, 4.0, 0.0]) is None
    assert leans_above([1.0, 2.0, 3.0, 4.0, 0.0, 5.0]) is True


def test_past_the_exact_count_the_approximation_agrees_with_it() -> None:
    """The last count done exactly and the first approximated, on the same
    shape of values: neither speaks at an even split, both at three in four."""
    for count in (EXACT_CASES, EXACT_CASES + 4):
        even = [float(i + 1) * (1 if i % 2 else -1) for i in range(count)]
        most = [float(i + 1) * (-1 if i % 4 == 0 else 1) for i in range(count)]
        assert leans_above(even) is False
        assert leans_above(most) is True


def by_turns(*cases: Sequence[float]) -> Target:
    """A target that answers each case with its own samples, in turn."""
    left = {f"c{i}": iter(values) for i, values in enumerate(cases)}

    def target(case: Case) -> Response:
        return Response(output=f"{next(left[case.id]):.6f}", input=case.id)

    return target


def run_noise(
    reference: Sequence[Sequence[float]], now: Sequence[Sequence[float]]
) -> tuple[RunNoise, Comparison]:
    declared = suite(cases=len(reference), samples=len(reference[0]))
    comparison, _, _ = pair(declared, by_turns(*reference), by_turns(*now))
    return comparison.expected_false_worse.noise, comparison


NOISIER = {
    "en": "samples varied more than the reference's, read over",
    "it": "hanno variato più di quelli del riferimento, letti su",
}


@pytest.mark.parametrize("locale", ["en", "it"])
def test_a_noisier_run_is_said_once_for_the_run(locale: Locale) -> None:
    found, comparison = run_noise([QUIET] * 5, [LOUD] * 5)
    assert found == RunNoise(state="noisier", reason=None, cases=5)
    expected = comparison.expected_false_worse
    said = expected_false_worse_sentence(expected, locale=locale)
    assert NOISIER[locale] in said
    lines = false_alarm_lines(comparison, locale=locale)
    assert sum(NOISIER[locale] in line for line in lines) == 1
    # Each check keeps its two numbers, and the rate reads the reference alone.
    each = comparison.deltas[0].false_worse
    assert each is not None
    assert each.rate == at_precision(upper_tail(2.0, 4))
    text = false_worse_sentence(each, locale=locale)
    assert f"{stdev(QUIET):.6f}" in text and f"{stdev(LOUD):.6f}" in text
    # The control: the two sides the other way round, and nothing is said.
    found, comparison = run_noise([LOUD] * 5, [QUIET] * 5)
    assert found == RunNoise(state="not_detected", reason=None, cases=5)
    expected = comparison.expected_false_worse
    assert expected_false_worse_sentence(expected, locale=locale) == (
        expected_false_worse_sentence(
            replace(expected, noise=RunNoise(state="not_detected", reason=None)),
            locale=locale,
        )
    )
    assert NOISIER[locale] not in expected_false_worse_sentence(expected, locale=locale)


def test_four_cases_are_not_enough_and_the_report_says_so() -> None:
    found, comparison = run_noise([QUIET] * 4, [LOUD] * 4)
    assert found == RunNoise(cases=4)
    assert (found.state, found.reason) == ("not_assessable", "too_few_cases")
    said = false_alarm_lines(comparison, locale="en")[0]
    assert "not enough cases" in said and "4 could be read, and it takes 5" in said


def test_a_case_that_moved_by_exactly_nothing_is_not_counted() -> None:
    found, _ = run_noise([QUIET] * 6, [LOUD] * 5 + [QUIET])
    assert (found.state, found.cases) == ("noisier", 5)
    found, _ = run_noise([QUIET] * 5, [LOUD] * 4 + [QUIET])
    assert (found.reason, found.cases) == ("too_few_cases", 4)


def test_the_checks_of_one_case_make_one_number() -> None:
    """Five checks on one case are one case: not five pieces of evidence. And
    two checks of a case that moved opposite ways cancel out."""

    def twice(cases: int, checks: int) -> Suite:
        return replace(
            suite(cases=cases),
            assertions=[
                ReadsScore(name=f"r{i}", floor_standard_errors=2.0)
                for i in range(checks)
            ],
        )

    comparison, _, _ = pair(twice(1, 5), fixed(*QUIET), fixed(*LOUD))
    assert comparison.expected_false_worse.of == 5
    assert comparison.expected_false_worse.noise == RunNoise(cases=1)
    comparison, run, baseline = pair(twice(5, 2), fixed(*QUIET), fixed(*LOUD))
    assert comparison.expected_false_worse.noise.state == "noisier"

    def crossed(one: Run, other: Run) -> Run:
        """`one`, with its second check's verdict taken from `other`."""
        return replace(
            one,
            results=tuple(
                replace(a, verdicts=(a.verdicts[0], b.verdicts[1]))
                for a, b in zip(one.results, other.results, strict=True)
            ),
        )

    found = compare(crossed(run, baseline), crossed(baseline, run))
    assert found.expected_false_worse.noise == RunNoise(cases=0)


def shortened(side: Run, counts: dict[str, int]) -> Run:
    """`side`, each case named in `counts` keeping that many judged samples of
    its check: what an unjudged sample leaves behind."""

    def short(verdict: Verdict, count: int) -> Verdict:
        kept = verdict.score.samples[:count]
        score = replace(
            verdict.score, samples=kept, sample_min=min(kept), sample_max=max(kept)
        )
        return replace(verdict, score=score)

    return replace(
        side,
        results=tuple(
            replace(
                case,
                verdicts=tuple(short(v, counts[case.case_id]) for v in case.verdicts),
            )
            if case.case_id in counts
            else case
            for case in side.results
        ),
    )


@pytest.mark.parametrize("locale", ["en", "it"])
@pytest.mark.parametrize("fewer", ["run", "reference"])
def test_a_check_judged_a_different_number_of_times_leaves_alone(
    fewer: str, locale: Locale
) -> None:
    """That check goes, whichever side has fewer, and the others are still
    read: at six cases the sentence stays, at five it is four."""
    said = {"en": "number of times in both: 1.", "it": "volte nei due: 1."}[locale]
    for cases, state, reason in (
        (6, "noisier", None),
        (5, "not_assessable", "too_few_cases"),
    ):
        declared = suite(cases=cases)
        baseline = execute(declared, fixed(*QUIET), created_at=CREATED)
        run = execute(declared, fixed(*LOUD), created_at=LATER)
        if fewer == "run":
            run = shortened(run, {"c0": 4})
        else:
            baseline = shortened(baseline, {"c0": 4})
        comparison = compare(run, baseline)
        found = comparison.expected_false_worse.noise
        assert (found.state, found.reason) == (state, reason)
        assert (found.cases, found.unequal_samples) == (cases - 1, 1)
        line = false_alarm_lines(comparison, locale=locale)[0]
        assert said in line
        assert (NOISIER[locale] in line) is (state == "noisier")


def test_a_check_that_lost_as_many_on_both_sides_is_read() -> None:
    declared = suite(cases=5)
    baseline = execute(declared, fixed(*QUIET), created_at=CREATED)
    run = execute(declared, fixed(*LOUD), created_at=LATER)
    found = compare(
        shortened(run, {"c0": 4}), shortened(baseline, {"c0": 4})
    ).expected_false_worse.noise
    assert found == RunNoise(state="noisier", reason=None, cases=5)


def test_one_judged_sample_on_each_side_is_left_out_and_not_counted() -> None:
    """The counts agree, and one sample has no spread to read: the check goes
    without a word, and the comparison does not stop on it."""
    declared = suite(cases=6)
    baseline = execute(declared, fixed(*QUIET), created_at=CREATED)
    run = execute(declared, fixed(*LOUD), created_at=LATER)
    found = compare(
        shortened(run, {"c0": 1}), shortened(baseline, {"c0": 1})
    ).expected_false_worse.noise
    assert found == RunNoise(state="noisier", reason=None, cases=5)


def test_a_check_left_out_for_its_count_is_in_no_other_count() -> None:
    """Still in the reference and judged five times, moving in the run and
    judged four: more samples vary more often, so it says nothing of which
    side varied. Two samples against one is a different count too."""
    declared = suite(cases=2)
    baseline = execute(declared, by_turns(TIED, TIED), created_at=CREATED)
    run = execute(declared, by_turns(LOUD, LOUD), created_at=LATER)
    for counts in ({"c0": 4}, {"c0": 1}):
        found = compare(shortened(run, counts), baseline).expected_false_worse.noise
        assert found == RunNoise(only_in_run=1, unequal_samples=1)


TIED = (0.8, 0.8, 0.8, 0.8, 0.8)
BINARY = (1.0, 0.0, 1.0, 1.0, 0.0)


def test_a_check_still_on_one_side_is_counted_and_left_out() -> None:
    reference = [QUIET] * 5 + [TIED] * 3 + [LOUD] * 2
    now = [LOUD] * 5 + [QUIET] * 3 + [TIED] * 2
    found, comparison = run_noise(reference, now)
    assert found == RunNoise(
        state="noisier", reason=None, cases=5, only_in_run=3, only_in_reference=2
    )
    said = false_alarm_lines(comparison, locale="en")[0]
    assert "all equal in the reference: 3; the other way round: 2." in said
    assert "happens by chance" in said
    # Still on both sides is in neither count, and where both are zero nothing
    # is said of it.
    found, comparison = run_noise([TIED] * 2 + [QUIET], [TIED] * 2 + [LOUD])
    assert (found.only_in_run, found.only_in_reference) == (0, 0)
    assert "the other way round" not in false_alarm_lines(comparison, locale="en")[0]


@pytest.mark.parametrize("odd", [TIED, BINARY])
def test_a_check_leaves_for_what_either_side_shows(odd: Sequence[float]) -> None:
    """The symmetry the 5% rests on: a check with no readable spread on one
    side is out whichever side that is, so five cases fall to four."""
    for reference, now in (([odd], [LOUD]), ([QUIET], [odd])):
        found, _ = run_noise([QUIET] * 4 + reference, [LOUD] * 4 + now)
        assert (found.reason, found.cases) == ("too_few_cases", 4)


def test_the_two_sides_swapped_give_the_same_cases_the_other_way() -> None:
    """Swapping the run and the reference swaps the two counts and moves no
    case in or out."""
    rng = random.Random(1939)
    grid = [
        [[round(rng.randint(0, 4) / 4, 2) for _ in range(5)] for _ in range(30)]
        for _ in range(2)
    ]
    there, _ = run_noise(grid[0], grid[1])
    back, _ = run_noise(grid[1], grid[0])
    assert there.cases == back.cases > FEWEST_CASES
    assert (there.only_in_run, there.only_in_reference) == (
        back.only_in_reference,
        back.only_in_run,
    )


def test_a_check_with_no_declared_floor_is_not_read() -> None:
    declared = suite(width=None, cases=5)
    comparison, _, _ = pair(declared, fixed(*QUIET), fixed(*LOUD))
    assert comparison.expected_false_worse.noise == RunNoise()


@pytest.mark.parametrize("locale", ["en", "it"])
def test_where_no_check_has_a_floor_only_the_counts_are_said(locale: Locale) -> None:
    found, comparison = run_noise([TIED] * 2, [LOUD] * 2)
    assert (found.only_in_run, found.only_in_reference) == (2, 0)
    said = false_alarm_lines(comparison, locale=locale)[0]
    assert {"en": "No check in this", "it": "Nessun controllo"}[locale] in said
    assert {"en": "the reference: 2;", "it": "riferimento: 2;"}[locale] in said
    assert {"en": "not enough cases", "it": "abbastanza casi"}[locale] not in said


def test_the_runs_noise_is_one_key_on_the_wire() -> None:
    _, comparison = run_noise([QUIET] * 5, [LOUD] * 5)
    shown = expected_false_worse_json(comparison)
    assert shown["run_noise"] == {
        "state": "noisier",
        "reason": None,
        "cases": 5,
        "varied_only_in_run": 0,
        "varied_only_in_reference": 0,
        "unequal_samples": 0,
    }
    assert "noisier" not in shown


@pytest.mark.parametrize("kind", ["reviewed", "calibration"])
def test_a_row_about_the_judge_carries_no_reading(kind: str) -> None:
    """Absent, not zero: the rate is of being reported worse, and no count of
    what got worse reads these rows. The same runs with the case a subject
    carry it, which is the control."""
    comparison, run, baseline = pair(suite(), fixed(*QUIET), fixed(*LOUD))
    assert only(comparison).false_worse is not None
    checked = baseline.results[0].verdicts[0]
    mark = (
        {
            "reviewed": Reviewed(
                check="reads", assertion_id=checked.assertion_id, good=True
            )
        }
        if kind == "reviewed"
        else {
            "calibration": CalibrationBand(
                check="reads", assertion_id=checked.assertion_id, low=0.6, high=0.9
            )
        }
    )

    def about_the_judge(side: Run) -> Run:
        return replace(side, results=(replace(side.results[0], **mark),))  # type: ignore[arg-type]

    run, baseline = about_the_judge(run), about_the_judge(baseline)
    judged = compare(run, baseline)
    delta = only(judged)
    assert delta.instrument
    assert delta.false_worse is None
    shown = delta_json(delta)
    for key in (
        "noise_false_worse",
        "noise_degrees_of_freedom",
        "smallest_reported_drop",
        "false_worse_reason",
        "false_worse_reference_sd",
        "false_worse_run_sd",
    ):
        assert shown[key] is None, key
    assert judged.expected_false_worse == ExpectedFalseWorse()


def test_the_views_comparison_page_carries_the_section() -> None:
    _, run, baseline = pair(suite(samples=5, width=2.0), noisy(0.8, 0.05, 18))
    page = compare_page(
        run, baseline, locale="en", suite="noisy", declared=None, register=()
    )
    assert 'class="false-alarms"' in page
    assert "about 6 times in 100" in page
    _, unsampled, before = pair(suite(samples=1, width=2.0), noisy(0.8, 0.05, 18))
    plain = compare_page(
        unsampled, before, locale="en", suite="noisy", declared=None, register=()
    )
    assert "false-alarms" not in plain


SUITE_PY = """
import random

from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, Suite

RNG = random.Random(19)


def judge(prompt):
    return JudgeReply(score=min(1.0, max(0.0, RNG.gauss(0.8, 0.05))), reason="noisy")


suite = Suite(
    tenant="acme",
    environment="dev",
    name="noisy",
    assertions=[
        LlmRubric(
            rubric="polite", judge=judge, threshold=0.5, tolerance=None, name="tone",
            floor_standard_errors=2,
        )
    ],
    cases=[Case(id="one"), Case(id="two")],
    samples=5,
    min_agreement="1/5",
)


def target(case):
    return Response(output="Fourteen days.", input="How long?")
"""


def test_the_explain_command_prints_the_section_and_its_json(tmp_path: Path) -> None:
    """The whole way through: a suite file, a run, a promotion, a second run,
    and `explain` reading the second against the first."""
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    first = cli(tmp_path, "run", "--suite", "suite.py")
    assert first.returncode in (0, 1), first.stderr
    runs = tmp_path / ".digline" / "acme" / "runs"
    reference = sorted(runs.rglob("*.json"))[-1].stem
    promoted = cli(
        tmp_path,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        reference,
        "--replacing",
        "none",
    )
    assert promoted.returncode == 0, promoted.stderr
    second = cli(tmp_path, "run", "--suite", "suite.py")
    assert second.returncode in (0, 1), second.stderr
    key = sorted(runs.rglob("*.json"))[-1].stem
    said = cli(tmp_path, "explain", "--suite", "suite.py", "--run", key)
    assert said.returncode in (0, 1), said.stderr
    assert "How often these checks raise a false alarm" in said.stdout
    assert "expect about 0.12 of the 2 checks with a noise floor" in said.stdout
    shown = cli(tmp_path, "explain", "--suite", "suite.py", "--run", key, "--json")
    document = json.loads(shown.stdout)
    assert document["expected_false_worse"]["of"] == 2
