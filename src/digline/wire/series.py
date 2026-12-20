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
    """What the runs of a series spent, as the store records it.

    `runs` is how many finished. `usd` is their bills added up, the target's line
    and the judges' each, and with them what each run that did not finish spent
    on the cases its journal holds, `unfinished_counted` of them.
    `every_cost_known` is `False` where a run of it did not price every call,
    `None` where one did not record whether it did or recorded no bill, so the
    sum is low. `unfinished` is how many runs of the suite, of any series, were
    started and never written, the rows `unfinished_runs` returns: a journal
    whose run file is already written is a run that finished.
    `unfinished_unread` is how many of those journals this digline cannot read:
    which series they were in is not known, and they are in no sum. (ADR 0085 §3)
    """

    name: str
    runs: int
    usd: float
    every_cost_known: bool | None
    unfinished: int
    unfinished_counted: int = 0
    unfinished_unread: int = 0


def series_qualified(series: Series, locale: Locale) -> str:
    """The qualifications a sum carries, each where it holds, each after a
    semicolon, so any sentence that states the sum can end with them."""
    said: list[str] = []
    if series.every_cost_known is False:
        said.append(phrase(locale, "series.at_least.unpriced"))
    elif series.every_cost_known is None:
        said.append(phrase(locale, "series.at_least.unrecorded"))
    for state, count in (
        ("counted", series.unfinished_counted),
        ("unread", series.unfinished_unread),
    ):
        if count:
            key = "one" if count == 1 else "many"
            said.append(phrase(locale, f"series.{state}.{key}", count=count))
    return "".join(f"; {part}" for part in said)


def series_said(series: Series, locale: Locale) -> str:
    """The series in one sentence: its runs, its spend, and what the spend
    cannot see."""
    counted = series.runs + series.unfinished_counted
    key = "one" if counted == 1 else "many"
    return (
        phrase(
            locale,
            f"series.said.{key}",
            name=series.name,
            runs=counted,
            usd=f"{series.usd:.4f}",
        )
        + series_qualified(series, locale)
        + "."
    )


def series_json(series: Series | None) -> dict[str, object] | None:
    """The series for a program, `None` where the run read names none: its
    name, its finished runs, the spend, whether every call was priced, how many
    runs of the suite did not finish, how many of those are in the sum, and how
    many journals could not be read."""
    if series is None:
        return None
    return {
        "name": series.name,
        "runs": series.runs,
        "usd": series.usd,
        "every_cost_known": series.every_cost_known,
        "unfinished_runs": series.unfinished,
        "unfinished_counted": series.unfinished_counted,
        "unfinished_unread": series.unfinished_unread,
    }
