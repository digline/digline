"""Sampling: judge noise, system noise, and the promise that neither costs
anything to a suite that does not ask for them.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from digline import __version__
from digline.core import (
    NO_CALLS,
    CallTotals,
    CaseResult,
    Contains,
    CostBudget,
    EvaluatorInputs,
    JudgeReply,
    JudgeTime,
    LlmRubric,
    Repeated,
    Run,
    RunUsage,
    Score,
    SystemConfig,
    Verdict,
    check_type,
    combine_samples,
    config_hash,
    origin,
    run_to_json,
)
from digline.run import Case, Response, Suite, default_mapper, execute
from digline.targets import Completion, ModelPrice, Pricing, ScoreJudge, Usage

CREATED = "2026-01-01T00:00:00+00:00"


def verdict(
    score: float | None,
    *,
    threshold: float = 0.7,
    name: str = "rubric",
    reason: str = "could not judge",
):
    if score is None:
        return Verdict(
            score=Score(name=name, score=None),
            threshold=threshold,
            status="error",
            reason=reason,
            assertion_id=f"id-{name}",
        )
    return Verdict(
        score=Score(name=name, score=score),
        threshold=threshold,
        status="pass" if score >= threshold else "fail",
        reason="judged",
        assertion_id=f"id-{name}",
    )


def wobbling_judge(*scores: float):
    """A judge that answers differently each time it is asked, like a real one."""
    calls = iter(scores * 100)

    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=next(calls), reason="wobble")

    return judge


def steady_target(case: Case) -> Response:
    return Response(output="Rome", input="capital?", cost_usd=0.01, latency_ms=100.0)


# --------------------------------------------------------------------------- #
# One sample changes nothing
# --------------------------------------------------------------------------- #


def test_combining_one_verdict_returns_that_verdict_untouched() -> None:
    only = verdict(0.9)
    assert combine_samples([only], min_agreement=1.0) is only


def test_a_suite_at_one_sample_produces_the_bytes_it_produced_before() -> None:
    """The guarantee sampling had to buy its way in with.

    `expected` is built the way the driver worked before sampling existed —
    call the assertion once on the mapped response, no folding — so if the fold
    ever leaks into the single-sample path the JSON stops matching."""
    assertions = [Contains(needle="Rome"), CostBudget(max_usd=0.02, tolerance=0.05)]
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=assertions,
        cases=[Case(id="one"), Case(id="two")],
    )
    run = execute(suite, steady_target, created_at=CREATED)
    # How long it took, which no other run could repeat, and that no case called
    # a judge: read here and left out of what is compared below. (ADR 0088 §2)
    assert run.duration is not None
    assert [case.judge_time for case in run.results] == [JudgeTime(0)] * 2
    run = replace(
        run,
        duration=None,
        results=tuple(replace(case, judge_time=None) for case in run.results),
    )

    expected = Run(
        tenant="acme",
        environment="dev",
        suite="qa",
        config_hash=suite.config_hash(),
        created_at=CREATED,
        # The two headers the driver stamps and a hand-built `Run` does not:
        # which digline wrote the document (ADR 0014 §3), and what the run
        # consumed (ADR 0025 §1). Written in rather than compared away, because
        # what this test is about is the *fold*: everything below this line is
        # what the driver produced before sampling existed, and the promise
        # being kept is that it still is.
        digline_version=__version__,
        # Who reported each configuration: a plain function, and no judge.
        target_config=SystemConfig(reported="nothing"),
        judge_config=SystemConfig(reported="no_instrument"),
        # Two calls at 0.01 each, and no counts: this target reports a cost
        # and no tokens, which is exactly the `counted < calls` case. Every
        # call seen and priced, and no judge: both lines complete (#563).
        usage=RunUsage(
            target=CallTotals(
                calls=len(suite.cases),
                counted=0,
                spent_usd=0.02,
                every_call_seen=True,
                every_cost_known=True,
            ),
            judge=NO_CALLS,
        ),
        results=tuple(
            CaseResult(
                case.id,
                # And who wrote each verdict's metadata, which the driver
                # stamps on every verdict since schema 22 and an assertion does
                # not (ADR 0034 §17.3): stamped here as `digline_version` is.
                # And its type, stamped beside it since schema 25's second
                # passenger. (ADR 0067 §1 (d))
                tuple(
                    replace(
                        a(default_mapper(steady_target(case), case)),
                        origin=origin(a),
                        check_type=check_type(a),
                    )
                    for a in assertions
                ),
            )
            for case in suite.cases
        ),
    )
    assert run_to_json(run) == run_to_json(expected)


def test_one_sample_adds_no_sampling_metadata() -> None:
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains(needle="Rome")],
        cases=[Case(id="one")],
    )
    run = execute(suite, steady_target, created_at=CREATED)
    assert run.results[0].verdicts[0].score.metadata == {}


# --------------------------------------------------------------------------- #
# Budgets judge one call, not the bill
# --------------------------------------------------------------------------- #


def test_a_budget_still_judges_a_single_call() -> None:
    """Raising `samples` must never trip `CostBudget` on its own: what the user
    pays per answer has not changed."""
    budget = CostBudget(max_usd=0.02, tolerance=0.05)
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[budget],
        cases=[Case(id="one")],
        samples=3,
        min_agreement=1.0,
    )
    run = execute(suite, steady_target, created_at=CREATED)
    combined = run.results[0].verdicts[0]

    single = budget(EvaluatorInputs(output="Rome", cost_usd=0.01))
    assert combined.status == "pass"
    assert combined.score.score == single.score.score  # the mean of three equals


def test_the_total_spent_is_recorded_and_travels() -> None:
    """Cost is money and sampling multiplies the bill, so the total is reported
    even though no assertion judges it. It is a number, so it survives
    redaction."""
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[CostBudget(max_usd=0.02, tolerance=0.05)],
        cases=[Case(id="one")],
        samples=3,
        min_agreement=1.0,
    )
    run = execute(suite, steady_target, created_at=CREATED)
    metadata = run.results[0].verdicts[0].score.metadata
    assert metadata["total_cost_usd"] == pytest.approx(0.03)
    # And what the samples measured survives the fold: without it, sampling
    # would cost the reader the raw values the graded score exists to expose.
    assert metadata["cost_usd"] == pytest.approx(0.01)  # mean per call
    assert metadata["max_usd"] == pytest.approx(0.02)  # a constant, untouched
    assert metadata["ratio"] == pytest.approx(0.5)

    from digline.core import redact

    assert redact(run).results[0].verdicts[0].score.metadata["total_cost_usd"] == (
        pytest.approx(0.03)
    )


# --------------------------------------------------------------------------- #
# agreement, spread, and what gets recorded
# --------------------------------------------------------------------------- #


def test_agreement_is_the_fraction_sharing_the_majority_verdict() -> None:
    """Two pass, one fail: agreement is two thirds, not a variance."""
    combined = combine_samples(
        [verdict(0.90), verdict(0.80), verdict(0.60)], min_agreement=0.6
    )
    assert combined.score.metadata["agreement"] == pytest.approx(2 / 3)


def test_a_wide_but_unanimous_spread_still_agrees() -> None:
    """0.80 to 0.99 is noisy and harmless; agreement says so and the spread
    reports the width for whoever wants the other view."""
    combined = combine_samples([verdict(0.80), verdict(0.99)], min_agreement=1.0)
    assert combined.status == "pass"
    assert combined.score.metadata["agreement"] == 1.0
    assert combined.score.metadata["spread"] == pytest.approx(0.19)


def test_a_narrow_spread_across_the_threshold_does_not_agree() -> None:
    """0.69 to 0.71 across a bar of 0.70 is the dangerous case, and only
    agreement tells it apart from the harmless one."""
    combined = combine_samples([verdict(0.71), verdict(0.69)], min_agreement=0.9)
    assert combined.status == "error"
    assert "did not agree" in combined.reason


#: ADR 0006 §12's table, one row per vote: the statuses, the agreement the
#: amended definition gives them, and the outcome at a floor of `3/5` and of
#: `4/5`. The last three rows are the ones that used to pass — the errors were
#: the "majority" — and the fifth is the amendment's motivating row: four
#: samples that could not judge satisfied `4/5`, and the one that could decided
#: the check alone.
AGREEMENT_ROWS = {
    "3 pass, 2 fail": (("pass",) * 3 + ("fail",) * 2, 0.6, "pass", "error"),
    "2 pass, 2 fail, 1 error": (
        ("pass", "pass", "fail", "fail", "error"),
        0.4,
        "error",
        "error",
    ),
    "3 error, 2 pass": (("error",) * 3 + ("pass",) * 2, 0.4, "error", "error"),
    "3 error, 1 pass, 1 fail": (
        ("error",) * 3 + ("pass", "fail"),
        0.2,
        "error",
        "error",
    ),
    "4 error, 1 pass": (("error",) * 4 + ("pass",), 0.2, "error", "error"),
}

SCORE_FOR = {"pass": 1.0, "fail": 0.0, "error": None}


def voted(statuses: tuple[str, ...]) -> list[Verdict]:
    """A binary vote at the threshold the brief's shape uses, one half — so a
    mean of 3/5 passes, as the table says."""
    return [verdict(SCORE_FOR[status], threshold=0.5) for status in statuses]


@pytest.mark.parametrize("row", sorted(AGREEMENT_ROWS))
def test_an_errored_sample_counts_against_agreement_never_for_it(row: str) -> None:
    statuses, agreement, at_three, at_four = AGREEMENT_ROWS[row]

    three = combine_samples(voted(statuses), min_agreement=0.6)
    four = combine_samples(voted(statuses), min_agreement=0.8)

    assert (three.status, four.status) == (at_three, at_four)
    if three.status != "error":
        assert three.score.metadata["agreement"] == pytest.approx(agreement)
    else:
        assert f"{agreement:.2f} of them share" in three.reason


def test_an_errored_majority_never_decides_the_check() -> None:
    """The motivating row, said as the property it breaks: under the old
    definition a vote whose errors outnumbered every judged side could still
    return pass or fail, decided by the minority that was judged. No floor
    allows that now — because no judged side outnumbers the errors, none can
    reach the floor the errors used to reach for it."""
    for errors in range(3, 5):
        for judged in (("pass",), ("pass", "fail"), ("fail",)):
            statuses = ("error",) * errors + judged
            if len(statuses) > 5:
                continue
            for floor in (0.6, 0.8):
                combined = combine_samples(voted(statuses), min_agreement=floor)
                assert combined.status == "error", (statuses, floor)


def test_the_reason_says_which_side_an_error_counts_on() -> None:
    combined = combine_samples(voted(("error",) * 4 + ("pass",)), min_agreement=0.8)
    assert "4 of 5 could not be judged" in combined.reason
    assert "counts against agreement, never for it" in combined.reason


def test_a_vote_with_no_error_keeps_the_reason_it_always_had() -> None:
    """*Since ADR 0012 §4's amendment of 2026-11-12* the samples that judged
    and disagreed close the reason with what they said, here all `judged`.
    Until then the reason ended at the scores."""
    combined = combine_samples(voted(("pass",) * 3 + ("fail",) * 2), min_agreement=0.8)
    assert combined.reason == (
        "the samples did not agree: 0.60 of them share the majority verdict, "
        "below the required 0.80 (scores: 1.000000, 1.000000, 1.000000, "
        "0.000000, 0.000000); every sample: judged"
    )


def _failing(reason: str) -> Verdict:
    return Verdict(
        score=Score(name="rubric", score=0.0),
        threshold=0.7,
        status="fail",
        reason=reason,
        assertion_id="id-rubric",
    )


def test_samples_that_all_failed_keep_each_reason() -> None:
    """Every sample failed, each for a reason of its own: the reason closes
    with each one, as it does where samples disagreed. Before, it was
    *mean of 3 samples (0, 0, 0)* and nothing said why. Mutation: dropping
    `statuses == {"fail"}` from `_said` turns it red. (P-1795)"""
    combined = combine_samples(
        [_failing("too long"), _failing("no refund window"), _failing("too long")],
        min_agreement=0.6,
    )
    assert combined.status == "fail"
    assert combined.reason == (
        "mean of 3 samples (0.000000, 0.000000, 0.000000); 2 samples: too long; "
        "1 sample: no refund window"
    )


def test_samples_that_all_failed_for_one_reason_give_that_reason() -> None:
    combined = combine_samples([_failing("too long")] * 3, min_agreement=0.6)
    assert combined.reason == "too long"


def test_samples_that_all_passed_keep_the_mean_alone() -> None:
    """Unchanged: a pass for three reasons is a pass, and the mean says it."""
    passing = [
        Verdict(
            score=Score(name="rubric", score=1.0),
            threshold=0.7,
            status="pass",
            reason=reason,
            assertion_id="id-rubric",
        )
        for reason in ("a", "b", "c")
    ]
    combined = combine_samples(passing, min_agreement=0.6)
    assert combined.reason == "mean of 3 samples (1.000000, 1.000000, 1.000000)"


def test_a_clean_vote_agrees_exactly_as_it_did() -> None:
    """Byte identity for every run with no errored sample: over every pass/fail
    vote of two to six samples, the amended agreement is the old one —
    the largest status count over the samples, errors eligible — so no stored
    run, baseline or measured threshold without an error moves."""
    from collections import Counter
    from itertools import product

    for n in range(2, 7):
        for statuses in product(("pass", "fail"), repeat=n):
            old = max(Counter(statuses).values()) / n
            combined = combine_samples(voted(statuses), min_agreement=0.5)
            assert combined.score.metadata["agreement"] == old, statuses


def test_the_recorded_metadata_is_all_numbers() -> None:
    combined = combine_samples(
        [verdict(0.90), verdict(0.80), verdict(0.85)], min_agreement=0.6
    )
    metadata = combined.score.metadata
    assert set(metadata) == {
        "samples",
        "agreement",
        "spread",
        "errored_samples",
        "scores",
        "judgements",
        "in_favour",
    }
    assert metadata["samples"] == 3
    assert (metadata["judgements"], metadata["in_favour"]) == (3, 3)
    assert metadata["scores"] == [0.90, 0.80, 0.85]


def test_measurements_that_disagree_are_dropped_rather_than_guessed() -> None:
    """There is no honest way to average two different strings, so a key the
    samples do not agree on does not survive."""

    def with_meta(score: float, **extra: object) -> Verdict:
        base = verdict(score)
        return Verdict(
            score=Score(name=base.score.name, score=score, metadata=extra),
            threshold=base.threshold,
            status=base.status,
            reason=base.reason,
            assertion_id=base.assertion_id,
        )

    combined = combine_samples(
        [
            with_meta(0.9, model="a", tokens=10),
            with_meta(0.8, model="b", tokens=20),
        ],
        min_agreement=1.0,
    )
    assert "model" not in combined.score.metadata  # disagreed
    assert combined.score.metadata["tokens"] == pytest.approx(15.0)  # averaged


def test_a_measurement_every_sample_agrees_on_is_kept_as_is() -> None:
    def with_meta(score: float, **extra: object) -> Verdict:
        base = verdict(score)
        return Verdict(
            score=Score(name=base.score.name, score=score, metadata=extra),
            threshold=base.threshold,
            status=base.status,
            reason=base.reason,
            assertion_id=base.assertion_id,
        )

    combined = combine_samples(
        [with_meta(0.9, model="claude"), with_meta(0.8, model="claude")],
        min_agreement=1.0,
    )
    assert combined.score.metadata["model"] == "claude"


def said(score: float, reason: str) -> Verdict:
    """A judged sample with its own reason: `verdict` gives every judged
    sample the same one, which the fold now says alone."""
    return replace(verdict(score), reason=reason)


def test_the_combined_score_is_the_mean() -> None:
    combined = combine_samples(
        [said(0.90, "a"), said(0.80, "b"), said(0.70, "c")], min_agreement=0.6
    )
    assert combined.score.score == pytest.approx(0.8)
    assert "mean of 3 samples" in combined.reason


def test_samples_that_all_said_the_same_say_it_and_no_mean() -> None:
    """Three samples that each said one thing said that thing: the mean is on
    the score and its samples, and the reason is what a reader of the case
    needs. Found on a hand-written multi-turn agent in Python."""
    combined = combine_samples(
        [verdict(0.9), verdict(0.8), verdict(0.9)], min_agreement=0.5
    )
    assert combined.reason == "judged"
    assert combined.score.samples == (0.9, 0.8, 0.9)
    # An errored sample is not the same thing said: the mean comes back.
    errored = combine_samples(
        [verdict(0.9), verdict(None, reason="judged"), verdict(0.9)],
        min_agreement=0.5,
    )
    assert errored.reason.startswith("mean of 3 samples"), errored.reason


# --------------------------------------------------------------------------- #
# Disagreement is `error`, not `fail`
# --------------------------------------------------------------------------- #


def test_below_the_floor_the_outcome_is_error_and_lists_the_scores() -> None:
    """A judgement that does not repeat is not a failure, it is a judgement that
    could not be given."""
    combined = combine_samples(
        [verdict(0.95), verdict(0.20), verdict(0.90)], min_agreement=0.9
    )
    assert combined.status == "error"
    assert combined.passed is False
    assert combined.score.score is None
    assert "0.950000" in combined.reason and "0.200000" in combined.reason


def test_a_suite_too_noisy_to_trust_cannot_be_promoted(tmp_path: Path) -> None:
    """The consequence that matters: an unstable check keeps the suite from ever
    becoming a reference."""
    from digline.host import REFUSALS
    from digline.store import FileResultStore

    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[
            LlmRubric(
                rubric="ok?",
                judge=wobbling_judge(0.95, 0.20, 0.90),
                threshold=0.7,
                tolerance=0.05,
            )
        ],
        cases=[Case(id="one")],
        samples=3,
        # With three samples the reachable floors are 1/3, 2/3 and 3/3. "Too
        # noisy to trust" means unanimity here — there is no 0.9 to reach for,
        # which is the whole point of refusing one.
        min_agreement="3/3",
    )
    run = execute(suite, steady_target, created_at=CREATED)
    assert run.results[0].verdicts[0].status == "error"

    store = FileResultStore(tmp_path)
    # Refused, and by name; which refusal is not the argument. Its one case
    # errored, so the run judged nothing too, and that is refused first.
    # (ADR 0049 §5)
    with pytest.raises(REFUSALS, match="one"):
        store.promote_baseline(
            store.write_run(run),
            suite.config_hash(),
            expected_baseline=None,
            promoted_at="2026-01-02T09:00:00+00:00",
            declared=None,
        )


def test_when_every_sample_errors_the_result_says_so() -> None:
    combined = combine_samples([verdict(None), verdict(None)], min_agreement=0.5)
    assert combined.status == "error"
    assert "no sample could be judged" in combined.reason


# --------------------------------------------------------------------------- #
# ...and says what the samples said (the twin of the target's mute reply)
# --------------------------------------------------------------------------- #
#
# The summary sentence is true and stays. What it must not do is *replace* the
# cause: since 0.8.0 a mute judge names the ending the provider declared and
# what to do about it, and a `Repeated` check was the one place that sentence
# never reached the run file.


def test_one_shared_cause_is_named_under_the_summary() -> None:
    mute = "the judge returned no text: output hit the max_tokens cap (512 of 512)"
    combined = combine_samples(
        [verdict(None, reason=mute) for _ in range(3)], min_agreement=0.5
    )
    assert combined.reason == f"no sample could be judged over 3 attempts: {mute}"


def test_causes_that_differ_are_reported_as_a_distribution() -> None:
    """The dominant one alone would hide the cause that appeared once — which is
    the one worth seeing, because the check is not flaky in one way, it is
    failing in two."""
    combined = combine_samples(
        [
            verdict(None, reason="hit the cap"),
            verdict(None, reason="was filtered"),
            verdict(None, reason="hit the cap"),
        ],
        min_agreement=0.5,
    )
    assert combined.reason == (
        "no sample could be judged over 3 attempts, for 2 different reasons — "
        "2 of 3: hit the cap; 1 of 3: was filtered"
    )


def test_a_partial_mean_names_what_its_errored_sample_said() -> None:
    """Some samples were judged, so there is a mean and the fold reports it —
    and, after it, what the sample that could not be judged said, in the form
    `_all_errored` gives it.

    **This was once deliberately not done.** When `_all_errored` landed
    (a071ac7, 2026-09-11), this test was named `the_partial_case_is_untouched`
    and said "Nothing here changed": the partial case was left out of that
    change on purpose, and kept the bare word `error`. #655 reversed that
    choice, because the sample that errored beside judged ones is the one most
    worth explaining, and one such sample reached a promoted baseline (#600)."""
    combined = combine_samples(
        [verdict(0.9), verdict(None, reason="hit the cap"), verdict(0.9)],
        min_agreement=0.5,
    )
    assert combined.status == "pass"
    assert combined.reason == (
        "mean of 3 samples (0.900000, error, 0.900000); "
        "1 of 3 could not be judged: hit the cap"
    )
    assert combined.score.metadata["errored_samples"] == 1


def test_a_partial_mean_reports_differing_causes_as_a_distribution() -> None:
    combined = combine_samples(
        [
            verdict(0.9),
            verdict(None, reason="hit the cap"),
            verdict(None, reason="was filtered"),
            verdict(0.9),
        ],
        min_agreement=0.5,
    )
    assert combined.reason == (
        "mean of 4 samples (0.900000, error, error, 0.900000); "
        "2 of 4 could not be judged, for 2 different reasons — "
        "1 of 4: hit the cap; 1 of 4: was filtered"
    )


def test_a_partial_mean_with_nothing_to_say_keeps_the_count_alone() -> None:
    """The twin of `_all_errored`'s blank case: the count is still the truth,
    and a dangling colon is not."""
    combined = combine_samples(
        [verdict(0.9), verdict(None, reason="  "), verdict(0.9)], min_agreement=0.5
    )
    assert combined.reason == (
        "mean of 3 samples (0.900000, error, 0.900000); 1 of 3 could not be judged"
    )


def test_a_mean_with_no_errored_sample_keeps_the_reason_it_always_had() -> None:
    """Byte for byte: the reasons are added only where a sample errored, so
    every run without one records the sentence it always did."""
    combined = combine_samples(
        [said(0.9, "a"), said(0.8, "a, again"), said(0.9, "a")], min_agreement=0.5
    )
    assert combined.reason == "mean of 3 samples (0.900000, 0.800000, 0.900000)"


def test_a_vote_that_did_not_agree_names_what_its_errored_sample_said() -> None:
    """The rule first, then what happened: the free text closes the sentence,
    so the cause is in the one form `_all_errored` already uses."""
    combined = combine_samples(
        [
            verdict(1.0, threshold=0.5),
            verdict(None, threshold=0.5, reason="hit the cap"),
            verdict(0.0, threshold=0.5),
        ],
        min_agreement=0.67,
    )
    assert combined.status == "error"
    assert combined.reason == (
        "the samples did not agree: 0.33 of them share the majority verdict, "
        "below the required 0.67 (scores: 1.000000, error, 0.000000); "
        "an errored sample counts against agreement, never for it; "
        "1 of 3 could not be judged: hit the cap; every sample: judged"
    )


def test_a_vote_that_did_not_agree_reports_differing_causes_as_a_distribution() -> None:
    combined = combine_samples(
        [
            verdict(1.0, threshold=0.5),
            verdict(None, threshold=0.5, reason="hit the cap"),
            verdict(None, threshold=0.5, reason="was filtered"),
            verdict(0.0, threshold=0.5),
        ],
        min_agreement=0.75,
    )
    assert combined.reason == (
        "the samples did not agree: 0.25 of them share the majority verdict, "
        "below the required 0.75 (scores: 1.000000, error, error, 0.000000); "
        "an errored sample counts against agreement, never for it; "
        "2 of 4 could not be judged, for 2 different reasons — "
        "1 of 4: hit the cap; 1 of 4: was filtered; every sample: judged"
    )


def test_a_sample_with_nothing_to_say_leaves_the_summary_alone() -> None:
    """`Verdict.reason` is mandatory, so an empty one cannot exist — but a
    blank one can, and a third-party assertion is where it would come from. The
    summary is still the truth, and a dangling colon is not."""
    combined = combine_samples(
        [verdict(None, reason="   "), verdict(None, reason=" ")], min_agreement=0.5
    )
    assert combined.reason == "no sample could be judged over 2 attempts"


class MuteJudge(ScoreJudge):
    """The adaptive grader that spent its whole budget thinking and said
    nothing.

    The real base rather than a callable that raises a copy of the sentence: the
    claim under test is that *the 0.8.0 sentence* survives the fold, and a
    hand-written imitation of it would keep passing after the real one moved.
    """

    def __init__(self) -> None:
        super().__init__(
            "fake-1",
            max_tokens=512,
            pricing=Pricing(per_model={"fake-1": ModelPrice(1.0, 2.0)}),
        )

    def _complete(self, system: str, prompt: str) -> Completion:
        return Completion(
            text="",
            usage=Usage(input_tokens=10, output_tokens=512),
            finish="length",
        )


def test_a_repeated_check_carries_the_judges_own_diagnosis() -> None:
    """End to end, which is the claim that matters: `Repeated` around a mute
    judge reaches the run document naming the ending and the fix."""
    combined = Repeated(
        inner=LlmRubric(rubric="ok?", judge=MuteJudge(), threshold=0.7, tolerance=0.05),
        samples=3,
        min_agreement="2/3",
    )(EvaluatorInputs(output="Rome"))

    assert combined.status == "error"
    assert combined.score.score is None
    assert "no sample could be judged over 3 attempts" in combined.reason
    assert "the judge returned no text" in combined.reason
    assert "raise max_tokens" in combined.reason


def test_the_document_renders_the_reason_it_is_given() -> None:
    """No output change is expected from any of this: the wire and the report
    render whatever `reason` says, and what moved is what `reason` says."""
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[
            Repeated(
                inner=LlmRubric(
                    rubric="ok?", judge=MuteJudge(), threshold=0.7, tolerance=0.05
                ),
                samples=2,
                min_agreement="2/2",
            )
        ],
        cases=[Case(id="one")],
    )
    run = execute(suite, steady_target, created_at=CREATED)
    document = json.loads(run_to_json(run))
    (case,) = document["results"]
    (check,) = case["verdicts"]
    assert "raise max_tokens" in check["reason"]


