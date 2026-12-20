"""A series of runs: the runs of a suite a person names together, what they
spent read from the store, and the ceiling over it. (ADR 0073)

A series is named, never inferred. `digline run --series NAME` writes the
name in `Run.metadata` under `SERIES_KEY`, which is what `--meta series=NAME`
writes, so a run made with either belongs to it and a run with neither belongs
to none. A commit is not a series: uncommitted edits share one `-dirty` SHA,
and three commits are three series (ADR 0073, Context, point 4).

**A run that did not finish is in the sum** (ADR 0085 §3, #1208): stopped by
`--max-cost` or crashed, it wrote no document, and its journal names the series
and bills every case it finished, the judges' calls too. Resumed and written,
it is counted once, as a written run.

**What a sum read here cannot see**, said in every sentence that states one: a
case that was interrupted half way, which is on no record, and a journal this
digline cannot read, written by 1.10 or before, which names no series. The sum
is therefore at least what the series spent, never more. And a call whose cost
was not known added nothing it did not know.

The ceiling is ADR 0064's, set from the sum instead of typed: before the first
call, a series at or above `--max-cost-series` refuses the run; otherwise the
run gets what is left as its own `--max-cost`, or the `--max-cost` given where
that is lower. During the run nothing new is read here.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from digline.core.refused import RefusedError
from digline.core.run import Run
from digline.host.unfinished import unfinished_runs
from digline.store.file_store import checked_name
from digline.store.protocol import Pending, ResultStore, SupportsJournal
from digline.wire.series import Series, series_qualified

__all__ = [
    "SERIES_KEY",
    "Series",
    "SeriesCeiling",
    "checked_series",
    "series_ceiling",
    "series_named",
    "series_of_newest",
    "series_spent",
]

#: The key of `Run.metadata` a run's series is written under, by `--series`
#: or by `--meta series=…`, and the one key there digline reads.
SERIES_KEY = "series"


def checked_series(name: str) -> str:
    """`name`, where it is a name, or `PathRefusedError` saying what one is:
    the rule a tenant and a suite follow, so a series can be typed on any
    command line and read back unchanged."""
    return checked_name(name, "series")


def series_named(metadata: Mapping[str, object]) -> str | None:
    """The series a run's metadata names, or `None` for a run in none. A value
    that is not a string is in none: `--meta` writes strings, and a document
    written otherwise was not written by a series option."""
    value = metadata.get(SERIES_KEY)
    return value if isinstance(value, str) else None


def series_spent(store: ResultStore, tenant: str, suite: str, name: str) -> Series:
    """The series `name` of `suite`, read from the store: its finished runs and
    the ones that did not finish, their bills added up."""
    listing = store.scan_runs(tenant, suite)
    runs: list[Run] = [
        run
        for run in (store.read_run(ref) for ref in listing.runs)
        if series_named(run.metadata) == name
    ]
    # Read as `unfinished_runs` reads it, so the count and the rows agree: a
    # journal whose run file is already written is a run that finished, and is
    # counted as one. A store that cannot journal holds no other.
    rows = (
        unfinished_runs(store, tenant, suite)
        if isinstance(store, SupportsJournal)
        else ()
    )
    stopped = [row for row in rows if row.series == name]
    usd = 0.0
    known: list[bool | None] = []
    for usage in (*(run.usage for run in runs), *(row.usage for row in stopped)):
        if usage is None:
            known.append(None)
            continue
        for line in (usage.target, usage.judge):
            usd += line.spent_usd
            if line.calls:
                known.append(line.every_cost_known)
    every_cost_known = False if False in known else None if None in known else True
    return Series(
        name=name,
        runs=len(runs),
        usd=usd,
        every_cost_known=every_cost_known,
        unfinished=len(rows),
        unfinished_counted=len(stopped),
        unfinished_unread=sum(1 for row in rows if row.refusal),
    )


def series_of_newest(
    store: ResultStore, tenant: str, newest: Run | None
) -> Series | None:
    """The series the newest run of a suite names, added up, or `None` where
    there is no run or it names none: what `where`, `explain` and the state
    page read. (ADR 0073 §3)"""
    if newest is None:
        return None
    name = series_named(newest.metadata)
    return None if name is None else series_spent(store, tenant, newest.suite, name)


@dataclass(frozen=True, slots=True)
class SeriesCeiling:
    """A series' ceiling, read before the first call: what the series spent,
    the ceiling, and the `--max-cost` given beside it, if one was."""

    series: Series
    ceiling_usd: float
    max_cost: float | None
    #: What the run being resumed has spent already, which is in the series' sum
    #: and in the run's own bill. A run's ceiling is read against its whole bill,
    #: so this is added back to it. Zero for a run that starts. (#1208)
    resuming_usd: float = 0.0

    @property
    def remainder_usd(self) -> float:
        """What the series has left, never below nothing."""
        return max(self.ceiling_usd - self.series.usd, 0.0)

    @property
    def spent(self) -> bool:
        """Whether the series is at or above its ceiling: the run is refused."""
        return self.series.usd >= self.ceiling_usd

    @property
    def holds(self) -> float:
        """The run's own ceiling: the remainder, with what a resumed run has
        spent already, or `--max-cost` where it is lower."""
        left = self.remainder_usd + self.resuming_usd
        if self.max_cost is not None and self.max_cost < left:
            return self.max_cost
        return left

    @property
    def remainder_holds(self) -> bool:
        """Whether the ceiling the run gets is the series' remainder, and not
        a lower `--max-cost`."""
        return self.holds == self.remainder_usd + self.resuming_usd

    def _spent_so_far(self) -> str:
        counted = self.series.runs + self.series.unfinished_counted
        runs = f"{counted} run{'' if counted == 1 else 's'}"
        return (
            f"series {self.series.name} has spent {self.series.usd:.4f} USD over {runs}"
        )

    def refusal(self) -> str:
        """Why the run is refused before its first call: spent, ceiling,
        remainder, and what the sum cannot see."""
        return (
            f"{self._spent_so_far()}, at or above its ceiling of "
            f"{self.ceiling_usd:.4f} USD, which leaves "
            f"{self.remainder_usd:.4f} USD: nothing was called"
            f"{series_qualified(self.series, 'en')}"
        )

    def sentence(self) -> str:
        """What the run's ceiling is and why, said before the first call."""
        said = (
            f"{self._spent_so_far()} of its ceiling of {self.ceiling_usd:.4f} "
            f"USD, which leaves {self.remainder_usd:.4f} USD"
        )
        if self.max_cost is None:
            said += ": this run's ceiling is that remainder"
        elif self.remainder_holds:
            said += (
                f": this run's ceiling is that remainder, below --max-cost "
                f"{self.max_cost:.4f} USD"
            )
        else:
            said += (
                f": this run's ceiling is --max-cost {self.max_cost:.4f} USD, "
                "below that remainder"
            )
        if self.resuming_usd:
            said += (
                f", and what it spent before the resume, {self.resuming_usd:.4f} "
                "USD, counts in it"
                if not self.remainder_holds
                else f", with the {self.resuming_usd:.4f} USD it spent before the "
                "resume"
            )
        return said + series_qualified(self.series, "en")

    def stopped(self) -> str:
        """Said after the stop where the remainder was the ceiling that
        stopped the run, beside ADR 0064's own sentence."""
        return (
            f"that ceiling was what series {self.series.name} had left of its "
            f"{self.ceiling_usd:.4f} USD: {self.remainder_usd:.4f} USD"
            + (
                f", with the {self.resuming_usd:.4f} USD this run had spent before "
                "the resume"
                if self.resuming_usd
                else ""
            )
        )


