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
    """The first line of a reading of a partial measurement."""
    return phrase(
        locale,
        "partial.line",
        cases=partial_cases(partial, declared, locale),
        samples=partial.samples,
        suite_samples=partial.suite_samples,
    )