# --------------------------------------------------------------------------- #
# Repeated: the judge, not the system
# --------------------------------------------------------------------------- #


def test_repeated_asks_the_inner_assertion_several_times() -> None:
    inner = LlmRubric(
        rubric="ok?",
        judge=wobbling_judge(0.90, 0.80, 0.85),
        threshold=0.7,
        tolerance=0.05,
    )
    combined = Repeated(inner=inner, samples=3, min_agreement="2/3")(
        EvaluatorInputs(output="Rome")
    )
    assert combined.score.metadata["samples"] == 3
    assert combined.score.score == pytest.approx(0.85)


def test_repeated_borrows_the_inner_threshold_and_tolerance() -> None:
    inner = LlmRubric(
        rubric="ok?", judge=wobbling_judge(0.9), threshold=0.75, tolerance=0.04
    )
    wrapper = Repeated(inner=inner, samples=2, min_agreement=1.0)
    assert (wrapper.threshold, wrapper.tolerance) == (0.75, 0.04)
    assert wrapper.accepts == inner.accepts
    assert wrapper.name == inner.name


def test_repeated_carries_its_own_identity() -> None:
    """Wrapping is a configuration change loud enough to show as new + missing:
    the right way for "this check is now judged three times" to reach a
    reviewer."""
    inner = LlmRubric(
        rubric="ok?", judge=wobbling_judge(0.9), threshold=0.7, tolerance=0.05
    )
    wrapper = Repeated(inner=inner, samples=3, min_agreement="2/3")
    assert wrapper.identity != inner.identity

    verdict_out = wrapper(EvaluatorInputs(output="Rome"))
    assert verdict_out.assertion_id == wrapper.identity


