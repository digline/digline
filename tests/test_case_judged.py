"""One definition of a judged case, read by every reader of the word.

A case is judged when none of its verdicts is `error`. A suspended case, and
an answer awaiting a person's verdict, are not judged. A case that holds no
verdict was asked no check, and is judged, with an empty outcome.
`nothing_judged` reads it for the cases that count, and `unjudged_cases`
counts the cases it says no to, less the two that were never asked to be.

Until 2026-12-07 the word had two definitions. `nothing_judged` called a case
with a `pass` and an `error` judged, and `unjudged_cases` called the same case
unjudged, so a run could exit `0` from `digline run` while the next command
said *0 of 4 cases judged* (#829). (ADR 0049 §3, as amended 2026-12-07)

The same amendment called a case that holds no verdict not judged, on the
premise that only a document no driver wrote carries one. The driver writes
one whenever a case is asked no check, so the premise was corrected the same
day: such a case is judged. `tests/test_case_asked_no_check.py` holds it
through `compare`.
"""

from __future__ import annotations

from typing import get_args

import pytest

from digline.core import (
    CaseResult,
    Declared,
    Reviewed,
    Run,
    Score,
    Status,
    Verdict,
    case_judged,
    nothing_judged,
    unjudged_cases,
)


def verdict(status: Status) -> Verdict:
    return Verdict(
        score=Score(
            name=f"check-{status}",
            score={"pass": 1.0, "fail": 0.0}.get(status),
        ),
        threshold=0.5,
        status=status,
        reason="r",
        assertion_id=f"id-{status}",
    )


def case(case_id: str, *statuses: Status, **fields: object) -> CaseResult:
    return CaseResult(
        case_id=case_id,
        verdicts=tuple(verdict(s) for s in statuses),
        **fields,  # type: ignore[arg-type]
    )


def a_run(*cases: CaseResult) -> Run:
    return Run(
        suite="s",
        tenant="t",
        environment="e",
        created_at="2026-12-07T00:00:00+00:00",
        config_hash="0" * 16,
        results=list(cases),
    )


def awaiting(status: Status) -> Reviewed:
    """An answer reviewed as a whole and awaiting the person's verdict, about
    the one check the case holds."""
    return Reviewed(check=None, assertion_id=None, good=None, judged=(f"id-{status}",))


@pytest.mark.parametrize(
    ("statuses", "judged"),
    [
        (("pass",), True),
        (("fail",), True),
        (("pass", "fail"), True),
        (("error",), False),
        # The case #829 is about: `nothing_judged` called it judged, and
        # `unjudged_cases` counted it as not.
        (("pass", "error"), False),
        (("fail", "error"), False),
        # Answered, and not applicable: not an error. (ADR 0092 §5)
        (("not_applicable",), True),
        (("not_applicable", "error"), False),
        # Holds no verdict: asked no check, judged with an empty outcome.
        ((), True),
    ],
)
def test_a_case_is_judged_when_none_of_its_verdicts_is_an_error(
    statuses: tuple[Status, ...], judged: bool
) -> None:
    assert case_judged(case("c", *statuses)) is judged


def test_every_status_is_asked_about() -> None:
    """The parametrisation above names every status a verdict may hold, so a
    status added to `Status` is a decision this file has to take."""
    assert set(get_args(Status.__value__)) == {
        "pass",
        "fail",
        "error",
        "not_applicable",
    }


def test_a_suspended_case_and_an_answer_awaiting_a_verdict_are_not_judged() -> None:
    assert not case_judged(case("c", suspended="set aside"))
    assert not case_judged(case("c", "pass", reviewed=awaiting("pass")))


def test_could_not_be_judged_is_the_complement_inside_what_was_asked() -> None:
    """`unjudged_cases` counts what `case_judged` says no to, less a suspended
    case and an answer awaiting a verdict, so the headline's three numbers
    add up."""
    run = a_run(
        case("judged", "pass", "fail"),
        case("mixed", "pass", "error"),
        case("errored", "error"),
        case("empty"),
        case("parked", suspended="set aside"),
        case("awaiting", "error", reviewed=awaiting("error")),
    )
    assert unjudged_cases(run) == 2
    judged = sum(1 for c in run.results if case_judged(c))
    assert judged == 2


def test_a_run_whose_every_case_holds_an_error_judged_nothing() -> None:
    """#829's run: every case holds a `pass` beside an `error`. On 1.0.1
    `nothing_judged` said `False` and the headline said *0 of 4 judged*."""
    run = a_run(*(case(f"c{n}", "pass", "error") for n in range(1, 5)))
    declared = Declared(
        subject=frozenset(f"c{n}" for n in range(1, 5)), watching=frozenset()
    )
    assert nothing_judged(run, declared)
    assert unjudged_cases(run) == 4


def test_one_judged_case_is_enough_for_something_judged() -> None:
    run = a_run(case("c1", "pass", "error"), case("c2", "pass"))
    assert not nothing_judged(run, None)
    assert unjudged_cases(run) == 1
