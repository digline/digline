"""Whether a run asked the system for the answers it judged, and which two runs
`compare` may pair. (ADR 0089 §4, §5)

Three facts a run records say that it did not ask, and one is read from its
cases. Every reader of the question asks it here: `compare` and its pairing,
`promote`, `explain`, the report, `where`. So the question has one answer, and
another way of not asking is added in one place.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from digline.core.run import Run, key_of

__all__ = [
    "AnswersFrom",
    "Measured",
    "NotAsked",
    "Unpairable",
    "UnpairableRunError",
    "measured_the_system",
    "refuse_unpairable",
    "unpairable",
]

#: A fact that says a run did not ask the system, in the order they are read:
#: - `rejudged`: the answers are a stored run's (`Run.rejudged_from`);
#: - `reviewed_round`: that re-judge holds the reviewed answers alone
#:   (`Run.rejudged_only`), and it is a re-judge too, so both are named;
#: - `captured`: the target declared that it reads captured answers back
#:   (`Run.answers`);
#: - `no_case_asked`: every case is a reviewed answer or a calibration case,
#:   whose answer is written with the case.
type NotAsked = Literal["rejudged", "reviewed_round", "captured", "no_case_asked"]

#: Where a run's answers came from: its kind, which `compare` pairs by.
type AnswersFrom = Literal["system", "before_the_run"]

#: Why `compare` does not pair a run with a reference: one is a round on the
#: reviewed answers, or the two are of two kinds, and which side asked.
type Unpairable = Literal["reviewed_round", "run_before", "reference_before"]


@dataclass(frozen=True, slots=True)
class Measured:
    """`measured_the_system`'s answer: true where the run asked the system, and
    where it did not, the facts that say so."""

    facts: tuple[NotAsked, ...] = ()

    def __bool__(self) -> bool:
        return not self.facts

    @property
    def answers_from(self) -> AnswersFrom:
        """The run's kind. A re-judge is of the kind of the run it replays: its
        answers are that run's, judged again, so `rejudged` alone does not say
        that they came before a run. (ADR 0089 §4)"""
        given = "captured" in self.facts or "no_case_asked" in self.facts
        return "before_the_run" if given else "system"


def measured_the_system(run: Run) -> Measured:
    """Whether `run` asked the system for the answers it judged.

    What a run records, and nothing deduced: a target that reads answers back
    and does not declare it writes a run this answers *yes* of. (ADR 0089 §6)
    A run with one case its target answers measured the system, on that case.
    """
    facts: list[NotAsked] = []
    if run.rejudged_from is not None:
        facts.append("rejudged")
    if run.rejudged_only is not None:
        facts.append("reviewed_round")
    if run.answers is not None:
        facts.append("captured")
    if run.results and all(
        case.reviewed is not None or case.calibration is not None
        for case in run.results
    ):
        facts.append("no_case_asked")
    return Measured(tuple(facts))


class UnpairableRunError(ValueError):
    """Raised by `compare()` for two runs it does not pair: a round on the
    reviewed answers, or two runs of two kinds. (ADR 0067 §1 (d), ADR 0089 §4)

    A `ValueError`, as `DifferentTenantsError` is, and a class of its own in
    `host.REFUSALS`.
    """


def unpairable(run: Run, reference: Run | None) -> Unpairable | None:
    """Why `compare` does not pair `run` with `reference`, or `None`. The one
    place both refusals are decided. With no reference, the round alone can be
    said, and it is: a reference would not change it."""
    sides = [run] if reference is None else [run, reference]
    for side in sides:
        if "reviewed_round" in measured_the_system(side).facts:
            return "reviewed_round"
    if reference is None:
        return None
    here = measured_the_system(run).answers_from
    if here == measured_the_system(reference).answers_from:
        return None
    return "run_before" if here == "before_the_run" else "reference_before"


def refuse_unpairable(run: Run, reference: Run | None) -> None:
    """`unpairable`, as the refusal a person reads: which of the two it is, and
    what to do."""
    why = unpairable(run, reference)
    if why is None:
        return
    key = key_of(run.created_at, run.config_hash)
    if why == "reviewed_round":
        if run.rejudged_only is None and reference is not None:
            key = key_of(reference.created_at, reference.config_hash)
        raise UnpairableRunError(
            f"run {key} is a round of `digline rejudge --reviewed`: it holds the "
            "reviewed answers alone and asked the target nothing, so it is not a "
            "measurement of the suite, and compare gives a verdict on one. Read "
            f"it with `digline explain --run {key}`, which says whether the "
            "judge agrees with the person"
        )
    assert reference is not None  # the other two are relations
    against = key_of(reference.created_at, reference.config_hash)
    asked, given = (
        (f"the reference {against}", f"run {key}")
        if why == "run_before"
        else (f"run {key}", f"the reference {against}")
    )
    raise UnpairableRunError(
        f"{asked} asked the system for its answers, and every answer of {given} "
        "was given before the run: one measures the system, the other the checks "
        "and the judge, so neither is a reference for the other. Read the run "
        f"alone with `digline explain --run {key}`, or promote a run of its kind"
    )
