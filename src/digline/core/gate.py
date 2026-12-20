"""The causes of exit codes 1 and 2, written once for every reader of them.

`2` says the numbers beside it are not what they look like: a case could not be
judged, a calibration case left its band, a pinned file drifted, a pin lost its
path, the run judged nothing, or a check could not be paired with its
reference. Two readers ask for the set and need it to be the same set.
`exit_code()` turns it into a number, behind a regression that outranks it;
and promotion refuses a run while any cause but the last holds, **whatever the
number says**, because a regression beside a drifted pin exits 1 and the drift
is no less there. (ADR 0053)

**The last is not a refusal, and that is a decision.** A promotion reads the
run it promotes against the reference it replaces, and after a check was
redefined under its name that pair is exactly the one that carries the cause:
the re-baseline a person makes on purpose. Refusing it would refuse the one way
out of the state the cause reports. (#642)

Here and not beside either reader, because they sit in two layers that cannot
import each other: `exit_code` is in `wire`, promotion's write step in `store`,
and `core` is the one layer both may import (`tests/test_layering.py`). Pure,
like everything here: no I/O, no clock.

**The causes of 1 are here for the same reason, and for one more.** Every
reading derived by itself why a run exits 1, most of them from `worse` alone,
and twice one said nothing got worse beside a 1. `causes_of_one` is the one
answer: `exit_code()` returns 1 where it is not empty, and the report, the
run list, `where` and `log` say what it names. (ADR 0012 §2, as amended
2026-12-17)
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Protocol

from digline.core.calibration import scale_lost
from digline.core.declared import Declared, nothing_judged
from digline.core.reviewed import contradicted

if TYPE_CHECKING:
    from digline.core.compare import AssertionDelta, Comparison
    from digline.core.run import CaseResult, Run

__all__ = [
    "CauseOfOne",
    "CauseOfTwo",
    "FactsOfOne",
    "awaiting_unjudged",
    "case_judged",
    "causes_of_one",
    "causes_of_one_alone",
    "causes_of_two",
    "pins_implicated",
    "unjudged_cases",
    "unpaired",
]

#: A cause of exit code 2, named as the headline's own field for it is named,
#: so the list on the wire reads as a list of keys beside it.
type CauseOfTwo = Literal[
    "unjudged",
    "scale_lost",
    "pinned_drifted",
    "pinned_lost",
    "nothing_judged",
    "unpaired",
]


#: A cause of exit code 1, named as the headline's own field for it is named,
#: by `CauseOfTwo`'s rule: a check got worse, a canary moved, and the judge
#: contradicted a person about a reviewed answer, in either direction.
type CauseOfOne = Literal[
    "worse",
    "canary_moved",
    "reviewed_passed_no",
    "reviewed_failed_yes",
]


class FactsOfOne(Protocol):
    """The four facts the causes of 1 are read from. `Headline` has them, and
    so does `RecordedOutcome`, the register's copy of a headline, where the
    two counts are `None` on a line from before they were recorded.

    Properties and not attributes, because both are frozen."""

    @property
    def worse(self) -> bool: ...
    @property
    def canary_moved(self) -> bool: ...
    @property
    def reviewed_passed_no(self) -> int | None: ...
    @property
    def reviewed_failed_yes(self) -> int | None: ...


def causes_of_one(facts: FactsOfOne) -> tuple[CauseOfOne, ...]:
    """Every cause of exit code 1 that holds, in the order `exit_code` has
    always read them. Empty when none does, and `exit_code` returns 1 exactly
    where it is not: it calls this, so a reading that names these causes
    cannot disagree with the number. (ADR 0012 §2, as amended 2026-12-17)

    **A moved canary is not a worsening.** Its cause is named apart from
    `worse`, and what a reading says of it is that the measure is not reliable.
    (ADR 0016 §5)"""
    causes: list[CauseOfOne] = []
    if facts.worse:
        causes.append("worse")
    if facts.canary_moved:
        causes.append("canary_moved")
    if facts.reviewed_passed_no:
        causes.append("reviewed_passed_no")
    if facts.reviewed_failed_yes:
        causes.append("reviewed_failed_yes")
    return tuple(causes)


def causes_of_one_alone(run: Run) -> tuple[CauseOfOne, ...]:
    """The causes of 1 a run carries with nothing to compare it against: the
    judge contradicted a person, whose verdict needs no reference. The other
    two are relations. What `run_exit_code` reads. (ADR 0059 §1)"""
    directions = {found.direction for found in contradicted(run)}
    causes: list[CauseOfOne] = []
    if "passed_no" in directions:
        causes.append("reviewed_passed_no")
    if "failed_yes" in directions:
        causes.append("reviewed_failed_yes")
    return tuple(causes)


def case_judged(case: CaseResult) -> bool:
    """Whether `case` was judged: none of its verdicts is `error`. The one
    definition every reader of the word reads, written here and nowhere else.
    (ADR 0049 §3, as amended 2026-12-07 and corrected the same day)

    **A suspended case is not judged**: somebody set it aside, and it holds
    no verdict. **Neither is an answer awaiting a person's verdict**, whatever
    its judge said: it is in no gate.

    **A case that holds no verdict is judged, with an empty outcome.** The
    driver writes one whenever a case is asked no check, as when every check
    reads its value from a key of `expect` the case does not declare (ADR 0069
    §2). No check was there to fail to answer, so it is not a case that could
    not be judged. Whether a run of such cases only judged anything is
    `nothing_judged`'s question, and it says no. **A case whose check does not
    apply is judged** the same way: the check read the answer and said so.
    (ADR 0092 §1)

    Until 2026-12-07 there were two definitions: `nothing_judged` called a
    case judged when one of its verdicts was `pass` or `fail`, and
    `unjudged_cases` called it unjudged when one was `error`, so a case with
    one of each was both (#829).
    """
    return (
        case.suspended is None
        and not _awaiting(case)
        and all(verdict.status != "error" for verdict in case.verdicts)
    )


def unjudged_cases(run: Run) -> int:
    """How many cases this run could not judge.

    Counted from the run and from nothing else, which is what makes it usable
    without a reference: a case the suite could not judge is a fact about the
    harness, true whether or not there is anything to compare against. It is
    what `digline report` exits on when there is no baseline.

    Cases, not verdicts, because that is what every sentence built on it says.

    In `core` since ADR 0053, which needed it beside the other causes of 2;
    `digline.report` still exports it.

    **An answer awaiting a person's verdict is not counted**: it is in no
    gate, so its judge's error is no cause of 2. `awaiting_unjudged` counts
    it, for the sentence that says so. (ADR 0067 §1 (a), ruled 2026-11-19,
    P-1710)

    **Read through `case_judged`**: the cases that were not judged, less the
    two that were never asked to be, a suspended case and an answer awaiting a
    verdict. So *could not be judged* is the complement of *judged* inside
    what was asked, and the headline's *"N of M cases judged"* adds up.
    (ADR 0049 §3, as amended 2026-12-07)
    """
    return sum(
        1
        for case in run.results
        if case.suspended is None and not _awaiting(case) and not case_judged(case)
    )


def awaiting_unjudged(run: Run) -> int:
    """How many answers awaiting a person's verdict their judge could not
    judge. Said, and never a cause of 2. (ADR 0067 §1 (a), P-1710)"""
    return sum(
        1
        for case in run.results
        if _awaiting(case)
        and any(verdict.status == "error" for verdict in case.verdicts)
    )


def _awaiting(case: CaseResult) -> bool:
    return case.reviewed is not None and case.reviewed.good is None


def unpaired(
    comparison: Comparison | None,
) -> tuple[tuple[AssertionDelta, AssertionDelta], ...]:
    """Each check the comparison could not pair with its reference: a
    `missing` and a `new` on the same case, in the same scope and under the same
    name, as `(missing, new)`. Empty without a reference.

    `compare()` pairs on the assertion's identity, and an identity can move
    while the name stays: a `Repeated` check's holds its `inner`'s threshold and
    tolerance, so a bar moved inside one turns the check into a `new` and a
    `missing`, and neither is counted. Measured before this existed: 0.75
    passing in the reference, 0.65 passing under a bar lowered from 0.7 to 0.6,
    and *Nothing got worse*, exit `0`. (#642)

    **Read from the two documents alone**, so every reader of a comparison
    gets the same answer: no suite, no recomputed identity. What they cannot
    say is whether the check was edited or replaced, because a rubric whose text
    changed and a rubric removed beside another added under the same default
    name leave the same two documents. So this names the pair and claims
    nothing about why.

    Several on one key are paired in the order `compare()` lists them, which
    is the order of the case's verdicts. A key with more on one side than the
    other leaves the rest as they were: a `new` or a `missing` with nothing to
    stand beside.
    """
    if comparison is None:
        return ()
    sides: dict[
        tuple[str, str, str], tuple[list[AssertionDelta], list[AssertionDelta]]
    ] = {}
    for delta in comparison.deltas:
        if delta.outcome not in ("missing", "new"):
            continue
        missing, new = sides.setdefault(
            (delta.scope, delta.case_id, delta.assertion), ([], [])
        )
        (missing if delta.outcome == "missing" else new).append(delta)
    return tuple(
        pair
        for missing, new in sides.values()
        # Not strict: a side with more is the rest, left as it was.
        for pair in zip(missing, new, strict=False)
    )


def causes_of_two(
    run: Run, comparison: Comparison | None, *, declared: Declared | None
) -> tuple[CauseOfTwo, ...]:
    """Every cause of exit code 2 that holds, in the order `exit_code` has
    always read them. Empty when none does.

    `comparison` is `run` held against its reference, or `None` where there is
    none — a first round, or a first promotion. The two pin causes and
    `unpaired` are relations, so without a reference they cannot hold. `declared` is the
    suite's declaration, for `nothing_judged`'s reason: a run document does not
    carry it. (ADR 0049 §3)

    **Causes, not the code.** Whether a regression outranks them is
    `exit_code`'s question, and promotion does not ask it. (ADR 0053)
    """
    causes: list[CauseOfTwo] = []
    if unjudged_cases(run):
        causes.append("unjudged")
    if scale_lost(run):
        causes.append("scale_lost")
    if comparison is not None and comparison.pinned_drifted:
        causes.append("pinned_drifted")
    if comparison is not None and comparison.pinned_lost:
        causes.append("pinned_lost")
    if nothing_judged(run, declared):
        causes.append("nothing_judged")
    if unpaired(comparison):
        causes.append("unpaired")
    return tuple(causes)


def pins_implicated(comparison: Comparison | None) -> tuple[str, ...]:
    """The paths behind the two pin causes, sorted: what a promotion has to
    name to accept them. Empty when neither holds.

    A drifted pin implicates its own path. A lost pin implicates both halves:
    the path the reference pinned and the run no longer records, and the pinned
    path with no reference, because nothing in either document says whether one
    became the other, so accepting one is accepting both. (ADR 0051 §3,
    ADR 0053)
    """
    if comparison is None:
        return ()
    paths = set(comparison.pinned_changed)
    if comparison.pinned_lost:
        paths.update(comparison.pinned_gone, comparison.pinned_unreferenced)
    return tuple(sorted(paths))
