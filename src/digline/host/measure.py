"""Running a suite and recording it as it goes: one composition, two front ends.

`execute()` produces a `Run` and knows nothing else; `write_run` stores one. The
four steps between them — open the journal, execute with a callback, write the
run, delete the journal — are what a *launch* is, and each front end used to
spell them out for itself. Journaling wired in two places is journaling that
drifts in one of them, so it lives here: the layer that touches the world and
the layer both front ends already sit on (ADR 0011 §7, ADR 0017 §11).
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import AbstractContextManager, contextmanager, nullcontext, suppress
from dataclasses import dataclass, field, replace
from enum import Enum
from pathlib import Path
from time import perf_counter
from typing import Literal, Protocol

from digline import __version__
from digline.core import (
    Artifact,
    CallTotals,
    CaseResult,
    DocumentRefusedError,
    Run,
    SystemConfig,
)
from digline.core.ratio import ratio_as_written
from digline.core.refused import Written
from digline.core.run import (
    SCHEMA_VERSION,
    EarlierLegs,
    config_of_both_legs,
    key_of,
)
from digline.host.environment import this_process
from digline.host.gate import marking
from digline.host.series import series_named
from digline.recorder import collecting, running
from digline.run import (
    CallPlan,
    Mapper,
    Response,
    Suite,
    Target,
    default_mapper,
    execute,
    judge_config,
    judges,
    planned_calls,
    price_digest_of,
    target_config,
)
from digline.run.casedigest import untellable
from digline.run.driver import evidence, partial_mark
from digline.store import (
    JournalHeader,
    JournalRefusedError,
    NotAReferenceError,
    Pending,
    ResultStore,
    RunRef,
    SuiteMismatchError,
    SupportsJournal,
    TenantMismatchError,
)
from digline.store.file_store import FileResultStore
from digline.store.protocol import TimesLeg
from digline.targets import Completion, HasObserved, ProviderTarget

__all__ = [
    "JournallingStore",
    "Measured",
    "Prepared",
    "around_target",
    "measure",
    "prepare",
    "refuse_unreadable_baseline",
    "seed_observed",
]


class JournallingStore(ResultStore, SupportsJournal, Protocol):
    """A store that holds runs *and* can record one as it goes.

    The two halves are separate protocols on purpose — a backend may implement
    `ResultStore` and no journal (ADR 0017 §5) — and this is the pair a launch
    needs, named once here rather than spelled out at every call site.
    """


@dataclass(frozen=True, slots=True)
class Prepared:
    """What the launch will be, decided before anything is called.

    Separate from `measure()` so a front end can refuse, and *announce*, before
    the first call: a refused resume must cost nothing, and the bill has to be
    stated before it is run up (`AGENTS.md` §7).
    """

    header: JournalHeader
    plan: CallPlan
    #: Cases a journal already holds and this launch will not call again.
    done: Mapping[str, CaseResult] = field(default_factory=dict[str, CaseResult])
    #: The journal being continued, or `None` for a fresh run.
    resume: Pending | None = None
    #: What the earlier legs already spent, carried into this leg's totals so
    #: the finished document bills the whole run. `None` on a fresh run, which
    #: is what `execute()` requires beside an empty `done`. (ADR 0025 §11)
    spent: CallTotals | None = None
    #: Errored cases being paid for a second time, `case_id` -> the layer that
    #: errored them. Named rather than counted so the announcement can say
    #: which, and digline can go on not deciding for the user. (ADR 0017 §9)
    retrying: Mapping[str, str] = field(default_factory=dict[str, str])
    #: The declared timings of the cases in `done`, from the journal, so the
    #: finished run summarises every leg. (ADR 0077 §3)
    timed: Mapping[str, tuple[Mapping[str, float], ...]] = field(
        default_factory=dict[str, tuple[Mapping[str, float], ...]]
    )
    #: What the earlier legs paid their judges and how long they took, so the
    #: finished run bills and times every leg. (ADR 0085 §3, ADR 0088 §5)
    earlier: EarlierLegs | None = None
    #: When each leg after the first began, this one the last. (ADR 0088 §4)
    resumed_at: tuple[str, ...] = ()

    @property
    def created_at(self) -> str:
        """The run's birth: a resumed run carries the original (ADR 0017 §8)."""
        return self.header.created_at


