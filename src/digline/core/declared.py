"""What a suite declares it measures, and whether a run judged any of it.

A run document records no list of the cases its suite declares, so whether a
run judged anything cannot be read from the run alone: a suite that measures a
subject, in a run that carries none of its subject cases, would fall to its
canaries, and a judged canary would turn it green. The front end that loaded
the suite hands the declaration to every path that turns a run into a code or
a reference, and `None` where there is no suite behind the document.
(ADR 0049 §3)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from digline.core.run import Run

__all__ = [
    "CaseKinds",
    "absent_cases",
    "CasesChanged",
    "Declared",
    "NotPassing",
    "all_awaiting",
    "all_not_applicable",
    "awaiting_cases",
    "cases_changed",
    "cases_that_count",
    "not_passing",
    "nothing_judged",
]


@dataclass(frozen=True, slots=True)
class Declared:
    """The cases a suite declares, by kind.

    `subject` holds the cases that are neither a canary, nor a calibration
    case, nor a reviewed answer; `watching` holds those three kinds, which
    watch the model or the judge rather than measure the system (ADR 0059 §1
    adds the third). Two sets of ids
    and nothing else, because §3's definition needs nothing else, and a value
    in core must not carry the suite's payload.
    """

    subject: frozenset[str]
    watching: frozenset[str]

    @property
    def every(self) -> frozenset[str]:
        """Every case the suite declares, of either kind."""
        return self.subject | self.watching

    def of(self, run: Run) -> Declared:
        """What `run` is about: the cases the suite declares, or, for a
        partial measurement, the ones it chose. (ADR 0076 §3)

        **A selection with no subject case, of a suite that declares some,
        counts nothing**, and so judged nothing: the canaries it chose watch
        the model, and ADR 0049 §3 counts them only for a suite that declares
        no subject case. Both sets are then empty, which is the one
        declaration under which no case counts.

        **A round on the reviewed answers is about the ones it holds**, read
        from its own field: it calls no target, so the subject cases the suite
        declares were never its to judge, and counted they made a round whose
        judge agreed with the person one that judged nothing. (ADR 0067 §1
        (d), as amended 2026-12-18)"""
        if run.rejudged_only is not None:
            return Declared(
                subject=frozenset(),
                watching=frozenset(
                    case.case_id for case in run.results if case.reviewed is not None
                ),
            )
        if run.partial is None:
            return self
        chosen = frozenset(run.partial.cases)
        subject = self.subject & chosen
        if self.subject and not subject:
            return Declared(subject=frozenset(), watching=frozenset())
        return Declared(subject=subject, watching=self.watching & chosen)


@dataclass(frozen=True, slots=True)
class CaseKinds:
    """The cases a suite declares, one set per kind: what a program counts
    them by.

    The four kinds are the ones a case can be, and a case is one of them
    only: a canary cannot be a calibration case, and a reviewed answer can be
    neither (`Case` refuses both). `subject` is `Declared.subject`, and the
    other three together are `Declared.watching`, which `declared` gives.
    A suspended case is in its kind, as `Declared` holds it.

    **Beside `Declared`, not inside it.** A program builds a `Declared` by
    hand from the ids it knows, and three more sets on it would read empty on
    every such value: a count of zero calibration cases where nobody said
    how many there are. This value is built from a suite and from nothing
    else. (ADR 0087 §3 would have allowed either.)
    """

    subject: frozenset[str]
    canaries: frozenset[str]
    calibration: frozenset[str]
    reviewed: frozenset[str]

    @property
    def declared(self) -> Declared:
        """The same cases as the two sets the exit code is read with."""
        return Declared(
            subject=self.subject,
            watching=self.canaries | self.calibration | self.reviewed,
        )

    def counts(self) -> dict[str, int]:
        """How many cases of each kind, keyed by the field's name, in the
        fields' order."""
        return {
            "subject": len(self.subject),
            "canaries": len(self.canaries),
            "calibration": len(self.calibration),
            "reviewed": len(self.reviewed),
        }


