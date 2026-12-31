"""A suite's runs, and the key of its baseline, as a program shows them. (#276)

The list `digline view` opens on, built for a program outside digline: every
readable run with its document, the key the baseline is known by, and what the
read could not show. **In clear, or projected, and the caller says which**: on
a projected page every run in the list is projected, through one minter, or the
call refuses (ADR 0038 §1).

`scan_runs` stays internal. This is the read a program that *shows* runs
needs, and the store's scan is one step of it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import NoReturn, cast

from digline.core import (
    DocumentRefusedError,
    Minter,
    ProjectionRefusedError,
    Run,
    TokenKind,
    is_token,
    key_of,
    project_served,
)
from digline.core.run import SCHEMA_VERSION, is_run_key
from digline.report import LeftOutPart, Locale, phrase
from digline.store import (
    Listing,
    NotAReferenceError,
    PathRefusedError,
    ResultStore,
    RunNotFoundError,
    SuiteMismatchError,
    TenantMismatchError,
)

__all__ = [
    "RunKey",
    "baseline_key",
    "RunKeys",
    "SuiteRuns",
    "left_out",
    "left_out_parts",
    "one_table",
    "run_keys",
    "suite_runs",
]

#: How many refused runs the line names before it counts the rest. The line
#: sits above or beside a table it qualifies, and every refused run is still
#: in `SuiteRuns.refused` for a caller that wants them all. (#339)
_NAMED_REFUSALS = 3

#: What the store refuses of one document it was asked to read. A run refused
#: this way is left out of the list and named; the others are still listed.
_DOCUMENT_REFUSALS = (
    DocumentRefusedError,
    PathRefusedError,
    RunNotFoundError,
    SuiteMismatchError,
    TenantMismatchError,
)


# `repr=False`: the `__repr__` below is written by hand, because the generated
# one prints every field, and `listing` holds file names. (#362)
@dataclass(frozen=True, slots=True, repr=False)
class SuiteRuns:
    """What `suite_runs` read, and what it could not.

    `runs` is `runs_page`'s input as it stands: `(key, run)` pairs, in key
    order, which is chronological where digline named the files. A key is the
    stored file's name; see `suite_runs` for what that means on a projected
    list. `baseline_key` is `None` in two situations,
    and `baseline_refused` tells them apart: empty when the suite has no
    baseline yet, a sentence when one is there and could not be read. A page
    must not say *no baseline yet* about a baseline it failed to read.

    `refused` is `(key, what refused it)` for every run the scan found and the
    read did not show. **On a projected listing, what refused it is the
    refusal's type and not its sentence**: a refusal can quote a name, and the
    page it is shown on names none.

    `unnamed` counts what a projected listing left out **without naming it**,
    because the only name it had was a file name that is not a run key: a
    readable run filed under a name other than its `key_of`, or a refused file
    whose name has no run key's form. Always 0 on a listing in clear.

    `skipped` and `unreadable_count` are the scan's part, as data and in both
    regimes: how many files were left out for their schema, by version, and
    how many this version cannot place at all. **Counts, never names**, and
    the second is not called `unreadable` because `Listing.unreadable`, one
    attribute away, is the file names. One word for a count in one place and
    for names in the other is how a reader takes one for the other. (#362)

    `listing` is the store's scan as it returned it, **in clear only**. It is
    `None` on a projected list, because its `runs` and its `unreadable` are
    file names, and the names are what a projected list exists to keep off a
    page: no reader needed them, every reader needed the counts above.
    Deprecated in clear too, and kept for the published `digline-mcp` that
    passes it to `runs_json`. It goes in a step of its own. (#362)
    """

    runs: tuple[tuple[str, Run], ...]
    baseline_key: str | None
    baseline_refused: str
    refused: tuple[tuple[str, str], ...]
    unnamed: int
    skipped: Mapping[int, int]
    unreadable_count: int
    listing: Listing | None
    #: Files the scan left out because their name is not their run's key. A
    #: count in both regimes; in clear the note also says each file and what to
    #: do. Not counted in `unnamed`, whose sentence, *whose name is not a run
    #: key*, is false of a file renamed to another run's key. (ADR 0040 §5)
    misfiled: int = 0
    #: The keys of the runs in `runs` that are partial measurements, the cases
    #: and the samples chosen at launch: a field and not a sentence, so a page
    #: marks the row and a reader that takes a run for a run of the suite can
    #: step over it by the mark. (ADR 0076 §3)
    partial: frozenset[str] = frozenset()

    def __post_init__(self) -> None:
        # The counts and the scan are one fact said twice where both are
        # present; a value that said them two ways would answer differently
        # depending on which attribute a caller read.
        if self.listing is not None and (
            dict(self.listing.skipped) != dict(self.skipped)
            or len(self.listing.unreadable) != self.unreadable_count
            or len(self.listing.misfiled) != self.misfiled
        ):
            raise ValueError(
                "SuiteRuns' counts disagree with its listing: skipped "
                f"{dict(self.skipped)} against {dict(self.listing.skipped)}, "
                f"{self.unreadable_count} unreadable against "
                f"{len(self.listing.unreadable)}, {self.misfiled} misfiled "
                f"against {len(self.listing.misfiled)}"
            )

    def __repr__(self) -> str:
        """Keys and counts, and never the scan.

        The generated `repr` printed `listing`, so a projected list put every
        file name back — a person's name, control characters — wherever it was
        logged, formatted or shown in a traceback. It also printed every `Run`
        in full. This shows what the fields already show on the regime they
        were built for: the keys of `runs` and `refused`, which on a projected
        list have a run key's form, and the counts. Strings through `!r`, so a
        control character in clear is escaped rather than written. (#362)
        """
        return (
            "SuiteRuns("
            f"runs={[key for key, _ in self.runs]!r}, "
            f"baseline_key={self.baseline_key!r}, "
            f"baseline_refused={self.baseline_refused!r}, "
            f"refused={[key for key, _ in self.refused]!r}, "
            f"unnamed={self.unnamed}, "
            f"skipped={dict(sorted(self.skipped.items()))!r}, "
            f"unreadable_count={self.unreadable_count}, "
            f"misfiled={self.misfiled}, "
            f"partial={sorted(self.partial)!r}, "
            f"listing={'None' if self.listing is None else '<in clear>'})"
        )

    def advice(self) -> tuple[str, ...]:
        """What to do about the runs skipped for their schema, in the
        direction the versions say: `Listing.advice`, on `skipped`. The one
        thing a caller read `listing` for that a count does not answer."""
        return Listing(runs=(), skipped=self.skipped).advice()

    def note(self) -> str:
        """One line naming what was left out, or empty when nothing was.

        **An empty note does not mean nothing is missing.** It names what the
        scan skipped, what the read refused, and a baseline whose run is not in
        the list. A run removed from the store is said only in that last case,
        for the reason `resolve_key` gives (#286).

        In English, for a terminal and for `--json`. A document shows
        `left_out`, which says the same in its locale. (#339)
        """
        return _line(_parts(self, "en", advise=False))


def left_out(listed: SuiteRuns, *, locale: Locale) -> str:
    """`listed.note()` as a document shows it, in the document's language.

    `locale` is **mandatory, with no default**, as on `render_html`: the line
    sits on a page with a recipient. Only its frame is translated. A refusal's
    sentence, in clear, is the store's and stays as the store wrote it.

    It says one thing `note()` does not: what to do about runs skipped for
    their schema, because a page has no second line to put that on.

    **It is true wherever it is shown**, beside a list or beside one case's
    history: neither line says anything that holds only for a list. (#339)
    """
    return _line(_parts(listed, locale, advise=True))


def left_out_parts(listed: SuiteRuns, *, locale: Locale) -> tuple[LeftOutPart, ...]:
    """`left_out` before it is joined into one line: the same parts, in the
    same order and the same words, for a page that lays them out as a list.

    Each part keeps its lead, because the lead is what says what the part is
    wherever the line is shown without a frame. The files a misfiled part names
    are its `items`, one sentence each, so a page can put each on its own line
    instead of between semicolons. `left_out` is these parts joined, and stays
    for a caller that wants one line. (#440)
    """
    return tuple(_parts(listed, locale, advise=True))


def _line(parts: list[LeftOutPart]) -> str:
    return "; ".join(
        f"{part.lead}: {'; '.join(part.items)}" if part.items else part.lead
        for part in parts
    )


def _parts(listed: SuiteRuns, locale: Locale, *, advise: bool) -> list[LeftOutPart]:
    parts: list[LeftOutPart] = []
    skipped = [
        phrase(locale, "left_out.schema", count=count, version=version)
        for version, count in sorted(listed.skipped.items())
    ]
    if listed.unreadable_count:
        skipped.append(
            phrase(locale, "left_out.unreadable", count=listed.unreadable_count)
        )
    if skipped:
        parts.append(
            LeftOutPart(phrase(locale, "left_out.ignored", parts=", ".join(skipped)))
        )
    if advise:
        # `Listing.advice` in the reader's language: the same two directions,
        # on the same comparison with the schema this digline writes.
        if any(version < SCHEMA_VERSION for version in listed.skipped):
            parts.append(LeftOutPart(phrase(locale, "left_out.migrate")))
        if any(version > SCHEMA_VERSION for version in listed.skipped):
            parts.append(LeftOutPart(phrase(locale, "left_out.upgrade")))
    if listed.refused:
        named = [f"{key} ({why})" for key, why in listed.refused[:_NAMED_REFUSALS]]
        rest = len(listed.refused) - _NAMED_REFUSALS
        if rest > 0:
            named.append(phrase(locale, "left_out.more", count=rest))
        parts.append(
            LeftOutPart(
                phrase(
                    locale,
                    "left_out.refused",
                    count=len(listed.refused),
                    keys=", ".join(named),
                )
            )
        )
    if listed.unnamed:
        parts.append(
            LeftOutPart(phrase(locale, "left_out.unnamed", count=listed.unnamed))
        )
    if listed.misfiled:
        lead = phrase(locale, "left_out.misfiled", count=listed.misfiled)
        # In clear only, where a file's name may be shown. The sentences are
        # the store's, as a refusal's are, and stay in its words.
        files = () if listed.listing is None else listed.listing.misfiled_sentences()
        parts.append(LeftOutPart(lead, files))
    if listed.baseline_refused:
        parts.append(
            LeftOutPart(
                phrase(locale, "left_out.baseline_refused", why=listed.baseline_refused)
            )
        )
    elif listed.baseline_key is not None and listed.baseline_key not in {
        key for key, _ in listed.runs
    }:
        parts.append(
            LeftOutPart(
                phrase(locale, "left_out.baseline_missing", run_key=listed.baseline_key)
            )
        )
    return parts


def suite_runs(
    store: ResultStore, tenant: str, suite: str, *, mint: Minter | None
) -> SuiteRuns:
    """Every readable run of `suite` in `tenant`, and the key of its baseline.

    **It opens every document.** A list that shows aggregates has to read them,
    and the store keeps no index: the cost is every stored run parsed in full,
    which is what `digline view` has always paid for its first screen.

    `mint` is **mandatory, with no default**, for `locale`'s reason: `None`
    lists in clear, a minter lists projected, and a default would answer for a
    caller which of the two a page shows. Projected, every run goes through
    `project_served` and **one wrapper around `mint` for the whole call**, so
    one name has one token across the list and not only within one run. That
    is what lets the page hold a row's aggregates against the baseline's by
    name. digline never opens the table (ADR 0036 §2); it calls what it was
    handed.

    **A run that cannot be projected is left out, never shown in clear.** It is
    named in `refused` by key.

    **A key is the name of the file the run is stored in.** Where digline
    wrote the file, the name is `key_of(created_at, config_hash)`: a time and
    a digest, which `rename` leaves alone, so it names nothing on either side.
    A file somebody named otherwise is another matter, and the two listings
    treat it differently:

    - **In clear**, it is listed and refused under its file name, as the store
      addresses it. That name is what `read_run` needs.
    - **Projected**, a file name is shown only where it names nothing. A
      readable run is listed only if its file name is its `key_of`. A refused
      file is named only if its name has a run key's form. Anything else is
      counted in `unnamed` and named nowhere, so control characters in a file
      name do not reach `note()` either. (Delta-pass over 0.25.2, F-1)

    **That repairs the page, not the split.** The store answers *what is a
    run's key* two ways, the file's name and `key_of`. That is #332, and an ADR
    is owed before it is closed.

    Raised, for the whole call:

    - `PathRefusedError` when `tenant` or `suite` is not one safe name;
    - `ProjectionRefusedError` when the minter answers wrong anywhere in the
      list: an answer without a token's form, one name given two tokens, or
      two names given one. A page built on that would pair rows that are not
      the same and miss rows that are;
    - anything the minter itself raises. A table that cannot be written is the
      owning process's failure, and no page is better than a page minted from
      part of it.

    **One callable is not proved to be one table.** Nothing on a projected
    document says which table minted it (ADR 0036). What this checks is the
    answers it was given.
    """
    listing = store.scan_runs(tenant, suite)
    table = None if mint is None else _OneTable(mint, where="list")

    runs: list[tuple[str, Run]] = []
    refused: list[tuple[str, str]] = []
    unnamed = 0
    for ref in listing.runs:
        try:
            run = store.read_run(ref)
            if table is not None:
                run = project_served(run, table)
        except ProjectionRefusedError as exc:
            if table is not None and table.faulted:
                raise
            why = _why(exc, projected=table is not None)
        except _DOCUMENT_REFUSALS as exc:
            why = _why(exc, projected=table is not None)
        else:
            # `rename` leaves `created_at` and `config_hash` alone, so the key
            # is the same before and after the projection.
            if table is not None and ref.key != key_of(run.created_at, run.config_hash):
                unnamed += 1
            else:
                runs.append((ref.key, run))
            continue
        if table is not None and not is_run_key(ref.key):
            unnamed += 1
        else:
            refused.append((ref.key, why))

    baseline_key: str | None = None
    baseline_refused = ""
    try:
        baseline = store.read_baseline(tenant, suite)
    except (*_DOCUMENT_REFUSALS, NotAReferenceError) as exc:
        baseline_refused = _why(exc, projected=table is not None)
    else:
        if baseline is not None:
            baseline_key = key_of(baseline.created_at, baseline.config_hash)

    return SuiteRuns(
        runs=tuple(runs),
        baseline_key=baseline_key,
        baseline_refused=baseline_refused,
        refused=tuple(refused),
        unnamed=unnamed,
        skipped=dict(listing.skipped),
        unreadable_count=len(listing.unreadable),
        misfiled=len(listing.misfiled),
        partial=frozenset(key for key, run in runs if run.partial is not None),
        # Withheld on a projected list: its `runs` and `unreadable` are file
        # names, which the fields above exist to keep off a page. (#362)
        listing=listing if table is None else None,
    )


def _why(exc: Exception, *, projected: bool) -> str:
    """The refusal as a page may show it: its sentence in clear, its type on a
    projected page."""
    return type(exc).__name__ if projected else str(exc)


def one_table(mint: Minter, *, where: str) -> Minter:
    """`mint`, held to one answer per (kind, text) for as long as the caller
    keeps the result: the check `suite_runs` makes across a list, for a caller
    that projects several documents into one answer. `where` names that answer
    in the refusal, as `list` names a page's. (ADR 0054 §7)"""
    return _OneTable(mint, where=where)


class _OneTable:
    """`mint`, held to one answer per (kind, text) across the whole list.

    `project_served` holds the minter to that within one run. A list is many
    runs on one page, and a minter that answered a name one way for the first
    row and another way for the second would pass every one of those checks
    while the page compared rows that do not pair. **Every answer passes
    through here first**, so a fault in the minter is caught by this wrapper
    and marked, and the list can tell it from a run that cannot be projected.

    Its sentences name the kind and never the text or the answer: the text is
    a name, and a minter that echoes it back has put a name in its answer.
    """

    def __init__(self, mint: Minter, *, where: str) -> None:
        self._mint = mint
        self._where = where
        self._by_text: dict[tuple[TokenKind, str], str] = {}
        self._by_token: dict[str, tuple[TokenKind, str]] = {}
        self.faulted = False

    def __call__(self, kind: TokenKind, text: str) -> str:
        # Held as `object`: the minter is the owning process's code, and its
        # annotation is a promise this checks rather than trusts.
        answer = cast(object, self._mint(kind, text))
        if not isinstance(answer, str) or not is_token(answer):
            self._fault(
                f"the minter answered a {kind} with something that does not have "
                "a token's form: 22 characters of url-safe base64"
            )
        token = answer
        if self._by_text.setdefault((kind, text), token) != token:
            self._fault(
                f"the minter gave one {kind} two tokens in one {self._where}: "
                "its rows would not pair"
            )
        owner = self._by_token.setdefault(token, (kind, text))
        if owner != (kind, text):
            self._fault(
                f"the minter gave a {kind} a token it had already given another "
                f"{owner[0]} in this {self._where}: two names would read as one"
            )
        return token

    def _fault(self, sentence: str) -> NoReturn:
        self.faulted = True
        raise ProjectionRefusedError(sentence)


@dataclass(frozen=True, slots=True)
class RunKey:
    """One stored run, as its file's name says it: the key, and the day the
    key begins with.

    `day` is `YYYY-MM-DD`, the first ten characters of a key of the form
    `key_of` gives, which keeps a `created_at`'s date as written. It is `None`
    for a file named otherwise: a name is not a date because it looks like
    one. The time of day is in the key too, made safe as a file name, and is
    not given as a time, because the slug cannot be turned back into one."""

    key: str
    day: str | None


@dataclass(frozen=True, slots=True)
class RunKeys:
    """What `run_keys` found: the stored runs of a suite by key, and the
    scan's counts of what it left out, as `SuiteRuns` carries them.

    `keys` is in key order, `suite_runs`'s order, which is chronological
    where digline named the files. `skipped`, `unreadable_count` and
    `misfiled` are the scan's exclusions, the same three `SuiteRuns` counts,
    and counts only, so a list of them names no file in either regime."""

    keys: tuple[RunKey, ...]
    skipped: Mapping[int, int]
    unreadable_count: int
    misfiled: int

    def advice(self) -> tuple[str, ...]:
        """What to do about the runs `skipped` counts, in the direction the
        versions say, as `SuiteRuns.advice` says it: `digline migrate` for one
        below the schema this digline reads, a newer digline for one above.
        Empty where nothing was skipped."""
        return Listing(runs=(), skipped=self.skipped).advice()


def run_keys(store: ResultStore, tenant: str, suite: str) -> RunKeys:
    """Every stored run of `suite` in `tenant` by key, without building one.

    `suite_runs` reads and, projected, projects every document, because a
    list that shows aggregates needs them. A program that wants the keys and
    the days pays for the store's scan alone: `scan_runs` opens each file for
    its schema, its `created_at` and its `config_hash`, builds no `Run`, and
    leaves out what `suite_runs` leaves out before reading. Raises
    `PathRefusedError` when `tenant` or `suite` is not one safe name.

    **What it does not say.** Whether each run can be read: a document the
    read would refuse is listed here, and is in `suite_runs`'s `refused`, not
    its `runs`. Which run is the reference: `baseline_key` reads that. And
    anything a run holds. (ADR 0087)
    """
    listing = store.scan_runs(tenant, suite)
    return RunKeys(
        keys=tuple(
            RunKey(key=ref.key, day=ref.key[:10] if is_run_key(ref.key) else None)
            for ref in listing.runs
        ),
        skipped=dict(listing.skipped),
        unreadable_count=len(listing.unreadable),
        misfiled=len(listing.misfiled),
    )


def baseline_key(store: ResultStore, tenant: str, suite: str) -> str | None:
    """The key of the run the reference of `suite` in `tenant` was promoted
    from, or `None` where the suite has no reference: the key a `RunKey.key`
    matches and `suite_runs` marks its row with, read from the reference
    alone.

    `suite_runs` says the same as `SuiteRuns.baseline_key`, by reading every
    run as well. This reads one document, the reference, and refuses what
    `read_baseline` refuses, raising it: a reference this digline cannot read
    is not *no reference*, and `None` is said only of the second.

    **What it does not say.** Whether that run is stored: a reference is
    committed and `runs/` is not, so in a clone or in CI the key names a run
    that is not there. Whether the reference still holds against the suite:
    `check_reference` asks that. And who promoted it, or when: the register
    keeps the history, and `Run.promoted_at` the time. (ADR 0087)
    """
    reference = store.read_baseline(tenant, suite)
    if reference is None:
        return None
    return key_of(reference.created_at, reference.config_hash)