@dataclass(frozen=True, slots=True)
class Measured:
    """A run, where it was stored, and what it was announced as costing."""

    ref: RunRef
    run: Run
    plan: CallPlan
    #: Why a call this run made could not be priced, once per distinct
    #: sentence. Beside the run and never in it: the person who ran the command
    #: reads it, after the bill. (ADR 0004 §8.3)
    unpriced: tuple[str, ...] = ()
    #: The names of the timings the target reported and the suite does not
    #: declare, once each, in the order first met: said to the person who ran
    #: the command, and in no summary. (ADR 0077 §2)
    undeclared_timings: tuple[str, ...] = ()
    #: Whether a baseline file stood for this suite when the run began, as
    #: `refuse_unreadable_baseline` found it: `True` for a file, readable or
    #: not, `False` for none. `None` where nobody looked, so a `Measured`
    #: built without it does not claim that there is no reference.
    baseline_found: bool | None = None


def prepare(
    suite: Suite,
    target: object,
    *,
    now: str,
    git_commit: str | None,
    artifacts: Mapping[str, Artifact],
    pinned: Sequence[str] = (),
    resume: Pending | None = None,
    retry_errors: bool = True,
) -> Prepared:
    """Decide what this launch is, and refuse a resume that would not be one.

    `now` is the only clock reading, and what becomes of it is the rule: a fresh
    run is born now, a resumed one keeps the `created_at` of the run it is
    finishing and records this leg's start beside it. So the resumed run writes
    the file the killed run was always going to write.

    Every refusal here happens **before the first call of the new leg** — and
    before the journal is opened at all, which is the other half of the same
    promise: a refused resume costs no call *and* leaves no file behind.
    """
    header = JournalHeader(
        tenant=suite.tenant,
        environment=suite.environment,
        suite=suite.name,
        # The same digest `execute()` stamps, or a resume would be refused for a
        # rule that did not move. (ADR 0022 §4)
        config_hash=suite.config_hash(pricing=price_digest_of(target)),
        cases_digest=suite.cases_digest(),
        created_at=now,
        started_at=now,
        digline_version=__version__,
        record_responses=suite.record_responses,
        git_commit=git_commit,
        artifacts={path: item.sha for path, item in artifacts.items()},
        pinned=tuple(pinned),
        target_config=target_config(target),
        judge_config=judge_config(suite),
        # What a partial measurement chose, as the run will say it, and the
        # floor given beside its count: what `--resume` rebuilds it from, and
        # what refuses a resume as another measurement. (ADR 0076 §4)
        partial=partial_mark(suite, pricing=price_digest_of(target)),
        partial_min_agreement=(
            None
            if suite.partial_of is None or suite.partial_of.min_agreement is None
            else ratio_as_written(suite.partial_of.min_agreement)
        ),
    )
    # Which process opens this leg, and on which host: what tells a journal
    # whose process is still running from one that was killed. Read here, where
    # the world is read, and outside `differences`. (#478)
    pid, host = this_process()
    header = replace(header, pid=pid, host=host)
    if resume is None:
        return Prepared(header=header, plan=planned_calls(suite))

    if resume.refusal:
        raise JournalRefusedError(resume.refusal)
    if resume.finished:
        raise JournalRefusedError(
            f"run {resume.key} is already written: the journal outlived the run "
            "it recorded, which is what a kill between the write and the delete "
            "leaves. There is nothing to finish"
        )
    assert resume.header is not None  # `refusal` is set when it is absent
    differences = header.differences(resume.header)
    if differences:
        raise JournalRefusedError(
            f"run {resume.key} cannot be resumed: "
            f"{', '.join(differences)} changed since it started. Every one of "
            "those is a fact the run document states, and half a run under one "
            f"of them and half under another is not a run. Start a new run, or "
            "put back what moved"
        )
    lost = untellable(suite.cases)
    if lost is not None:
        # The digests agree and prove nothing: one value in the cases is written
        # as its type's name, so a case edited there would read as the same.
        # (ADR 0017 §6.1)
        raise JournalRefusedError(
            f"run {resume.key} cannot be resumed: {lost.sentence()}. Start a new run"
        )

    ghosts = sorted(set(resume.done) - {case.id for case in suite.cases})
    if ghosts:
        # The last refusal, and the one the delta-pass over 0.11.0 found
        # missing. `execute()` refuses the same thing — it is an invariant of
        # the driver, and a library caller building `done` by hand meets it
        # there (ADR 0017 §4) — but by then the journal has been opened and a
        # leg written, so a refused resume cost a file and answered in a
        # `ValueError`. Both halves of §6's promise are the point: refused
        # *before the first call*, and the journal left exactly where it was.
        raise JournalRefusedError(
            f"run {resume.key} cannot be resumed: its journal holds a verdict "
            f"for {len(ghosts)} case(s) the suite does not declare "
            f"({', '.join(ghosts)}). The header agreed with this suite, so "
            "the disagreement is in the records themselves — a journal edited "
            "by hand, or one that is not the journal its header claims. A run "
            "may not be assembled out of two case sets"
        )

    empty = sorted(
        case_id
        for case_id, result in resume.done.items()
        if not result.verdicts and result.suspended is None
    )
    if empty:
        # Beside the refusal above and for its reason: the record, not the
        # suite, is what is wrong. A suite cannot declare a case with no
        # questions — one with no assertions is refused outright — so an entry
        # that answers nothing and was not set aside is a damaged record, and
        # recording an error for it would be a verdict about a question the
        # record does not say was asked. (ADR 0027 §5)
        raise JournalRefusedError(
            f"run {resume.key} cannot be resumed: its journal holds "
            f"{len(empty)} case(s) with no verdict and no suspension "
            f"({', '.join(empty)}). A case that ran answers every check it was "
            "asked, and one set aside says so; an entry that does neither is a "
            "journal edited by hand or cut short. Start a new run"
        )

    keep = dict(resume.done)
    retrying: dict[str, str] = {}
    if retry_errors:
        # An errored verdict exits 2 and cannot be promoted, so a resume that
        # kept them would spend its remaining calls finishing a run nobody can
        # use. What the cause is stays a fact to report, never a filter.
        # (ADR 0017 §9)
        retrying = {
            case_id: resume.causes.get(case_id, "")
            for case_id in sorted(resume.errored)
        }
        for case_id in retrying:
            keep.pop(case_id, None)
    return Prepared(
        header=replace(
            header, created_at=resume.header.created_at, leg=resume.legs + 1
        ),
        plan=planned_calls(suite, done=keep, retried=len(retrying)),
        done=keep,
        # The whole journal's bill, including the cases being retried: their
        # earlier calls were paid for, and paying twice costs twice. `keep` is
        # about what will not be *called* again, which is a different question
        # from what has already been *spent*. (ADR 0025 §11)
        spent=resume.spent,
        resume=resume,
        retrying=retrying,
        timed={case_id: resume.timed.get(case_id, ()) for case_id in keep},
        earlier=resume.earlier,
        resumed_at=(*resume.resumed_at, now),
    )


