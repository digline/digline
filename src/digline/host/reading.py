"""Three readings, composed once for every front end. (ADR 0020 §5, §8)

`cmd_explain` and the MCP `explain` tool held a run against the store's
baseline the same way, and `digline log` and the MCP `log` tool read the same
history. Composed twice, they are two answers waiting to happen; composed here,
in the layer both front ends already sit on (ADR 0011 §7), they are one.

`reported` is the third, and the only one that produces a document: the report
`digline report` prints, composed here so a second front end renders it the
same way, redaction included. Printing it, or writing it to a file, stays with
the front end, which is the only layer allowed to do either.

The window bounds are normalised here too, because this is the layer allowed
to know what a time zone is: the fold below compares strings, and only strings
of one shape compare as instants.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal

from digline.core import (
    CauseOfOne,
    Comparison,
    Minter,
    RubricComparison,
    Run,
    Stability,
    Unpairable,
    causes_of_one,
    causes_of_one_alone,
    compare,
    key_of,
    project_declared,
    project_served,
    redact,
    reviewed_stability,
    rubric_comparison,
    unpairable,
    withhold_artifacts,
)
from digline.host.errors import UsageError
from digline.host.listing import one_table, suite_runs
from digline.host.resolve import read_run
from digline.host.series import series_of_newest
from digline.report import (
    Fact,
    IdentityLog,
    Locale,
    facts,
    headline,
    identity_log,
    render_html,
    render_run_html,
)
from digline.run import Suite
from digline.store import (
    FileResultStore,
    Register,
    RegisterRefusedError,
    ResultStore,
    RunNotFoundError,
)
from digline.wire import exit_code, run_exit_code
from digline.wire.series import Series

__all__ = ["Explained", "Reported", "explained", "history", "instant", "reported"]

_DATE = re.compile(r"\A\d{4}-\d{2}-\d{2}\Z")


@dataclass(frozen=True, slots=True)
class Explained:
    """A run read back, and the reference it was read against if there is one.

    `run` and `baseline` ride along because the CLI warns when either came from
    a newer digline; the reading itself is `facts`, `reading` and `exit_code`,
    named as `explain --json`'s keys are: `reading` says which of the two
    documents this is.
    """

    run: Run
    baseline: Run | None
    facts: tuple[Fact, ...]
    reading: Literal["comparison", "run"]
    exit_code: int
    #: The series the run names, and what its finished runs spent; `None`
    #: where it names none, and under a projection, which names no series:
    #: the reading is the store's owner's. (ADR 0073 §3)
    series: Series | None = None
    #: The comparison the facts were read from, where the reading is one:
    #: what each check's floor says about its own false alarms is said from
    #: it, by the function the report says it with. `None` where the run is
    #: read alone. (ADR 0090)
    comparison: Comparison | None = None
    #: Why `exit_code` is 1, by the one function it is read with; empty
    #: where it is not. (ADR 0012 §2, as amended 2026-12-17)
    exit_one_causes: tuple[CauseOfOne, ...] = ()
    #: Why a suite with a reference is read alone: `unpairable`'s word, `None`
    #: where there is no reference or the two were compared. (ADR 0089 §4)
    unpaired: Unpairable | None = None


def explained(
    store: ResultStore, suite: Suite, key: str, *, mint: Minter | None = None
) -> Explained:
    """The scope follows the store, never a flag (ADR 0012 §1).

    `mint` projects the reading: the run, the baseline and the cases the suite
    declares go through one table before anything is composed from them, so
    every name in the answer is the token its run carries. `None` reads in
    clear, as every caller before ADR 0054 did. A default here and not
    mandatory, unlike `suite_runs`', because a published `digline-mcp` calls
    this without it and a core must not break it. (ADR 0054 §7)

    With no baseline, "worse" is a relation with nothing on the other side, so
    only an unjudged case or a lost scale can move the code. With one, the code
    is `compare`'s, computed by the same function. The headline is built in
    `en` because only its number is used, and the number does not depend on
    the locale.
    """
    run = read_run(store, suite, key)
    baseline = store.read_baseline(suite.tenant, suite.name)
    # A partial measurement is about the cases it chose. (ADR 0076 §3)
    declared = suite.declared().of(run)
    source = _source(store, suite, run)
    others, unread = _others(store, suite, run)
    # Read before the projection, which drops the metadata that names it,
    # and only in clear. (ADR 0073 §3)
    series = series_of_newest(store, suite.tenant, run) if mint is None else None
    if mint is not None:
        table = one_table(mint, where="reading")
        run = project_served(run, table)
        baseline = None if baseline is None else project_served(baseline, table)
        declared = project_declared(declared, table)
        # Through the same table, so a check's name is one token in both.
        if isinstance(source, Run):
            source = project_served(source, table)
        others = tuple(project_served(other, table) for other in others)
    rubrics = _rubrics(source, run)
    stability = _stability(run, others, unread)
    unpaired = None if baseline is None else unpairable(run, baseline)
    if baseline is None or run.partial is not None or unpaired is not None:
        # A lost scale needs no reference either: it compares a score with a
        # declared band, not with a past. (ADR 0024 §4.5)
        # And a partial measurement is read alone: the reference is a
        # measurement of the suite, which it is not. (ADR 0076 §3)
        # So are a round on the reviewed answers, which measures the judge
        # against a person, and a run of the other kind: `compare` refuses
        # both and sends here. (ADR 0067 §1 (d), ADR 0089 §4)
        return Explained(
            run,
            None,
            facts(
                run,
                composites=suite.composites(),
                rubrics=rubrics,
                stability=stability,
                declared=declared,
            ),
            "run",
            run_exit_code(run, declared=declared),
            series,
            exit_one_causes=causes_of_one_alone(run),
            unpaired=unpaired,
        )
    comparison = compare(run, baseline)
    head = headline(comparison, run, baseline, locale="en", declared=declared)
    return Explained(
        run,
        baseline,
        facts(
            run,
            comparison,
            composites=suite.composites(),
            rubrics=rubrics,
            stability=stability,
            declared=declared,
        ),
        "comparison",
        exit_code(head),
        series,
        comparison,
        causes_of_one(head),
    )


def _source(store: ResultStore, suite: Suite, run: Run) -> Run | str | None:
    """The run `run` was re-judged from, where it is a re-judge holding a
    reviewed answer: the run, or its key where the store no longer holds it,
    which the reading then says. `None` where there is nothing to compare.
    (ADR 0067 §1 (d)) Nor where the answers are another suite's. (ADR 0083
    §6)"""
    if run.rejudged_from is None or run.rejudged_from_suite is not None:
        return None
    if not any(case.reviewed is not None for case in run.results):
        return None
    try:
        return read_run(store, suite, run.rejudged_from)
    except RunNotFoundError:
        return run.rejudged_from


def _others(store: ResultStore, suite: Suite, run: Run) -> tuple[tuple[Run, ...], int]:
    """The suite's other stored runs this version can read, where `run` holds
    a reviewed answer with a person's verdict, for the stability of its
    verdicts, and how many the scan passed over for their schema: `((), 0)`
    otherwise, so a suite with none reads nothing more. A scan, so a file of
    a foreign schema is passed over, as `--run latest` passes it over, and
    counted, so the reading says it. (ADR 0067 §3, as noted 2026-11-22 and
    by the ruling of 2026-11-23, P-1719)"""
    if not any(
        case.reviewed is not None and case.reviewed.good is not None
        for case in run.results
    ):
        return (), 0
    own = key_of(run.created_at, run.config_hash)
    listing = store.scan_runs(suite.tenant, suite.name)
    return tuple(
        read_run(store, suite, ref.key) for ref in listing.runs if ref.key != own
    ), sum(listing.skipped.values())


def _stability(run: Run, others: tuple[Run, ...], unread: int = 0) -> Stability | None:
    """`run`'s stability across `others`, or `None` where it holds no
    reviewed answer, which reads its samples alone and finds nothing.
    `unread` is the count of runs the scan passed over."""
    if not any(case.reviewed is not None for case in run.results):
        return None
    return reviewed_stability(run, others, unread=unread)


def _rubrics(source: Run | str | None, run: Run) -> RubricComparison | None:
    if source is None:
        return None
    if isinstance(source, str):
        return RubricComparison.unread(source)
    return rubric_comparison(source, run)


@dataclass(frozen=True, slots=True)
class Reported:
    """The report, and the exit code its own contents account for.

    `run` is the run as read, never the redacted copy the document was rendered
    from, and it rides along with `baseline` for `Explained`'s reason: the front
    end warns when either came from a newer digline.
    """

    document: str
    exit_code: int
    run: Run
    baseline: Run | None


def reported(
    store: ResultStore, suite: Suite, key: str, *, locale: Locale, redacted: bool
) -> Reported:
    """The document `digline report` prints, composed where every front end can.

    Both keywords are mandatory. `locale` because this is a document with a
    recipient who did not choose English: the first locale in `host/` that
    reaches the reader, where `explained` and the register entry build `en` for
    a number only. `redacted` because whether a document is complete is decided
    by the caller, never inherited from a default.

    Comparative or not follows from whether a reference exists, never a flag.
    """
    read = read_run(store, suite, key)
    baseline = store.read_baseline(suite.tenant, suite.name)
    # Read off the run as read, before any redaction: what it carries is
    # names, identities, types and statuses, no reason. (ADR 0067 §1 (d))
    rubrics = _rubrics(_source(store, suite, read), read)
    # And the stability of its reviewed answers, read across the suite's other
    # runs: names, identities and statuses, no reason. (ADR 0067 §3)
    stability = _stability(read, *_others(store, suite, read))

    unpaired = None if baseline is None else unpairable(read, baseline)
    if baseline is None or read.partial is not None or unpaired is not None:
        # A partial measurement is read alone, under a first line that says
        # what it is: the reference is a measurement of the suite, which it is
        # not. (ADR 0076 §3)
        #
        # Not a refusal, and this is the whole point of the command existing.
        # `need_baseline` — which `compare` still uses, rightly — says "run it,
        # look at the result, then promote", and `report` *was* the only way to
        # look. Naming looking as the prerequisite for looking is a dead end,
        # and the first person to hit it is always someone on their first run.
        #
        # Automatic rather than a flag, for the reason `--redacted` is not a
        # choice about what the document says: complete or redacted follows
        # from `run.redacted`, and comparative or not follows from whether a
        # reference exists. A flag would have to be an error when a baseline is
        # present, and would leave the dead end intact for whoever has not yet
        # learned the flag.
        return _reported_single(
            read,
            suite,
            locale=locale,
            redacted=redacted,
            rubrics=rubrics,
            stability=stability,
            unpaired=unpaired,
        )

    run = read
    comparison = compare(run, baseline)

    if redacted:
        # Applied to the input, so the document can never claim to be complete:
        # `render_html` reads `Run.redacted`, it is not told what to print.
        #
        # The artifact outcomes are the exception, and deliberately: they are
        # computed *here*, where both runs are in hand, then stripped of their
        # payload. A redacted run compared on its own reports `unknown` because
        # it has no digest and must not guess; this caller does not have to
        # guess, so the document can say that a file moved without saying what
        # it was. Decision 9 on a file instead of on a reason. (ADR 0003 §5)
        complete_artifacts = comparison.artifact_deltas
        run = redact(run, suite.disclosure)
        comparison = compare(run, baseline)
        if not suite.disclosure.artifact_body:
            comparison = replace(
                comparison,
                artifact_deltas=withhold_artifacts(
                    replace(comparison, artifact_deltas=complete_artifacts)
                ).artifact_deltas,
            )

    declared = suite.declared()
    # From the comparison the document is rendered from, never a fresh one:
    # over a redacted run a fresh `compare` has lost the digests, reads a moved
    # pin as `unknown`, and exits 0 under a page saying the file moved. Before
    # the document, which says it under its answer.
    code = exit_code(
        headline(comparison, run, baseline, locale=locale, declared=declared)
    )
    document = render_html(
        comparison,
        run,
        baseline,
        locale=locale,
        declared=declared,
        composites=suite.composites(),
        rubrics=rubrics,
        stability=stability,
        exit_code=code,
    )
    return Reported(document, code, read, baseline)


def _reported_single(
    read: Run,
    suite: Suite,
    *,
    locale: Locale,
    redacted: bool,
    rubrics: RubricComparison | None = None,
    stability: Stability | None = None,
    unpaired: Unpairable | None = None,
) -> Reported:
    """The run on its own, and an exit code that claims no more than it can.

    Never `EXIT_WORSE`: "worse" is a relation and there is nothing here to be
    worse than. `EXIT_UNJUDGED` survives, because a case the suite could not
    judge is a fact about the harness rather than about a reference — the
    partial contract mirrors what the document itself claims.
    """
    run = read
    if redacted:
        # No artifact-outcome rescue here, unlike the comparison path: those
        # outcomes are computed from two runs, and the reason that code exists
        # — a redacted run compared alone reports `unknown` — cannot arise
        # where nothing is compared.
        run = redact(run, suite.disclosure)

    document = render_run_html(
        run,
        locale=locale,
        composites=suite.composites(),
        rubrics=rubrics,
        stability=stability,
        unpaired=unpaired,
    )
    # And so does a lost scale: a band is declared, not referenced. (ADR 0024
    # §4.5)
    return Reported(
        document, run_exit_code(run, declared=suite.declared().of(read)), read, None
    )


def history(
    store: FileResultStore,
    suite: Suite,
    *,
    since: str = "",
    until: str = "",
    mint: Minter | None = None,
) -> IdentityLog:
    """Every readable run of the suite, folded into the identity reading.

    What the scan could not read is passed on as counts, so the reading can say
    *N runs were not read* instead of describing a shorter history. So is what
    the store refused to read after the scan passed it: the runs come through
    `suite_runs`, and until #314 one such run failed the whole reading.

    **A baseline that cannot be read still refuses the reading**, as it did
    before #314. The fold needs the baseline's run, not only its key, to count
    the run it names among those not read, and `suite_runs` keeps only the key.
    So it is read again here, bare.

    `mint` projects it: the runs come through `suite_runs` with it and the
    reference through `project_served`, so the fold reads tokens. The register
    carries counts and keys, which a projection leaves alone. `None` reads in
    clear, as `explained`'s does and for its reason. (ADR 0054 §7)

    The register rides along (ADR 0021 §8). A register that cannot be read is
    not a reason to refuse the reading of the runs: it is passed on as a flag,
    and the reading says so rather than showing an empty register.
    """
    listed = suite_runs(store, suite.tenant, suite.name, mint=mint)
    baseline = store.read_baseline(suite.tenant, suite.name)
    try:
        register = store.read_register(suite.tenant, suite.name)
        register_unreadable = False
    except RegisterRefusedError:
        register, register_unreadable = Register(), True
    if mint is not None and baseline is not None:
        # Through the same callable as the runs, so the reference's names are
        # the tokens its runs carry. (ADR 0054 §7)
        baseline = project_served(baseline, one_table(mint, where="history"))
    return identity_log(
        listed.runs,
        tenant=suite.tenant,
        suite=suite.name,
        since=since,
        until=until,
        skipped=listed.skipped,
        unreadable=listed.unreadable_count,
        refused=len(listed.refused),
        baseline=(
            None
            if baseline is None
            else (key_of(baseline.created_at, baseline.config_hash), baseline)
        ),
        register=register.entries,
        register_torn=register.torn,
        register_unreadable=register_unreadable,
    )


def instant(value: str | None, *, name: str) -> str:
    """A window bound, as the fold compares it: a UTC date, or a UTC instant to
    the second. Empty stays empty — an open end.

    An instant with no time zone is refused rather than assumed: a stored
    `created_at` is UTC, and `2026-09-14T08:00` could be any of twenty-four
    hours of it. A date needs no zone, because it is compared as a day.
    """
    if not value:
        return ""
    if _DATE.fullmatch(value):
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as exc:
            raise UsageError(f"{name} {value!r} is not a calendar date") from exc
        return value
    try:
        moment = datetime.fromisoformat(value)
    except ValueError as exc:
        raise UsageError(
            f"{name} {value!r} is neither a date (2026-09-14) nor an ISO 8601 "
            "instant with a time zone (2026-09-14T08:00:00+02:00)"
        ) from exc
    if moment.tzinfo is None:
        raise UsageError(
            f"{name} {value!r} names no time zone. A stored run is dated in UTC, "
            "and an instant without a zone could be any hour of that day: add "
            "one, such as +00:00, or give a date."
        )
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S")
