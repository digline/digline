"""ADR 0006: repeated samples and the noise floor.

The ADR was written against a real event — the same suite, the same
`config_hash`, three runs inside fifteen minutes, one case going 5/5 → 2/5 →
5/5, and a reported regression that was nothing. The two surviving runs are in
`tests/fixtures/brief/`, and the last section of this file asserts against them
rather than against a hand-written approximation of them.

Everything above that section is the machinery, tested where it is defined:
what a sampled `Score` records, what survives serialization and redaction, what
a document written before this ADR gains on migration, and where the floor of
§5 does and does not reach.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

import pytest

from digline.core import (
    Accuracy,
    AssertionDelta,
    CaseOutcome,
    CaseResult,
    Comparison,
    Contains,
    JudgeReply,
    Label,
    LlmRubric,
    Precision,
    Repeated,
    Run,
    Score,
    Verdict,
    combine_samples,
    compare,
    on_the_line,
    per_sample_outcomes,
    redact,
    run_from_json,
    run_to_json,
    tolerance_or_zero,
    with_noise_interval,
)
from digline.core.run import SCHEMA_VERSION, run_from_dict
from digline.report import headline, render_html
from digline.report.text import LOCALES, Locale, phrase
from digline.run import Case, Suite, planned_calls
from digline.store.migrate import upgrade_document
from digline.wire import EXIT_OK, exit_code

CREATED = "2026-01-01T00:00:00+00:00"


def make_run(verdicts: Sequence[Verdict], *, case_id: str = "c1") -> Run:
    return Run(
        tenant="acme",
        environment="staging",
        suite="s",
        config_hash="h",
        created_at=CREATED,
        results=(CaseResult(case_id=case_id, verdicts=tuple(verdicts)),),
    )


def sample(
    score: float,
    *,
    threshold: float = 0.5,
    name: str = "check",
    width: float | None = None,
) -> Verdict:
    """One un-folded sample: what an assertion returns before anything repeats
    it. `width` is the floor its check declares (ADR 0050), carried by the fold."""
    return Verdict(
        score=Score(name=name, score=score),
        threshold=threshold,
        status="pass" if score >= threshold else "fail",
        reason=f"sample scored {score}",
        assertion_id=f"id-{name}",
        floor_standard_errors=width,
    )


# -- §4: what a sampled score records ------------------------------------- #


# --------------------------------------------------------------------------- #
# On the line: measured, named, and gating nothing (ADR 0018 §8)
# --------------------------------------------------------------------------- #


def _folded(scores: Sequence[float], threshold: float = 0.5) -> Verdict:
    return combine_samples(
        [
            Verdict(
                score=Score(name="rubric", score=score),
                threshold=threshold,
                status="pass" if score >= threshold else "fail",
                reason="sample",
                assertion_id="rubric",
            )
            for score in scores
        ],
        min_agreement=0.5,
    )


def test_a_band_that_covers_the_threshold_is_on_the_line() -> None:
    """The verdict landed where it did because of which samples were drawn: the
    same check asked again could say the other thing, and a reader shown it as a
    clean pass has been told more than was measured."""
    assert on_the_line(_folded([0.4, 0.6, 0.55])) is True


def test_a_band_that_clears_the_threshold_is_not() -> None:
    assert on_the_line(_folded([0.8, 0.9, 0.85])) is False


def test_a_band_of_width_zero_on_the_threshold_is_not_on_the_line() -> None:
    """Every sample scored 1 against a threshold of 1: the band is one point,
    and no draw could have said otherwise, so it covers nothing."""
    assert on_the_line(_folded([1.0, 1.0, 1.0], threshold=1.0)) is False
    # The control: the same threshold, one sample below it, is on the line.
    assert on_the_line(_folded([1.0, 0.0, 1.0], threshold=1.0)) is True


def test_an_unsampled_check_is_never_on_the_line() -> None:
    """With one sample there is no interval, and an absence is not a finding —
    the same silence ADR 0006 §5 keeps about a noise floor nobody measured."""
    alone = Verdict(
        score=Score(name="rubric", score=0.5),
        threshold=0.5,
        status="pass",
        reason="one sample",
        assertion_id="rubric",
    )
    assert on_the_line(alone) is False


def test_being_on_the_line_moves_no_exit_code() -> None:
    """It names a fact; it does not gate. The exit codes are the contract
    (`AGENTS.md` §6) and a check that sits on its bar is not a regression — so a
    run whose checks are all on the line exits exactly as it would have."""
    straddling = _folded([0.4, 0.6, 0.55])
    assert straddling.status == "pass"
    run = Run(
        tenant="acme",
        environment="staging",
        suite="qa",
        config_hash="h",
        created_at="2026-01-01T00:00:00+00:00",
        results=(CaseResult("one", (straddling,)),),
    )
    head = headline(compare(run, run), run, run, locale="en", declared=None)
    assert head.on_the_line == 1
    assert head.worse is False
    assert exit_code(head) == EXIT_OK
    # And it is said out loud rather than only counted.
    assert "on the line" in head.sentence


def test_a_single_sample_records_no_interval() -> None:
    """The absence rule, and the reason a suite at `samples=1` is untouched by
    this ADR: there is nothing to record, so nothing is."""
    plain = Score(name="check", score=0.9)
    assert plain.samples == ()
    assert plain.sample_min is None and plain.sample_max is None
    assert not plain.sampled


def test_the_fold_records_the_raw_samples_and_the_interval() -> None:
    folded = combine_samples(
        [sample(1.0), sample(1.0), sample(0.0), sample(0.0), sample(0.0)],
        min_agreement=0.5,
    )
    # §2: the scalar is untouched — the mean of five binary samples is the
    # majority vote, and 2/5 is 0.4.
    assert folded.score.score == 0.4
    assert folded.score.samples == (1.0, 1.0, 0.0, 0.0, 0.0)
    assert folded.score.sample_min == 0.0
    assert folded.score.sample_max == 1.0


def test_the_fields_carry_the_same_numbers_as_the_metadata() -> None:
    """Two views of one measurement. The metadata half is reported, the fields
    are acted on — but they must never disagree."""
    folded = combine_samples([sample(0.8), sample(0.6), sample(0.7)], min_agreement=0.5)
    assert list(folded.score.samples) == folded.score.metadata["scores"]


def test_an_errored_sample_is_not_in_the_interval_but_is_still_counted() -> None:
    errored = Verdict(
        score=Score(name="check", score=None),
        threshold=0.5,
        status="error",
        reason="could not judge",
        assertion_id="id-check",
    )
    folded = combine_samples([sample(1.0), sample(1.0), errored], min_agreement=0.5)
    assert folded.score.samples == (1.0, 1.0)
    assert folded.score.metadata["errored_samples"] == 1


def test_an_interval_that_the_samples_do_not_span_is_refused() -> None:
    with pytest.raises(ValueError, match="not the one its samples span"):
        Score(
            name="check", score=0.5, samples=(0.4, 0.6), sample_min=0.0, sample_max=1.0
        )


def test_half_an_interval_is_refused() -> None:
    """A noise floor built from one end would admit movement in a direction
    nobody measured, and would do it silently."""
    with pytest.raises(ValueError, match="without sample_min and sample_max"):
        Score(name="check", score=0.5, samples=(0.4, 0.6), sample_min=0.4)


def test_an_interval_without_samples_is_refused() -> None:
    with pytest.raises(ValueError, match="without the samples it spans"):
        Score(name="check", score=0.5, sample_min=0.4, sample_max=0.6)


def test_rounding_the_mean_does_not_drop_the_interval() -> None:
    """`Verdict` rebuilds its `Score` when the mean needs rounding, which is
    most sampled checks. A rebuild that dropped the fields would delete the
    noise floor of exactly those, and would do it invisibly."""
    folded = combine_samples([sample(1.0), sample(0.0), sample(1.0)], min_agreement=0.5)
    assert folded.score.score == 0.666667
    assert folded.score.samples == (1.0, 0.0, 1.0)


# -- §4: they travel ------------------------------------------------------- #


def test_the_interval_survives_redaction() -> None:
    """Stated rather than inherited: as `Score` fields they bypass `travels()`,
    so `redact()` copies them explicitly. They measure the system's own
    variability, like `spread`, not what it judged."""
    folded = combine_samples([sample(1.0), sample(0.0), sample(1.0)], min_agreement=0.5)
    run = make_run([folded])
    stripped = redact(run)
    kept = stripped.results[0].verdicts[0].score
    assert kept.samples == (1.0, 0.0, 1.0)
    assert (kept.sample_min, kept.sample_max) == (0.0, 1.0)
    # And the payload still went.
    assert stripped.results[0].verdicts[0].reason == "<redacted>"


# -- §4 and §11: the document ---------------------------------------------- #


def test_a_sampled_verdict_round_trips_through_the_document() -> None:
    folded = combine_samples([sample(1.0), sample(0.0), sample(1.0)], min_agreement=0.5)
    back = run_from_json(run_to_json(make_run([folded])))
    restored = back.results[0].verdicts[0].score
    assert restored.samples == (1.0, 0.0, 1.0)
    assert (restored.sample_min, restored.sample_max) == (0.0, 1.0)


def test_an_unsampled_run_writes_none_of_the_three_keys() -> None:
    """Absent, never `null`. This is what keeps a run file from a suite at
    `samples=1` byte for byte the file it was before this ADR."""
    document = run_to_json(make_run([sample(0.9)]))
    assert "sample_min" not in document
    assert '"samples"' not in document


def test_migration_derives_the_interval_from_the_scores_already_recorded() -> None:
    """§11. Reading a list that is in the document is not the guessing
    `migrate.py` refuses, and it is the difference between every promoted
    baseline being a noise floor on the day of the release and being one after
    everybody re-promotes."""
    old: dict[str, Any] = {
        "schema_version": 8,
        "tenant": "acme",
        "environment": "staging",
        "redacted": False,
        "suite": "s",
        "config_hash": "h",
        "created_at": CREATED,
        "git_commit": None,
        "metadata": {},
        "artifacts": {},
        "target_config": {},
        "judge_config": {},
        "aggregate": [],
        "results": [
            {
                "case_id": "c1",
                "suspended": False,
                "verdicts": [
                    {
                        "assertion": "check",
                        "assertion_id": "id-check",
                        "score": 0.4,
                        "status": "fail",
                        "threshold": 0.5,
                        "tolerance": 0.0,
                        "reason": "mean of 5 samples",
                        "metadata": {
                            "samples": 5,
                            "agreement": 0.6,
                            "spread": 1.0,
                            "errored_samples": 0,
                            "scores": [1.0, 1.0, 0.0, 0.0, 0.0],
                        },
                    }
                ],
            }
        ],
    }
    upgraded = upgrade_document(old)
    assert upgraded["schema_version"] == SCHEMA_VERSION
    verdict = upgraded["results"][0]["verdicts"][0]
    assert verdict["samples"] == [1.0, 1.0, 0.0, 0.0, 0.0]
    assert verdict["sample_min"] == 0.0
    assert verdict["sample_max"] == 1.0


def test_migration_invents_no_interval_for_an_unsampled_verdict() -> None:
    """At one sample there is no interval. `[score, score]` would hand a check a
    noise floor of zero width dressed as a measurement."""
    old: dict[str, Any] = {
        "schema_version": 8,
        "tenant": "acme",
        "environment": "staging",
        "redacted": False,
        "suite": "s",
        "config_hash": "h",
        "created_at": CREATED,
        "git_commit": None,
        "metadata": {},
        "artifacts": {},
        "target_config": {},
        "judge_config": {},
        "aggregate": [],
        "results": [
            {
                "case_id": "c1",
                "suspended": False,
                "verdicts": [
                    {
                        "assertion": "check",
                        "assertion_id": "id-check",
                        "score": 0.9,
                        "status": "pass",
                        "threshold": 0.5,
                        "tolerance": 0.0,
                        "reason": "scored 0.9",
                        "metadata": {},
                    }
                ],
            }
        ],
    }
    verdict = upgrade_document(old)["results"][0]["verdicts"][0]
    assert "samples" not in verdict
    assert "sample_min" not in verdict


# -- §5 and §6: where the floor reaches, and where it does not ------------- #


def compare_one(now: Verdict, before: Verdict) -> AssertionDelta:
    """One check, one case, on both sides."""
    comparison = compare(make_run([now]), make_run([before]))
    assert len(comparison.deltas) == 1
    return comparison.deltas[0]


def folded(
    *scores: float, threshold: float = 0.5, width: float | None = None
) -> Verdict:
    return combine_samples(
        [sample(value, threshold=threshold, width=width) for value in scores],
        min_agreement=0.0,
    )


def test_a_drop_inside_the_baselines_interval_is_unchanged() -> None:
    """The rule this ADR exists for, on the floor ADR 0050 gives it: a check
    that declares two standard errors of the movement. The baseline wobbled
    between 0.6 and 1.0 over its own five samples, mean 0.88; a run landing at
    0.7 is inside 0.88 ± 0.226274, so it has not said anything the baseline did
    not already say."""
    before = folded(1.0, 1.0, 0.6, 1.0, 0.8, width=2)
    now = folded(0.7, 0.7, 0.7, 0.7, 0.7, width=2)
    delta = compare_one(now, before)
    assert delta.outcome == "unchanged"
    assert delta.within_noise
    assert (delta.noise_min, delta.noise_max, delta.noise_samples) == (
        0.653726,
        1.106274,
        5,
    )


def test_a_drop_outside_the_interval_is_still_a_regression() -> None:
    before = folded(1.0, 1.0, 0.9, 1.0, 0.9, width=2)
    now = folded(0.6, 0.6, 0.6, 0.6, 0.6, width=2)
    delta = compare_one(now, before)
    assert delta.outcome == "regressed"
    assert not delta.within_noise
    # The floor rides along anyway: the report says what the movement left.
    assert (delta.noise_min, delta.noise_max) == (0.890718, 1.029282)
    assert "outside the baseline's noise floor (0.890718-1.029282" in delta.reason


def test_the_floor_is_the_baselines_and_never_this_runs() -> None:
    """A run that got less stable must not widen its own excuse. The baseline is
    the promoted, reviewed measurement; this one is not."""
    before = folded(0.9, 0.9, 0.9, 0.9, 0.9)
    now = folded(1.0, 1.0, 0.6, 0.6, 0.6)  # spans 0.6-1.0, mean 0.76
    delta = compare_one(now, before)
    assert delta.outcome == "regressed"
    assert not delta.within_noise


def test_a_rise_inside_the_interval_is_not_an_improvement_either() -> None:
    """One test for both directions. Noise explains a movement whichever way it
    went, and calling this an improvement would be the same false finding with
    a friendlier name."""
    before = folded(0.6, 1.0, 0.6, 0.6, 0.6, width=2)
    now = folded(0.9, 0.9, 0.9, 0.9, 0.9, width=2)
    delta = compare_one(now, before)
    assert delta.outcome == "unchanged"
    assert delta.within_noise


def test_an_unanimous_baseline_has_no_floor() -> None:
    """§6. Five out of five is the ordinary case away from the boundary, and it
    leaves an interval of zero width — so every later change of mind is still
    reported. That is right rather than unfortunate.

    ADR 0006 §6: "An interval of zero width is not a noise floor … so there is
    no interval, so the absolute rule holds." The name already said so; until
    #602 the body asserted the interval `(1.0, 1.0)` that the rule says is not
    there, and the comparison printed it as though it had been measured."""
    before = folded(1.0, 1.0, 1.0, 1.0, 1.0)
    now = folded(1.0, 1.0, 1.0, 0.0, 1.0)
    delta = compare_one(now, before)
    assert delta.outcome == "regressed"
    assert not delta.within_noise
    assert (delta.noise_min, delta.noise_max) == (None, None)
    assert delta.noise_samples == 0
    assert "individual samples" not in delta.reason


def test_a_baseline_with_no_samples_keeps_the_absolute_rule() -> None:
    """The third branch of §5: a baseline that predates this ADR, or a suite at
    `samples=1`. Today's rule, unchanged, and nothing pretends to know the
    noise."""
    before = Verdict(
        score=Score(name="check", score=0.9),
        threshold=0.5,
        status="pass",
        reason="scored 0.9",
        assertion_id="id-check",
    )
    now = Verdict(
        score=Score(name="check", score=0.7),
        threshold=0.5,
        status="pass",
        reason="scored 0.7",
        assertion_id="id-check",
    )
    delta = compare_one(now, before)
    assert delta.outcome == "regressed"
    assert delta.noise_min is None and delta.noise_samples == 0
    assert "individual samples" not in delta.reason


def test_a_flip_is_never_within_noise() -> None:
    """§6, and the guardrail that needs no extra code: rule 3 of `compare()`
    sits above rule 4, so a drop through the threshold is reported whatever the
    samples did."""
    before = folded(1.0, 0.0, 1.0, 1.0, 1.0)  # mean 0.8, spans 0.0-1.0
    now = folded(0.0, 0.0, 1.0, 0.0, 0.0)  # mean 0.2, inside that interval
    delta = compare_one(now, before)
    assert delta.outcome == "regressed"
    assert not delta.within_noise


def test_the_declared_tolerance_is_checked_before_the_measured_floor() -> None:
    """Both produce `unchanged`, and the reason says which one spoke."""
    before = combine_samples(
        [sample(v, threshold=0.5) for v in (1.0, 0.6, 1.0, 1.0, 1.0)],
        min_agreement=0.0,
    )
    now = combine_samples(
        [
            Verdict(
                score=Score(name="check", score=0.9),
                threshold=0.5,
                tolerance=0.2,
                status="pass",
                reason="s",
                assertion_id="id-check",
            )
            for _ in range(2)
        ],
        min_agreement=0.0,
    )
    delta = compare_one(now, before)
    assert delta.outcome == "unchanged"
    assert not delta.within_noise
    assert "within tolerance" in delta.reason


# -- §7: the aggregate gets an interval of its own ------------------------- #


def outcome(case_id: str, label: Label, *scores: float) -> CaseOutcome:
    return CaseOutcome(case_id=case_id, label=label, verdict=folded(*scores))


def test_an_aggregate_records_what_a_single_sample_would_have_said() -> None:
    """An aggregate is computed once per run from the folded verdicts, so it has
    no samples and §5 would never reach it. Evaluating it once per sample index
    is what gives it an interval — and it costs no call to anything."""
    outcomes = [
        outcome("a", "positive", 1.0, 1.0, 1.0),
        outcome("b", "positive", 1.0, 0.0, 1.0),
        outcome("c", "negative", 1.0, 1.0, 0.0),
    ]
    verdict = with_noise_interval(
        Accuracy(over="check", threshold="1/2", tolerance=0.0), outcomes
    )
    # Sample 0: all three agree with the mark. Sample 1: two of three.
    # Sample 2: two of three.
    assert verdict.score.samples == (1.0, 0.666667, 0.666667)
    assert verdict.score.sample_min == 0.666667
    assert verdict.score.sample_max == 1.0


def test_the_recorded_aggregate_score_is_the_folded_one_and_does_not_move() -> None:
    """The per-sample values answer a different question — "what would a single
    run have said" — and their only job is to size the noise. Every threshold
    measured against the current definition stays valid."""
    outcomes = [
        outcome("a", "positive", 1.0, 1.0, 1.0),
        outcome("b", "positive", 1.0, 0.0, 1.0),
        outcome("c", "negative", 1.0, 1.0, 0.0),
    ]
    accuracy = Accuracy(over="check", threshold="1/2", tolerance=0.0)
    assert (
        with_noise_interval(accuracy, outcomes).score.score
        == accuracy(outcomes).score.score
    )


def test_an_unsampled_run_gives_its_aggregate_no_interval() -> None:
    plain = Verdict(
        score=Score(name="check", score=1.0),
        threshold=0.5,
        status="pass",
        reason="scored 1.0",
        assertion_id="id-check",
    )
    outcomes = [CaseOutcome(case_id="a", label="positive", verdict=plain)]
    verdict = with_noise_interval(
        Accuracy(over="check", threshold="1/2", tolerance=0.0), outcomes
    )
    assert not verdict.score.sampled


def test_cases_that_do_not_agree_on_how_many_samples_give_no_interval() -> None:
    """Sample 2 of one case and sample 3 of another are not one run. An
    aggregate is a statement about the whole run: it is either the same run N
    times or it is nothing."""
    outcomes = [
        outcome("a", "positive", 1.0, 1.0, 1.0),
        outcome("b", "positive", 1.0, 0.0),
    ]
    assert per_sample_outcomes(outcomes) == ()
    verdict = with_noise_interval(
        Accuracy(over="check", threshold="1/2", tolerance=0.0), outcomes
    )
    assert not verdict.score.sampled


def test_a_suspended_case_is_excluded_from_every_sample() -> None:
    outcomes = [
        outcome("a", "positive", 1.0, 1.0, 0.0),
        CaseOutcome(case_id="b", label="negative", verdict=None),
    ]
    slices = per_sample_outcomes(outcomes)
    assert len(slices) == 3
    assert all(one[1].verdict is None for one in slices)


def test_the_aggregates_interval_reaches_compare() -> None:
    """End to end: the aggregate of a run that wobbled by one case is `unchanged`
    against a baseline whose own samples covered that much."""
    baseline_outcomes = [
        outcome("a", "positive", 1.0, 1.0, 1.0),
        outcome("b", "positive", 1.0, 0.0, 1.0),
        outcome("c", "negative", 1.0, 1.0, 1.0),
    ]
    now_outcomes = [
        outcome("a", "positive", 1.0, 1.0, 1.0),
        outcome("b", "positive", 0.0, 0.0, 0.0),
        outcome("c", "negative", 1.0, 1.0, 1.0),
    ]
    accuracy = Accuracy(over="check", threshold="1/2", tolerance=0.0)
    before = with_noise_interval(accuracy, baseline_outcomes)
    now = with_noise_interval(accuracy, now_outcomes)
    assert before.score.score == 1.0 and now.score.score == 0.666667
    comparison = compare(
        Run(
            tenant="acme",
            environment="staging",
            suite="s",
            config_hash="h",
            created_at=CREATED,
            aggregate=(now,),
        ),
        Run(
            tenant="acme",
            environment="staging",
            suite="s",
            config_hash="h",
            created_at=CREATED,
            aggregate=(before,),
        ),
    )
    delta = comparison.deltas[0]
    assert delta.scope == "run"
    assert delta.outcome == "unchanged"
    assert delta.within_noise


def test_an_aggregate_whose_slices_tie_away_from_its_score_keeps_its_floor() -> None:
    """A guard on how far #602's change reaches, not a test of the change: it
    passes with it and without it.

    A case's verdict has the mean of its samples as its score, so a tied
    interval sits on the score, covers only a delta of zero, and the tolerance
    has already answered that. An aggregate's recorded score is computed from
    the folded verdicts while its interval comes from one aggregate per sample
    index (§7), so here every slice reads 0.5 and the recorded score is 1.0.
    That zero-width interval is away from the score, it does excuse a movement,
    and emptying it would turn this `unchanged` into a regression. The rule
    that empties a tied interval empties it only where it sits on the score."""
    accuracy = Accuracy(over="check", threshold="1/2", tolerance=0.0)
    # Each case passes once in two, at opposite indices: both folded verdicts
    # pass at 0.5, and each slice agrees with the marks once in two.
    before = with_noise_interval(
        accuracy,
        [outcome("a", "positive", 1.0, 0.0), outcome("b", "positive", 0.0, 1.0)],
    )
    now = with_noise_interval(
        accuracy,
        [outcome("a", "positive", 1.0, 1.0), outcome("b", "positive", 0.0, 0.0)],
    )
    assert before.score.score == 1.0
    assert before.score.sample_min == before.score.sample_max == 0.5
    assert now.score.score == 0.5
    comparison = compare(
        Run(
            tenant="acme",
            environment="staging",
            suite="s",
            config_hash="h",
            created_at=CREATED,
            aggregate=(now,),
        ),
        Run(
            tenant="acme",
            environment="staging",
            suite="s",
            config_hash="h",
            created_at=CREATED,
            aggregate=(before,),
        ),
    )
    delta = comparison.deltas[0]
    assert delta.scope == "run"
    assert delta.outcome == "unchanged"
    assert delta.within_noise
    assert (delta.noise_min, delta.noise_max, delta.noise_samples) == (0.5, 0.5, 2)


# -- The run this ADR was written about ------------------------------------ #

FIXTURES = Path(__file__).parent / "fixtures" / "brief"
BASELINE = "2026-09-01T12-44-02-518586-00-00-98fc65b1e49e930e.json"
CRIED_WOLF = "2026-09-01T12-29-17-700450-00-00-98fc65b1e49e930e.json"
WOBBLED = "2026-08-24-evals-skills-for-coding-agents"

#: What the suite declared, copied from `brief`'s own `suite.py`. Not imported —
#: that is another repository — and not guessed either: the thresholds are in
#: the fixtures themselves, on every aggregate verdict.
AGREES = "agrees_with_mark"


def brief_labels() -> dict[str, Label]:
    raw = cast(
        dict[str, str],
        json.loads((FIXTURES / "labels.json").read_text(encoding="utf-8")),
    )
    return {case_id: cast(Label, label) for case_id, label in raw.items()}


def brief_run(name: str) -> Run:
    """One fixture, brought up to the current schema the way `digline migrate`
    brings up a stored run — which is where the per-case intervals come from."""
    raw = cast(
        Mapping[str, Any],
        json.loads((FIXTURES / name).read_text(encoding="utf-8")),
    )
    return run_from_dict(upgrade_document(raw))


def brief_outcomes(run: Run) -> tuple[CaseOutcome, ...]:
    labels = brief_labels()
    return tuple(
        CaseOutcome(
            case_id=case.case_id,
            label=labels[case.case_id],
            verdict=next(v for v in case.verdicts if v.score.name == AGREES),
        )
        for case in run.results
    )


def with_aggregates(run: Run) -> Run:
    """The same run with its aggregates recomputed through §7.

    The fixtures were written under schema 8, before an aggregate had an
    interval, and the migration deliberately does not invent one: the per-sample
    aggregates need the marks and the declared assertion, and a run file carries
    neither. So the test supplies what a run of this suite would supply today,
    and the arithmetic is the driver's own.
    """
    outcomes = brief_outcomes(run)
    rebuilt: list[Verdict] = []
    for recorded in run.aggregate:
        assertion = (
            Precision(
                over=AGREES,
                threshold=recorded.threshold,
                tolerance=tolerance_or_zero(recorded.tolerance),
            )
            if recorded.score.name == "precision"
            else Accuracy(
                over=AGREES,
                threshold=recorded.threshold,
                tolerance=tolerance_or_zero(recorded.tolerance),
            )
        )
        verdict = with_noise_interval(assertion, outcomes)
        # The reconstruction has to reproduce what was recorded, or it is
        # measuring something else and the assertions below mean nothing.
        assert verdict.score.score == recorded.score.score
        rebuilt.append(verdict)
    return replace(run, aggregate=tuple(rebuilt))


#: SHA-256 of each file as it was copied out of `digline/brief` at `2ff19d6`.
#: Recorded rather than recomputed, and the README beside them says where they
#: came from and when.
COPIED_BYTES = {
    "2026-09-01T12-29-17-700450-00-00-98fc65b1e49e930e.json": (
        "85762415c0867e40f1e96181f31b316070412d834583c2e9e187c8b7b4dcc141"
    ),
    "2026-09-01T12-44-02-518586-00-00-98fc65b1e49e930e.json": (
        "3ca44fce5594705880bfdc030bb913f7067989336de2c4222cb693fe1c099c44"
    ),
    "labels.json": ("8b6600404186129ec8d1823ce5f99a12fb5ed5a2b1f0545b383935643fa6eaf4"),
}


def test_the_fixtures_are_the_bytes_that_were_copied() -> None:
    """The fixtures are evidence, and evidence that can be edited is not.

    Everything below asserts that a real run reads a particular way. That claim
    is worth exactly as much as the guarantee that the run is the one that
    happened — so the bytes are pinned, and a fixture quietly adjusted until a
    test agreed with it fails here instead of passing there.

    Re-copying from `brief` is legitimate and means updating these digests in
    the same commit, where a reviewer sees both halves at once.
    """
    for name, expected in sorted(COPIED_BYTES.items()):
        actual = hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest()
        assert actual == expected, f"{name} is not the file that was copied in"


def test_the_fixtures_are_the_same_suite_fifteen_minutes_apart() -> None:
    """The premise, asserted rather than assumed: same configuration, same
    prompts. If these ever diverge the rest of this section is about two
    different things."""
    baseline, cried_wolf = brief_run(BASELINE), brief_run(CRIED_WOLF)
    assert baseline.config_hash == cried_wolf.config_hash == "98fc65b1e49e930e"
    assert {p: a.sha for p, a in baseline.artifacts.items()} == {
        p: a.sha for p, a in cried_wolf.artifacts.items()
    }


def test_migration_gives_the_wobbling_case_its_interval() -> None:
    verdict = next(
        v
        for case in brief_run(CRIED_WOLF).results
        if case.case_id == WOBBLED
        for v in case.verdicts
        if v.score.name == AGREES
    )
    assert verdict.score.samples == (1.0, 1.0, 0.0, 0.0, 0.0)
    assert verdict.score.score == 0.4


def _votes(recorded: Verdict) -> list[Verdict]:
    """A recorded folded verdict, taken apart into the samples it was folded
    from. Only faithful where no sample errored — an errored one leaves nothing
    in `samples` — which the test that uses it asserts first."""
    assert recorded.score.samples, "an unsampled verdict has no votes to re-fold"
    return [
        sample(score, threshold=recorded.threshold, name=recorded.score.name)
        for score in recorded.score.samples
    ]


def test_the_brief_fixtures_fold_exactly_as_they_were_recorded() -> None:
    """ADR 0006 §12's byte-identity promise, on the real runs: neither fixture
    has an errored sample, so the amended agreement re-folds every sampled
    verdict in both to the status, score and agreement it recorded."""
    folded = 0
    for name in (BASELINE, CRIED_WOLF):
        for case in brief_run(name).results:
            for recorded in case.verdicts:
                if not recorded.score.samples:  # unsampled: nothing to re-fold
                    continue
                assert recorded.score.metadata["errored_samples"] == 0
                again = combine_samples(_votes(recorded), min_agreement=0.6)
                assert (
                    again.status,
                    again.score.score,
                    again.score.metadata["agreement"],
                ) == (
                    recorded.status,
                    recorded.score.score,
                    recorded.score.metadata["agreement"],
                ), (name, case.case_id, recorded.score.name)
                folded += 1
    # A guard on the guard: two runs of twenty-one cases, three sampled checks
    # each. An empty loop would prove nothing and pass.
    assert folded == 2 * 21 * 3


def test_the_brief_split_meets_three_in_five_at_its_edge_and_four_refuses_it() -> None:
    """The canonical 3–2 split, and where each floor binds on it. `3/5` is met
    exactly — agreement 0.60 — so the case stays a real `fail` that `compare()`
    gets to read, which is the story ADR 0006 is about. `4/5` refuses the same
    vote as `error`: a genuine 3–2 split is what it exists to catch. Both answers
    are the ones the old definition gave, because nothing here errored."""
    recorded = next(
        v
        for case in brief_run(CRIED_WOLF).results
        if case.case_id == WOBBLED
        for v in case.verdicts
        if v.score.name == AGREES
    )
    at_three = combine_samples(_votes(recorded), min_agreement=0.6)
    at_four = combine_samples(_votes(recorded), min_agreement=0.8)

    assert (at_three.status, at_three.score.metadata["agreement"]) == ("fail", 0.6)
    assert at_four.status == "error"


def _untoleranced(run: Run) -> Run:
    """The same run with every declared tolerance set to zero.

    Used to reach the measured floor on purpose. `compare()` checks the declared
    tolerance before the interval (ADR 0006 §5), so a test that wants the second
    rule has to silence the first — and silencing it here, on the run, is
    honest: it is the same document with a different declaration, not a
    different measurement.
    """
    return replace(
        run,
        aggregate=tuple(replace(v, tolerance=0.0) for v in run.aggregate),
        results=tuple(
            replace(
                case,
                verdicts=tuple(replace(v, tolerance=0.0) for v in case.verdicts),
            )
            for case in run.results
        ),
    )


def test_the_run_that_cried_wolf_is_quiet_at_the_aggregate() -> None:
    """The finding this ADR was written for, and the one ADR 0009 moved.

    Accuracy moved by one case in twenty-one against a tolerance declared as one
    case in twenty-one. **Which control answers is what changed, not the
    answer.** Before ADR 0009 the subtraction left a residue of 7.6e-17, the
    delta missed its own tolerance edge, and the measured floor was what quieted
    the run — 0.666667 to 0.809524, with 0.714286 inside it. Now the delta is
    rounded at storage precision, the declared tolerance catches it first, and
    the floor never has to speak.

    ADR 0006 keeps its argument: the run is `unchanged`, which is the whole of
    what its story turns on, and the measured floor still exists for every
    movement wider than the declared tolerance. The fixtures are untouched —
    they are evidence, and evidence is not adjusted to agree with a test.
    """
    comparison = compare(
        with_aggregates(brief_run(CRIED_WOLF)),
        with_aggregates(brief_run(BASELINE)),
    )
    accuracy = next(
        d for d in comparison.deltas if d.scope == "run" and d.assertion == "accuracy"
    )
    assert accuracy.outcome == "unchanged"
    # The declared rule spoke, so `within_noise` is false: it is a fact about
    # the measured floor, and the measured floor was never consulted.
    assert not accuracy.within_noise
    assert accuracy.reason == "delta -0.047619 within tolerance 0.047619"
    assert accuracy.delta == -0.047619
    # The interval is still measured, still recorded, and still rides along —
    # it just did not decide this one. (ADR 0006 §10)
    assert (accuracy.noise_min, accuracy.noise_max) == (0.666667, 0.809524)
    assert accuracy.current is not None
    assert accuracy.current.score.score == 0.714286


def test_the_measured_floor_still_answers_past_the_declared_tolerance() -> None:
    """The half of ADR 0006 that ADR 0009 does not touch, pinned on the same
    fixtures. Declare no tolerance and the floor is the only rule left — and it
    still covers the movement that cried wolf, which is what §5 is for."""
    now, before = (
        with_aggregates(brief_run(CRIED_WOLF)),
        with_aggregates(brief_run(BASELINE)),
    )
    comparison = compare(_untoleranced(now), _untoleranced(before))
    accuracy = next(
        d for d in comparison.deltas if d.scope == "run" and d.assertion == "accuracy"
    )
    assert accuracy.outcome == "unchanged"
    assert accuracy.within_noise
    assert "inside the range of the baseline's individual samples" in accuracy.reason


def test_no_aggregate_of_that_run_is_reported_as_a_regression() -> None:
    """Precision was inside its declared tolerance and accuracy is inside the
    measured floor, so the gate is quiet. Both controls, one run."""
    comparison = compare(
        with_aggregates(brief_run(CRIED_WOLF)),
        with_aggregates(brief_run(BASELINE)),
    )
    assert [d.assertion for d in comparison.regressed if d.scope == "run"] == []


def test_the_per_case_flip_is_still_reported() -> None:
    """§6, and not a failure of the test. One case decided 5/5 and now decided
    2/5 has moved, and one case is a diagnosis — the aggregate is the gate."""
    comparison = compare(
        with_aggregates(brief_run(CRIED_WOLF)),
        with_aggregates(brief_run(BASELINE)),
    )
    flipped = [d for d in comparison.regressed if d.case_id == WOBBLED]
    assert [d.assertion for d in flipped] == [AGREES]
    assert not flipped[0].within_noise


def test_the_run_it_came_back_to_needs_no_promotion() -> None:
    """The third run of the ADR's story is the baseline itself — `12-44-02`
    reproduces the first run's numbers to six decimal places, which is why
    `brief` promoted it. Nothing was re-promoted in between, and nothing is
    reported."""
    comparison = compare(
        with_aggregates(brief_run(BASELINE)), with_aggregates(brief_run(BASELINE))
    )
    assert not comparison.has_regressions
    assert not comparison.errored


# -- §10: the copy, in both locales ---------------------------------------- #


def noise_comparison() -> Comparison:
    """One check within the noise, one beyond it, against the same baseline."""
    steady = folded(0.9, 0.9, 0.9, 0.9, 0.9, threshold=0.5, width=2)
    wobbly = folded(1.0, 0.6, 1.0, 1.0, 1.0, threshold=0.5, width=2)
    now_within = folded(0.75, 0.75, 0.75, 0.75, 0.75, threshold=0.5, width=2)
    now_beyond = folded(0.6, 0.6, 0.6, 0.6, 0.6, threshold=0.5, width=2)
    return compare(
        make_run(
            [replace_name(now_within, "wobbly"), replace_name(now_beyond, "steady")]
        ),
        make_run([replace_name(wobbly, "wobbly"), replace_name(steady, "steady")]),
    )


def replace_name(verdict: Verdict, name: str) -> Verdict:
    return replace(
        verdict,
        score=Score(
            name=name,
            score=verdict.score.score,
            metadata=verdict.score.metadata,
            samples=verdict.score.samples,
            sample_min=verdict.score.sample_min,
            sample_max=verdict.score.sample_max,
        ),
        assertion_id=f"id-{name}",
    )


@pytest.mark.parametrize("locale", LOCALES)
def test_the_within_noise_sentence_names_the_interval(locale: Locale) -> None:
    comparison = noise_comparison()
    run = make_run([])
    document = render_html(comparison, run, run, locale=locale, declared=None)
    # Rendered at FLOAT_PRECISION like every other score, and with the dot, so
    # two renderings of one run still diff line by line.
    assert "0.693726–1.146274" in document
    assert "5" in document


def test_the_english_sentences_read_as_the_adr_wrote_them() -> None:
    comparison = noise_comparison()
    run = make_run([])
    document = render_html(comparison, run, run, locale="en", declared=None)
    assert (
        "Score moved from 0.920000 to 0.750000 — inside the reference&#x27;s "
        "noise floor (0.693726–1.146274, 2 standard errors of the movement" in document
    )
    assert "not counted as a regression." in document
    # The steady baseline's five samples are all 0.9: no interval (ADR 0006
    # §6), so the sentence names none.
    assert "Score fell from 0.900000 to 0.600000." in document
    assert "0.900000–0.900000" not in document


def test_the_italian_sentences_say_the_same_thing() -> None:
    comparison = noise_comparison()
    run = make_run([])
    document = render_html(comparison, run, run, locale="it", declared=None)
    assert (
        "dentro il pavimento di rumore del riferimento "
        "(0.693726–1.146274, 2 errori standard del movimento" in document
    )
    assert "Il punteggio è sceso da 0.900000 a 0.600000." in document
    assert "0.900000–0.900000" not in document
    assert "non conta come peggioramento" in document


@pytest.mark.parametrize("locale", LOCALES)
def test_the_headline_counts_what_moved_within_noise(locale: Locale) -> None:
    run = make_run([])
    head = headline(noise_comparison(), run, run, locale=locale, declared=None)
    assert head.within_noise == 1
    assert head.worse
    assert phrase(locale, "fact.noise.one") in head.sentence


def test_a_run_that_never_sampled_gets_no_noise_sentence() -> None:
    """Silent at zero, like the artifact clause: a sentence about noise nobody
    measured is one the reader learns to skip, and the clause that matters gets
    skipped with it."""
    before = Verdict(
        score=Score(name="check", score=0.9),
        threshold=0.5,
        status="pass",
        reason="scored 0.9",
        assertion_id="id-check",
    )
    run = make_run([])
    head = headline(
        compare(make_run([before]), make_run([before])),
        run,
        run,
        locale="en",
        declared=None,
    )
    assert head.within_noise == 0
    assert "noise" not in head.sentence
    # A drop, so a sentence about the movement is rendered and is the one that
    # could carry the interval: comparing the run with itself would print none.
    dropped = replace(before, score=Score(name="check", score=0.7))
    document = render_html(
        compare(make_run([dropped]), make_run([before])),
        run,
        run,
        locale="en",
        declared=None,
    )
    assert "Score fell from 0.900000 to 0.700000" in document
    assert "individual samples" not in document


# -- §8: the multiplied bill, declared before it is spent ------------------ #


def plan_suite(**kwargs: Any) -> Suite:
    return Suite(
        tenant="acme",
        environment="staging",
        name="s",
        assertions=kwargs.pop("assertions", [Contains(needle="x")]),
        cases=kwargs.pop("cases", [Case(id="a"), Case(id="b")]),
        **kwargs,
    )


def test_the_plan_is_the_multiplication_nobody_expects() -> None:
    """Twenty cases at `samples=5` is a hundred calls, not twenty."""
    plan = planned_calls(
        plan_suite(
            cases=[Case(id=str(i)) for i in range(20)], samples=5, min_agreement="3/5"
        )
    )
    assert plan.target_calls == 100
    assert plan.sentence() == (
        "tenant 'acme' · 20 cases × 5 samples = 100 calls to the target"
    )


def test_a_suspended_case_is_not_counted_because_it_is_not_called() -> None:
    """A number that included it could not be reconciled with the invoice."""
    plan = planned_calls(
        plan_suite(cases=[Case(id="a"), Case(id="b", suspended="ticket 412")])
    )
    assert plan.cases == 1


def test_a_repeated_judge_is_named_rather_than_folded_into_one_number() -> None:
    """Nothing here claims to know which of the other assertions call a model,
    so nothing multiplies them in."""
    repeated = Repeated(
        inner=LlmRubric(
            rubric="does it answer?",
            judge=lambda prompt: JudgeReply(score=1.0, reason="stub"),
            threshold=0.7,
            tolerance=0.05,
        ),
        samples=3,
        min_agreement="2/3",
    )
    plan = planned_calls(plan_suite(assertions=[Contains(needle="x"), repeated]))
    assert plan.repeats == (("llm_rubric", 3),)
    assert "each answer is judged 3 times by llm_rubric" in plan.sentence()


def test_the_plan_reads_correctly_at_one_of_everything() -> None:
    plan = planned_calls(plan_suite(cases=[Case(id="a")]))
    assert plan.sentence() == "tenant 'acme' · 1 case × 1 sample = 1 call to the target"