def seed_observed(suite: Suite, target: object, pending: Pending) -> None:
    """Give the target and the judges back what an earlier leg observed.

    The object that held *the provider answered as X* died with the killed
    process. Seeded, an alias that rolled across the seam raises on the first
    call of the new leg exactly as it would have raised on the next call of the
    old one — the run is still written, that one case errors, and nothing is
    averaged (ADR 0017 §7).

    The judges are seeded from one merged configuration, which is what
    `judge_config` produces: with a single instrument it is that instrument's,
    and with several there are no shared values to seed and nothing happens.
    """
    _seed(target, pending.observed_target)
    for judge in judges(suite.assertions):
        _seed(judge, pending.observed_judge)


def _seed(holder: object, observed: SystemConfig) -> None:
    if isinstance(holder, HasObserved):
        holder.observed.resume(observed.values)


def _not_to_compare(args: tuple[object, ...]) -> object:
    """What the read of a reference said, and what to do before a run is made
    against it, from the refusal's `args`. A quoted message stays quoted.
    (ADR 0043 §2)"""
    said = args[0] if args else ""
    after = (
        ". Nothing was called: a run now would be paid for and could not be "
        "compared. Put the reference back as your repository has it. Running "
        "with none instead is for the person who promotes to decide"
    )
    return said.around("", after) if isinstance(said, Written) else f"{said}{after}"


