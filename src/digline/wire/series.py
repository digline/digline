"""A series of runs and what it spent, for a person and for a program: the
value `digline.host.series` reads from the store, its sentence in either
language, and its `--json` form. (ADR 0073 §3; ADR 0011 §6)

One rendering for every front end: `where`, `explain`, the state page and
`digline run`'s ceiling say the sum and its qualifications in these words, so
no two can come to say it differently.
"""

from __future__ import annotations

from dataclasses import dataclass

from digline.report.text import Locale, phrase

__all__ = ["Series", "series_json", "series_qualified", "series_said"]


@dataclass(frozen=True, slots=True)
class Series:
    """What the finished runs of a series spent, as their documents record it.

    `usd` is their bills added up, the target's line and the judges' each.
    `every_cost_known` is `False` where a run of it did not price every call,
    `None` where one did not record whether it did or recorded no bill, so the
    sum is low. `unfinished` is how many runs of the suite were started and
    never written, the rows `unfinished_runs` returns: a journal whose run file
    is already written is a run that finished. They are in no series and
    their spend is in no sum."""

    name: str
    runs: int
    usd: float
    every_cost_known: bool | None
    unfinished: int


def series_qualified(series: Series, locale: Locale) -> str:
    """The qualifications a sum carries, each where it holds, each after a
    semicolon, so any sentence that states the sum can end with them."""
    said: list[str] = []
    if series.every_cost_known is False:
        said.append(phrase(locale, "series.at_least.unpriced"))
    elif series.every_cost_known is None:
        said.append(phrase(locale, "series.at_least.unrecorded"))
    if series.unfinished:
        key = "one" if series.unfinished == 1 else "many"
        said.append(phrase(locale, f"series.unfinished.{key}", count=series.unfinished))
    return "".join(f"; {part}" for part in said)


def series_said(series: Series, locale: Locale) -> str:
    """The series in one sentence: its runs, its spend, and what the spend
    cannot see."""
    key = "one" if series.runs == 1 else "many"
    return (
        phrase(
            locale,
            f"series.said.{key}",
            name=series.name,
            runs=series.runs,
            usd=f"{series.usd:.4f}",
        )
        + series_qualified(series, locale)
        + "."
    )


def series_json(series: Series | None) -> dict[str, object] | None:
    """The series for a program, `None` where the run read names none: its
    name, its finished runs, their spend, whether every call was priced, and
    how many runs of the suite did not finish and are in no sum."""
    if series is None:
        return None
    return {
        "name": series.name,
        "runs": series.runs,
        "usd": series.usd,
        "every_cost_known": series.every_cost_known,
        "unfinished_runs": series.unfinished,
    }