def test_repeated_refuses_a_pointless_repetition() -> None:
    inner = Contains(needle="Rome")
    with pytest.raises(ValueError, match="at least 2"):
        Repeated(inner=inner, samples=1, min_agreement=1.0)
    with pytest.raises(ValueError, match=r"outside \(0, 1\]"):
        Repeated(inner=inner, samples=3, min_agreement=0.0)


# --------------------------------------------------------------------------- #
# The suite has to declare what it accepts
# --------------------------------------------------------------------------- #


def test_sampling_without_a_declared_floor_is_refused() -> None:
    """Same reason `LlmRubric.tolerance` is mandatory: a floor on a noisy value
    that nobody chose is a green light nobody gave."""
    with pytest.raises(ValueError, match="without\n?\\s*declaring min_agreement"):
        Suite(
            tenant="acme",
            environment="dev",
            name="qa",
            assertions=[Contains(needle="Rome")],
            cases=[Case(id="one")],
            samples=3,
        )


def test_zero_samples_are_refused() -> None:
    with pytest.raises(ValueError, match="at least"):
        Suite(
            tenant="acme",
            environment="dev",
            name="qa",
            assertions=[Contains(needle="Rome")],
            cases=[Case(id="one")],
            samples=0,
        )


def test_samples_and_the_floor_change_the_config_hash() -> None:
    """Comparable but not promotable: a baseline taken at one sample is not a
    reference for a suite that now takes three."""
    checks = [Contains(needle="Rome")]
    once = config_hash(checks)
    thrice = config_hash(checks, samples=3, min_agreement=0.9)
    stricter = config_hash(checks, samples=3, min_agreement=1.0)
    assert len({once, thrice, stricter}) == 3


