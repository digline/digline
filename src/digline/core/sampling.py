"""Sampling: what to do when the same question, asked twice, answers twice.

Two different kinds of noise, and they are not the same problem:

- **The judge varies** on one output. `Repeated` wraps an assertion and asks it
  several times.
- **The system varies** on one input. That needs several calls to the target,
  which only the driver can make; it hands the resulting verdicts here.

Both end at `combine_samples`, so one definition of agreement serves both.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from statistics import fmean
from typing import ClassVar, cast

from digline.core.assertions import (
    FIRST_FAILED_STEP,
    AssertionBase,
    dataclass_identity,
)
from digline.core.protocols import Assertion
from digline.core.ratio import Ratio, as_agreement, as_count
from digline.core.refused import RefusedError
from digline.core.types import (
    STORAGE_STEP,
    CheckKind,
    EvaluatorInputs,
    Origin,
    OutputKind,
    Score,
    Status,
    Verdict,
    at_precision,
    declared_floor,
    meets,
    within,
)

__all__ = [
    "APPLIED_KEY",
    "AT_LEAST_KEY",
    "AT_LEAST_OF_KEY",
    "COST_KEY",
    "IN_FAVOUR_KEY",
    "JUDGEMENTS_KEY",
    "JUDGEMENT_THRESHOLD_KEY",
    "MEAN_SCORE_KEY",
    "NOT_APPLICABLE_KEY",
    "TOTAL_COST_KEY",
    "Repeated",
    "budget_exceedances",
    "combine_samples",
    "said_each_sample",
    "counted",
    "declared_at_least",
    "directions",
    "fold_judgements",
    "judged",
    "judgements_per_answer",
    "on_the_line",
    "origin",
]

#: The one metadata key whose *total* across samples is reported.
#:
#: Not a generic rule and not magic: cost is money, and sampling multiplies the
#: bill while `CostBudget` — correctly — keeps judging one call at a time. The
#: value summed here was written by the assertions themselves, so everything in
#: `Score.metadata` still originates from something that measured it.
COST_KEY = "cost_usd"
TOTAL_COST_KEY = "total_cost_usd"

#: How many single judgements a folded verdict rests on, and how many of them
#: passed: a `Repeated` of 3 under `Suite(samples=2)` is 6 and however many of
#: the 6 passed. Summed through every fold, so the outer fold keeps what the
#: inner one counted; its `scores` are the inner means and could not say it.
JUDGEMENTS_KEY = "judgements"
IN_FAVOUR_KEY = "in_favour"

#: Where the check did not apply to some sample, and only there: how many of
#: `samples` it did apply to, which is what the mean, the interval and the
#: agreement are over, and how many single judgements said it does not, summed
#: through every fold as the two counts above are. (ADR 0092 §4)
APPLIED_KEY = "applied_samples"
NOT_APPLICABLE_KEY = "not_applicable_judgements"

#: What a check that declares `at_least = "k/n"` records beside its count
#: (ADR 0067 §7, by the ruling of 2026-11-23, P-1719): k and n, as two numbers
#: so they cross a boundary as every other count does (`travels`); the mean of
#: the judgements, which the score was before the count replaced it; and the
#: threshold each judgement was held to, which `threshold` no longer says.
AT_LEAST_KEY = "at_least"
AT_LEAST_OF_KEY = "at_least_of"
MEAN_SCORE_KEY = "mean_score"
JUDGEMENT_THRESHOLD_KEY = "judgement_threshold"


def _agreement(statuses: Sequence[Status]) -> float:
    """The fraction of *all* the samples that reached the majority judged
    verdict.

    **This is the definition, and it was chosen over the alternatives.** Not the
    variance of the scores, nor the width of the spread, because agreement
    answers the question a reader actually has: *would this check have said the
    same thing if I had run it again?*

    A rubric whose scores wobble between 0.80 and 0.88 is noisy and harmless; one
    that wobbles between 0.69 and 0.71 across a threshold of 0.70 is not, and only
    agreement tells the two apart. The spread is reported alongside for whoever
    wants the other view.

    **Only `pass` and `fail` can be the majority.** An errored sample is in the
    denominator and never in the numerator: it counts against agreement, never
    for it. Counted like the other two, four samples that could not judge would
    "agree" and let the fifth decide the check alone — which is what happened
    until ADR 0006 §12, and which no decision had ever chosen. With no errored
    sample the two definitions are the same number.

    **A sample the check did not apply to is no vote**, for or against, and is
    in neither the numerator nor the denominator. (ADR 0092 §4)

    Only the size of the majority matters, not which side it is, so a tie needs
    no breaking.
    """
    votes = [status for status in statuses if status != "not_applicable"]
    judged = Counter(status for status in votes if status != "error")
    return max(judged.values(), default=0) / len(votes)


def _numeric(verdicts: Sequence[Verdict], key: str) -> list[float]:
    """The values of `key` across the samples, when every one of them measured
    it as a number. Booleans are excluded: `isinstance(True, int)` is true in
    Python, and averaging flags is meaningless."""
    found: list[float] = []
    for verdict in verdicts:
        value = verdict.score.metadata.get(key)
        if isinstance(value, bool) or not isinstance(value, int | float):
            return []
        found.append(float(value))
    return found


def _judgement_counts(verdicts: Sequence[Verdict]) -> dict[str, int]:
    """`judgements` and `in_favour` over `verdicts`: a sample that is itself a
    fold brings its own two counts, and any other sample is one judgement if it
    returned a pass or a fail, in favour if it passed. An errored leaf sample
    judged nothing and counts in neither. One that said the check does not
    apply counts in a third, written only where there is one. (ADR 0092 §4)"""
    judged = in_favour = not_applicable = 0
    for verdict in verdicts:
        inner = (
            verdict.score.metadata.get(JUDGEMENTS_KEY),
            verdict.score.metadata.get(IN_FAVOUR_KEY),
        )
        if all(isinstance(n, int) and not isinstance(n, bool) for n in inner):
            judged += cast(int, inner[0])
            in_favour += cast(int, inner[1])
            not_applicable += _count(verdict, NOT_APPLICABLE_KEY)
        elif verdict.status == "not_applicable":
            not_applicable += 1
        elif verdict.status != "error":
            judged += 1
            in_favour += verdict.status == "pass"
    return {
        JUDGEMENTS_KEY: judged,
        IN_FAVOUR_KEY: in_favour,
        **({NOT_APPLICABLE_KEY: not_applicable} if not_applicable else {}),
    }


def _folded_metadata(verdicts: Sequence[Verdict]) -> Mapping[str, object]:
    """What the samples measured, carried through the fold.

    Without this the combined verdict would keep only the sampling statistics
    and drop `cost_usd`, `max_usd`, `ratio` — the raw values a budget records,
    and the whole reason its score is graded rather than binary. Sampling must
    not cost the reader the facts.

    The rule matches the one used for the score itself: **numbers are averaged**
    — which leaves a constant like a declared cap untouched and turns a measured
    cost into the mean per call. Anything else is kept when every sample agrees
    on it and dropped when they disagree, because there is no honest way to
    average two different strings. `first_failed_step` is a number and a
    position: the mean of steps 2 and 4 names a step nobody failed at, so it is
    kept only where the samples agree. (ADR 0091 §4)
    """
    if not verdicts:
        return {}
    shared = set(verdicts[0].score.metadata)
    for verdict in verdicts[1:]:
        shared &= set(verdict.score.metadata)

    folded: dict[str, object] = {}
    for key in sorted(shared):
        numbers = [] if key == FIRST_FAILED_STEP else _numeric(verdicts, key)
        if numbers:
            folded[key] = fmean(numbers)
            continue
        values = [v.score.metadata[key] for v in verdicts]
        if all(value == values[0] for value in values[1:]):
            folded[key] = values[0]
    return folded


def _all_errored(verdicts: Sequence[Verdict]) -> str:
    """The summary sentence, carrying the cause the samples themselves gave.

    "No sample could be judged over 3 attempts" is true and worth saying — it is
    the fact that decides the status — but on its own it *replaced* what each
    sample had reported, and what each sample had reported was the whole
    diagnosis: since 0.8.0 a mute judge says which ending the provider declared
    and what to do about it, and a `Repeated` check was the one place that
    sentence never reached the run file.

    **Grouped on the sentence, not on a cause code**, because the samples give
    sentences and a cause code would be a second vocabulary to keep in step. Two
    samples truncated at the same cap produce the same string and count as one
    reason; two truncated at different token counts do not, and saying so twice
    is more honest than a grouping that pretends to know they are the same.

    **The distribution, not the dominant one.** With a handful of samples the
    whole of it fits in a sentence, and "2 of 3 hit the cap, 1 of 3 was filtered"
    is the shape an operator acts on: the one it hides — a cause that appeared
    once — is exactly the one worth seeing, because the run is not flaky in one
    way, it is failing in two. Most common first, and ties keep the order the
    samples came in, so the sentence is deterministic for a given run.

    The grouping is `_causes`, which the partially judged fold uses too.
    """
    return f"no sample could be judged over {len(verdicts)} attempts{_causes(verdicts)}"


def _causes(verdicts: Sequence[Verdict]) -> str:
    """What the errored samples among `verdicts` said, as the tail of a sentence
    that has just counted them: `": <cause>"` for one cause, the distribution for
    several, and nothing when none said anything — a dangling colon is not a
    cause. Counted over *all* the samples, so "1 of 4" reads against the same
    total as the sentence it closes.

    **One form, wherever an errored sample is reported** (#655). It was
    `_all_errored`'s alone, and the partially judged fold wrote the bare word
    `error` and dropped the cause; a second form for the same fact is the defect
    this function exists to prevent.
    """
    attempts = len(verdicts)
    causes = Counter(
        v.reason.strip() for v in verdicts if v.status == "error" and v.reason.strip()
    )
    if not causes:
        return ""
    if len(causes) == 1:
        return f": {next(iter(causes))}"
    spread = "; ".join(
        f"{count} of {attempts}: {cause}" for cause, count in causes.most_common()
    )
    return f", for {len(causes)} different reasons — {spread}"


def _errored_clause(verdicts: Sequence[Verdict]) -> str:
    """The clause that closes a partially judged fold's reason: how many samples
    could not be judged, then what they said. Free text last, so nothing the
    samples wrote ever sits inside digline's own sentence. Empty when every
    sample was judged, so such a fold keeps the reason it always had."""
    errored = sum(1 for v in verdicts if v.status == "error")
    if not errored:
        return ""
    return f"; {errored} of {len(verdicts)} could not be judged{_causes(verdicts)}"


def _rendered(verdicts: Sequence[Verdict]) -> str:
    return ", ".join(
        "error" if v.score.score is None else f"{v.score.score:.6f}" for v in verdicts
    )


#: How the reason of a fold opens where the check did not apply to some sample.
#: What follows it is about the samples it did apply to. (ADR 0092 §4)
APPLIED_OPENING = "the check applied to {applied} of {samples} samples: "


def _none_applied(verdicts: Sequence[Verdict]) -> Verdict:
    """The fold of samples none of which was judged, at least one because the
    check did not apply to it.

    Not applicable, unless a sample errored: that one might have been the one
    the rule was about, so the answer is still owed, and it is an error.
    (ADR 0092 §4)
    """
    first = verdicts[0]
    errored = sum(1 for v in verdicts if v.status == "error")
    reasons = {v.reason for v in verdicts}
    return replace(
        first,
        score=Score(
            name=first.score.name,
            score=None,
            metadata={
                **_folded_metadata([v for v in verdicts if v.status != "error"]),
                "samples": len(verdicts),
                "errored_samples": errored,
                APPLIED_KEY: errored,
                **_judgement_counts(verdicts),
            },
        ),
        status="error" if errored else "not_applicable",
        reason=(
            f"the check applied to none of the {len(verdicts) - errored} samples "
            f"that could be read{_errored_clause(verdicts)}"
            if errored
            else next(iter(reasons))
            if len(reasons) == 1
            else f"the check applied to none of the {len(verdicts)} samples"
            f"{_each_said(verdicts)}"
        ),
    )


def combine_samples(
    verdicts: Sequence[Verdict], *, min_agreement: float, each: bool = False
) -> Verdict:
    """Fold repeated verdicts for one check into the one that gets recorded.

    **With a single sample this is the identity function.** Sampling must not
    change a run that does not sample: the verdict is returned untouched, with
    no metadata added, so a suite left at `samples=1` produces the same bytes it
    produced before sampling existed.

    Otherwise:

    - the score is the **mean of the per-sample scores**, so a budget still
      judges what one call cost — which is what the user pays per answer — and
      raising `samples` never trips `CostBudget` on its own;
    - `agreement` and `spread` say how much the samples disagreed;
    - below `min_agreement` the outcome is **`error`**, not `fail`. A judgement
      that does not repeat is not a failure, it is a judgement that could not be
      given — which is what the third state is for, and it means a suite too
      noisy to trust cannot be promoted to a baseline. An errored sample counts
      against agreement, never for it (ADR 0006 §12), so samples that could not
      judge never outvote the ones that did;
    - with **no** sample judged at all the outcome is `error` too, and the
      reason carries the samples' own cause under the summary — see
      `_all_errored`. Folding must not cost the reader the diagnosis it folded;
    - with **some** samples judged and some errored, the mean's reason and the
      did-not-agree reason both close with how many could not be judged and what
      they said, in the same form — see `_causes` (#655);
    - a sample the check **did not apply to** is no answer to the question and
      is left out: the mean, the interval and the agreement are over the
      others, and the metadata and the reason say how many those were. With no
      sample it applied to, see `_none_applied`. (ADR 0092 §4)

    Metadata carries `samples`, `agreement`, `spread`, `errored_samples` and the
    raw `scores`. All numbers, so all of it crosses a boundary: the software
    house sees how unstable a check is without seeing what it judged. What the
    samples themselves measured is folded in alongside — see
    `_folded_metadata` — so sampling does not cost the reader the raw values.

    The raw scores and the interval they span are also written **on the
    `Score`**, where `compare()` reads them as the noise floor of ADR 0006 §5.
    The same numbers as `metadata["scores"]`, deliberately: the metadata half is
    reported and the fields are acted on, and a rule that acted on a
    stringly-keyed bag is a rule one typo disables silently.

    The scalar is unchanged by all of this. ADR 0006 §2 kept the mean where it
    was — the defect was never that the centre sat in the wrong place, it was
    that one number cannot say how far it moves — so every baseline recorded
    before that ADR records the number this function still computes.

    With `each`, the folded reason ends with what the samples said, each
    distinct reason once and in the order first given, where the check's own
    class asks for it (`SAYS_EACH_SAMPLE`): a check on the steps names the
    tools, and a mean does not. (ADR 0018 §1)
    """
    if not verdicts:
        raise ValueError("combine_samples needs at least one verdict")
    if len(verdicts) == 1:
        return verdicts[0]

    first = verdicts[0]
    scores = [v.score.score for v in verdicts if v.score.score is not None]
    applied = [v for v in verdicts if v.status != "not_applicable"]
    if not scores and len(applied) < len(verdicts):
        return _none_applied(verdicts)
    agreement = _agreement([v.status for v in verdicts])
    # Which samples the scores leave out, in sample order, so a reader can put
    # each score against its sample. Recorded only where some were judged: with
    # none, there is nothing to align. (ADR 0080 §3)
    errored_at = (
        tuple(i for i, v in enumerate(verdicts) if v.status == "error")
        if scores
        else ()
    )
    not_applicable_at = tuple(
        i for i, v in enumerate(verdicts) if v.status == "not_applicable"
    )
    # How many the fold is over, said in the metadata and at the head of the
    # reason, and only where it is not all of them. (ADR 0092 §4)
    over: dict[str, object] = {}
    opening = ""
    if not_applicable_at:
        over = {APPLIED_KEY: len(applied)}
        opening = APPLIED_OPENING.format(applied=len(applied), samples=len(verdicts))

    def failed(reason: str, metadata: Mapping[str, object] | None = None) -> Verdict:
        return Verdict(
            score=Score(
                name=first.score.name,
                score=None,
                metadata=dict(metadata or {}),
                errored_at=errored_at,
                not_applicable_at=not_applicable_at,
            ),
            threshold=first.threshold,
            tolerance=first.tolerance,
            status="error",
            reason=reason,
            assertion_id=first.assertion_id,
            floor_standard_errors=first.floor_standard_errors,
        )

    if not scores:
        return failed(_all_errored(verdicts))
    # Rounded on both sides, like every other limit (ADR 0009 §1 and §7). The
    # reachability guard in `as_agreement` already judged this value at storage
    # precision, and comparing raw quotients here made the two disagree: with
    # three samples `min_agreement=0.666667` was accepted as reachable and then
    # rejected two-of-three as "did not agree: 0.67 ... below the required
    # 0.67". The guard and the gate are one comparison now.
    if not meets(agreement, min_agreement):
        # Said only when it applies, so a vote with no errored sample keeps the
        # sentence it always had. Where it applies it is the sentence a reader
        # needs: four errors in the scores and "0.20 agree" read as a bug
        # unless something says which side an error counts on. The rule comes
        # before the count, so the samples' own words close the sentence. (#655)
        errored = len(applied) - len(scores)
        against = (
            "; an errored sample counts against agreement, never for it"
            f"{_errored_clause(applied)}"
            if errored
            else ""
        )
        return failed(
            f"{opening}the samples did not agree: {agreement:.2f} of them share "
            f"the majority verdict, below the required {min_agreement:.2f} "
            f"(scores: {_rendered(applied)}){against}"
            f"{_said(applied, each=each)}",
            # The counts the fold has just computed, carried onto the verdict
            # that refuses. Without them the one check a reader most needs
            # explained — the one that errored *because* the samples disagreed —
            # is the only one carrying nothing to explain it with, and `spread`
            # cannot tell two directions from three. All numbers, so all of it
            # crosses a boundary by `travels()`. (ADR 0018 §8)
            metadata={
                "samples": len(verdicts),
                "agreement": agreement,
                "errored_samples": errored,
                "scores": list(scores),
                **_judgement_counts(verdicts),
                **over,
            },
        )

    # Rounded *before* the status is decided, because `Verdict` rounds the
    # score and then checks the status against it. Deciding from the unrounded
    # mean lets the two disagree at the boundary: three samples of exactly 0.7
    # average to 0.6999999999999998, which is `fail` before rounding and `pass`
    # after — and the Verdict refuses to exist, so a check that passes on its
    # own becomes an `error` the moment it is wrapped. (friction 31)
    mean = at_precision(fmean(scores))
    metadata: dict[str, object] = dict(_folded_metadata(applied))
    metadata.update(
        {
            "samples": len(verdicts),
            "agreement": agreement,
            "spread": max(scores) - min(scores),
            "errored_samples": len(applied) - len(scores),
            "scores": list(scores),
            **_judgement_counts(verdicts),
            **over,
        }
    )
    # What was spent on a sample the check did not apply to was spent.
    costs = _numeric(
        [
            v
            for v in verdicts
            if v.status != "not_applicable" or COST_KEY in v.score.metadata
        ],
        COST_KEY,
    )
    if costs:
        metadata[TOTAL_COST_KEY] = sum(costs)

    return Verdict(
        score=Score(
            name=first.score.name,
            score=mean,
            metadata=metadata,
            # The samples that *were judged*, in the order they were produced.
            # An errored sample contributes nothing to an interval it has no
            # value in; `errored_samples` above is where its absence is counted.
            samples=tuple(scores),
            sample_min=min(scores),
            sample_max=max(scores),
            # **A fold of folds is stamped here, on the mechanism.** Where any
            # verdict folded was itself sampled, each value in `samples` is a
            # mean of judgements. Stamped in the one function every fold passes
            # through, rather than on a list of the cases known to do it —
            # `Repeated` in a sampled suite, a nested `Repeated`, a
            # `--judge-samples` replay of one — because that list was wrong
            # three times before it was measured. (ADR 0024 §6.5)
            sample_means=any(v.score.sampled or v.score.sample_means for v in verdicts),
            errored_at=errored_at,
            not_applicable_at=not_applicable_at,
        ),
        threshold=first.threshold,
        tolerance=first.tolerance,
        status="pass" if meets(mean, first.threshold) else "fail",
        reason=f"{opening}{_folded_reason(applied, each=each)}",
        assertion_id=first.assertion_id,
        floor_standard_errors=first.floor_standard_errors,
    )


#: How the reason of a fold that kept no single reason opens: the mean, then
#: the scores. The one place it is written, so `said_each_sample` can read it.
MEAN_OPENING = "mean of {samples} samples ("


def said_each_sample(verdict: Verdict) -> bool:
    """Whether a sampled verdict that failed in every sample closes its
    reason with what each sample said: its samples failed for different
    reasons. Where they gave one reason the fold kept that reason alone, and
    it opens with no mean. (P-1795)"""
    samples = verdict.score.metadata.get("samples")
    if verdict.status != "fail" or not isinstance(samples, int) or samples < 2:
        return False
    opening = MEAN_OPENING.format(samples=samples)
    applied = verdict.score.metadata.get(APPLIED_KEY)
    if isinstance(applied, int):
        # The check did not apply to every sample, and the mean is over those
        # it did apply to. (ADR 0092 §4)
        opening = APPLIED_OPENING.format(
            applied=applied, samples=samples
        ) + MEAN_OPENING.format(samples=applied)
    return verdict.reason.startswith(opening)


def _folded_reason(verdicts: Sequence[Verdict], *, each: bool) -> str:
    """The reason a fold of samples that produced a score gives.

    **Where every sample judged and gave the same reason, that reason**, and
    nothing about a mean: three samples that each said *the answer names the
    refund window* said one thing, and *mean of 3 samples (1, 1, 1); every
    sample: the answer names the refund window* buried it behind arithmetic a
    reader of the case did not need. Found on a hand-written multi-turn agent
    in Python, whose every sampled reason read as a mean. The scores stay on
    the verdict, and its samples beside them.

    Otherwise the mean, the samples that could not judge, and what the
    samples said where they differ (`_said`), as before.
    """
    reasons = {v.reason for v in verdicts}
    if len(reasons) == 1 and all(v.score.score is not None for v in verdicts):
        return next(iter(reasons))
    return (
        f"{MEAN_OPENING.format(samples=len(verdicts))}{_rendered(verdicts)})"
        f"{_errored_clause(verdicts)}"
        f"{_said(verdicts, each=each)}"
    )


def _said(verdicts: Sequence[Verdict], *, each: bool) -> str:
    """What the samples that judged said, where the fold keeps it: always for
    a check whose class asks (`each`, ADR 0018 §1), for any check where those
    samples did not all reach the same verdict, and for one where every one
    of them failed. A judge that passed an answer once and failed it twice
    gave three readings, and the mean says none of them; its words are what a
    reader of the case needs. So are a judge's three reasons for failing it:
    *mean of 3 samples (0, 0, 0)* says the answer failed and not why, which is
    what a person fixing it reads the check for (P-1795). Where those reasons
    were one reason, `_folded_reason` already gives it alone. The samples that
    could not judge are said by `_errored_clause`. (ADR 0012 §4, as
    amended 2026-11-12)"""
    judged = [v for v in verdicts if v.score.score is not None]
    if not judged:
        return ""
    if each:
        return _each_said(verdicts)
    statuses = {v.status for v in judged}
    if len(statuses) > 1 or statuses == {"fail"}:
        return _each_said(judged)
    return ""


def _each_said(verdicts: Sequence[Verdict]) -> str:
    """What the samples said, after the mean: one reason where they all said
    the same, each distinct one with how many said it otherwise."""
    said: dict[str, int] = {}
    for verdict in verdicts:
        said[verdict.reason] = said.get(verdict.reason, 0) + 1
    if len(said) == 1:
        return f"; every sample: {next(iter(said))}"
    return "; " + "; ".join(
        f"{count} sample{'' if count == 1 else 's'}: {reason}"
        for reason, count in said.items()
    )


def _sample_scores(verdict: Verdict) -> tuple[float, ...]:
    """The per-sample scores, wherever this verdict kept them.

    A folded verdict that produced a score carries them on the `Score`, where
    `compare()` reads them as a noise floor. One that **errored** has no score
    and therefore no interval, so its samples live in `metadata["scores"]` —
    the same numbers, in the one place a scoreless verdict can hold them.
    """
    if verdict.score.samples:
        return verdict.score.samples
    raw = verdict.score.metadata.get("scores")
    if not isinstance(raw, list):
        return ()
    return tuple(
        float(value)
        for value in cast("list[object]", raw)
        if isinstance(value, int | float) and not isinstance(value, bool)
    )


def _count(verdict: Verdict, key: str) -> int:
    value = verdict.score.metadata.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def on_the_line(verdict: Verdict) -> bool:
    """Whether the interval this check measured contains its own threshold.

    A check that is *on the line* passed or failed by which samples happened to
    be drawn: the band it measured covers the bar, so the same check asked
    again could say the other thing. Reported as a fact of its own, **distinct
    from passing and failing**, because a reader shown it as a clean pass has
    been told something the measurement does not support.

    It is not a third status and it moves no exit code — the exit codes are the
    contract, and this is not a regression. What it is is the instrument
    admitting that a verdict rests on the draw. (ADR 0018 §8)

    An unsampled check is never on the line: with one sample there is no
    interval, and silence is what *not known* sounds like. Nor is a band of
    width zero: every sample scored the same, so the same check asked again
    says the same thing, and a band that is one point on the threshold covers
    nothing a draw could move. Three samples of 1 against a threshold of 1
    read as on the line before this, on a Java application with a judged
    suite.
    """
    score = verdict.score
    if score.sample_min is None or score.sample_max is None:
        return False
    if score.sample_min == score.sample_max:
        return False
    return within(score.sample_min, verdict.threshold) and meets(
        score.sample_max, verdict.threshold
    )


def directions(verdict: Verdict) -> tuple[int, int, int]:
    """`(passed, failed, errored)` across this check's samples.

    ADR 0006 §13's vocabulary, counted. **Two directions is disagreement;
    three is a judge that is not measuring one thing**, and `spread` — max
    minus min — reports both as the same figure, which is why this exists
    beside it rather than instead of it.

    Its reason for being is the check that errors under the agreement floor:
    *two passed, two failed and one could not be judged* is the sentence that
    explains the refusal, and the refusal is the one verdict a reader cannot
    read off a score. (ADR 0018 §8)
    """
    if AT_LEAST_KEY in verdict.score.metadata:
        # A counted verdict's threshold is k/n, and its scores are what each
        # judgement scored against the bar the judgement was held to: the
        # counts the fold wrote are the directions. (ADR 0067 §7)
        judgements = _count(verdict, JUDGEMENTS_KEY)
        favour = _count(verdict, IN_FAVOUR_KEY)
        return favour, judgements - favour, _count(verdict, "errored_samples")
    scores = _sample_scores(verdict)
    passed = sum(1 for score in scores if meets(score, verdict.threshold))
    return passed, len(scores) - passed, _count(verdict, "errored_samples")


#: The two caps a budget declares, and the metadata key each records it under.
_CAPS: Mapping[str, str] = {"max_usd": "cost_usd", "max_ms": "latency_ms"}


def budget_exceedances(verdict: Verdict) -> tuple[int, int, float, bool] | None:
    """`(over, judged, worst, pinned)` for a sampled budget, or `None`.

    A ceiling declared **per call** and checked only on the fold is not the
    ceiling the suite declared: the mean of five calls can sit under a cap that
    three of them went over. This recovers the per-call answer from what the
    document already carries, and needs no new measurement.

    Two facts make that possible, and both are load-bearing.
    `budget_score_at_precision` forces a sample's stored score onto the side of
    the threshold that `within(measured, cap)` puts it on, so
    `meets(sample, threshold)` **is** the within-cap test — the count is exact.
    And the cap is a constant, so the fold's averaging leaves it untouched,
    which is what lets the worst call be recovered by inverting the score:
    `cap * (1 - s) / s`, at the smallest sample.

    `pinned` is the one honest limit. That same clamp pins a sample within a
    storage step of the cap onto the threshold, so its inverted figure would
    read as *exactly at the cap* — a number the clamp chose rather than the
    call. A caller that prints a figure must say *at the cap* instead.

    `None` where the question does not arise: an unsampled check, a verdict
    that is not a budget, or a cap that is not a positive number.
    """
    scores = _sample_scores(verdict)
    if len(scores) < 2:
        return None
    cap = next(
        (
            float(found)
            for key in _CAPS
            if isinstance(found := verdict.score.metadata.get(key), int | float)
            and not isinstance(found, bool)
            and found > 0
        ),
        None,
    )
    if cap is None:
        return None
    over = sum(1 for score in scores if not meets(score, verdict.threshold))
    if not over:
        return None
    worst = min(scores)
    pinned = worst == at_precision(verdict.threshold - STORAGE_STEP)
    return over, len(scores), at_precision(cap * (1.0 - worst) / worst), pinned


@dataclass(frozen=True, slots=True)
class Repeated(AssertionBase):
    """Asks `inner` several times and folds the answers. For judge noise.

    Use it around `LlmRubric`: the output is the same each time, so what varies
    is the grader. For *system* noise — the same input answered differently —
    set `Suite.samples`, because that needs several calls to the target and only
    the driver can make those.

    Wrapping an assertion **changes its identity**, so the first comparison
    after wrapping reports a `new` and a `missing` for that check. Deliberate: a
    loud one-off event in a pull request is the right way for "this check is now
    judged three times" to reach a reviewer.
    """

    inner: Assertion
    samples: int
    #: A count of samples, so it may be written as one: `"2/3"` or a Fraction.
    #: A float that no `k/samples` can produce is refused (see `as_agreement`).
    min_agreement: Ratio
    name: str = ""
    #: `"k/n"`, as on a judged check: declared here, on the check the suite
    #: lists, and never on what it wraps. (ADR 0067 §7)
    at_least: str | None = field(default=None, kw_only=True)
    KIND: ClassVar[CheckKind] = "wrapper"
    # Copied from `inner` rather than declared: two copies of a threshold drift
    # apart, and the wrapper has no opinion of its own about where the bar sits.
    # `init=False` makes it impossible to pass one that contradicts the inner.
    threshold: float = field(init=False, default=0.0)
    tolerance: float | None = field(init=False, default=None)
    floor_standard_errors: float | None = field(init=False, default=None)
    accepts: frozenset[OutputKind] = field(init=False, default=frozenset())

    def __post_init__(self) -> None:
        object.__setattr__(self, "threshold", self.inner.threshold)
        object.__setattr__(self, "tolerance", self.inner.tolerance)
        object.__setattr__(self, "floor_standard_errors", declared_floor(self.inner))
        object.__setattr__(self, "accepts", self.inner.accepts)
        if self.samples < 2:
            raise RefusedError(
                f"Repeated.samples must be at least 2, got {self.samples}: "
                "repeating once is the assertion itself"
            )
        object.__setattr__(
            self,
            "min_agreement",
            as_agreement(
                self.min_agreement,
                samples=self.samples,
                field="Repeated.min_agreement",
            ),
        )
        if not self.name:
            object.__setattr__(self, "name", self.inner.name)
        if getattr(self.inner, "at_least", None) is not None:
            raise RefusedError(
                f"Repeated {self.name!r} wraps a check that declares at_least: "
                "declare it on the repeated, the check the suite lists, where "
                "every judgement it counts is folded"
            )
        if self.at_least is not None:
            _, n = as_count(self.at_least, field="Repeated.at_least")
            each = judgements_per_answer(self)
            if n % each:
                raise RefusedError(
                    f"Repeated {self.name!r} declares at_least "
                    f"{self.at_least!r}, and it judges each answer {each} "
                    f"times: n is the suite's samples times {each}"
                )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        combined = combine_samples(
            [self.inner(inputs) for _ in range(self.samples)],
            min_agreement=float(self.min_agreement),
        )
        # Stamped with *this* assertion's name and identity: the fold above
        # carries the inner's, and the record has to name what the suite
        # declared.
        verdict = Verdict(
            score=Score(
                name=self.name,
                score=combined.score.score,
                metadata=combined.score.metadata,
                # Re-stamped, not recomputed: this is the same fold under this
                # assertion's name, and an interval dropped here would be a
                # `Repeated` check that silently has no noise floor.
                samples=combined.score.samples,
                sample_min=combined.score.sample_min,
                sample_max=combined.score.sample_max,
                # Carried with the samples it qualifies: a nested `Repeated`
                # folds means, and dropping the stamp here is exactly how the
                # document would forget it. (ADR 0024 §6.5)
                sample_means=combined.score.sample_means,
                errored_at=combined.score.errored_at,
                not_applicable_at=combined.score.not_applicable_at,
            ),
            threshold=combined.threshold,
            tolerance=combined.tolerance,
            status=combined.status,
            reason=combined.reason,
            assertion_id=self.identity,
            floor_standard_errors=self.floor_standard_errors,
        )
        # Counted here where this fold is every judgement the check gets, so
        # the check called on its own says what it says in a run. Where the
        # suite samples too, n is larger and the driver counts after its own
        # fold. (ADR 0067 §7; fixed decision 1)
        at_least = declared_at_least(self)
        if at_least is None or at_least[1] != judgements_per_answer(self):
            return verdict
        return counted(verdict, at_least)

    @property
    def identity(self) -> str:
        """`AssertionBase.identity`, with the floor width kept out of `inner`.

        `inner` is fingerprinted whole, so without this its width would reach
        this identity, and a moved width would unpair a `Repeated` check that
        the same edit leaves paired everywhere else. Its threshold and tolerance
        still reach it, as they did before the width existed. (ADR 0050)
        """
        return dataclass_identity(
            self,
            self.IDENTITY_EXCLUDED,
            # `at_least` beside the width: a field every judged check gained,
            # which would otherwise reach this identity as a `null` and move
            # every `Repeated` stored. (ADR 0067 §7)
            nested=frozenset({"floor_standard_errors", "at_least"}),
        )


def judged(assertion: Assertion) -> bool:
    """Whether a model places this check's value on a scale.

    Read off the class's `KIND`, followed through `Repeated` to what it wraps —
    `Repeated` declares `wrapper` because its nature is the thing it wraps. A
    class that declares no `KIND` is not judged as far as anything here can
    know, and nothing guesses. The one definition both judge measurements read:
    which check a calibration case may name, and which checks
    `--judge-samples` asks more than once. (ADR 0024 §4.2, §5)
    """
    current: object = assertion
    while isinstance(current, Repeated):
        current = current.inner
    kind = getattr(type(current), "KIND", None)
    if kind == "wrapper":
        # A wrapper's nature is the thing it wraps — and where the thing wrapped
        # is not a digline value there is no `KIND` to read, so the wrapper may
        # declare the answer on the **instance**. `FromAutoevals` is the case:
        # an autoevals scorer has no kind of its own, and only the author knows
        # whether it asks a model. Undeclared stays *not judged* here, and is
        # named by `undeclared_kinds` so the default never decides in silence.
        # (ADR 0024 §6.4, amended 2026-09-19)
        declared = getattr(current, "judged", None)
        return declared if isinstance(declared, bool) else False
    return kind == "judged"


def origin(assertion: object) -> Origin:
    """Who writes this check's metadata keys: `builtin` where digline's own code
    does, `foreign` otherwise. **About who writes the metadata, not who wrote
    the class.** (ADR 0034 §17.3)

    Followed through `Repeated` to what it wraps, as `judged` is: a wrapper's
    keys are its inner check's, beside the driver's own, which a projection
    keeps in clear whatever this says. `builtin` needs both halves:
    - the class is in `digline`'s own package. A suite's assertion, a
      plugin's, or a subclass of a digline class written in a suite, is
      `foreign`;
    - the class does not declare `FOREIGN_METADATA`. `FromAutoevals` does: its
      class is digline's and the keys it records are the scorer's.

    Takes a case check or a run-level one alike: the driver stamps both, and
    neither protocol is needed to read a class.
    """
    current: object = assertion
    while isinstance(current, Repeated):
        current = current.inner
    cls = type(current)
    ours = cls.__module__ == "digline" or cls.__module__.startswith("digline.")
    if ours and not getattr(cls, "FOREIGN_METADATA", False):
        return "builtin"
    return "foreign"


def fold_judgements(
    judgements: Sequence[Sequence[Verdict]], *, min_agreement: float
) -> Verdict:
    """One judged check over the recorded answers of a case, each judged M times.

    `judgements[i]` is the M verdicts the check returned for recorded answer
    `i`, **in the order the calls were made**. The calls are serial, so that
    order is the execution order and never the order in which they happened to
    return: if they are ever parallelised, this list must still be built in
    call order, or "first" below stops being reproducible.

    **What is recorded is what a plain replay records.** Each answer contributes
    its *first* judgement — the first, in that order, that returned a score —
    and those are folded by `combine_samples` exactly as the driver folds one
    judgement per answer. So a `--judge-samples` replay records the same
    quantity as a plain replay and as its source run, which judged each answer
    once; the other judgements are measurement, and they reach metadata only.
    Averaging all M would produce a document that looks like a replay, carries
    the same field names, and measures something else. Where no judgement of an
    answer returned a score, that answer is unjudged and contributes its first
    errored verdict, which is the existing rule. (ADR 0024 §5.5) A judge never
    says a check does not apply; a check of somebody else's that is asked here
    may, and an answer none of whose judgements errored is then that.

    **Metadata, never the `Score` fields.** `compare()` reads `sample_min` and
    `sample_max` as the baseline's noise floor; the judge's range must not reach
    it, or a replay that asked the target nothing would widen the excuse of
    every real run measured against it (ADR 0024 §5.3). The keys, all numbers:

    - `judge_samples` — M;
    - `judge_errored` — judgements, across every answer, that returned no score.
      An error in one of M is a fault of the instrument, not of the case, and
      the chance of one grows with M, so it is counted rather than escalated;
    - `judge_min`, `judge_max`, `judge_answer` — the lowest and highest score of
      **the one answer whose judgements spread widest**, and that answer's
      position, from 1. Both bounds come from the same answer on purpose: a
      minimum on one answer and a maximum on another describe two different
      questions, not an unstable judge — the confusion ADR 0024 §7.3 forbids
      between the two noise intervals. No separate range key: it is
      `judge_max - judge_min`, and two copies of one number drift. On a tie the
      **lowest position** wins, so identical data reports the same answer on
      every run. Absent where no answer returned two scores: there is no range
      to report, and the reading says so.
    """
    if not judgements or any(not answer for answer in judgements):
        raise ValueError("fold_judgements needs at least one judgement per answer")
    chosen = [
        next(
            (v for v in answer if v.score.score is not None),
            next((v for v in answer if v.status == "error"), answer[0]),
        )
        for answer in judgements
    ]
    folded = combine_samples(chosen, min_agreement=min_agreement)

    count = len(judgements[0])
    metadata: dict[str, object] = dict(folded.score.metadata)
    metadata["judge_samples"] = count
    metadata["judge_errored"] = sum(
        1 for answer in judgements for v in answer if v.status == "error"
    )
    widest: tuple[float, float, int] | None = None
    for position, answer in enumerate(judgements, start=1):
        scores = [v.score.score for v in answer if v.score.score is not None]
        if len(scores) < 2:
            continue
        low, high = min(scores), max(scores)
        # Strictly wider, so a tie keeps the lower position.
        if widest is None or at_precision(high - low) > at_precision(
            widest[1] - widest[0]
        ):
            widest = (low, high, position)
    if widest is not None:
        metadata["judge_min"], metadata["judge_max"], metadata["judge_answer"] = widest
    return replace(folded, score=replace(folded.score, metadata=metadata))


def declared_at_least(check: object) -> tuple[int, int] | None:
    """`(k, n)` where `check` declares `at_least = "k/n"`, `None` where it
    declares none.

    Read with a default rather than through the `Assertion` protocol, as
    `declared_floor` reads a width: the protocol gains no member, so a check of
    somebody else's written before the field existed declares nothing. A
    malformed value is refused, never read as none. (ADR 0067 §7)
    """
    value: object = getattr(check, "at_least", None)
    if value is None:
        return None
    return as_count(value, field=f"{getattr(check, 'name', 'the check')}.at_least")


def judgements_per_answer(check: object) -> int:
    """How many times `check` judges one answer: the product of every
    `Repeated` it is, followed down, and 1 for any other check. The suite's
    `samples` multiplies it into the n `at_least` declares. (ADR 0067 §7)"""
    each = 1
    current: object = check
    while isinstance(current, Repeated):
        each *= current.samples
        current = current.inner
    return each


def counted(verdict: Verdict, at_least: tuple[int, int]) -> Verdict:
    """The folded verdict of a check that declares `at_least = "k/n"`, as a
    count. (ADR 0067 §7, by the ruling of 2026-11-23, P-1719)

    **The score is the share of the n judgements in favour, and the threshold
    is k/n**, so the status is the comparison it is everywhere else and
    `Verdict`'s one rule holds: a status never contradicts its score against
    its threshold. The §7 of the record had the mean stay the score, and the
    ruling moved it here, because a pass on two of three at a mean below the
    judgement's threshold is a verdict `Verdict` refuses to build. So
    `compare`'s tolerance and the `uncertain` fact read the count.

    Beside it, in metadata: the mean the score was (`mean_score`), the bar
    each judgement was held to (`judgement_threshold`), and k and n. The
    `Score`'s interval is left empty: its samples are means on another scale,
    and `compare` would read them as the count's noise floor. They stay in
    `scores`. A judgement that could not judge is not in favour, and the
    share is over n all the same. One that said the check does not apply is no
    vote, so the share is over n without it, against the same k/n: the verdict
    is judged where the rule applied, as any fold is. (ADR 0092 §4)

    A verdict in error stays in error, with k/n as its threshold and the
    same keys, so a reader of the document sees what it would have been held
    to. A verdict already counted is returned as it is: a `Repeated` counts
    its own fold where that fold is every judgement, and the driver's single
    sample after it is that verdict.
    """
    k, n = at_least
    metadata = verdict.score.metadata
    if (
        metadata.get(AT_LEAST_KEY) == k
        and metadata.get(AT_LEAST_OF_KEY) == n
        and verdict.threshold == at_precision(k / n)
    ):
        return verdict
    declared = {
        AT_LEAST_KEY: k,
        AT_LEAST_OF_KEY: n,
        JUDGEMENT_THRESHOLD_KEY: verdict.threshold,
    }
    threshold = at_precision(k / n)
    if verdict.status == "error" or verdict.score.score is None:
        return replace(
            verdict,
            score=replace(verdict.score, metadata={**metadata, **declared}),
            threshold=threshold,
        )
    if JUDGEMENTS_KEY in metadata:
        judgements = _count(verdict, JUDGEMENTS_KEY)
        favour = _count(verdict, IN_FAVOUR_KEY)
    else:
        judgements, favour = 1, int(verdict.status == "pass")
    if judgements > n:
        return replace(
            verdict,
            score=Score(
                name=verdict.score.name,
                score=None,
                metadata={**metadata, **declared},
            ),
            threshold=threshold,
            status="error",
            reason=(
                f"at_least counts {n} judgements, and this check was judged "
                f"{judgements} times: n is the suite's samples times the "
                "repeats"
            ),
        )
    asked = n - _count(verdict, NOT_APPLICABLE_KEY)
    share = at_precision(favour / asked)
    unjudged = asked - judgements
    return replace(
        verdict,
        score=Score(
            name=verdict.score.name,
            score=share,
            metadata={
                **metadata,
                **declared,
                MEAN_SCORE_KEY: verdict.score.score,
            },
        ),
        threshold=threshold,
        status="pass" if meets(share, threshold) else "fail",
        reason=(
            f"{favour} of {asked} judgements reached {verdict.threshold:g}, at "
            f"least {k}{f' of {n}' if asked != n else ''} needed"
            + (f", {unjudged} could not be judged" if unjudged else "")
            + f"; {verdict.reason}"
        ),
    )
