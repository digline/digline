"""The runs of a suite that were started and never written, read for a program.

`Series.unfinished` counts them, and `digline run` names each one on stderr
with the process that opened it. A program that reads a store had the count
and nothing else. This is the same reading as the note, one row per journal,
from the same store method and the same answer about the process (#478;
ADR 0017 §5).

**It reads, and writes nothing.** A journal whose run file already exists is
not unfinished, and is left out here; `digline run` removes it and says so,
and this does neither.
"""

from __future__ import annotations

from dataclasses import dataclass

from digline.host.environment import ProcessState, process_state
from digline.store import Pending, SupportsJournal

__all__ = ["Unfinished", "unfinished_of", "unfinished_runs"]


@dataclass(frozen=True, slots=True)
class Unfinished:
    """One run that was started and never written, as its journal says it.

    `key` is the run's key, the one `--resume KEY` takes. `created_at` is when
    the run started, as its first leg recorded it, and the time its document
    will carry once it is finished. `cases_journalled` is how many cases the
    journal holds a result for, and `legs` how many processes wrote it.

    `pid` and `host` name the process that opened the **newest** leg, the one
    that may still be writing: after a resume, the first leg's process is the
    one that was killed. `process` is what this process can tell of it, read
    when the row is built, by the function the note of `digline run` reads.

    `refusal` is set, and `created_at` is `None`, for a journal this digline
    cannot read: it is named, never dropped, because it holds paid work.
    """

    key: str
    created_at: str | None
    cases_journalled: int
    legs: int
    pid: int | None
    host: str
    process: ProcessState
    refusal: str = ""


def unfinished_of(item: Pending) -> Unfinished:
    """`item`, as a row of `unfinished_runs`: the one place a journal's
    process is asked about, so the note `digline run` prints and a program
    read the same answer."""
    return Unfinished(
        key=item.key,
        created_at=None if item.header is None else item.header.created_at,
        cases_journalled=len(item.done),
        legs=item.legs,
        pid=item.pid,
        host=item.host,
        process=process_state(item.pid, item.host),
        refusal=item.refusal,
    )


def unfinished_runs(
    store: SupportsJournal, tenant: str, suite: str
) -> tuple[Unfinished, ...]:
    """Every run of `suite` in `tenant` that was started and never written,
    in key order, which is the order they started in.

    Read through `SupportsJournal.pending`, which `FileResultStore` provides,
    so it needs the store and two names, not the suite's file. Raises
    `DirectoryUnreadableError` where the journal directory exists and cannot be
    opened, rather than answering that nothing is unfinished. (#365)
    """
    return tuple(
        unfinished_of(item)
        for item in store.pending(tenant, suite)
        if not item.finished
    )