def refuse_unreadable_baseline(
    store: ResultStore, suite: Suite, *, accepting_schema: int | None = None
) -> bool:
    """Refuse to spend where the comparison the spending is for cannot be read.

    A baseline `read_baseline` refuses makes every `compare` of this suite exit
    64, so a run made now is paid for and cannot be compared. `run` and
    `rejudge` call this before their first call to a target or a judge, `run
    --check` where it would have, and `pytest-digline` before `--digline-run`.
    (#621)

    **Whatever the read refuses is refused here**, with the type it raised: a
    file that is not JSON or declares no schema, a baseline of another tenant or
    suite, a projection nobody promoted. Until 1.12 only the schema was, and the
    rest was found by `compare`, after the calls were paid for.

    **No baseline is no refusal.** A first run has nothing to be compared with.

    **Both directions, and the advice differs** (ADR 0014 §5). A newer baseline
    asks for a newer digline, and `migrate` would be the wrong advice there: it
    never moves a document backwards. An older one asks for `migrate`.

    `accepting_schema` runs anyway when it names exactly the schema the
    baseline declares, as `--accepting-pin` accepts exactly the paths a
    promotion implicates. Naming another schema, or one where nothing is
    unreadable, is refused: an acceptance of nothing is a mistake, not a no-op.
    It accepts a schema and nothing else: there is no way past a damaged file
    but putting it right or taking it away.

    **It returns whether a baseline file stands for this suite**, the answer
    the read above already holds: `False` for none, `True` for one that was read
    or accepted. A caller that only wants the refusal ignores it.
    """
    try:
        found = store.read_baseline(suite.tenant, suite.name) is not None
    except DocumentRefusedError as exc:
        if exc.declared_schema is None:
            raise DocumentRefusedError(
                _not_to_compare(exc.args), role=exc.role
            ) from exc
        declared, unreadable, found = exc.declared_schema, exc, True
    except (TenantMismatchError, SuiteMismatchError, NotAReferenceError) as exc:
        raise type(exc)(_not_to_compare(exc.args)) from exc
    else:
        declared, unreadable = None, None

    flag = "--accepting-baseline-schema"
    if accepting_schema is not None:
        if declared is None:
            raise DocumentRefusedError(
                f"{flag} {accepting_schema} names schema {accepting_schema}, and "
                f"the baseline of suite {suite.name!r} for tenant {suite.tenant!r} "
                "is not at a schema this digline cannot read: there is nothing to "
                "accept"
            )
        if accepting_schema != declared:
            raise DocumentRefusedError(
                f"{flag} {accepting_schema} names schema {accepting_schema}, and "
                f"the baseline declares schema {declared}",
                declared_schema=declared,
            )
        return found
    if declared is None:
        return found
    remedy = (
        "Upgrade digline to one that reads it"
        if declared > SCHEMA_VERSION
        else "Run `digline migrate` to bring it up to date"
    )
    raise DocumentRefusedError(
        f"the baseline of suite {suite.name!r} for tenant {suite.tenant!r} is at "
        f"schema {declared}, and this digline reads schema {SCHEMA_VERSION}, so "
        "a run now would be paid for and could not be compared. Nothing was "
        f"called. {remedy}, or accept it by name with `{flag} {declared}` on "
        "`digline run` or `digline rejudge`",
        declared_schema=declared,
    ) from unreadable


def around_target(
    target: object,
) -> Callable[[], AbstractContextManager[Callable[[Response], Response]]]:
    """What a run enters around each call of its target: the collection of
    the calls it makes through wrapped clients, priced by the target's own
    list where it has one. (ADR 0060 §3)

    A `ProviderTarget` has a list, the suite's declared prices or the
    plugin's, and each collected call is priced at **the model the call
    reports**, not the one the target was asked for: an agent may call two.
    A call whose model the list does not have, or that reports none, is not
    priced, and then the case's cost is not known. Any other target has no
    list the run could read, and its collected calls are not priced.
    """
    if not isinstance(target, ProviderTarget):
        return collecting
    pricing = target.pricing

    def price(call: Completion) -> tuple[float | None, str | None]:
        if call.unpriced is not None:
            return None, call.unpriced
        usage = call.usage
        if usage is None:
            return None, None
        if call.model is None:
            return None, (
                "a call collected from the target reported no model, so its "
                "price list cannot price it"
            )
        if not pricing.knows(call.model):
            return None, (
                f"a call collected from the target reported the model "
                f"{call.model!r}, which its price list does not have. Add it "
                "with `pricing=` to price it"
            )
        why = pricing.why_unpriced(call.model, usage)
        if why is not None:
            return None, why
        return pricing.cost(call.model, usage), None

    def around() -> Generator[Callable[[Response], Response]]:
        with collecting(price=price) as settle:
            yield settle

    return contextmanager(around)


