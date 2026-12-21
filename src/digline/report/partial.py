"""The line every reading prints about a partial measurement. (ADR 0076 §3)

One function, in every locale, so `run`, `report`, `explain`, `view`, `list`
and `diff` say the same thing: what was measured, at how many samples where
the suite asks how many, and that it is not a run of the suite.
"""

from __future__ import annotations

from digline.core.run import Partial
from digline.report.text import Locale, phrase

__all__ = ["partial_cases", "partial_line"]


def partial_cases(partial: Partial, declared: int | None, locale: Locale) -> str:
    """`1 of 40 cases`, or `1 case` where how many the suite declares is not
    known: a document records the cases chosen, never the suite's count."""
    count = len(partial.cases)
    if declared is not None:
        return phrase(locale, "partial.cases.of", count=count, declared=declared)
    if count == 1:
        return phrase(locale, "partial.cases.one")
    return phrase(locale, "partial.cases.many", count=count)


def partial_line(partial: Partial, declared: int | None, locale: Locale) -> str:
    """The first line of a reading of a partial measurement, and what diff
    reads it beside: another taken at the same samples, and a run of the suite
    too where those samples are the suite's own and the floor is the suite's.
    The floor is not recorded, so the line names it as the condition.

    Where the checks asked were a proposal's, that is said in its place: none
    of them is the suite's, so no run of the suite is read beside it.
    (ADR 0081 §10)"""
    if partial.proposal is not None:
        return phrase(
            locale,
            "partial.line.proposal",
            cases=partial_cases(partial, declared, locale),
            samples=partial.samples,
            checks=len(partial.proposal.checks),
            digest=partial.proposal.digest,
        )
    return phrase(
        locale,
        "partial.line.suite_samples"
        if partial.samples == partial.suite_samples
        else "partial.line",
        cases=partial_cases(partial, declared, locale),
        samples=partial.samples,
        suite_samples=partial.suite_samples,
    )