def test_the_default_config_hash_is_unchanged_by_the_new_arguments() -> None:
    """A suite that never mentions sampling must hash exactly as it did."""
    checks = [Contains(needle="Rome")]
    assert config_hash(checks) == config_hash(checks, samples=1, min_agreement=None)


# --------------------------------------------------------------------------- #
# The driver samples the target
# --------------------------------------------------------------------------- #


def test_the_target_is_called_once_per_sample_per_case() -> None:
    seen: list[str] = []

    def counting(case: Case) -> Response:
        seen.append(case.id)
        return Response(output="Rome", cost_usd=0.01)

    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains(needle="Rome")],
        cases=[Case(id="one"), Case(id="two")],
        samples=3,
        min_agreement=1.0,
    )
    execute(suite, counting, created_at=CREATED)
    assert seen == ["one", "one", "one", "two", "two", "two"]


def test_a_target_that_fails_once_errors_the_whole_case() -> None:
    """A target that cannot answer has not answered, and a partly-sampled case
    would be a weaker measurement claiming to be the declared one."""
    attempts = {"n": 0}

    def flaky(case: Case) -> Response:
        attempts["n"] += 1
        if attempts["n"] == 2:
            raise TimeoutError("second call timed out")
        return Response(output="Rome", cost_usd=0.01)

    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains(needle="Rome")],
        cases=[Case(id="one")],
        samples=3,
        min_agreement=1.0,
    )
    run = execute(suite, flaky, created_at=CREATED)
    verdicts = run.results[0].verdicts
    assert all(v.status == "error" for v in verdicts)
    assert "TimeoutError" in verdicts[0].reason