@dataclass(frozen=True, slots=True)
class CasesChanged:
    """The case ids on one side and not the other, each sorted. (ADR 0065 §2)

    Read from the newer side: `added` are the ids it has and the older side
    has not, `removed` the ones the older side has and it has not. Between a
    run and its suite the suite is the newer side, and between a run and a
    reference the run is. Empty, and false, where the two sets are the same.
    """

    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.added or self.removed)


@dataclass(frozen=True, slots=True)
class NotPassing:
    """What a run does not pass: each case it measures with the names of its
    checks that failed, and the run-level checks that failed, each sorted.
    (ADR 0072 §2)

    Read for a reference before it is signed, so a person promoting is told
    that from then on `compare` reads these failures as the norm. Only `fail`:
    an `error` is condition 3's, and is refused before this is read. Empty,
    and false, where everything the run measured passed.
    """

    cases: tuple[tuple[str, tuple[str, ...]], ...] = ()
    run_level: tuple[str, ...] = ()

    def __bool__(self) -> bool:
        return bool(self.cases or self.run_level)


def not_passing(run: Run) -> NotPassing:
    """The cases and run-level checks `run` does not pass. (ADR 0072 §2)

    **The cases that measure the system, and none of the three that watch.**
    A canary watches the model and a calibration case the judge's scale, and
    each has a reading of its own; a reviewed answer's expected verdict is the
    person's, which condition 12 reads, so its `fail` may be exactly what was
    expected. Read off the document, as `cases_that_count` reads a run with no
    declaration, so the same reference answers the same way on any checkout.
    """
    cases = tuple(
        (case.case_id, names)
        for case in sorted(run.results, key=lambda c: c.case_id)
        if not case.canary and case.calibration is None and case.reviewed is None
        if (
            names := tuple(
                sorted(
                    {
                        verdict.score.name
                        for verdict in case.verdicts
                        if verdict.status == "fail"
                    }
                )
            )
        )
    )
    run_level = tuple(
        sorted(
            {
                verdict.score.name
                for verdict in run.aggregate
                if verdict.status == "fail"
            }
        )
    )
    return NotPassing(cases=cases, run_level=run_level)


def absent_cases(run: Run, declared: Declared | None) -> tuple[str, ...]:
    """The cases the suite declares and `run` does not carry, sorted: for a
    partial measurement, among the cases it chose. Empty with no declaration
    to read.

    Such a case is one of the cases that count and is not judged (ADR 0049
    §3), and it is not a regression (ADR 0076, *Context*, 3): it does not move
    the code, and `promote` refuses the run (ADR 0065 §2). It is named so
    that *every case could be judged* is never said over a run that lacks
    one. (Ruled 2026-12-16, P-1915)

    **Only a case the run would have had to carry**, which is the ruling of
    P-1917: a partial measurement is read against the cases it chose
    (`Declared.of`, ADR 0076 §3), and **a re-judge has none**. It replays its
    source's recorded answers (ADR 0015 §6), or, under `--reviewed`, the
    source's reviewed answers and nothing else (ADR 0067 §1 (d)), so what it
    carries is fixed by its source and no declared case can be missing from
    it. A case its source lacked is named where the source is read."""
    if declared is None or run.rejudged_from is not None:
        return ()
    carried = frozenset(case.case_id for case in run.results)
    return tuple(sorted(declared.of(run).every - carried))


def awaiting_cases(run: Run) -> frozenset[str]:
    """The ids of the reviewed answers in `run` awaiting a person's verdict.
    The judge judged them, and no gate reads that verdict. (ADR 0067 §1 (a))"""
    return frozenset(
        case.case_id
        for case in run.results
        if case.reviewed is not None and case.reviewed.good is None
    )