def series_ceiling(
    store: ResultStore,
    tenant: str,
    suite: str,
    name: str | None,
    ceiling_usd: float,
    max_cost: float | None,
    *,
    resuming: Pending | None = None,
) -> SeriesCeiling:
    """The ceiling over series `name`, read before the first call: `resuming` is
    the journal of the run this launch finishes, if it finishes one. Or the
    refusal of a ceiling that cannot hold: one over no series, or not a
    positive number of USD."""
    if name is None:
        raise RefusedError(
            "a ceiling over a series needs the series named: it sums the runs "
            "that name it, and this run names none"
        )
    if not (math.isfinite(ceiling_usd) and ceiling_usd > 0):
        raise RefusedError(
            f"the series ceiling is {ceiling_usd!r}: a cost ceiling is a "
            "positive number of USD"
        )
    return SeriesCeiling(
        series=series_spent(store, tenant, suite, name),
        ceiling_usd=ceiling_usd,
        max_cost=max_cost,
        resuming_usd=_spent_in(resuming, name),
    )


def _spent_in(item: Pending | None, name: str) -> float:
    """What the journal being resumed put in the series' sum: nothing where its
    run was in no series, whose whole bill then counts against the remainder."""
    if item is None or item.series != name or item.earlier is None:
        return 0.0
    return item.spent.spent_usd + item.earlier.judge.spent_usd