def test_a_suspended_case_is_not_sampled_at_all() -> None:
    seen: list[str] = []

    def counting(case: Case) -> Response:
        seen.append(case.id)
        return Response(output="Rome", cost_usd=0.01)

    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains(needle="Rome")],
        cases=[Case(id="live"), Case(id="parked", suspended="ticket 412")],
        samples=3,
        min_agreement=1.0,
    )
    execute(suite, counting, created_at=CREATED)
    assert seen == ["live", "live", "live"]


# --------------------------------------------------------------------------- #
# "k out of n" (friction 11)
# --------------------------------------------------------------------------- #


def test_a_decimal_that_no_count_can_produce_is_refused() -> None:
    """It happened twice inside one hour of writing a real suite: `0.67` for two
    out of three, which is *above* 2/3, so every two-vote case errored for the
    opposite of the intended reason."""
    inner = Contains(needle="Rome")
    with pytest.raises(ValueError, match="3 samples cannot produce"):
        Repeated(inner=inner, samples=3, min_agreement=0.67)
    with pytest.raises(ValueError, match="1/3 = 0.333333, 2/3 = 0.666667"):
        Repeated(inner=inner, samples=3, min_agreement=0.67)


def test_the_fraction_may_be_written_as_one() -> None:
    from fractions import Fraction

    inner = Contains(needle="Rome")
    written = Repeated(inner=inner, samples=3, min_agreement="2/3")
    typed = Repeated(inner=inner, samples=3, min_agreement=Fraction(2, 3))
    assert written.min_agreement == pytest.approx(2 / 3)
    assert written.identity == typed.identity