class _Derived(Enum):
    """The default of `measure`'s `marker_root`, private and distinct from
    `None`, which is a caller's own statement that nothing is recording.
    An enum of one member, so a type checker narrows on `is` as it does on
    `None`."""

    FROM_STORE = "from the store"


@contextmanager
def _leg_timed(journal: object, started: float) -> Generator[None]:
    """Write the leg's time in its journal where the leg ends and the run is not
    written: a ceiling, an interruption, a refusal. `BaseException`, because
    Ctrl-C is one, and re-raised unchanged. (ADR 0088 §2)"""
    try:
        yield
    except BaseException:
        if isinstance(journal, TimesLeg):
            # A time that cannot be written is not recorded: it never takes the
            # place of what ended the leg, whatever the journal raises, a
            # journal of one's own included.
            with suppress(Exception):
                journal.leg_ended((perf_counter() - started) * 1000.0)
        raise


def _refuse_other_files(
    prepared: Prepared, artifacts: Mapping[str, Artifact] | None, pinned: Sequence[str]
) -> None:
    """Refuse to finish a run with files `prepare()` was not shown.

    `prepare()` compared the ones it was handed with the journal's, and the ones
    the document will hold are these. Asked before the journal is opened, so a
    refused resume leaves no leg behind; `execute()` would refuse it too, after.
    (ADR 0017 §4.1)
    """
    handed = {path: item.sha for path, item in (artifacts or {}).items()}
    same = handed == dict(prepared.header.artifacts)
    if not same or tuple(pinned) != prepared.header.pinned:
        raise JournalRefusedError(
            "the run cannot be resumed: `measure()` was handed other `artifacts` or "
            "`pinned` than `prepare()` was, so the files the document would name are "
            "not the ones compared with the journal's. Pass both functions the same"
        )


def _marker_root(
    given: Path | None | Literal[_Derived.FROM_STORE], store: JournallingStore
) -> Path | None:
    """The root the gate's marker goes under: as given, or derived from the
    store, or refused where the store names no project. (ADR 0058 §4)"""
    if given is not _Derived.FROM_STORE:
        return given
    if isinstance(store, FileResultStore):
        return store.root.parent
    raise TypeError(
        "measure() needs marker_root for a store that is not a "
        f"FileResultStore ({type(store).__name__}): the gate's marker is "
        "written under a project directory, so that an application recording "
        "itself in another process files this run's calls as the gate's, and "
        "this store names none. Pass the project directory, or None where no "
        "application can be recording. (ADR 0058 §4)"
    )