def all_awaiting(run: Run, declared: Declared | None) -> bool:
    """Whether every case that counts is an answer awaiting a verdict: the
    reason `nothing_judged` holds, said as its own sentence. (ADR 0067 §1 (a),
    ruled 2026-11-19, P-1710)"""
    counting = cases_that_count(run, declared)
    return bool(counting) and counting <= awaiting_cases(run)


def all_not_applicable(run: Run, declared: Declared | None) -> bool:
    """Whether every verdict on a case that counts says its check does not
    apply, and there is at least one: the reason `nothing_judged` holds, said
    as its own sentence. (ADR 0092 §5)"""
    counting = cases_that_count(run, declared) - awaiting_cases(run)
    statuses = [
        verdict.status
        for case in run.results
        if case.case_id in counting
        for verdict in case.verdicts
    ]
    return bool(statuses) and all(status == "not_applicable" for status in statuses)


def nothing_judged(run: Run, declared: Declared | None) -> bool:
    """Whether none of the cases that count was judged. (ADR 0049 §3)

    The cases that count are, in three clauses, the first that applies: the
    subject cases the suite declares; if it declares none, its canaries,
    calibration cases and reviewed answers; and with no declaration to read,
    the same two clauses applied to the cases the document carries.

    **The declaration decides, not the run.** A run that carries none of the
    declared subject cases still counts them, and judged none of them, so a
    judged canary cannot turn a subject suite green. A result the suite no
    longer declares counts under neither set.

    A case is judged as `case_judged` says: none of its verdicts is `error`,
    so a suspended case is not, and neither is a case with an `error` beside a
    `pass`. **A judged case that holds no verdict does not make the run judge
    something**: it was asked no check, so it measured nothing, and a run of
    such cases only is not a measurement (fixed decision 3). So a run judged
    something when a case that counts is judged and holds a `pass` or a
    `fail`. (ADR 0049 §3, as amended 2026-12-07 and corrected the same day)
    **A check that did not apply is neither**, so a run in which nothing
    applied measured nothing. (ADR 0092 §5)
    Aggregates never count: a figure over the cases is not evidence that the
    cases were judged.

    **An answer awaiting a person's verdict is never judged here**, whatever
    its judge said: it is in no gate, so a run whose only cases await one
    measured nothing and does not pass, fixed decision 3. (ADR 0067 §1 (a),
    ruled 2026-11-19, P-1710)
    """
    # Imported here and not at the top: `gate` imports this module for
    # `nothing_judged`, so a top-level import would be a cycle.
    from digline.core.gate import case_judged

    counting = cases_that_count(run, declared) - awaiting_cases(run)
    return not any(
        case_judged(case)
        and any(verdict.status in ("pass", "fail") for verdict in case.verdicts)
        for case in run.results
        if case.case_id in counting
    )


def cases_that_count(run: Run, declared: Declared | None) -> frozenset[str]:
    """The ids of the cases that count, by §3's three clauses: what
    `nothing_judged` reads, and what a refusal names. (ADR 0049 §3)

    A declared case the run does not carry is among them: absent is one of the
    ways a case goes unjudged.
    """
    if declared is not None:
        # Narrowed to what the run is about here too, so that a caller which
        # hands in the suite's whole declaration reads a partial measurement and
        # a round as every other does.
        about = declared.of(run)
        return about.subject or about.watching
    subject = frozenset(
        case.case_id
        for case in run.results
        if not case.canary and case.calibration is None and case.reviewed is None
    )
    # With no subject case in the document, every case it carries is a canary,
    # a calibration case or a reviewed answer: the second clause, read off the
    # run.
    return subject or frozenset(case.case_id for case in run.results)


def cases_changed(older: frozenset[str], newer: frozenset[str]) -> CasesChanged:
    """The ids `newer` has and `older` has not, and the reverse, each sorted.
    The one place the difference is taken, so a refusal, a comparison and a
    state of `where` cannot disagree about it. (ADR 0065 §2)"""
    return CasesChanged(
        added=tuple(sorted(newer - older)), removed=tuple(sorted(older - newer))
    )