def test_an_unreachable_fraction_is_refused_too() -> None:
    """The value is refused, not the notation: `"2/4"` is as impossible with
    three samples as `0.67` is."""
    with pytest.raises(ValueError, match="3 samples cannot produce"):
        Repeated(inner=Contains(needle="Rome"), samples=3, min_agreement="2/4")


def test_a_suite_refuses_the_same_decimal() -> None:
    with pytest.raises(ValueError, match="5 samples cannot produce"):
        Suite(
            tenant="acme",
            environment="dev",
            name="qa",
            assertions=[Contains(needle="Rome")],
            cases=[Case(id="one")],
            samples=5,
            min_agreement=0.5,
        )


def test_the_exact_decimal_is_accepted_because_it_is_the_value() -> None:
    """`2/5` is exact in decimal, so `0.4` is right — it was right by luck
    before, and now it is right by check."""
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains(needle="Rome")],
        cases=[Case(id="one")],
        samples=5,
        min_agreement=0.4,
    )
    assert suite.min_agreement == pytest.approx(2 / 5)


def test_a_check_that_passes_alone_still_passes_folded() -> None:
    """Found writing the `prompt-first` example, not writing the engine.

    Three samples of exactly `0.7` against a threshold of `0.7` average to
    `0.6999999999999998`. The fold judged the unrounded mean and said `fail`;
    `Verdict` rounds the score to `0.7` and refuses a `fail` that its own score
    contradicts — so a rubric that passes on its own turned into `error` the
    moment it was wrapped in `Repeated`. Thresholds are round numbers and rubric
    scores land on them, so this is the ordinary case, not the exotic one.
    """
    on_the_nose = LlmRubric(
        rubric="r",
        judge=lambda prompt: JudgeReply(score=0.4 + 0.3 * 0 + 0.3 * 1, reason="x"),
        threshold=0.7,
        tolerance=0.1,
    )
    alone = on_the_nose(EvaluatorInputs(output="hello"))
    assert alone.status == "pass"

    folded = Repeated(inner=on_the_nose, samples=3, min_agreement="2/3")(
        EvaluatorInputs(output="hello")
    )
    assert folded.status == "pass", "wrapping a passing check must not fail it"
    assert folded.score.score == 0.7


def test_the_folded_score_is_the_one_the_verdict_carries() -> None:
    """The general rule behind it: whatever decides the status has to be the
    number the reader sees, or the two can disagree."""
    scores = iter([0.1, 0.2, 0.30000000000000004])
    drifting = LlmRubric(
        rubric="r",
        judge=lambda prompt: JudgeReply(score=next(scores), reason="x"),
        threshold=0.2,
        tolerance=0.5,
    )
    folded = Repeated(inner=drifting, samples=3, min_agreement="1/3")(
        EvaluatorInputs(output="hello")
    )
    assert folded.score.score is not None
    expected = "pass" if folded.score.score >= folded.threshold else "fail"
    assert folded.status == expected