def measure(
    suite: Suite,
    target: Target,
    *,
    store: JournallingStore,
    prepared: Prepared,
    run_metadata: Mapping[str, object] | None = None,
    artifacts: Mapping[str, Artifact] | None = None,
    pinned: Sequence[str] = (),
    modules_unchecked: Sequence[str] | None = None,
    mapper: Mapper = default_mapper,
    accepting_baseline_schema: int | None = None,
    marker_root: Path | None | Literal[_Derived.FROM_STORE] = _Derived.FROM_STORE,
    max_cost: float | None = None,
) -> Measured:
    """Run the suite, recording as it goes, and store what came out.

    The journal is deleted only once the run file exists, and by `complete()`,
    which is named for what it means: a journal removed for any other reason is
    paid work thrown away.

    First, before anything is called: a baseline at a schema this digline
    cannot read is refused unless `accepting_baseline_schema` names it — see
    `refuse_unreadable_baseline`. (#621)

    `max_cost` is `execute()`'s ceiling on what the run measures it spent,
    in USD. Above it the run stops between two cases with
    `CostCeilingReached`, and the journal, which is not completed, keeps the
    cases already paid for, so `--resume` finishes it. (ADR 0064 §2)

    `marker_root` is the project whose `.digline/<suite.tenant>/` holds the
    gate's marker while the run is in progress (`host.gate`), so that an
    application recording itself in another process marks the run's calls as
    the gate's. `None` only where the caller says no application can be
    recording: a test's stub target.

    Left out, it is derived from the store, and never assumed to be `None`: a
    `FileResultStore` names the project it lives in, the directory the CLI and
    the MCP server pass, so a call written for 1.0, without the argument,
    marks its run as `digline run` does. Any other store names no project, and
    the call is refused before anything is opened: a run whose marker nobody
    wrote would file its own calls as the application's, silently. (ADR 0058
    §4, and its note of 2026-11-09)
    """
    root = _marker_root(marker_root, store)
    baseline_found = refuse_unreadable_baseline(
        store, suite, accepting_schema=accepting_baseline_schema
    )
    if prepared.resume is not None:
        _refuse_other_files(prepared, artifacts, pinned)
        seed_observed(suite, target, prepared.resume)
        # What the run was launched with stays the run's, and a value named
        # again is the one named last.
        run_metadata = {**prepared.resume.metadata, **(run_metadata or {})}
    # The journal names the series from the metadata the document will carry, so
    # what an unfinished run spent is in its series' sum whichever front end
    # launched it. (ADR 0085 §3, #1208)
    journal = store.open_journal(
        replace(
            prepared.header,
            series=series_named(run_metadata or {}),
            metadata=dict(run_metadata or {}),
        )
    )
    # What the results being reused were judged under: leg 1's header, which
    # `prepare()` compared with this suite's. Read there and not off the suite,
    # which would match whatever had changed. (ADR 0017 §4.1)
    first = None if prepared.resume is None else prepared.resume.header
    judged_under = (
        None
        if first is None
        else evidence(
            tenant=first.tenant,
            environment=first.environment,
            suite=first.suite,
            config_hash=first.config_hash,
            cases_digest=first.cases_digest,
            artifacts=first.artifacts,
            pinned=first.pinned,
            target=first.target_config,
            judge=first.judge_config,
            record_responses=first.record_responses,
            git_commit=first.git_commit,
            digline_version=first.digline_version,
        )
    )
    unpriced: list[str] = []
    undeclared: list[str] = []
    # Inside `running()`: the recorder, on or off, writes nothing of a run's
    # calls, the target's or a judge's, which are the gate's and not the
    # application's traffic.
    marker = (
        nullcontext()
        if root is None
        else marking(
            root,
            suite.tenant,
            run_id=key_of(prepared.created_at, prepared.header.config_hash),
            started_at=prepared.header.started_at,
            suite=suite.name,
        )
    )
    # The document is written and the journal completed inside the marker's
    # block, before the marker is removed: a removal that fails then raises
    # over a run already stored, instead of losing one whose calls were paid
    # for. Left behind, the marker is what a killed run leaves, and it goes
    # stale (`host.gate`).
    started = perf_counter()
    with marker, _leg_timed(journal, started):
        with running():
            run = execute(
                suite,
                target,
                created_at=prepared.created_at,
                mapper=mapper,
                git_commit=prepared.header.git_commit,
                run_metadata=run_metadata,
                artifacts=artifacts,
                pinned=pinned,
                modules_unchecked=modules_unchecked,
                done=prepared.done,
                spent=prepared.spent,
                judged_under=judged_under,
                on_case=journal.append,
                on_unpriced=unpriced.append,
                around_target=around_target(target),
                max_cost=max_cost,
                timed=prepared.timed,
                earlier=prepared.earlier,
                on_undeclared_timing=undeclared.append,
            )
        if prepared.resume is not None:
            run = replace(
                run,
                target_config=config_of_both_legs(
                    prepared.resume.observed_target, run.target_config
                ),
                # One per leg after the first, each the clock its launch read.
                # (ADR 0018 §3, ADR 0088 §4)
                resumed_at=prepared.resumed_at,
            )
        ref = store.write_run(run)
        journal.complete()
    return Measured(
        ref=ref,
        run=run,
        plan=prepared.plan,
        unpriced=tuple(unpriced),
        undeclared_timings=tuple(undeclared),
        baseline_found=baseline_found,
    )
