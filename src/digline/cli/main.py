"""The command line: the last layer, and one of the front ends.

It no longer *is* the layer that touches the world — `digline.host` is, and this
composes it. The clock and git are still read once per command and passed down
as values; they are now read through `digline.host` so that a second front end
reads them the same way rather than growing its own. (ADR 0011 §7)

Each command does one thing, and nothing promotes as a side effect of anything
else. Which commands there are, and what each one is for in a line, is
`build_parser()` below: argparse's own list, which is what `tools/home_capture.py`
reads for the site rather than a list kept beside it. This paragraph used to
repeat them — a copy of something two hundred lines down in this same file, and
a copy of a thing that grows (ADR 0012 §3).

`compare` and `diff` are two commands and not one with a flag, because **the
exit code is the contract**: `compare` gates and `diff` never does, and a user
must never have to remember which mode they selected (ADR 0008 §2).

**None of this is `--help`.** What a reader of the source needs — why the layer
exists, what it is allowed to touch — is not what someone typing `digline -h`
needs, and this docstring used to be printed to them: argparse rewrapped an
architecture note into a paragraph, and told them there were four commands while
listing seven. The help text is written where the parser is built; the reasons
live here and in `docs/adr/`.
"""

from __future__ import annotations

import argparse
import errno
import functools
import json
import math
import os
import shlex
import signal
import sys
import threading
import traceback
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Any, NoReturn

from digline import __version__
from digline.cli.output import emit, flush, own_stdout, say
from digline.cli.view import Launchable, LiveSuite, ProposalChoice, Runner, serve
from digline.core import (
    DISPOSITIONS,
    Run,
    SourceSuite,
    SystemConfig,
    Written,
    compare,
    key_of,
    nothing_judged,
    refuse_unpairable,
    rubric_comparison,
)
from digline.core.declared import not_passing
from digline.core.refused import RefusedError
from digline.core.run import SCHEMA_VERSION
from digline.host import (
    LATEST,
    NO_BASELINE,
    REFUSALS,
    SAID_ALONE,
    SUITE_RULE,
    SUITE_SUFFIX,
    SUMMARY_LIMIT,
    WORKTREE_NOTE,
    Loaded,
    Planned,
    PromotionCheck,
    Resolved,
    UsageError,
    carried_lines,
    check_promotion,
    check_reference,
    diffed,
    explained,
    git_commit,
    history,
    hold_in,
    import_carry,
    import_elect,
    import_listing,
    in_a_worktree,
    instant,
    listed,
    listing_lines,
    load_suite,
    load_target,
    need_baseline,
    plan_run,
    pricing_for,
    promote,
    promotion_notes,
    proposal_places,
    proposed_suite,
    read_artifacts,
    read_run,
    record,
    record_compare,
    record_status,
    recorder_status,
    refuse_partial,
    refuse_unreadable_baseline,
    refused_exit,
    reported,
    resolve_key,
    revise,
    revise_file,
    run_check_of,
    run_planned,
    slow_import_notes,
    stopped_of,
    suggest_for,
    suggest_model,
    suggest_new,
    suite_file_of,
    suite_runs,
    switch_off,
    switch_on,
    target_for,
    tenants_under,
    unfinished_of,
    unignored,
    unignored_notes,
    utc_now_iso,
    where,
    written_lines,
)
from digline.host.diffed import refuse_one_run
from digline.host.gate import STALE_SECONDS
from digline.host.importing import status_setups_said
from digline.host.layout import ManyRootsError, choose_root
from digline.host.promotion import COMPARED, not_passing_note
from digline.host.series import (
    SERIES_KEY,
    SeriesCeiling,
    checked_series,
    series_ceiling,
    series_named,
)
from digline.report import (
    against_line,
    artifact_lines,
    case_words,
    config_lines,
    errored_verdicts,
    explain_text,
    headline,
    judge_reading,
    judge_words,
    log_text,
    module_lines,
    phrase,
    rubric_lines,
    rule_lines,
    rule_words,
    summary_lines,
    suspended_words,
)
from digline.report.pages import VIEW_PORT
from digline.report.partial import partial_line
from digline.report.per_sample import compare_per_sample
from digline.report.render import (
    false_alarm_lines,
    given_before_fact,
    identity_fact,
    nothing_judged_text,
    source_said,
    tolerance_fraction_lines,
    unfailed_lines,
    unpaired_said,
)
from digline.report.timings import (
    case_time_heading,
    case_time_lines,
    compare_duration_lines,
    compare_timing_lines,
    duration_lines,
    judge_time_lines,
    run_timing_lines,
    timing_heading,
)
from digline.run import (
    CostCeilingReached,
    Replay,
    ReplayError,
    Suite,
    planned_calls,
    refuse_cost_ceiling,
    rejudge,
    rejudge_reviewed,
    reviewed_left_out,
    reviewed_round,
    source_identity,
    suite_notes,
    target_config,
)
from digline.store import (
    FileResultStore,
    JournalRefusedError,
    PathRefusedError,
    Pending,
    RemovedRun,
    ResultStore,
    RunNotFoundError,
    RunRef,
    SupportsJournal,
    migrate_suite,
    refusals_for,
)
from digline.wire import (
    EXIT_INTERNAL,
    EXIT_OK,
    EXIT_UNJUDGED,
    EXIT_USAGE,
    EXIT_WORSE,
    OUTPUT_VERSION,
    RunStopped,
    SetupValue,
    SuiteRecordings,
    TenantRecorder,
    ahead_note,
    compare_json,
    contradiction_notes,
    diff_json,
    episode_shape,
    exit_code,
    explain_json,
    log_json,
    record_compare_json,
    recorder_status_json,
    run_check_json,
    run_exit_code,
    run_json,
    run_stopped_json,
    usage_lines,
)
from digline.wire.promotion import promotion_check_json
from digline.wire.recordings import import_listing_json
from digline.wire.reference import reference_check_json, reference_check_lines
from digline.wire.series import series_said
from digline.wire.where import (
    WHERE_DOCS,
    Where,
    docs_url,
    where_command,
    where_json,
    where_roots_json,
    where_said,
    where_title,
    where_values,
)

__all__ = [
    "EXIT_OK",
    "EXIT_UNJUDGED",
    "EXIT_USAGE",
    "EXIT_WORSE",
    "OUTPUT_VERSION",
    "exit_code",
    "main",
]

LOCALES: tuple[str, ...] = ("en", "it")

RUN_HELP = "a run key, or 'latest' for the most recent run of this suite"

#: Both halves of what the check buys, in one sentence, because a reader who
#: meets only the first will trust it for more than it does. (ADR 0031 §3)
REPLACING_HELP = (
    "the baseline this promotion replaces, as `compare` printed it, or "
    f"'{NO_BASELINE}' for a suite that has none yet. Refused if the baseline "
    "has moved since: replacing a moved reference is never silent — though "
    "passing the key the refusal names, without comparing again, still does it"
)

#: `run`'s meaning, on the commands that check a run's hash: the target whose
#: declared price the hash includes. A data suite has one target and refuses it.
TARGET_HELP = (
    "same syntax as --suite; the target the run was made with, for a suite.py "
    "that holds more than one"
)

if TYPE_CHECKING:
    # Imported where the command runs, so the CLI's start does not load a
    # server it may not run.
    from digline.host.proxy import Proxy


def _meta(pairs: Sequence[str]) -> Mapping[str, object]:
    """`--meta k=v`, repeatable. Values stay strings: a command line gives
    strings, and guessing at types would make `1499` arrive as a number that
    `travels()` would then wave through from `Score.metadata`."""
    out: dict[str, object] = {}
    for pair in pairs:
        key, sep, value = pair.partition("=")
        if not sep or not key:
            raise UsageError(f"--meta expects key=value, got {pair!r}")
        out[key] = value
    return out


def _series_meta(args: argparse.Namespace) -> Mapping[str, object]:
    """`--meta`, with `--series NAME` written in it as `series=NAME`: the same
    key, so a run given both with different names is refused, and the name is
    held to the rule a suite's is, whichever option gave it. (ADR 0073 §2)"""
    metadata = dict(_meta(args.meta))
    given = metadata.get(SERIES_KEY)
    if args.series is not None:
        if given is not None and given != args.series:
            raise UsageError(
                f"--series {args.series!r} and --meta series={given!r} name two "
                "series, and a run belongs to one"
            )
        metadata[SERIES_KEY] = args.series
    named = metadata.get(SERIES_KEY)
    if isinstance(named, str):
        try:
            checked_series(named)
        except PathRefusedError as exc:
            raise UsageError(Written.of(exc, "", named=False)) from exc
    return metadata


def _series_ceiling(
    args: argparse.Namespace,
    store: ResultStore,
    suite: Suite,
    metadata: Mapping[str, object],
    resume: Pending | None,
) -> SeriesCeiling | None:
    """The series' ceiling where `--max-cost-series` is given, read from the
    store before the first call, or `None`. (ADR 0073 §3)"""
    if args.max_cost_series is None:
        return None
    try:
        return series_ceiling(
            store,
            suite.tenant,
            suite.name,
            series_named(metadata),
            args.max_cost_series,
            args.max_cost,
            resuming=resume,
        )
    except RefusedError as exc:
        raise UsageError(Written.of(exc, "--max-cost-series: ", named=False)) from exc


def _check_perimeter(suite: Suite, tenant: str | None, environment: str | None) -> None:
    """`--tenant` and `--env` verify; they do not override.

    They are properties of the declared suite (ADR 0002 §1), and a command-line
    override is exactly how a run ends up filed under the wrong customer. As a
    check they earn their keep: a CI job can state what it believes it is
    running and be told when it is wrong.
    """
    if tenant is not None and tenant != suite.tenant:
        raise UsageError(
            f"--tenant {tenant!r} does not match the suite, which declares "
            f"{suite.tenant!r}. The suite decides; this flag only verifies."
        )
    if environment is not None and environment != suite.environment:
        raise UsageError(
            f"--env {environment!r} does not match the suite, which declares "
            f"{suite.environment!r}. The suite decides; this flag only verifies."
        )


def _load(args: argparse.Namespace) -> tuple[Suite, Loaded, FileResultStore]:
    """Loaded once per command: a Python suite imported twice would execute the
    user's module twice, and a module with a side effect would perform it twice.

    `Loaded` carries whichever half the form still owes — the module for a
    suite.py, the declared target for a suite.toml.
    """
    # `--root` is the perimeter, and a data suite may only read inside it
    # (ADR 0007 §6). It is passed here rather than at the one call that reads
    # artifacts, because `cases` is opened during the load itself.
    suite, loaded = load_suite(args.suite, root=Path(args.root))
    _check_perimeter(suite, args.tenant, args.env)
    return suite, loaded, FileResultStore(args.root)


def _resolve(store: ResultStore, suite: Suite, key: str) -> str:
    """`resolve_key` for a terminal: the key, and the note on stderr."""
    return _resolved(store, suite, key).key


def _resolved(store: ResultStore, suite: Suite, key: str) -> Resolved:
    """`resolve_key` for a terminal, keeping the note for a `--json` too.

    The host returns what the scan stepped over rather than printing it
    (ADR 0011 §7). Here that becomes a line on stderr — `latest` is resolved
    inside commands whose stdout may be JSON, and a note that broke a pipeline
    would teach people to ignore it. `compare`, `diff` and `explain` also put
    it in their `--json`, because MCP's tools of those names carry it and the
    two surfaces are one object. (#433)
    """
    resolved = resolve_key(store, suite, key)
    if resolved.note:
        say(f"note: {resolved.note}", err=True)
    return resolved


def _warn_if_ahead(*runs: Run | None) -> None:
    """Say so, once, when a document in hand came from a newer digline.

    On stderr, where `_resolve`'s note already goes and for its reason: stdout
    may be JSON or an HTML document, and a warning that broke a pipeline would
    teach people to ignore warnings.

    Once for the command rather than once per file: a run and its baseline are
    two documents and one installation, and the same sentence twice is a
    sentence that gets skimmed. Never an exit code — the codes are a contract
    about the suite, and this is about the tool. (ADR 0014 §4)
    """
    note = ahead_note(run.digline_version for run in runs if run is not None)
    if note:
        say(f"warning: {note}", err=True)


def _pricing(args: argparse.Namespace, loaded: Loaded) -> str:
    """The declared-price digest of the target this command is about.

    `run` chooses its target with `--target`, and until ADR 0022 `promote`,
    `view` and `rejudge` could not — so a multi-target suite could sign a run of
    one system as the reference for another. They take the same flag now, and
    the hash they check is computed off the same target (ADR 0022 §5), by the
    one function `digline.host.promote` uses.
    """
    return pricing_for(loaded, args.target, args.suite)


def _say_accepted_schema(schema: int | None) -> None:
    """Said once the command has spent, as `--accepting-pin` is said once the
    promotion is written: an acceptance that reached here matched the schema
    exactly, or the command was refused before it. (#621)"""
    if schema is not None:
        say(
            f"digline: accepted, by --accepting-baseline-schema, a baseline at "
            f"schema {schema} this digline cannot read: this run cannot be "
            "compared with it until one digline reads both",
            err=True,
        )


def cmd_run(args: argparse.Namespace) -> int:
    # The clock and git are read here and nowhere else, then passed down as
    # plain values so everything below stays reproducible.
    #
    # Read *before* the suite is imported: importing a Python module writes
    # `__pycache__`, so asking git afterwards would report a tree our own import
    # had just dirtied. The marker describes the repository as the user left it.
    commit = git_commit(Path(args.root))
    now = utc_now_iso()
    suite, loaded, store = _load(args)
    # A partial measurement, chosen at launch and refused by name before
    # anything is opened or called: the selection is the suite's to check.
    # (ADR 0076 §1, §4)
    suite = _partial(args, suite)
    target = load_target(args.target, loaded, args.suite)
    resume = _resume(
        store,
        suite,
        args.resume,
        finishing=lambda key: _finishing(args, key),
        tidy=not args.check,
    )
    # A killed partial measurement is finished as the same one: its header
    # says which cases and how many samples. (ADR 0076 §4)
    suite = _resumed_partial(suite, resume, suite_file_of(args.suite, loaded.module))
    # The series is read before the plan: the estimate names it where the run
    # it reads is of another. (ADR 0073)
    metadata = _series_meta(args)
    # A resume that names no series keeps the run in the one it started in:
    # otherwise what it spent would leave that sum on the day it is written.
    # (ADR 0085 §3)
    if resume is not None and resume.series and SERIES_KEY not in metadata:
        metadata = {**metadata, SERIES_KEY: resume.series}
    named = metadata.get(SERIES_KEY)

    # What the run will be and what it is likely to cost, decided before any
    # call by the composition the page that launches a run calls too, so the
    # line under its button is the command that does the same. (ADR 0061 §2,
    # ADR 0081 §6)
    try:
        planned = plan_run(
            suite,
            target,
            store,
            base=Path(args.suite).resolve().parent,
            root=Path(args.root),
            now=now,
            commit=commit,
            resume=resume,
            retry_errors=not args.keep_errors,
            series=named if isinstance(named, str) else None,
        )
    except JournalRefusedError as exc:
        # A refused resume is a usage error and never a verdict: nothing was
        # measured, so 1 and 2 would both be lies about a suite. (ADR 0017 §11)
        raise UsageError(Written.of(exc, "", named=False)) from exc
    prepared = planned.prepared

    # Announced before the first call, on stderr so a shell capturing the key
    # still captures only the key. Arithmetic over the declared suite: no
    # provider is asked, nothing is priced, and the figure that surprises people
    # is the multiplication itself. (ADR 0006 §8)
    say(f"digline: {prepared.plan.sentence()}", err=True)
    # What this measurement is, beside what it costs: not a run of the suite.
    # (ADR 0076 §3)
    if prepared.header.partial is not None and suite.partial_of is not None:
        say(
            "digline: "
            + partial_line(
                prepared.header.partial, len(suite.partial_of.whole.cases), "en"
            ),
            err=True,
        )
    # And what it is likely to cost, read from the suite's newest stored run,
    # or the sentence that says there is no figure: an estimate, never a
    # bound, and never compared with --max-cost. (ADR 0064 §1)
    say(f"digline: {planned.estimate.sentence()}", err=True)
    # The series this run belongs to, and its ceiling where one is given: the
    # runs that name the series added up, read before the first
    # call. Spent, the run is refused with 64, a request never acted on;
    # otherwise the remainder is this run's --max-cost, or the --max-cost
    # given where that is lower, and the stop during the run is ADR 0064's,
    # exit 2. (ADR 0073 §3)
    ceiling = _series_ceiling(args, store, suite, metadata, resume)
    max_cost: float | None = args.max_cost
    if ceiling is not None:
        if ceiling.spent:
            # Refused before the first call, with 64 as before; under --json
            # the document says why, and that no journal was left. (ADR 0087
            # §5)
            if args.json and not args.check:
                _emit_stopped(
                    stopped_of(
                        store,
                        planned,
                        reason="series_ceiling",
                        spent_usd=ceiling.series.usd,
                        ceiling_usd=ceiling.ceiling_usd,
                        series=ceiling.series.name,
                    )
                )
            raise UsageError(ceiling.refusal())
        say(f"digline: {ceiling.sentence()}", err=True)
        max_cost = ceiling.holds
    # Named where the author is reading, at the one moment the suite is loaded,
    # and never guessed: a check whose class declares no KIND is left out of the
    # shape reading, and saying so here is what keeps that exclusion from being
    # silent. KIND stays optional; nothing fails without it. (ADR 0024 §6.4)
    # The same place for the same reason: a tolerance that switches a check off
    # is read by whoever declared it here, and nowhere later — `compare` is
    # read by CI and reviewers, every time, and a line repeated there forever is
    # one people learn to skip. Said, never refused, and no exit code. (#386)
    notes = suite_notes(suite)
    for note in notes:
        say(f"digline: {note}", err=True)
    if prepared.retrying:
        say(f"digline: retrying {_retry_note(prepared.retrying)}", err=True)
    if args.check:
        return _run_check(args, store, planned, max_cost)

    try:
        measured = run_planned(
            planned,
            store=store,
            metadata=metadata,
            modules_unchecked=loaded.modules_unchecked,
            accepting_baseline_schema=args.accepting_baseline_schema,
            marker_root=Path(args.root),
            max_cost=max_cost,
        )
    except CostCeilingReached as stopped:
        # The run stopped between two cases, with the journal holding what was
        # paid for: the sentence says where it was, and the command that
        # finishes it. 2, not 64: the request was taken and the run did not
        # judge every case; not 1, because nothing was compared. (ADR 0064 §2)
        key = key_of(prepared.created_at, prepared.header.config_hash)
        say(f"digline: {stopped}.", err=True)
        # Where the ceiling that stopped it was a series' remainder, the
        # series and the remainder, beside it. (ADR 0073 §3)
        by_series = ceiling is not None and ceiling.remainder_holds
        if ceiling is not None and by_series:
            say(f"digline: {ceiling.stopped()}.", err=True)
        say(f"digline: finish it with {_finishing(args, key)}", err=True)
        # And under --json, the same stop as a document, where stdout was
        # empty. (ADR 0087 §5)
        if args.json:
            _emit_stopped(
                stopped_of(
                    store,
                    planned,
                    reason="series_ceiling" if by_series else "max_cost",
                    spent_usd=stopped.spent_usd,
                    ceiling_usd=stopped.ceiling_usd,
                    series=ceiling.series.name
                    if ceiling is not None and by_series
                    else None,
                )
            )
        return EXIT_UNJUDGED
    except REFUSALS as refused:
        # Refused after the plan was announced, inside the run: the sentence
        # goes to stderr through `main`, with 64, and under --json the stop
        # says the refusal's type and the journal it left, if any. (ADR 0087
        # §5; #1183)
        if args.json:
            _emit_stopped(
                stopped_of(
                    store, planned, reason="refused", refusal=type(refused).__name__
                )
            )
        raise
    except (KeyboardInterrupt, SystemExit):
        # Ctrl-C, or code the suite reached asking to end the process: the
        # exit stays what it was, and under --json the journal left is named
        # first. A process killed by a signal it does not catch says nothing.
        # (ADR 0087 §5)
        if args.json:
            _emit_stopped(stopped_of(store, planned, reason="interrupted"))
        raise
    _say_accepted_schema(args.accepting_baseline_schema)

    # After the run is written, so the generated rules exist by then: the
    # first run in a fresh repository writes them and says nothing. (#523)
    for note in unignored_notes(suite.tenant, unignored(Path(args.root), suite.tenant)):
        say(f"digline: {note}", err=True)
    # Where the store sits in a linked worktree, what was just written goes
    # when the worktree goes. One line; nothing outside a repository. (P-1685)
    if in_a_worktree(Path(args.root)):
        say(f"digline: {WORKTREE_NOTE}", err=True)

    errored = len(errored_verdicts(measured.run))
    # A name the target reported and the suite does not declare, once each:
    # it stays on the recorded answer and enters no summary, and the person
    # who ran the command is told, on stderr whatever the output. (ADR 0077 §2)
    for name in measured.undeclared_timings:
        say(
            f"digline: the target reported a timing the suite does not declare: {name}",
            err=True,
        )
    if args.json:
        emit(
            json.dumps(
                run_json(
                    measured.ref,
                    measured.plan,
                    resumed=resume is not None,
                    # What a partial measurement chose, from its document.
                    # (ADR 0076 §2)
                    partial=measured.run.partial,
                    usage=measured.run.usage,
                    # And the contradiction the terminal says beside the bill,
                    # from the same function. (P-1582)
                    # The series' ceiling first, as MCP's `run` carries it.
                    # (ADR 0073 §3)
                    notes=(
                        *(() if ceiling is None else (ceiling.sentence(),)),
                        *notes,
                        *contradiction_notes(measured.run),
                    ),
                    errored_checks=errored,
                    unpriced=measured.unpriced,
                    # Each case's target time, from the answers it recorded.
                    run=measured.run,
                )
            )
        )
    else:
        # What it cost, to stderr, before the key: a bill is not a result and
        # must not land in the shell variable below. (ADR 0025 §9)
        for line in usage_lines(measured.run.usage):
            say(f"digline: {line}", err=True)
        # Why a cost is not known, after the bill that says it is not: the
        # sentence the plugin or the price list wrote for the person who ran
        # the command, once each. It used to reach that person as the reason
        # of an errored check. (ADR 0004 §8.3)
        for sentence in measured.unpriced:
            say(f"digline: cost not computable: {sentence}", err=True)
        # How many checks could not run, said above zero only: `--json`
        # carries the number always, a person needs it only when it is not
        # nothing. (#654)
        if errored:
            key = "one" if errored == 1 else "many"
            say(
                f"digline: {phrase('en', f'fact.errored_checks.{key}', count=errored)}",
                err=True,
            )
        # And a reviewed answer the judge contradicted, beside it: the run
        # exits 0, and report, explain and compare exit 1 on it, so the person
        # who ran the command hears it here first. The `next:` line below then
        # names explain, because promote refuses such a run. (ADR 0059 §1)
        # Who contradicted, the judge or a check on the steps, in the sentence
        # `explain` opens with, and the one `--json` and MCP carry in `notes`.
        # (ADR 0059 §1, amended 2026-11-05)
        for note in contradiction_notes(measured.run):
            say(f"digline: {note}.", err=True)
        # That the run asked the system nothing, before any other command says
        # it. (ADR 0089 §3)
        if given := given_before_fact(measured.run, "en"):
            say(f"digline: {given}", err=True)
        # Only the key on stdout, so a shell can capture it:
        #   KEY=$(digline run --suite …)
        say(measured.ref.key)
    judged_nothing = nothing_judged(measured.run, suite.declared())
    # Where the run went, and what to type next, on stderr beside the bill:
    # stdout stays the key, which the action reads. `recorded` is said for
    # every run written and only then, so a refusal before the write says
    # neither line. `next` uses what this run produced, so a run that judged
    # nothing has none. It names `compare` where a baseline was read, and
    # `migrate` where one was accepted at another schema. (B0)
    shown = _as_typed(store.run_path(measured.ref), args.root)
    say(f"digline: recorded {shown}", err=True)
    if not judged_nothing and measured.baseline_found is not None:
        # `promote` is named only where it will take this run: the refusals
        # are asked of the function `promote` itself asks, against the
        # configuration this run was made under, which is the one in force.
        # A run that judged nothing never reaches here. (#844)
        promotable = not refusals_for(
            measured.run, measured.run.config_hash, declared=suite.declared()
        )
        # And never a run whose own exit is not 0: `report` and `explain`
        # would say 1 or 2 of the run `promote` keeps. A contradiction is the
        # 1 a lone run can say, and it is read with `explain`. (P-1530)
        exit_of_run = run_exit_code(measured.run, declared=suite.declared())
        for command in _next_commands(
            args,
            measured.baseline_found,
            promotable=promotable and exit_of_run == EXIT_OK,
            contradicted=exit_of_run == EXIT_WORSE,
            partial_key=None if measured.run.partial is None else measured.ref.key,
        ):
            say(f"digline: next: {command}", err=True)
    # `0` asserts that a measurement was made, and a run that judged none of
    # the cases its suite measures made none. The run is written and its key
    # printed all the same: the document is real, the measurement is missing.
    # **Only this cause**, not `run_exit_code`'s other two: a case that could
    # not be judged beside judged ones, and a lost scale, still exit `0` here,
    # while `report` and `explain` say `2` about the same run. (ADR 0049 §3,
    # amended 2026-10-22; #654)
    if judged_nothing:
        # Its own sentence where every case awaits a person's verdict: the
        # judge judged them, and no gate reads it. (ADR 0067 §1 (a); P-1710)
        said = nothing_judged_text(measured.run, suite.declared(), "en")
        say(f"digline: {said}", err=True)
        return EXIT_UNJUDGED
    return EXIT_OK


def _run_check(
    args: argparse.Namespace,
    store: ResultStore,
    planned: Planned,
    max_cost: float | None,
) -> int:
    """`run --check`: the run planned and announced, as `cmd_run` does above,
    and stopped before the first call. (#1174)

    The two refusals `run` gives after this point and before its first call
    are asked here of the functions `run` asks: a baseline that cannot be read
    or is at a schema this digline does not read, which `measure` refuses
    before it opens the journal, and a ceiling nothing can stay under, which
    `execute` refuses. Each one exits 64 with the sentence `run` gives, through `main`.

    **Not asked: the target's `preflight` and each judge's.** They are the
    plugin's code, and what they do is theirs: the HTTP target sends a request
    to its address, and a provider plugin may build its client there. A
    model with no price, or a case missing a template variable, is refused by
    `run` and not here, and the last line says so.

    Exit 0 where the run would start, the estimate missing included: `run`
    starts without one, and `--max-cost` is read against what the run
    measures, never against the estimate. (ADR 0064 §1, §2) Where it is
    missing, the line before the last says which half of the question was
    answered, since the run that would answer the other is not made.
    """
    refuse_unreadable_baseline(
        store, planned.suite, accepting_schema=args.accepting_baseline_schema
    )
    refuse_cost_ceiling(max_cost)
    if planned.estimate.key is None:
        say(
            f"digline: the calls are known and the cost is not: {planned.estimate.why}",
            err=True,
        )
    say(
        "digline: nothing was called and nothing was written: this was run "
        "--check, which does not ask the target's preflight or a judge's",
        err=True,
    )
    # The plan as a document, on stdout, where `run` prints a run's. Every
    # line above stays on stderr. (ADR 0087 §4)
    if args.json:
        emit(json.dumps(run_check_json(run_check_of(planned, max_cost=max_cost))))
    return EXIT_OK


def _emit_stopped(stopped: RunStopped) -> None:
    """A run that stopped before it was written, on stdout as `run --json`
    prints a run. (ADR 0087 §5)"""
    emit(json.dumps(run_stopped_json(stopped)))


def _as_typed(path: Path, root: str) -> Path:
    """`path` as the person reads it from the folder they typed the command in.

    The store resolves its root, so the path it hands back is absolute. Shown
    relative to the working directory when `--root` was relative, the default
    `.` included, and left absolute when `--root` was.
    """
    if Path(root).is_absolute():
        return path
    return Path(os.path.relpath(path))


def _next_commands(
    args: argparse.Namespace,
    baseline_found: bool,
    *,
    promotable: bool,
    contradicted: bool = False,
    partial_key: str | None = None,
) -> list[str]:
    """The commands after this run, each with a shell comment saying what it
    does, in the order to type them.

    It can be pasted whole: the words are quoted as a shell splits them, and
    the comment is a comment there. It repeats the options that move where the
    next command looks or what it signs (`_where`): `--target` on `promote`,
    which signs the system the run measured (ADR 0022 §5); `compare` and
    `migrate` take no target. The rest describe how this run was made, and the
    next command takes none of them.

    A run let through with `--accepting-baseline-schema` is followed by
    `migrate`, not `compare`. That is not `run` judging the reference: the
    person declared its schema with the flag, and `compare` refuses a reference
    at an older schema until it is migrated. **Where the schema named is newer
    than this digline's, neither works**: `migrate` moves no document backwards,
    and what reads that reference is a newer digline. `explain` and `report` read
    the reference too, and refuse it, so the line names `list`. (ADR 0014 §5)

    **With no reference, `promote` is named only where it will take the run**
    (`promotable`): a run with a case that could not be judged, or any other
    refusal the document carries, is followed by `explain`, which reads the
    run back and says which checks could not be judged. `run` printed a
    `promote` that `promote` refused with exit 64 until #844.

    **Nor where the run's own exit is not 0** (`run_exit_code`): the caller
    passes `promotable` false then, and `contradicted` where that exit is a
    check that contradicted a person, the judge or one on the steps, which
    `explain` names.

    **And where it will, `report` comes first.** A promotion keeps the run as
    what every later run is held to, and nothing before it had shown the run
    to anybody: `promote` was the one line printed, and the first reference of
    a hand-written agent in Python was promoted unread. The report is the
    document a person reads it in, so it is named before the promotion, and
    the promotion stays one line further down.

    **A partial measurement is read back by its key**, `partial_key`, and by
    nothing else: `latest` steps over it, `compare` and `promote` refuse it.
    (ADR 0076 §3)

    **And `view` last, on every run**: the same run, its comparison and its
    cases on a page, which a first reading did not find from the terminal. It
    is a line of its own after the others, so the lines before it read as
    they did.
    """
    view = ["digline", "view", "--suite", args.suite, *_where(args, target=True)]
    shown = (
        f"{shlex.join(view)}  # shows the runs, the comparison and each case on a page"
    )
    if partial_key is not None:
        words = ["digline", "explain", "--suite", args.suite, "--run", partial_key]
        words += _where(args, target=False)
        return [
            f"{shlex.join(words)}  # reads this partial measurement back; "
            "diff reads it beside another partial measurement taken with the "
            "same --case, --samples and --min-agreement",
            shown,
        ]
    accepted: int | None = args.accepting_baseline_schema
    if baseline_found and accepted is not None and accepted > SCHEMA_VERSION:
        words = ["digline", "list", "--suite", args.suite]
        does = "shows this run; upgrade digline to compare it with the reference"
    elif baseline_found and accepted is not None:
        words = ["digline", "migrate", "--suite", args.suite]
        does = "brings the store to this digline's schema"
    elif baseline_found:
        words = ["digline", "compare", "--suite", args.suite, "--run", "latest"]
        does = "says whether anything got worse"
    elif promotable:
        words = ["digline", "promote", "--suite", args.suite, "--run", "latest"]
        words += ["--replacing", "none"]
        does = "keeps this run as the reference"
    else:
        words = ["digline", "explain", "--suite", args.suite, "--run", "latest"]
        does = (
            "reads this run back; a check contradicted a person"
            if contradicted
            else "reads this run back; promote would refuse it"
        )
    words += _where(args, target=not baseline_found and promotable)
    following = [f"{shlex.join(words)}  # {does}"]
    if baseline_found or not promotable:
        return [*following, shown]
    read = ["digline", "report", "--suite", args.suite, "--run", "latest"]
    read += ["--locale", "en", "--out", "report.html", *_where(args, target=False)]
    return [f"{shlex.join(read)}  # read it before you promote", *following, shown]


def _partial(args: argparse.Namespace, suite: Suite) -> Suite:
    """The suite `run` measures: as declared, or the partial measurement
    `--case` and `--samples` choose, refused by name at 64 before the first
    call. Beside `--resume` neither is taken: the journal's header already
    says which cases and how many samples. (ADR 0076 §1, §4)"""
    chosen = bool(args.case) or args.samples is not None
    if args.resume is not None and (chosen or args.min_agreement is not None):
        raise UsageError(
            "--case, --samples and --min-agreement are not taken beside "
            "--resume: the journal's header already says which cases and how "
            "many samples, and a second answer would be a second measurement"
        )
    if not chosen:
        if args.min_agreement is not None:
            raise UsageError(
                "--min-agreement is the floor of a partial measurement, given "
                "with --samples or --case; the suite's own is declared in it"
            )
        return suite
    try:
        return suite.partial(
            cases=args.case or None,
            samples=args.samples,
            min_agreement=args.min_agreement,
        )
    except RefusedError as exc:
        raise UsageError(Written.of(exc, "", named=False)) from exc


def _resumed_partial(suite: Suite, resume: Pending | None, suite_file: Path) -> Suite:
    """The partial measurement a journal's header records, rebuilt from the
    suite as declared, or `suite` where it records none. (ADR 0076 §4)"""
    if resume is None or resume.header is None or resume.header.partial is None:
        return suite
    recorded = resume.header.partial
    try:
        chosen = suite.partial(
            cases=list(recorded.cases),
            samples=recorded.samples,
            min_agreement=resume.header.partial_min_agreement,
        )
        if recorded.proposal is None:
            return chosen
        # The checks it was measuring are in the proposal's file and nowhere
        # else: read back as they stood, or refused. (ADR 0081 §5, §10)
        (place,) = proposal_places(suite_file, Path("."), Path("."))
        if not place.is_file():
            raise RefusedError(
                f"it was measuring checks of {place}, which is not there"
            )
        return proposed_suite(
            chosen,
            place,
            drawn=recorded.proposal.digest,
            digests=recorded.proposal.checks,
        )
    except RefusedError as exc:
        raise UsageError(
            Written.of(exc, f"--resume {resume.key}: ", named=False)
        ) from exc


def _finishing(args: argparse.Namespace, key: str) -> str:
    """The command that finishes the journalled run `key`, as this launch was
    given its suite and the options that move where it looks or what it calls."""
    words = ["digline", "run", "--suite", args.suite, "--resume", key]
    return shlex.join(words + _where(args, target=True))


def _where(args: argparse.Namespace, *, target: bool) -> list[str]:
    """The options a printed command repeats so that it looks where this one
    looked and signs what this one would: `--root` when it is not `.`,
    `--tenant` and `--env` when given, and `--target` when given and `target`
    says the command takes one."""
    words: list[str] = []
    if args.root != ".":
        words += ["--root", args.root]
    if args.tenant is not None:
        words += ["--tenant", args.tenant]
    if args.env is not None:
        words += ["--env", args.env]
    if target and args.target is not None:
        words += ["--target", args.target]
    return words


def _retry_note(retrying: Mapping[str, str]) -> str:
    """Which errored cases are being paid for again, and what errored them.

    The cause is reported and never acted on: a `mapper` that raises will raise
    again, and a reader who sees the same word three resumes running learns that
    this one is not the target's weather. Deciding *for* them which failures are
    worth money would be digline inventing a taxonomy of its own. (ADR 0017 §9)
    """
    counts: dict[str, int] = {}
    for cause in retrying.values():
        counts[cause or "unknown"] = counts.get(cause or "unknown", 0) + 1
    named = ", ".join(f"{count} × {cause}" for cause, count in sorted(counts.items()))
    return f"{len(retrying)} errored case(s): {named}"


def _whose(item: Pending) -> str:
    """What the process that opened the journal's newest leg is doing, as far
    as this one can tell. An invitation either way: nothing is refused, and no
    lock is taken (ADR 0017 §5). Read from the row `unfinished_runs` gives a
    program, so the two cannot answer differently. (#478)"""
    state = unfinished_of(item).process
    if state == "running":
        return (
            f"Its process, pid {item.pid} on this host, is still running, unless "
            "another process has taken that pid since: if it is the digline that "
            "started the run, resuming now pays for its cases twice."
        )
    if state == "ended":
        return f"Its process, pid {item.pid} on this host, has ended."
    if state == "elsewhere":
        return (
            f"It was started on {item.host}, so whether its process is still "
            "running cannot be told from here."
        )
    return (
        "Its journal records no process, so whether one is still running "
        "cannot be told."
    )


def _resume(
    store: SupportsJournal,
    suite: Suite,
    requested: str | None,
    *,
    finishing: Callable[[str], str],
    tidy: bool = True,
) -> Pending | None:
    """The journal this launch continues, or `None`, with a word either way.

    Four behaviours, and each one is a refusal to cost somebody money by
    surprise (ADR 0017 §11):

    - `--resume` with nothing pending **refuses**. Somebody who typed it
      believed there was something to finish, and starting the whole suite
      instead is a four-dollar misunderstanding.
    - a plain `run` with a journal pending still runs, and says what would
      finish it: silently abandoning paid calls is the same surprise pointed the
      other way.
    - a journal whose run file already exists is removed, with a line saying so.
    - a journal that cannot be read is named and **left on disk**: it holds paid
      work, and a file this digline does not understand is not one it may throw
      away on a guess.

    `tidy` false is `run --check`, which writes nothing: a journal whose run
    file exists is named and left, for the run to remove. (#1174)
    """
    found = store.pending(suite.tenant, suite.name)
    for item in found:
        if item.finished and not tidy:
            say(
                f"note: the journal of {item.key} is already written; run removes it",
                err=True,
            )
        elif item.finished:
            store.drop_pending(suite.tenant, suite.name, item.key)
            say(f"note: removed the journal of {item.key}, already written", err=True)
    live = [item for item in found if not item.finished]

    if requested is None:
        for item in live:
            # One this digline cannot read cannot be resumed by it either: the
            # sentence that says what can finish it, and no `--resume` here.
            if item.refusal:
                say(f"note: {item.refusal}", err=True)
                continue
            say(
                f"note: run {item.key} was started and never written "
                f"({len(item.done)} case(s) journalled). {_whose(item)} "
                f"Finish it with `{finishing(item.key)}`",
                err=True,
            )
        return None

    usable = [item for item in live if not item.refusal]
    for item in live:
        if item.refusal:
            say(f"note: {item.refusal}", err=True)
    if requested == LATEST:
        if not usable:
            raise UsageError(
                f"--resume: no run of {suite.name!r} was left unfinished in "
                f"tenant {suite.tenant!r}. A resume finishes a killed run; it "
                "does not start one, which is the whole of the difference "
                "between paying for the rest of a suite and paying for all of it"
            )
        # Key order is chronological: it begins with the slugged `created_at`.
        return usable[-1]
    chosen = next((item for item in usable if item.key == requested), None)
    if chosen is None:
        known = ", ".join(item.key for item in usable) or "none"
        raise UsageError(
            f"--resume {requested!r}: no such unfinished run of {suite.name!r} "
            f"(pending: {known})"
        )
    return chosen


def _from_another_suite(
    args: argparse.Namespace, suite: Suite, store: FileResultStore
) -> tuple[str, Run]:
    """`rejudge --from-suite`: the run named, in the suite it is of.

    The other suite is named and never loaded: what a re-judge reads of it is
    the stored run, so nothing of its declaration is needed and its module is
    not imported. (ADR 0083 §1)
    """
    if args.from_suite == suite.name:
        raise UsageError(
            f"--from-suite names {suite.name!r}, which is the suite of --suite: "
            "leave it out, and rejudge reads that suite's own runs"
        )
    if args.reviewed:
        raise UsageError(
            "--from-suite and --reviewed ask for two things: a round on the "
            "reviewed answers compares a check with itself, corrected, and two "
            "suites' checks that share a name are two checks. Leave one out"
        )
    # `latest`, the notes and the address are the same functions, asked of the
    # other name: they read a suite's tenant and name, and nothing it declares.
    other = replace(suite, name=args.from_suite)
    resolved = resolve_key(store, other, args.run)
    if resolved.note:
        say(f"note: suite {other.name!r}: {resolved.note}", err=True)
    return resolved.key, read_run(store, other, resolved.key)


def cmd_rejudge(args: argparse.Namespace) -> int:
    """Judge a stored run's recorded answers again, and write a run that says so.

    Sibling of `run`, not of `compare`: it *produces* a run and gates nothing —
    the gate is `compare`, as it is for every other way of producing one
    (ADR 0008 §2). What it prints on stdout is the key, so the shell habit is
    unchanged:

        KEY=$(digline rejudge --suite eval/suite.py --run latest)

    The refusals come from `Replay` and arrive before the first judge is paid.
    """
    commit = git_commit(Path(args.root))
    created_at = utc_now_iso()

    suite, loaded, store = _load(args)
    if args.from_suite is None:
        key = _resolve(store, suite, args.run)
        source = read_run(store, suite, key)
    else:
        key, source = _from_another_suite(args, suite, store)
    # Before the first judge is paid, as `measure` does for `run`. (#621)
    refuse_unreadable_baseline(
        store, suite, accepting_schema=args.accepting_baseline_schema
    )
    _warn_if_ahead(source)

    judge_samples = args.judge_samples or 0
    if judge_samples == 1:
        raise UsageError(
            "--judge-samples 1 asks the judge once, which is what rejudge already "
            "does: a range needs at least 2"
        )
    # A round on the reviewed answers alone judges the run's reviewed answers
    # and nothing else, so what it plans is that round's. Its refusals come
    # before the first judge is paid, as `Replay`'s do. (ADR 0067 §1 (d))
    planned = suite
    if args.reviewed:
        try:
            planned = reviewed_round(suite, source)
        except ReplayError as exc:
            raise UsageError(Written.of(exc, "", named=False)) from exc
    # The refusals of a replay first, then whether the two suites ask one target:
    # a run of another system, refused before a judge is paid, or what was
    # checked and what is the person's word, said on stderr. (ADR 0083 §2, §3)
    from_suite: SourceSuite | None = None
    if args.from_suite is not None:
        target = target_for(loaded, args.target, args.suite)
        artifacts = read_artifacts(
            suite, target, Path(args.suite).resolve().parent, root=Path(args.root)
        )
        try:
            Replay(suite, source)
            from_suite = source_identity(
                source,
                target_config=SystemConfig()
                if target is None
                else target_config(target),
                artifacts=artifacts,
            )
        except ReplayError as exc:
            raise UsageError(Written.of(exc, "", named=False)) from exc
        say(
            f"digline: the answers are those of {source_said(key, source.suite, 'en')}"
            f", paired by case id. {identity_fact(from_suite, 'en')}",
            err=True,
        )
    plan = planned_calls(planned, judge_samples=judge_samples)
    say(f"digline: {plan.sentence(replayed=True)}", err=True)
    # What `run` says before the first call, said here too: a re-judge loads the
    # suite and judges with it, and under `--judge-samples` a judge whose class
    # declares no KIND is not repeated. (#396; ADR 0024 §6.4)
    notes = suite_notes(suite)
    for note in notes:
        say(f"digline: {note}", err=True)

    if args.reviewed and (left := reviewed_left_out(suite, source)):
        say(
            f"digline: {left} reviewed answer(s) the suite declares are not in "
            f"run {key} and are not judged: a round on the reviewed answers "
            "judges the run's",
            err=True,
        )

    unpriced: list[str] = []
    judge_again = (
        rejudge_reviewed
        if args.reviewed
        else functools.partial(rejudge, from_suite=from_suite)
    )
    try:
        run = judge_again(
            suite,
            source,
            key=key,
            created_at=created_at,
            git_commit=commit,
            run_metadata=_meta(args.meta),
            pricing=_pricing(args, loaded),
            judge_samples=judge_samples,
            on_unpriced=unpriced.append,
        )
    except ReplayError as exc:
        raise UsageError(Written.of(exc, "", named=False)) from exc

    ref = store.write_run(run)
    _say_accepted_schema(args.accepting_baseline_schema)
    # A re-judge writes a run of its own into `runs/`, so it says what `run`
    # says, after the write for the same reason. (#523)
    for note in unignored_notes(suite.tenant, unignored(Path(args.root), suite.tenant)):
        say(f"digline: {note}", err=True)
    # A re-judge pays the judge, so it says what it spent as `run` does: the
    # bill on stderr, then each sentence that says why a cost is not known.
    # Until this it said neither, and its `--json` carried no `usage` either.
    # (ADR 0025 §9; ADR 0004 §8.3 and the note under §8.0, item 2)
    if not args.json:
        for line in usage_lines(run.usage):
            say(f"digline: {line}", err=True)
        for sentence in unpriced:
            say(f"digline: cost not computable: {sentence}", err=True)
    # The measurement is reported by the command that took it, beside the line
    # that announced its cost — never on its own and never without the
    # calibration result. (ADR 0024 §5.4)
    reading = judge_reading(run, locale="en") if judge_samples else None
    if reading is not None:
        say(f"digline: {reading}", err=True)
    # What the round changed, at the end, read against the run it was made
    # from: which reviewed answers changed verdict, for which check, paired by
    # name. (ADR 0067 §1 (d))
    if args.reviewed:
        compared = rubric_comparison(source, run)
        if compared is not None:
            for line in rubric_lines(compared, locale="en"):
                say(f"digline: {line}", err=True)
    if args.json:
        emit(
            json.dumps(
                run_json(
                    ref,
                    plan,
                    judge_reading=reading,
                    replayed=True,
                    usage=run.usage,
                    notes=notes,
                    errored_checks=len(errored_verdicts(run)),
                    unpriced=unpriced,
                    # The times the run it replayed recorded with its answers.
                    run=run,
                )
            )
        )
    else:
        say(ref.key)
    return EXIT_OK


def cmd_compare(args: argparse.Namespace) -> int:
    suite, loaded, store = _load(args)
    resolved = _resolved(store, suite, args.run)
    run = read_run(store, suite, resolved.key)
    # Before anything is compared, and before the reference is looked for: a
    # partial measurement on either side is read by `diff`. (ADR 0076 §3)
    refuse_partial(run, side="run")
    # And a round on the reviewed answers, here for the same reason: without a
    # reference, the refusal below would send the person to promote one.
    # `compare()` asks the same function again, with both sides.
    refuse_unpairable(run, None)
    baseline = need_baseline(store, suite)
    refuse_partial(baseline, side="the baseline")
    _warn_if_ahead(run, baseline)

    comparison = compare(run, baseline)
    head = headline(
        comparison, run, baseline, locale=args.locale, declared=suite.declared()
    )
    # A tolerance written as a fraction of cases, read over another count:
    # said on standard error beside the other warnings, whatever the format,
    # because it qualifies the one number a gate reads. (P-1734)
    for line in tolerance_fraction_lines(suite.run_assertions, run, args.locale):
        say(f"digline: {line}", err=True)
    # `latest` is the newest run, whatever it was made under: one made before
    # the suite's checks, judge or price moved is compared without a word,
    # and its figures read as the suite's in force. Said beside the other
    # warnings, and only for `latest`, the run nobody named. (P-1790)
    if args.run == LATEST:
        in_force = suite.config_hash(
            pricing=pricing_for(loaded, None, f"suite {suite.name!r}")
        )
        if in_force != run.config_hash:
            said = phrase(
                args.locale,
                "compare.config_moved",
                run=resolved.key,
                run_hash=run.config_hash,
                now=in_force,
            )
            say(f"digline: {said}", err=True)

    if args.json:
        payload = compare_json(
            comparison,
            head,
            baseline=baseline,
            full=args.json == "full",
            note=resolved.note,
            run=run,
        )
        emit(json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False))
        return exit_code(head)

    # A line at a time: the unpaired clause lists its pairs one to a line, and
    # `say()` shows a break inside a line as `\x0a`. Every other break in the
    # sentence was made visible where it was built (`render._one_line`).
    for line in head.sentence.split("\n"):
        say(line)
    # Right under the verdict, because it is what the verdict is relative to —
    # and the key a promotion of this run has to name. (ADR 0031 §2)
    say(against_line(baseline, locale=args.locale))
    # What was under test, before what it did: a prompt that moved changes how
    # every line below it reads, and learning that afterwards is learning it too
    # late. The tally only — the diff is in the report, one command away.
    moved = artifact_lines(comparison, locale=args.locale)
    # The named deltas beside the file tally, and unlike the file tally they are
    # the whole fact rather than a pointer to the document: `temperature
    # 0.3 → 0.7` fits on one line and is what the reader would have gone to the
    # report for. (ADR 0005 §5)
    moved = (*moved, *config_lines(comparison, locale=args.locale))
    # And the rules last of the three, because they are the ruler rather than
    # the thing measured: what was under test, what it was measured with, then
    # the bar it was held to. (ADR 0028 §8)
    moved = (*moved, *rule_lines(comparison, locale=args.locale))
    # And the modules the judged run could not read from source, by name: the
    # headline has the count. (ADR 0052, decision 2)
    moved = (*moved, *module_lines(run, locale=args.locale))
    if moved:
        say()
        for line in moved:
            say(f"  {line}")
    # Then *which* ones. "1 check got worse" without naming it sends the reader
    # to open an HTML file to learn a fact that fits on one line.
    lines = summary_lines(
        comparison, run, baseline, locale=args.locale, limit=SUMMARY_LIMIT
    )
    if lines:
        say()
        for line in lines:
            say(line)
    # Last, and in the terminal only: what a sample cost and took, this run
    # beside the reference's mean, which is all a reference keeps (P-1794).
    spent = compare_per_sample(run, baseline, locale=args.locale)
    if spent is not None:
        say()
        say(spent)
    # And the declared timings, both sides, after it: read, never an exit
    # code. (ADR 0077 §5)
    timed = compare_timing_lines(comparison, locale=args.locale)
    if timed:
        say()
        for line in timed:
            say(line)
    # And how long the judges and the run took, both sides. (ADR 0088 §7)
    took = compare_duration_lines(run, baseline, locale=args.locale)
    if took:
        say()
        for line in took:
            say(line)
    return exit_code(head)


def cmd_diff(args: argparse.Namespace) -> int:
    """Two runs, neither of them a reference. Always exits 0 on a report.

    `exit_code()` is deliberately not called and must never be: a verdict exists
    only against an approved reference, and neither side of a diff was approved
    by anybody (ADR 0008 §1). The refusals below are usage errors — the report
    could not be produced — which is a different thing from a report whose
    contents somebody dislikes, and only the first is a non-zero exit.
    """
    suite, _loaded, store = _load(args)
    sides = tuple(_resolved(store, suite, k) for k in args.runs)
    keys = (sides[0].key, sides[1].key)
    # Before either run is read, as `diffed` refuses it: on the keys,
    # whatever the files hold.
    refuse_one_run(keys)
    left = read_run(store, suite, keys[0])
    right = read_run(store, suite, keys[1])
    _warn_if_ahead(left, right)

    # The reading a program gets from `digline.host.diffed`, and the only one
    # this command prints. (ADR 0011 §7)
    reading = diffed(left, right, keys=keys, locale=args.locale)

    if args.json:
        emit(
            json.dumps(
                diff_json(
                    reading.difference,
                    left,
                    right,
                    keys=keys,
                    labels=reading.labels,
                    sentence=reading.sentence,
                    full=args.json == "full",
                    notes=(sides[0].note, sides[1].note),
                ),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
        return EXIT_OK

    for line in reading.lines():
        say(line)
    return EXIT_OK


def _short_commit(commit: str | None) -> str:
    # Said, not a dash, and the page's words: a run outside git and one in a
    # repository with no commit yet both record none.
    if commit is None:
        return "no commit"
    sha, dirty, _ = commit.partition("-dirty")
    return f"{sha[:7]}{'-dirty' if dirty else ''}"


def cmd_list(args: argparse.Namespace) -> int:
    """Every stored run of this suite, newest first, marked for what it is.

    The baseline carries `*` and a rejudged run carries `~`. The second is not
    decoration: `rejudge` writes a run like any other — a key, a date, a
    commit, a case count — and before this the only place that said its answers
    were replayed rather than measured was `rejudged_from`, inside the JSON.
    This listing is the surface somebody reads first, and it showed a replay as
    a measurement.

    Deliberately without filters. `--run KEY` is mandatory everywhere else and
    only `run` prints a key, so without this a developer who came back the next
    day had no way to name yesterday's run. That is the whole job; anything more
    would be inventing a surface before knowing what it is for.
    """
    suite, _loaded, store = _load(args)

    # A run the store refuses, or a baseline it cannot read, is left out and
    # named in the note below the table. Until #314 either one failed the whole
    # listing, so one bad file hid every good run beside it.
    listed = suite_runs(store, suite.tenant, suite.name, mint=None)
    baseline_key = listed.baseline_key
    rows = [run for _key, run in listed.runs]
    # Sorted on the recorded fact, not on the filename that encodes it.
    rows.sort(key=lambda run: run.created_at, reverse=True)
    note = listed.note()

    if not rows:
        say(f"no runs for suite {suite.name!r} in tenant {suite.tenant!r}")
        if note:
            say(note)
            for line in listed.advice():
                say(line)
        return EXIT_OK

    # Above the table and not in it: every row shares the perimeter, so a column
    # would repeat one fact on every line, and a repeated fact is the kind a
    # reader stops reading. The empty listing already named it; the full one
    # did not (friction 64).
    say(f"tenant {suite.tenant!r} · {suite.name}")
    say(f"  {'KEY':<49}  {'CREATED':<33}  {'ENV':<12}  {'COMMIT':<14}  CASES")
    replayed = partial = False
    for run in rows:
        key = key_of(run.created_at, run.config_hash)
        # Two markers sharing one column, which they can do because they cannot
        # collide: `promote` refuses a run that declares `rejudged_from`
        # (`ReplayedRunError`), so nothing listed here is both the baseline and
        # a replay. One column rather than two is the baseline marker's own
        # precedent — the row already carries a key, a date, an environment, a
        # commit and a count, and a sixth field would push the line past a
        # terminal, which is how a marker stops being read.
        # A third that cannot collide either: `promote` refuses a partial
        # measurement (`PartialMeasurementError`). (ADR 0076 §3)
        if run.rejudged_from is not None:
            mark, replayed = "~", True
        elif run.partial is not None:
            mark, partial = "%", True
        elif key == baseline_key:
            mark = "*"
        else:
            mark = " "
        say(
            f"{mark} {key:<49}  {run.created_at:<33}  {run.environment:<12}  "
            f"{_short_commit(run.git_commit):<14}  {len(run.results)}"
        )
    # Built rather than printed inline, so the blank line above the legend
    # appears once whichever markers this listing actually used.
    legend: list[str] = []
    if baseline_key is not None:
        legend.append("* = current baseline")
    if replayed:
        legend.append(
            "~ = rejudged: another run's recorded answers judged again, "
            "not a measurement"
        )
    if partial:
        legend.append(
            "% = partial measurement: the cases and the samples chosen at "
            "launch, not a run of the suite; diff reads it beside another "
            "partial measurement at the same samples and floor"
        )
    if legend:
        say()
        for line in legend:
            say(line)
    if note:
        # Below the table, because it is about what is *not* in it. Never
        # silent: a listing that quietly drops history reads exactly like a
        # listing of a shorter history.
        say()
        say(note)
        for line in listed.advice():
            say(line)
    _warn_if_ahead(*rows)
    return EXIT_OK


def cmd_promote(args: argparse.Namespace) -> int:
    # A name with nothing to put it beside would be dropped in silence, and a
    # person who typed it meant something by it. (ADR 0065 §1)
    if args.by is not None and not args.excluding and not args.accepting:
        raise UsageError(
            "--by names who leaves a case out of the reference or accepts a "
            "contradiction, and no case was named: add --exclude CASE or "
            "--accept-contradiction CASE, or drop --by"
        )
    # `promote` prints lines and writes; a program reads what it would do
    # through `--check --json`, whose keys a `promote --json` would share.
    if args.json and not args.check:
        raise UsageError(
            "--json is for promote --check, which reads what promote would do; "
            "promote itself prints lines: add --check, or drop --json"
        )
    suite, loaded, store = _load(args)
    key = _resolve(store, suite, args.run)
    if args.check:
        return _promote_check(args, loaded, store, key)
    # The clock is read here, in the layer allowed to read it, and handed down
    # as a value — the rule `created_at` already follows. What it stamps is the
    # human signature's own time: `created_at` says when the run was measured.
    # The configuration hash is computed inside, off the suite and the target
    # measured, which is what a program outside digline calls too (#256).
    promoted = promote(
        store,
        loaded,
        key,
        target=args.target,
        # What the person compared against, as they typed it. (ADR 0031 §1)
        replacing=args.replacing,
        promoted_at=utc_now_iso(),
        accepting_pins=frozenset(args.accepting_pins),
        excluding=frozenset(args.excluding),
        excluded_by=args.by or "",
        accepting_contradictions=frozenset(args.accepting),
    )
    # The resolved key, never the literal "latest": what was promoted must be
    # nameable afterwards. And the tenant first, read off the stored run and
    # not the suite: this is the one line a promotion prints, and a suite
    # copied between customers promoted over another's reference with exit 0
    # while it named nobody (friction 64).
    say(f"tenant {promoted.tenant!r} · {promoted.suite} baseline set to {key}")
    # What it held the run against, and what it did not read again.
    say(COMPARED)
    # A check that met its agreement with a sample that never voted: said here,
    # where the reference is signed, and nowhere it would refuse. (#656)
    for note in promotion_notes(promoted):
        say(note)
    # What the reference just signed does not pass, by name: from now on
    # `compare` reads it as the norm. A warning on standard error, never a
    # refusal, and the exit stays 0. (ADR 0072 §2)
    warning = not_passing_note(not_passing(promoted))
    if warning:
        say(warning, err=True)
    # The authorisation is said here and nowhere else: the reference does not
    # record it, so this line, in whatever log keeps it, is where a reader finds
    # that a pinned file's movement was accepted and which one. (ADR 0053)
    if args.accepting_pins:
        say(
            "accepted, by --accepting-pin, the movement of the files declared "
            f"not to change: {', '.join(sorted(set(args.accepting_pins)))}"
        )
    # Said here and recorded in the reference, unlike a pin's acceptance: who
    # left which case out is what every comparison against it says again.
    # (ADR 0065 §1)
    for item in promoted.excluded_at_promotion:
        say(f"excluded at promotion: {item.case_id}, by {item.by}")
    # Recorded in the reference too, and said by every comparison against it
    # while it stands; it holds for this run alone. (ADR 0067 §6)
    for accepted in promoted.accepted_contradictions:
        say(
            f"contradiction accepted at promotion: {accepted.case_id}, "
            f"{accepted.check}, {accepted.against} of {accepted.judgements} "
            f"judgements against the person, by {accepted.by}"
        )
    return EXIT_OK


def cmd_reference(args: argparse.Namespace) -> int:
    """`digline reference`: whether the reference in force still stands for
    the suite in force, asked of its document alone. No run is read, no target
    is called, nothing is written. Exit 0 where every condition asked held, 1
    where one did not, 64 where there is no reference or it cannot be read;
    a 0 here is never a complete answer, and the lines say what was not asked.
    (ADR 0086)"""
    suite, loaded, store = _load(args)
    reference = need_baseline(store, suite)
    _warn_if_ahead(reference)
    checked = check_reference(
        loaded,
        reference,
        target=args.target,
        suite_spec=args.suite,
        base=Path(args.suite).resolve().parent,
        root=Path(args.root),
    )
    if args.json:
        emit(
            json.dumps(
                reference_check_json(checked),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        for line in reference_check_lines(checked):
            say(line)
    return EXIT_OK if checked.every_asked_holds else EXIT_WORSE


def _promote_check(
    args: argparse.Namespace, loaded: Loaded, store: FileResultStore, key: str
) -> int:
    """`promote --check`: what `promote` would write, or the refusal it would
    raise first, asked of the store with every condition and nothing written.
    Exit 0 where it would write and 1 where it would refuse; a run that cannot
    be found, or a suite that cannot be loaded, is refused as `promote`
    refuses it, 64, because the question could not be asked."""
    checked = check_promotion(
        store,
        loaded,
        key,
        target=args.target,
        replacing=args.replacing,
        accepting_pins=frozenset(args.accepting_pins),
        excluding=frozenset(args.excluding),
        excluded_by=args.by or "",
        accepting_contradictions=frozenset(args.accepting),
    )
    if args.json:
        emit(
            json.dumps(
                promotion_check_json(checked),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        lines = _promote_check_lines(checked, by=args.by or "")
        # What a run that passed everywhere does not rule out, where it would
        # become the reference: the figure a reader is about to hold later
        # runs to, and *N of N* is not a failure rate of zero. Before the
        # closing line, in English, as every line here is. (P-1790)
        if checked.would_write:
            run = read_run(store, loaded.suite, key)
            lines[-1:-1] = unfailed_lines(run, "en")
        for line in lines:
            say(line)
        # The same warning `promote` would give, on standard error beside the
        # answer; in the JSON it is the key `failing`. (ADR 0072 §2)
        if checked.failing is not None:
            warning = not_passing_note(checked.failing)
            if warning:
                say(warning, err=True)
    # 1, like a comparison that got worse: the command was answered, and the
    # answer is no. A refusal that stopped the question is 64, from `main`.
    return EXIT_OK if checked.would_write else EXIT_WORSE


def _promote_check_lines(checked: PromotionCheck, *, by: str) -> list[str]:
    head = f"tenant {checked.tenant!r} · {checked.suite}"
    hashes = (
        f"config_hash in force {checked.config_hash}, the run's "
        f"{checked.run_config_hash or 'not read'}"
    )
    lines: list[str]
    if checked.refusal is None:
        lines = [
            f"{head}: promote would set the baseline to {checked.run}, "
            f"replacing {checked.replacing}",
            f"it would write {checked.cases} cases and {checked.checks} checks",
            hashes,
            COMPARED,
        ]
        if checked.accepting_pins:
            lines.append(
                "it would accept the movement of the files declared not to "
                f"change: {', '.join(checked.accepting_pins)}"
            )
        lines.extend(f"it would exclude: {case}, by {by}" for case in checked.excluding)
        lines.extend(
            f"it would accept the contradiction on: {case}, by {by}"
            for case in checked.accepting_contradictions
        )
    else:
        name, message = checked.refusal
        lines = [
            f"{head}: promote would refuse {checked.run}, replacing "
            f"{checked.replacing}: {name}",
            message,
            hashes,
        ]
    lines.append("nothing was written: this was promote --check")
    return lines


def cmd_delete(args: argparse.Namespace) -> int:
    """Remove a run, its journal legs and its replays across the tenant.

    The key is written out: `latest` moves under a repeated command, and a
    delete has to be repeatable on the key it started from. It exits 0 when
    something was removed and when nothing was, and says which; a refusal
    exits 64 like every refusal. No confirmation and no force flag: the way
    past the baseline's refusal is to promote another run. (ADR 0044 §2)
    """
    if args.run == LATEST:
        raise UsageError(
            f"delete takes a run key, not {LATEST!r}: {LATEST!r} names the newest "
            "readable run, so the same command would remove a different run "
            "each time it was repeated. Find the key with `digline list` and "
            "write it out"
        )
    suite, _loaded, store = _load(args)
    removal = store.delete_run(
        RunRef(tenant=suite.tenant, suite=suite.name, key=args.run)
    )
    for line in _removed(suite, removal.run, removal.nothing):
        say(line)
    for replay in removal.replays:
        for line in _removed_replay(store, replay):
            say(line)
    if removal.unread:
        # §5's sentence, whole: a count of unknowns, never of missed replays.
        say(
            f"{removal.unread} documents in tenant {suite.tenant} could not be "
            f"read. Whether any of them was a replay of {args.run} is not known, "
            "and none of them was removed."
        )
    return EXIT_OK


def _legs(count: int) -> str:
    return f"{count} journal leg{'' if count == 1 else 's'}"


def _removed(suite: Suite, run: RemovedRun, nothing: bool) -> list[str]:
    """The line about the run asked for. It never says *removed* of something
    that was not there. (ADR 0044 §2)"""
    where = f"in suite {suite.name}, tenant {suite.tenant}"
    if nothing:
        return [
            f"nothing is filed under {run.ref.key} {where}: no document, no legs, "
            "no replay. Nothing was removed."
        ]
    if not run.document and not run.legs:
        return [
            f"nothing was filed under {run.ref.key} itself {where}: no document "
            "and no legs. Its replays were removed:"
        ]
    what = [
        *(["its document"] if run.document else []),
        *([_legs(run.legs)] if run.legs else []),
    ]
    if not run.document:
        what.append("no document")
    return [f"removed run {run.ref.key} {where}: {' and '.join(what)}."]


def _removed_replay(store: ResultStore, replay: RemovedRun) -> list[str]:
    """A replay removed, and what was wrong with how it was filed, if anything.

    Never silent about a filing: a document filed otherwise than it holds is a
    fact about the store's health, not only about the delete. (ADR 0044 §3.4)
    """
    ref = replay.ref
    legs = f" and {_legs(replay.legs)}" if replay.legs else ""
    lines = [
        f"removed replay {ref.key} of suite {ref.suite}, tenant {ref.tenant}: "
        f"its document{legs}."
    ]
    filing = replay.filed_as
    if filing is None:
        return lines
    wrong: list[str] = []
    if filing.name != ref.key:
        wrong.append(f"its name is not its key {ref.key}")
    if ref.tenant != filing.tenant:
        wrong.append(f"it declares tenant {ref.tenant}")
    if ref.suite != filing.suite:
        wrong.append(f"it declares suite {ref.suite}")
    if not wrong:
        wrong.append("it declares no tenant or no suite that is a string")
    lines.append(
        f"  it was filed as {filing.name}.json in suite {filing.suite}, tenant "
        f"{filing.tenant}, and {', and '.join(wrong)}: the store held a "
        "document filed otherwise than it says."
    )
    if filing.name != ref.key:
        # §5's two documents under one key: the one that stays answers to it.
        try:
            store.read_run(
                RunRef(tenant=filing.tenant, suite=filing.suite, key=ref.key)
            )
        except RunNotFoundError:
            return lines
        except REFUSALS:
            pass
        lines.append(
            f"  {ref.key} still names a document in suite {filing.suite}: only "
            f"the copy filed as {filing.name}.json was removed, and that document "
            f"and any journal legs under {ref.key}, which are its, were left."
        )
    return lines


def cmd_register(args: argparse.Namespace) -> int:
    """A person's disposition about a comparison, appended to the register.

    The human's memory, beside the operator's journal, which is the machine's
    (ADR 0021 §1). It writes one line into a committed file and exits 0 when it
    did — like `promote`, and never with the comparison's code: the gate is
    `compare`'s, and a recording command that failed a pipeline would be a
    second gate on one fact.

    The reason is not an argument. A note field is where somebody writes the
    customer's name; the reason belongs in the message of the commit that adds
    the line, which the entry's run key now lets anyone join to its run.
    """
    suite, _loaded, store = _load(args)
    key = _resolve(store, suite, args.run)
    # The clock, read here and handed down, as `promote` reads it.
    entry, path = record(
        store, suite, key, disposition=args.disposition, recorded_at=utc_now_iso()
    )
    shown = path
    if path.is_relative_to(Path(args.root).resolve()):
        shown = path.relative_to(Path(args.root).resolve())
    say(
        f"{suite.name}: recorded {entry.disposition} for {key} against the "
        f"reference {entry.baseline_key}"
    )
    say(f"commit {shown} — the reason belongs in that commit's message")
    return EXIT_OK


def cmd_migrate(args: argparse.Namespace) -> int:
    """Bring the stored documents of this suite up to the current schema.

    Runs and the baseline together: a baseline left behind would be unreadable
    the moment anything compared against it, which is every command that
    matters.
    """
    suite, _loaded, store = _load(args)

    report = migrate_suite(store, suite.tenant, suite.name, dry_run=args.dry_run)
    if report.absent:
        # Said, and exit 0, as `delete` and `list` answer an absence: a suite
        # never run here has nothing to bring up to date. (ADR 0044 §2)
        say(
            f"no document is stored for suite {suite.name!r} in tenant "
            f"{suite.tenant!r}: nothing was migrated"
        )
        return EXIT_OK

    verb = "would migrate" if args.dry_run else "migrated"
    for path, came_from in report.migrated:
        say(f"{verb} {Path(path).name} from schema {came_from}")
    say(
        f"{len(report.migrated)} {verb}, {report.already_current} already current, "
        f"{len(report.refused)} refused"
    )
    for path, why in report.refused:
        # The refusal is the interesting output, so it goes to stderr where a
        # script will see it even when stdout is being read for the counts.
        say("", err=True)
        say(f"refused {Path(path).name}: {why}", err=True)
    return EXIT_OK if report.ok else EXIT_USAGE


def cmd_view(args: argparse.Namespace) -> int:
    """Serve the four screens over this suite's stored runs.

    It reads `.digline/` and writes nothing at all unless `--allow-promote` was
    typed, in which case it writes what `promote` writes. Nothing is remembered
    between requests, so there is no state to lose and none to migrate — the
    store is the only thing that persists, as everywhere else.

    The flag is larger than one promotion and is meant to read that way: it is
    the decision `digline promote` makes about one named run, delegated in
    advance for every run in the store, for as long as the server is up.
    (ADR 0032 §1) Delegated to one browser: the server mints a launch key and
    promotes only for the browser that opens the address it prints. There is
    no option for the key, by design — it is not a second control. (ADR 0033)
    """
    _allowed_run(args)
    if args.suite is None:
        return _view_tenant(args)
    suite, loaded, store = _load(args)
    pricing = _pricing(args, loaded)

    def reload() -> tuple[Suite, ModuleType | None, str]:
        again, found, _ = _load(args)
        return again, found.module, _pricing(args, found)

    serve(
        suite,
        store,
        port=args.port,
        pricing=pricing,
        allow_promote=args.allow_promote,
        allow_record=args.allow_record,
        root=args.root,
        module=loaded.module,
        suite_arg=args.suite,
        live=LiveSuite(
            (suite, loaded.module, pricing),
            watched=_suite_directory(args.suite, loaded.module),
            load=reload,
        ),
        runner=_runner(args) if args.allow_run else None,
    )
    return EXIT_OK


def _allowed_run(args: argparse.Namespace) -> None:
    """`--allow-run` refused without `--suite` and without `--max-cost`, and
    `--max-cost` refused without `--allow-run`, before anything is served.

    The page runs a partial measurement of the suite in force, so a server of
    a tenant's pages, or of a proposal with no suite, has nothing to run. And
    a page that spends money does it under a ceiling it cannot move: the
    server's, given at its start. (ADR 0081 §1, §5)"""
    if args.allow_run and args.suite is None:
        raise UsageError(
            "--allow-run launches a partial measurement of a suite, and no "
            "--suite was given: start digline view with --suite and the "
            "suite's file. A proposal with no suite is never run"
        )
    if args.allow_run and args.max_cost is None:
        raise UsageError(
            "--allow-run needs --max-cost USD: every run the page launches "
            "stops above it, and the page's form cannot raise it"
        )
    if args.max_cost is not None and not args.allow_run:
        raise UsageError(
            "--max-cost on digline view is the ceiling of the runs --allow-run "
            "launches from the page, and --allow-run was not given"
        )
    if args.max_cost is not None and not (
        math.isfinite(args.max_cost) and args.max_cost > 0
    ):
        raise UsageError(
            f"--max-cost is {args.max_cost!r}: a cost ceiling is a positive "
            "number of USD"
        )


def _runner(args: argparse.Namespace) -> Runner:
    """What the page launches, composed as `digline run --case ID…
    --samples N` composes it: the clock and git read at the launch, the suite
    loaded as it stands, the selection asked of `Suite.partial`, and the plan
    from `plan_run`, the function `cmd_run` calls (ADR 0061 §2, ADR 0081 §6).
    The command line under the button is the same run, with the server's
    ceiling in it."""
    base = ["digline", "run", "--suite", args.suite, "--max-cost", f"{args.max_cost:g}"]
    base += _where(args, target=True)

    def plan(
        cases: Sequence[str],
        samples: int | None,
        min_agreement: str | None,
        proposal: ProposalChoice | None,
    ) -> Launchable:
        commit = git_commit(Path(args.root))
        now = utc_now_iso()
        suite, loaded, store = _load(args)
        chosen = suite.partial(
            cases=list(cases) or None, samples=samples, min_agreement=min_agreement
        )
        if proposal is not None:
            (place,) = proposal_places(
                suite_file_of(args.suite, loaded.module), Path("."), Path(".")
            )
            chosen = proposed_suite(
                chosen, place, drawn=proposal.drawn, checks=proposal.checks
            )
        target = load_target(args.target, loaded, args.suite)
        planned = plan_run(
            chosen,
            target,
            store,
            base=Path(args.suite).resolve().parent,
            root=Path(args.root),
            now=now,
            commit=commit,
        )
        return Launchable(
            planned=planned,
            store=store,
            modules_unchecked=tuple(loaded.modules_unchecked),
            marker_root=Path(args.root),
            declared=len(suite.cases),
        )

    return Runner(
        max_cost=args.max_cost,
        plan=plan,
        base=base,
        finishing=lambda key: _finishing(args, key),
    )


def _suite_directory(spec: str, module: ModuleType | None) -> Path | None:
    """The directory whose files a server watches to load the suite again:
    the suite file's, from the path given or from the module it loaded."""
    given = Path(spec.split(":")[0])
    if given.is_file():
        return given.resolve().parent
    if module is not None and module.__file__ is not None:
        return Path(module.__file__).resolve().parent
    return None


def _view_tenant(args: argparse.Namespace) -> int:
    """`digline view` with no `--suite`: a tenant's pages, *Where you are*
    first. The tenant is `--tenant`, or the one tenant `.digline/` holds; two
    or none, and the command says which to name. Promotion is a suite's run,
    so `--allow-promote` is refused here; the recorder's switch is a tenant's,
    so `--allow-record` is not."""
    if args.allow_promote:
        raise UsageError(
            "--allow-promote promotes a suite's run, and no --suite was given: "
            "start digline view with --suite and the suite's file"
        )
    tenant = args.tenant
    if tenant is None:
        found = tenants_under(Path(args.root))
        if len(found) != 1:
            held = ", ".join(found) if found else "none"
            raise UsageError(
                f"without --suite, digline view serves one tenant's pages, and "
                f"{Path(args.root) / '.digline'} holds {held}: name one with "
                "--tenant, as digline record on --tenant names it"
            )
        tenant = found[0]
    serve(
        None,
        FileResultStore(args.root),
        port=args.port,
        allow_record=args.allow_record,
        root=args.root,
        tenant=tenant,
    )
    return EXIT_OK


def cmd_explain(args: argparse.Namespace) -> int:
    """The run read back at length, and the comparison too where there is one.

    The scope follows the store, never a flag: `report`'s pattern, for
    `report`'s reason — making a reader name the scope means making them know,
    before they type, which of two documents they are entitled to (ADR 0012 §1).

    It gates like `report` and not like `diff`. Explain with a baseline holds a
    run against the same approved reference `compare` gates on, so withholding
    the exit code would mean exiting 1 on a one-line summary of a regression and
    0 on three paragraphs about it.
    """
    suite, _loaded, store = _load(args)
    # Composed in the host, because the MCP `explain` tool reads a run back the
    # same way and two compositions are two answers waiting to happen.
    resolved = _resolved(store, suite, args.run)
    read = explained(store, suite, resolved.key)
    _warn_if_ahead(read.run, read.baseline)

    if args.json:
        emit(
            json.dumps(
                explain_json(
                    read.facts,
                    reading=read.reading,
                    exit_code=read.exit_code,
                    note=resolved.note,
                    run=read.run,
                    baseline=read.baseline,
                    show_held_out=args.show_held_out,
                    series=read.series,
                    expected_false_worse=(
                        None
                        if read.comparison is None
                        else read.comparison.expected_false_worse
                    ),
                    exit_one_causes=read.exit_one_causes,
                ),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
        return read.exit_code

    # The cases on one side only and the cases left out at promotion, after
    # the counts and in the terminal alone, as the judge's words are: text,
    # never a fact, never in --json. (ADR 0065; P-1676)
    cases = case_words(read.run, read.baseline, locale=args.locale)
    # The suite's review rule, under the agreement reading and in the
    # terminal alone, as the judge's words are. (ADR 0067 §2, ADR 0012 §4)
    rule = rule_words(suite.review_rule, locale=args.locale)
    # What a partial measurement is, first, in the locale asked: it is read
    # alone, and never stands for the suite. (ADR 0076 §3)
    if read.run.partial is not None:
        say(partial_line(read.run.partial, len(suite.cases), args.locale))
        say()
    # And why a suite with a reference is read without it. (ADR 0089 §4)
    elif read.unpaired is not None:
        say(unpaired_said(read.unpaired, args.locale))
        say()
    for line in explain_text(
        read.facts,
        locale=args.locale,
        cases=cases,
        rule=rule,
        # The reason each suspended case states, in the line that says it was
        # set aside, read off the run as the judge's words are: the terminal
        # alone, never a fact, never in --json. (ADR 0012 §4, as amended
        # 2026-12-06)
        stated=suspended_words(read.run),
        show_held_out=args.show_held_out,
    ):
        say(line)
    # What each check's noise floor says about its own false alarms, after the
    # facts, by the function the report says it with: the run's expected count
    # first, then one line per sampled check. Nothing where no check was
    # sampled, or the run is read alone. (ADR 0090)
    alarms = (
        []
        if read.comparison is None
        else false_alarm_lines(read.comparison, locale=args.locale)
    )
    if alarms:
        say()
        say(phrase(args.locale, "false_worse.title"))
        for line in alarms:
            say(f"  {line}")
    # The series the run names, and what its runs spent, after the
    # facts: a sum over runs, not a fact about this one. (ADR 0073 §3)
    if read.series is not None:
        say()
        say(series_said(read.series, args.locale))
    # The run's declared timings, in a section of their own after the facts:
    # a summary over the run's answers, read and never judged. (ADR 0077 §5)
    timed = run_timing_lines(read.run, locale=args.locale)
    if timed:
        say()
        say(timing_heading(read.run, locale=args.locale))
        for line in timed:
            say(f"  {line}")
    # How long the run took by phase, and its legs; then each case's target time,
    # from the answers the run recorded, and its judges': always said, so a run
    # that recorded none says so rather than saying nothing. (ADR 0088 §7)
    for heading, lines in (
        (phrase(args.locale, "duration.heading"), duration_lines),
        (case_time_heading(read.run, locale=args.locale), case_time_lines),
        (phrase(args.locale, "judge_time.heading"), judge_time_lines),
    ):
        say()
        say(heading)
        for line in lines(read.run, locale=args.locale):
            say(f"  {line}")
    # The judge's words, after the facts and in the terminal alone: read off
    # the run, never a fact, never in --json. (ADR 0012 §4, as amended
    # 2026-11-12)
    # The cut names the whole command, as `run`'s next line does: `report`
    # needs the suite and the locale too, and a key alone is not a command.
    key = key_of(read.run.created_at, read.run.config_hash)
    report = ["digline", "report", "--suite", args.suite, "--run", key]
    report += ["--locale", args.locale, "--out", "report.html"]
    words = judge_words(
        read.run, locale=args.locale, report=[*report, *_where(args, target=False)]
    )
    if words:
        say()
        for line in words:
            say(line)
    return read.exit_code


def cmd_log(args: argparse.Namespace) -> int:
    """Which model answered, read down this suite's stored runs. (ADR 0020)

    **Not a gate: it exits 0 whenever it could read the store**, whatever it
    found. A roll is a fact about the system, and the verdict about a suite is
    `compare`'s — where a changed answering model is already a named delta and
    a moved canary already exits 1. Two gates on one fact teach a pipeline to
    mute one of them.
    """
    suite, _loaded, store = _load(args)
    reading = history(
        store,
        suite,
        since=instant(args.since, name="--since"),
        until=instant(args.until, name="--until"),
    )
    if args.json:
        emit(
            json.dumps(log_json(reading), sort_keys=True, indent=2, ensure_ascii=False)
        )
        return EXIT_OK
    for line in log_text(reading, locale=args.locale):
        say(line)
    return EXIT_OK


def cmd_report(args: argparse.Namespace) -> int:
    # Composed in `host.reported`; what stays is what only a front end may do:
    # warn, print, and write the file `--out` names.
    suite, _loaded, store = _load(args)
    result = reported(
        store,
        suite,
        _resolve(store, suite, args.run),
        locale=args.locale,
        redacted=args.redacted,
    )
    _warn_if_ahead(result.run, result.baseline)
    if args.out:
        # A verdict about an argument, not a crash: the option and its path,
        # the errno's text, no class name, as `toml_suite` says of a cases file
        # it could not read. (#672)
        # Written where the person named, and through no link standing there:
        # truncated in place, so a device such as `/dev/stdout` still takes
        # it, and `O_NOFOLLOW` refuses a link at the name, which a checkout
        # can carry.
        out = Path(args.out)
        try:
            descriptor = os.open(
                out,
                os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0),
                0o666,
            )
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(result.document)
        except OSError as exc:
            if exc.errno == errno.ELOOP:
                raise UsageError(
                    f"--out {args.out}: is a link, and the report is written to "
                    "a file and never through a link. Name the file it points "
                    "to, or another. Nothing was written"
                ) from None
            raise UsageError(
                Written.of(
                    exc, f"--out {args.out}: could not be written: ", named=False
                )
            ) from exc
    else:
        emit(result.document)
    return result.exit_code


def cmd_record(args: argparse.Namespace) -> int:
    """`digline record on|off|status|import|compare`: the recorder's switch,
    per tenant, what it has kept, the cases a person elects from it, and a
    suite's answers by setup. (ADR 0058 §4, §10)

    One subcommand with its action as an argument, so it reads like every
    other: the options that belong to one action are refused, by name, with
    another, rather than ignored.
    """
    belongs: dict[str, tuple[str, ...]] = {
        "production": ("on",),
        "sample": ("on",),
        "redact": ("on",),
        "ceiling": ("on",),
        "interval": ("on",),
        "json": ("import", "status", "compare"),
        "good": ("import", "revise"),
        "bad": ("import", "revise"),
        "by": ("import", "revise"),
        "held_in": ("revise",),
        "choose": ("import",),
        "held_out": ("import",),
        "whole": ("import",),
        "failing": ("import", "revise"),
        "suite": ("import", "status", "compare", "revise"),
        "case": ("compare", "revise"),
        "since": ("compare",),
        "setup": ("compare",),
        "show_setup": ("compare",),
        "app": ("proxy",),
        "port": ("proxy",),
        "upstream": ("proxy",),
        "episode_idle": ("proxy",),
    }
    for option, actions in belongs.items():
        given = getattr(args, option)
        if given not in (None, False, []) and args.action not in actions:
            owners = " and ".join(f"`digline record {a}`" for a in actions)
            raise UsageError(
                f"--{option.replace('_', '-')} belongs to {owners}, not "
                f"`digline record {args.action}`"
            )
    if args.action == "status":
        return cmd_record_status(args)
    if args.action == "import":
        return cmd_record_import(args)
    if args.action == "revise":
        return cmd_record_revise(args)
    if args.action == "compare":
        return cmd_record_compare(args)
    if args.action == "proxy":
        return cmd_record_proxy(args)
    if args.tenant is None:
        raise UsageError(f"`digline record {args.action}` needs --tenant")
    if args.action == "off":
        path = switch_off(Path(args.root), args.tenant)
        say(f"recording off for tenant {args.tenant!r}: {path}")
        _say_values(Path(args.root), args.tenant)
        return EXIT_OK
    path = switch_on(
        Path(args.root),
        args.tenant,
        production=args.production,
        sample=args.sample,
        redact=args.redact,
        ceiling=args.ceiling,
        interval=args.interval,
    )
    say(f"recording on for tenant {args.tenant!r}: {path}")
    if in_a_worktree(Path(args.root)):
        say(f"digline: {WORKTREE_NOTE}", err=True)
    # The file is the truth, and `on` prints it: a value left from before, a
    # sample of 0.5 among them, is seen here and not in what is recorded.
    _say_values(Path(args.root), args.tenant)
    if not args.production:
        say(
            "  development: what the file leaves out is a default; an "
            "application that resolves its tenant per request is production "
            "(wrap(tenant=callable) in Python, DiglineRecorder.production in "
            "Java and Node; the proxy's --tenant is never production), and "
            "refuses this file unless it declares sample, redact and ceiling"
        )
    return EXIT_OK


def _record_suite(args: argparse.Namespace) -> tuple[Suite, Loaded]:
    """The suite `--suite` names, a `suite.py` or a `suite.toml`: either may
    declare where captured cases go (ADR 0059 §4)."""
    return load_suite(args.suite, root=Path(args.root))


def _values_line(tenant: TenantRecorder) -> str:
    """The switch's values as the recorder will use them, each one a default
    where the file does not declare it."""
    declared = set(tenant.declared)

    def shown(key: str, value: object, unit: str = "") -> str:
        mark = "" if key in declared else " (default)"
        return f"{key} {value}{unit}{mark}"

    values = [
        f"on {'true' if tenant.on else 'false'}",
        shown("sample", tenant.sample),
        shown("redact", tenant.redact),
        shown("ceiling", tenant.ceiling, " bytes"),
        shown("interval", tenant.interval, " s"),
    ]
    if "production" in declared:
        values.append("production")
    return ", ".join(values)


def _say_values(root: Path, tenant: str) -> None:
    [status] = recorder_status(root, tenant)
    if status.switch == "valid":
        say(f"  values: {_values_line(status)}")


def cmd_record_proxy(args: argparse.Namespace) -> int:
    """Listen on 127.0.0.1, forward each call to its provider, and record it
    as the recorder in process does, under the tenant's switch, until
    interrupted. Then every open episode and the counts are written.
    (ADR 0062 §3)"""
    if args.tenant is None:
        raise UsageError("`digline record proxy` needs --tenant")
    from digline.host.proxy import DEFAULT_PORT, EPISODE_IDLE, start_proxy

    root = Path(args.root)
    # Stopped as a server is, by SIGTERM, the same way as by Ctrl-C: the open
    # episodes and the counts are written either way. Installed before the
    # first line is said, and the lines are inside the `try`: whoever starts
    # the proxy may stop it as soon as it has read them.
    signal.signal(signal.SIGTERM, _interrupted)
    # A switch the recorder refuses is a refusal like any other here.
    proxy = start_proxy(
        root=root,
        tenant=args.tenant,
        app=args.app if args.app is not None else "proxy",
        port=args.port if args.port is not None else DEFAULT_PORT,
        upstream=args.upstream or (),
        episode_idle=(
            args.episode_idle if args.episode_idle is not None else EPISODE_IDLE
        ),
    )
    try:
        _say_proxy(proxy, root, args.tenant)
        # Read by whoever started it, as `digline view`'s port is: not held
        # in a buffer while the proxy runs.
        flush()
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        proxy.stop()
    say("digline record proxy: stopped; open episodes and the counts are written")
    return EXIT_OK


def _say_proxy(proxy: Proxy, root: Path, tenant: str) -> None:
    """Where the proxy listens, what it records and how to point an SDK at
    it. The recording line is the switch the proxy read, which
    `DIGLINE_RECORD=1` gives where no file does: the status reads the file
    alone."""
    from urllib.parse import urlsplit

    from digline.host.proxy import upstream_proxy

    [status] = recorder_status(root, tenant)
    switch = proxy.recorder.switch
    say(f"digline record proxy: listening on {proxy.address}")
    say(f"  tenant:     {tenant}, app {proxy.recorder.app}")
    say(f"  writes to:  {status.recordings_path}")
    if switch is not None and switch.on:
        source = "recorder.toml" if status.switch == "valid" else "DIGLINE_RECORD=1"
        say(
            f"  recording:  on, from {source}: sample {switch.sample:g}, "
            f"ceiling {switch.ceiling} bytes, interval {switch.interval:g} s"
        )
    else:
        say("  recording:  off for this tenant: calls are forwarded, none is written")
    for route, wire in sorted(proxy.wires.items()):
        upstream = proxy.upstreams.get(route)
        problem = getattr(wire, "problem", None)
        if problem is not None:
            where = f"cannot forward: {problem}"
        elif upstream is None:
            where = wire.upstream
        else:
            where = f"{upstream} (--upstream)"
        # The company proxy a route goes through, by host and port: its
        # credentials, where its URL has them, are never said. (P-1671)
        target = urlsplit(upstream or wire.upstream)
        via = (
            upstream_proxy(target.hostname or "")
            if problem is None and target.scheme == "https"
            else None
        )
        if via is not None:
            where += f", through {via.hostname}:{via.port or 80} (HTTPS_PROXY)"
        say(f"  route {route}: {where}")
    if not proxy.wires:
        say("  no route: install digline-openai, digline-anthropic or digline-bedrock")
    say("  point the SDK here:")
    for route, wire in sorted(proxy.wires.items()):
        # An SDK that reads its address from a variable of its own names it,
        # Bedrock's AWS_ENDPOINT_URL_BEDROCK_RUNTIME.
        variable = getattr(wire, "variable", None) or f"{route.upper()}_BASE_URL"
        say(f"    {variable}={proxy.address}{wire.base}")


def _interrupted(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


def cmd_record_import(args: argparse.Namespace) -> int:
    """Recorded answers made a suite's cases, in two invocations (ADR 0023 §4).

    Without `--good` or `--bad` it lists and writes nothing. With them, and
    `--by`, it writes the answers named, each as a reviewed answer, and stops:
    no commit, no run, no promotion. There is no dialogue, no default and no
    preselection. With `--json` it lists for a program, counts and shapes
    with no recorded word, and writes nothing: a yes or a no is never a
    program's. What is read and said is the host's; this lays it out.
    (ADR 0058 §4, ADR 0059; ADR 0023 §9, as noted 2026-11-06)
    """
    if args.tenant is None or args.suite is None:
        raise UsageError("`digline record import` needs --tenant and --suite")
    writes = args.good or args.bad or args.choose or args.by is not None
    if args.json and writes:
        raise UsageError(
            "--json lists and writes nothing, so it is refused with --good, "
            "--bad, --choose and --by: a yes or a no about an answer is a "
            "person's, given by reading the answer, and a listing for a program "
            "has no answer in it to read. Leave out --json to write them"
        )
    if args.carry and (
        writes or args.json or args.held_out or args.whole or args.failing
    ):
        raise UsageError(
            "--carry writes, for each question reviewed under an earlier setup, "
            "the setup in force's answer awaiting a verdict, with the earlier "
            "answer's held-out membership and form: it takes no --good, --bad, "
            "--choose, --by, --held-out, --whole, --failing or --json "
            "(ADR 0074 §3)"
        )
    if "" in (args.good or ()) or "" in (args.bad or ()):
        raise UsageError(
            "--good and --bad take the id of an answer, as the listing prints "
            "it, once per answer"
        )
    if not writes and (args.held_out or args.whole or args.failing):
        raise UsageError(
            "--held-out, --whole and --failing say how answers are written, and "
            "nothing here writes one: name it with --choose, --good or --bad"
        )
    suite, loaded = _record_suite(args)
    found = import_listing(
        Path(args.root), suite, loaded.module, args.tenant, taken_from=args.taken_from
    )
    if args.carry:
        # The question and its held-out membership carried, never a verdict,
        # and the counts beside them, on standard error. (ADR 0074 §3)
        for line in carried_lines(found, import_carry(found)):
            say(line, err=True)
        return EXIT_OK
    if writes:
        written = import_elect(
            found,
            good=args.good or (),
            bad=args.bad or (),
            by=args.by,
            choose=args.choose or (),
            held_out=args.held_out,
            whole=args.whole,
            failing=args.failing or (),
        )
        for line in written_lines(found, written):
            say(line)
        return EXIT_OK
    if args.json:
        flags = [] if args.root in ("", ".") else ["--root", args.root]
        emit(
            json.dumps(
                import_listing_json(
                    listed(found),
                    review=["digline", "view", "--suite", args.suite, *flags],
                ),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
        return EXIT_OK
    for line in listing_lines(found):
        say(line)
    return EXIT_OK


def cmd_record_revise(args: argparse.Namespace) -> int:
    """A person's verdict after she read the disagreements, written beside the
    one she gave blind, in the suite's capture file. It writes and stops: no
    commit, no run, no promotion. `at` is the host's clock, `utc_now_iso`.
    (ADR 0067 §2; `--failing` by the ruling of 2026-11-19, P-1710)

    With `--held-in ID`, a held-out answer is moved among the held-in ones,
    with the name and the time, and nothing else is said: no verdict, no
    `--case`. (ADR 0067 §1 (e), by the ruling of 2026-11-23, P-1719)"""
    if args.held_in is not None:
        return _record_hold_in(args)
    if args.tenant is None or args.suite is None or args.case is None:
        raise UsageError(
            "`digline record revise` needs --tenant, --suite and --case, and "
            "--good or --bad, with --by"
        )
    verdicts = [*(args.good or ()), *(args.bad or ())]
    if len(verdicts) != 1 or verdicts[0] != "":
        raise UsageError(
            "`digline record revise` takes one of --good and --bad, with no id: "
            "the case is --case"
        )
    suite, loaded = _record_suite(args)
    path = revise_file(Path(args.root), suite, loaded.module, args.tenant)
    revise(
        path,
        args.case,
        good=bool(args.good),
        failing=tuple(args.failing or ()),
        by=args.by,
        at=utc_now_iso(),
        suite=suite,
    )
    say(
        f"revised {args.case} in {path}, "
        f"{'--good' if args.good else '--bad'}, by {args.by}: the verdict given "
        "blind stays beside it; nothing was committed, run or promoted "
        "(ADR 0067 §2)"
    )
    return EXIT_OK


def _record_hold_in(args: argparse.Namespace) -> int:
    if args.tenant is None or args.suite is None:
        raise UsageError(
            "`digline record revise --held-in ID` needs --tenant and --suite, with --by"
        )
    if args.case is not None or args.good or args.bad or args.failing:
        raise UsageError(
            "--held-in ID moves an answer among the held-in ones and says no "
            "verdict: it takes no --case, --good, --bad or --failing; revise "
            "the verdict in a command of its own"
        )
    suite, loaded = _record_suite(args)
    path = revise_file(Path(args.root), suite, loaded.module, args.tenant)
    hold_in(path, args.held_in, by=args.by, at=utc_now_iso(), suite=suite)
    say(
        f"moved {args.held_in} among the held-in answers in {path}, by "
        f"{args.by}: its verdicts now count in the held-in figures and no "
        "longer test the rubric; nothing was committed, run or promoted "
        "(ADR 0067 §1 (e))"
    )
    return EXIT_OK


def cmd_record_compare(args: argparse.Namespace) -> int:
    """A suite's recorded answers, by case and by setup: shown, never judged,
    and nothing written. The layout of `record_compare`'s structure, and
    nothing else: what is read and what is refused is the host's."""
    if args.tenant is None or args.suite is None:
        raise UsageError("`digline record compare` needs --tenant and --suite")
    suite, _ = load_suite(args.suite, root=Path(args.root))
    found = record_compare(
        Path(args.root),
        suite,
        args.tenant,
        case=args.case,
        since=args.since,
        setups=args.setup,
        show_setup=args.show_setup,
    )
    if args.json:
        emit(
            json.dumps(
                record_compare_json(found),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
        return EXIT_OK
    short = [setup[:8] for setup in found.setups]
    say(
        f"tenant {found.tenant!r} · suite {found.suite} · "
        f"{_many(found.recordings, 'recording')} · "
        f"{_many(len(short), 'setup')}" + (f": {', '.join(short)}" if short else "")
    )
    kept = [
        part
        for part in (
            None if found.case is None else f"case {found.case}",
            None if found.since is None else f"since {found.since}",
        )
        if part is not None
    ]
    if kept:
        say(f"  only: {', '.join(kept)}")
    if found.pair is not None:
        a, b = (setup[:8] for setup in found.pair)
        say(f"  side by side: A {a}, B {b}")
    if found.setup_keys is not None:
        say(
            f"  keys the two setups differ on ({found.same_keys} the same):"
            if found.setup_keys
            else f"  the two setups hold the same {found.same_keys} keys"
        )
        for key in found.setup_keys:
            if any(value is not None and value.children for value in (key.a, key.b)):
                # An episode's child setups, one per line: each by its digest
                # and the model it names, never as a list in one line.
                say(f"    {key.key}:")
                for side, value in (("A", key.a), ("B", key.b)):
                    if value is None:
                        say(f"      not in {side}")
                        continue
                    for child in value.children:
                        model = child.model or "model not recorded"
                        say(f"      {side} {child.digest} · {model}")
                continue
            sides = [
                f"{side} {_setup_value(value)}"
                if value is not None
                else f"not in {side}"
                for side, value in (("A", key.a), ("B", key.b))
            ]
            say(f"    {key.key}: {' · '.join(sides)}")
    if not found.cases:
        say(
            f"nothing recorded for suite {found.suite} in tenant {found.tenant!r}"
            + (f" ({', '.join(kept)})" if kept else "")
        )
    for case in found.cases:
        say("")
        say(f"case {case.id} · {case.kind}")
        say(f"  input:  {json.dumps(case.vars, ensure_ascii=False, sort_keys=True)}")
        for setup in case.setups:
            side = ""
            if found.pair is not None:
                side = "A " if setup.setup == found.pair[0] else "B "
            shaped = case.kind == "episode" and (setup.calls or setup.models)
            shape = f" · {episode_shape(setup)}" if shaped else ""
            say(f"  setup {side}{setup.setup[:8]}{shape}")
            if not setup.answers:
                say("    nothing recorded")
            for answer in setup.answers:
                # Equal answers one after the other are one line, counted:
                # never hidden, and the dates say when the run began and ended.
                times = (
                    f"  ×{answer.times}, through {answer.last_at or 'undated'}"
                    if answer.times > 1
                    else ""
                )
                say(
                    f"    {answer.first_at or 'undated'}  {answer.digest}{times}: "
                    f"{answer.text}"
                )
    say("")
    left = (
        f"not shown: {found.orphans} orphans, {found.detached} calls whose "
        f"episode is not among the files, {found.interrupted} interrupted "
        f"episodes, {found.oversize} over the ceiling of a recording, "
        f"{found.unreadable} files that are not readable recordings"
    )
    if found.since is not None:
        left += f", {found.undated} with no recorded_at"
    say(f"{_many(len(found.cases), 'case')}; {left}")
    return EXIT_OK


def _setup_value(value: SetupValue) -> str:
    """A setup's value as the view shows it: its first line, quoted, and its
    length where that line is not the whole of it. A list of messages is its
    first message's text and how many there are, never JSON with its quotes
    escaped."""
    shown = f'"{value.preview}"' + ("…" if value.clipped else "")
    if value.message_count is not None:
        many = "message" if value.message_count == 1 else "messages"
        return f"{shown} ({value.message_count} {many})"
    return f"{shown} ({value.chars} characters)" if value.clipped else shown


def _names_a_suite(spec: str) -> bool:
    """Whether `--suite` names a suite to load rather than the name of one
    that does not exist yet: a file that is there, a `.py` or `.toml` path,
    or `module:attribute`. Anything else is a name, and is never imported."""
    return (
        Path(spec).is_file()
        or spec.endswith((".py", SUITE_SUFFIX))
        or "/" in spec
        or ":" in spec
    )


def cmd_where(args: argparse.Namespace) -> int:
    """Where the project is and the next step, read from `.digline/`: the
    first of eleven states that holds, the counts that put it there, the
    command for the next step and the page that says more. Not a gate: it
    exits 0 whenever it could read the store. (`digline.host.where`)"""
    each: tuple[str, ...] | None = getattr(args, "each_root", None)
    if each is None:
        return _where_at(args, args.root)
    # No root was named and the file declares several, none of which the
    # command was started inside: one answer per root, each the answer
    # `--root <that root>` would give. (ADR 0070 §2)
    if args.json:
        emit(
            json.dumps(
                where_roots_json(
                    args.layout_file,
                    [(root, _where_json_at(args, root)) for root in each],
                ),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
        return EXIT_OK
    for index, root in enumerate(each):
        if index:
            say("")
        say(phrase(args.locale, "view.where.root", root=root, file=args.layout_file))
        _where_at(args, root)
    return EXIT_OK


def _where_found(args: argparse.Namespace, root_arg: str) -> tuple[Where, list[str]]:
    """What `where` reads at one root, and the `--root` flags its next command
    repeats."""
    root = Path(root_arg)
    suite: Suite | None = None
    module = None
    suite_file: Path | None = None
    if args.suite is not None:
        suite, loaded = load_suite(args.suite, root=root)
        _check_perimeter(suite, args.tenant, None)
        module = loaded.module
        suite_file = suite_file_of(args.suite, module)
    found = where(root, args.tenant, suite=suite, module=module, suite_file=suite_file)
    flags = [] if root_arg in ("", ".") else ["--root", root_arg]
    return found, flags


def _where_json_at(args: argparse.Namespace, root_arg: str) -> dict[str, object]:
    found, flags = _where_found(args, root_arg)
    return where_json(found, suite_arg=args.suite, root=flags)


def _where_at(args: argparse.Namespace, root_arg: str) -> int:
    """`where` at one root: the reading `digline where --root <root>` prints."""
    if args.json:
        emit(
            json.dumps(
                _where_json_at(args, root_arg),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
        return EXIT_OK
    found, flags = _where_found(args, root_arg)
    suite_named = args.suite is not None
    say(phrase(args.locale, where_title(found), **where_values(found, args.locale)))
    # The sentence `--json` carries as `next.say`, from the same function.
    say(where_said(found, suite_named=suite_named, locale=args.locale))
    for shape, count in found.shapes:
        say(f"  {shape.says()} · {count}")
    # A fact beside the state: a check no case is asked gates nothing, in any
    # state. (`digline.run.suite.idle_checks`)
    if found.idle_checks:
        say(
            phrase(
                args.locale,
                "view.where.idle_checks",
                checks=", ".join(found.idle_checks),
            )
        )
    # And the newest run's series, with what its runs spent: a fact
    # beside the state, as the check above is. (ADR 0073 §3)
    if found.series is not None:
        say(series_said(found.series, args.locale))
    command = where_command(found, args.suite, flags)
    if command:
        say(f"{phrase(args.locale, 'view.where.command')}: {shlex.join(command)}")
    for page, anchor in WHERE_DOCS[found.state]:
        say(f"{phrase(args.locale, 'view.where.docs')}: {docs_url(page, anchor)}")
    return EXIT_OK


def cmd_suggest(args: argparse.Namespace) -> int:
    """A first suite, proposed into `suite.proposed.toml` and never marked.

    Everything it says is on standard error, in digline's own words: no
    recorded text reaches either stream, so standard output carries nothing.
    What is read, proposed and refused is the host's. (ADR 0063)"""
    root = Path(args.root)
    if _names_a_suite(args.suite):
        if ":" not in args.suite and not Path(args.suite).is_file():
            raise UsageError(
                f"--suite {args.suite!r} is no file that is there: {SUITE_RULE}"
            )
        try:
            suite, loaded = load_suite(args.suite, root=root)
        except UsageError as exc:
            # A bare word is a suite here only because a file of that name is
            # in the directory, and a name meant for a suite that does not
            # exist yet lands here too. The refusal says why it was read as a
            # suite, and the rule that names --tenant and --repository.
            if args.suite.endswith((".py", SUITE_SUFFIX)) or any(
                mark in args.suite for mark in "/:"
            ):
                raise
            raise UsageError(
                Written.of(
                    exc,
                    "",
                    f". --suite {args.suite!r} was read as a suite because a "
                    f"file of that name is here: {SUITE_RULE}",
                    named=False,
                )
            ) from exc
        _check_perimeter(suite, args.tenant, None)
        suite_file = suite_file_of(args.suite, loaded.module)
        # `[suggest]` is read from a suite.toml alone. It names the model and
        # does not ask it: the assistant is called with `--model`, which wins,
        # or with `--assist`, which asks the model the suite names. A bare
        # `digline suggest` calls nothing, and says the command that would.
        # (ADR 0063 §4, as amended 2026-11-10)
        declared = (
            suggest_model(suite_file) if suite_file.suffix == SUITE_SUFFIX else None
        )
        if args.model is not None:
            model: str | None = args.model
            model_from = "--model" + (
                f", which wins over [suggest] in {suite_file.name}" if declared else ""
            )
        elif args.assist:
            if declared is None:
                raise UsageError(
                    f"--assist asks the model [suggest] names in a suite.toml, and "
                    f"{suite_file.name} names none: give --model instead"
                )
            model = declared
            model_from = f"[suggest] in {suite_file.name}, asked by --assist"
        else:
            model, model_from = None, ""
            if declared is not None:
                would = ["digline", "suggest", "--suite", args.suite, "--assist"]
                say(
                    f"assistant: not called. [suggest] in {suite_file.name} names "
                    f"{declared}, and is asked only with --assist: "
                    f"{shlex.join(would)}",
                    err=True,
                )
        done = suggest_for(
            root,
            suite,
            suite_file=suite_file,
            module=loaded.module,
            repository=args.repository,
            model=model,
            model_from=model_from,
            say=lambda line: say(line, err=True),
        )
    else:
        if args.assist:
            raise UsageError(
                "--assist asks the model [suggest] names in a suite.toml, and a "
                "suite that does not exist yet has none: give --model instead"
            )
        done = suggest_new(
            root,
            args.suite,
            tenant=args.tenant,
            repository=args.repository,
            here=Path.cwd(),
            model=args.model,
            say=lambda line: say(line, err=True),
        )
    for line in done.lines:
        say(line, err=True)
    return EXIT_OK


def cmd_record_status(args: argparse.Namespace) -> int:
    """Whether each tenant records, where, how much, and whether it stopped at
    its ceiling. Not a gate: it exits 0 whenever it could read the store.
    With `--suite`, how many of its recordings came after its last import:
    the tenant is the suite's where `--tenant` does not name one, and is asked
    for only where `--suite` is a name with no suite to read it from."""
    loaded = None
    if args.suite is not None:
        if args.tenant is None and not _names_a_suite(args.suite):
            raise UsageError(
                f"`digline record status --suite {args.suite}` needs --tenant: "
                "it is a name, not a suite file that declares one"
            )
        _, loaded = _record_suite(args)
    # The reading a program calls, so the command and the program cannot read
    # the recorder differently. (ADR 0087)
    tenants = record_status(Path(args.root), tenant=args.tenant, loaded=loaded)
    if args.json:
        emit(
            json.dumps(
                recorder_status_json(tenants),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            )
        )
        return EXIT_OK
    if not tenants:
        say(
            f"no tenant under {Path(args.root) / '.digline'} has a recorder "
            "switch or recordings"
        )
        return EXIT_OK
    for tenant in tenants:
        state = {
            "absent": "no switch file",
            "invalid": "switch file invalid",
            "valid": "recording on" if tenant.on else "recording off",
        }[tenant.switch]
        say(f"tenant {tenant.tenant!r} · {state}")
        say(f"  switch:     {tenant.switch_path}")
        if tenant.refusal is not None:
            say(f"  refused:    {tenant.refusal}")
        if tenant.switch == "absent":
            say(
                "  without a file, an application records only with "
                "DIGLINE_RECORD=1, and only in development"
            )
        if tenant.switch == "valid":
            # No line on what production would refuse: a file that declares
            # production is held to it and shows as refused above, and one
            # that does not is a development file, where it is noise.
            say(f"  values:     {_values_line(tenant)}")
        # Not under an invalid file, which keeps the recorder from writing:
        # the line would say where nothing goes. (P-1918)
        if tenant.switch != "invalid":
            say(f"  writes to:  {tenant.recordings_path}")
        # The size the ceiling is held against: the recordings as written.
        ceiling = "" if tenant.ceiling is None else f", ceiling {tenant.ceiling}"
        stopped = "; stopped at the ceiling" if tenant.stopped_at_ceiling else ""
        say(
            f"  size:       {_many(tenant.size, 'byte')} of recordings "
            f"(as written; disk use is higher){ceiling}{stopped}"
        )
        for suite in tenant.suites:
            if suite.import_not_read == "no_capture":
                since = (
                    "since the last import: not read, the suite declares no "
                    "capture source"
                )
            elif suite.imported is None:
                since = "since the last import: not read (pass --suite)"
            elif suite.imported:
                since = f"{suite.since_last_import} since the last import"
            else:
                since = f"never imported, {suite.since_last_import} in all"
            say(f"  suite {suite.suite}: {_suite_counts(suite)}; {since}")
            # The same sentence the import says at its head, from the same
            # reading of the recordings. (P-1671)
            earlier = status_setups_said(suite)
            if earlier is not None:
                say(f"    {earlier}")
            if suite.not_recorded:
                missed = ", ".join(
                    f"{reason} {n}" for reason, n in suite.not_recorded.items()
                )
                say(f"    not recorded: {missed}")
            if suite.noted:
                said = ", ".join(f"{what} {n}" for what, n in suite.noted.items())
                say(f"    recorded, and noted: {said}")
            if suite.from_gate:
                # The run's own calls, recorded by an application in another
                # process while a `digline run` was in progress: never listed,
                # imported or compared, and never deleted. (ADR 0058, 2026-11-05)
                say(
                    f"    {suite.from_gate} from gate runs, kept apart: not "
                    "listed, imported or compared"
                )
        if tenant.stale_gate_markers:
            runs = ", ".join(
                "unreadable" if run_id is None else run_id
                for run_id in tenant.stale_gate_markers
            )
            say(
                f"  gate markers: {len(tenant.stale_gate_markers)} left by a run "
                f"that did not remove it, untouched for more than "
                f"{int(STALE_SECONDS) // 60} minutes or dated in the future, and "
                f"ignored: {runs}"
            )
        if tenant.uncounted:
            who = (
                "1 process keeps"
                if tenant.uncounted == 1
                else f"{tenant.uncounted} processes keep"
            )
            say(
                f"  not counted: {who} recordings and no counts, so what "
                "was not recorded there is not known"
            )
        if tenant.unreadable:
            what = (
                "file that is not a recording"
                if tenant.unreadable == 1
                else "files that are not recordings"
            )
            say(f"  unreadable: {tenant.unreadable} {what}")
    return EXIT_OK


def _many(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def _suite_counts(suite: SuiteRecordings) -> str:
    """A suite's recordings, said only where they are: its calls, with how
    many were inside an episode and how many are orphans, and its episodes,
    with how many were interrupted. A suite of episodes whose calls name
    another suite says no *0 calls*, and one of calls says no *0 episodes*."""
    parts: list[str] = []
    if suite.calls or not suite.episodes:
        calls = _many(suite.calls, "call")
        if suite.inside_episodes:
            calls += f", {suite.inside_episodes} inside " + (
                "an episode" if suite.inside_episodes == 1 else "episodes"
            )
        parts.append(f"{calls}, {_many(suite.orphans, 'orphan')}")
    if suite.episodes:
        episodes = _many(suite.episodes, "episode")
        if suite.interrupted:
            episodes += f", {suite.interrupted} interrupted"
        parts.append(episodes)
    return ", ".join(parts)


#: Where `_Once` keeps every value an option was given while a command line is
#: read. `_Parser.parse_known_args` removes it before the namespace is
#: returned, so no reader ever sees it.
_GIVEN = "_digline_given_"


class _Once(argparse.Action):
    """`store`, keeping every value an option was given on the way.

    The value is stored as `store` stores it, so an option reads as it always
    did. Each one is also kept, under a reserved name, for
    `_Parser.parse_known_args` to compare once the line is read. (#567)
    """

    def __init__(
        self,
        option_strings: Sequence[str],
        dest: str,
        nargs: Any = None,
        const: Any = None,
        **kwargs: Any,
    ) -> None:
        # The checks `store`'s own class makes, which this one does not inherit.
        if nargs == 0:
            raise ValueError(
                f"{dest}: an option that stores a value cannot take zero of them; "
                "a flag is `store_true` or `store_const`"
            )
        if const is not None and nargs != argparse.OPTIONAL:
            raise ValueError(
                f"{dest}: a `const` is the value of an option given with none, "
                f"so it needs `nargs={argparse.OPTIONAL!r}`"
            )
        super().__init__(option_strings, dest, nargs=nargs, const=const, **kwargs)

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: str | Sequence[Any] | None,
        option_string: str | None = None,
    ) -> None:
        setattr(namespace, self.dest, values)
        key = _GIVEN + self.dest
        given: list[tuple[str, object]] = getattr(namespace, key, [])
        # A positional has no option string, and is consumed once anyway.
        name = self.option_strings[-1] if self.option_strings else self.dest
        setattr(namespace, key, [*given, (name, values)])


class _Parser(argparse.ArgumentParser):
    """argparse's parser, refusing a command line with the usage code.

    `error()` is argparse's own body with one number changed: 64, `EXIT_USAGE`,
    where argparse exits 2, which is `EXIT_UNJUDGED`, so a pipeline that
    mistyped a flag read *the run could not be judged*. ADR 0008 §1 declared 64
    for a bad flag from the start. Every subcommand's parser is one of these
    too, because `add_subparsers` builds them of the parent's type, and the
    tests run all thirteen. `exit()` is left alone: `--help` and `--version`
    end the process through it with 0, and they are answers, not refusals.

    **And it refuses an option given different values.** argparse keeps the
    last value of a repeated option and drops the others without a word, so
    `--suite a.py --suite b.py` measured `b.py` and never said `a.py` was gone
    (#567). A command line that says two things at once is the person's
    mistake, and guessing which one they meant is deciding for them in silence.
    The same value twice drops nothing and passes; values are compared as
    stored, after `type=`. An option declared `append` is repeatable by
    choice, and a flag takes no value, so neither is touched.

    **One place, not a list.** The constructor makes `_Once` the default
    action, for every `add_argument` without an `action=` and for an explicit
    `"store"`. An option added tomorrow is covered without anybody remembering
    to mark it, where `action=` on each option would be a list that ages.
    `register` is a public method of argparse but not a documented one. If it
    went away the parser would fail on the first command with an
    `AttributeError`, not quietly; if it stayed and stopped being consulted,
    the tests that repeat every option would go red.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.register("action", None, _Once)
        self.register("action", "store", _Once)

    # This accepts any namespace and returns `Any`. argparse's stub overloads
    # the method on the namespace's type, and the checker cannot match this
    # one signature to those overloads.
    def parse_known_args(  # pyright: ignore[reportIncompatibleMethodOverride]
        self, args: Sequence[str] | None = None, namespace: Any = None
    ) -> tuple[Any, list[str]]:
        parsed, extras = super().parse_known_args(args, namespace)
        for key in [name for name in vars(parsed) if name.startswith(_GIVEN)]:
            given: list[tuple[str, object]] = getattr(parsed, key)
            delattr(parsed, key)
            values = [value for _, value in given]
            if any(value != values[0] for value in values[1:]):
                named = ", ".join(repr(value) for value in values)
                self.error(
                    f"argument {given[0][0]}: given different values ({named}); "
                    "it takes one, so give it once"
                )
        return parsed, extras

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(EXIT_USAGE, f"{self.prog}: error: {message}\n")


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="digline",
        # Not `__doc__`. A module docstring is written for whoever opens the
        # file; `--help` is read by somebody who wants to know what to type.
        description=(
            "Check that an LLM's answers have not got worse, against a baseline "
            "in your repository, reporting how much the score moves on its own "
            "when you sample."
        ),
        epilog=(
            "Options for one command: digline <command> -h. Exit codes 0, 1 "
            "and 2 are verdicts, and each means digline ran: "
            "https://digline.dev/product/api/"
        ),
    )
    # Right after the parser and before the subcommands, so it is reachable as
    # `digline --version` and not only as a flag on one of them. `action=
    # "version"` prints and exits 0 inside argparse, which is why nothing in
    # `main()` dispatches on it.
    parser.add_argument(
        "--version",
        action="version",
        version=f"digline {__version__}",
        help="print the version and exit",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    def common(sub: argparse.ArgumentParser, *, suite_required: bool = True) -> None:
        sub.add_argument(
            "--suite",
            required=suite_required,
            help="path/to/suite.py[:attribute] or package.module[:attribute]",
        )
        sub.add_argument("--root", default=None, help=ROOT_HELP)
        sub.add_argument(
            "--tenant",
            help="verify the suite's tenant; never overrides"
            if suite_required
            else (
                "verify the suite's tenant; never overrides. Without --suite, "
                "the tenant whose pages to serve"
            ),
        )
        sub.add_argument(
            "--env", help="verify the suite's environment; never overrides"
        )

    def accepting_baseline_schema(sub: argparse.ArgumentParser) -> None:
        # On the two commands that spend: `run` calls the target and `rejudge`
        # the judge. The shape is `--accepting-pin`'s: a named number that must
        # match the one the refusal prints, defaulting to accepting nothing.
        # (#621)
        sub.add_argument(
            "--accepting-baseline-schema",
            type=int,
            default=None,
            metavar="N",
            dest="accepting_baseline_schema",
            help=(
                "spend although the baseline is at schema N, which this digline "
                "cannot read, so the run cannot be compared until it can; N "
                "must be the schema the refusal names, or the command is refused"
            ),
        )

    def document_locale(sub: argparse.ArgumentParser) -> None:
        # Mandatory for a *document*: its language has a recipient, and that is
        # not settled by omission.
        sub.add_argument("--locale", required=True, choices=LOCALES)

    def terminal_locale(sub: argparse.ArgumentParser) -> None:
        # Optional for *terminal output*, which is for the developer and follows
        # the runtime rule: English unless asked otherwise. The sentence stays
        # the same as the report's because both come from `headline()`; there is
        # no need to make the user restate it.
        sub.add_argument("--locale", default="en", choices=LOCALES)

    run_p = subparsers.add_parser("run", help="execute the suite and write a run")
    common(run_p)
    run_p.add_argument("--target", help="same syntax as --suite; defaults to 'target'")
    run_p.add_argument(
        "--meta",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="repeatable; recorded in Run.metadata, payload unless disclosed",
    )
    run_p.add_argument("--json", action="store_true")
    run_p.add_argument(
        "--resume",
        nargs="?",
        const=LATEST,
        metavar="KEY",
        help=(
            "finish a run that was started and never written; "
            "no KEY means the most recent one"
        ),
    )
    run_p.add_argument(
        "--keep-errors",
        action="store_true",
        help="with --resume: keep journalled errors instead of retrying them",
    )
    run_p.add_argument(
        "--case",
        action="append",
        default=[],
        metavar="ID",
        help=(
            "repeatable: measure this case alone, a partial measurement that "
            "promote and compare refuse and diff reads"
        ),
    )
    run_p.add_argument(
        "--samples",
        type=int,
        metavar="N",
        help=(
            "a partial measurement at N samples a case; without --case, every "
            "case. A floor N cannot reach is refused, never rescaled"
        ),
    )
    run_p.add_argument(
        "--min-agreement",
        metavar="RATIO",
        help=(
            'with --samples: the floor of this measurement, e.g. "7/10", where '
            "the suite's cannot be reached at N"
        ),
    )
    run_p.add_argument(
        "--max-cost",
        type=float,
        metavar="USD",
        help=(
            "stop the run, between two cases, once what it has measured it spent "
            "is above USD; the cases already run are kept for --resume"
        ),
    )
    run_p.add_argument(
        "--check",
        action="store_true",
        help=(
            "plan the run and stop before the first call: say the plan and the "
            "cost estimate run says, call no target, judge or provider, and "
            "write nothing. Exit 0 where the run would start; a run refused "
            "before its first call is refused the same way, 64. The target's "
            "and the judges' own preflight are not asked"
        ),
    )
    run_p.add_argument(
        "--series",
        metavar="NAME",
        help=(
            "name the series this run belongs to, written in Run.metadata as "
            "series=NAME; where, explain and the view add up a series' spend"
        ),
    )
    run_p.add_argument(
        "--max-cost-series",
        type=float,
        metavar="USD",
        help=(
            "with --series: refuse the run if the series' runs have "
            "spent USD or more, otherwise give the run what is left as its "
            "--max-cost, or --max-cost where that is lower"
        ),
    )
    accepting_baseline_schema(run_p)
    run_p.set_defaults(func=cmd_run)

    rej_p = subparsers.add_parser(
        "rejudge",
        help="judge a stored run's recorded answers again, declaring the source",
    )
    common(rej_p)
    rej_p.add_argument("--run", required=True, metavar="KEY", help=RUN_HELP)
    rej_p.add_argument(
        "--from-suite",
        metavar="NAME",
        help=(
            "judge a run of another suite of this tenant, by the suite's name and "
            "not its file: --run is then that suite's. Both must ask one target"
        ),
    )
    rej_p.add_argument("--target", help=TARGET_HELP)
    rej_p.add_argument(
        "--judge-samples",
        type=int,
        metavar="M",
        help=(
            "ask each judged check M times per recorded answer and report the "
            "judge's own range beside the calibration result; what each verdict "
            "records is unchanged (M >= 2)"
        ),
    )
    rej_p.add_argument(
        "--meta",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="repeatable; recorded in Run.metadata, payload unless disclosed",
    )
    rej_p.add_argument(
        "--reviewed",
        action="store_true",
        help=(
            "judge again the run's reviewed answers alone, under the suite as "
            "declared now: no target is called, and the verdicts are compared "
            "with the run's, paired by check name"
        ),
    )
    rej_p.add_argument("--json", action="store_true")
    accepting_baseline_schema(rej_p)
    rej_p.set_defaults(func=cmd_rejudge)

    cmp_p = subparsers.add_parser("compare", help="compare a run with the baseline")
    common(cmp_p)
    terminal_locale(cmp_p)
    cmp_p.add_argument("--run", required=True, metavar="KEY", help=RUN_HELP)
    cmp_p.add_argument(
        "--json",
        nargs="?",
        const="headline",
        choices=("headline", "full"),
        help="emit JSON: the headline alone, or 'full' to add the deltas",
    )
    cmp_p.set_defaults(func=cmd_compare)

    diff_p = subparsers.add_parser(
        "diff", help="report what differs between two runs; judges neither"
    )
    common(diff_p)
    # The terminal rule, not the document one: this writes to a terminal, and
    # `CLAUDE.md` splits the locale grade on document-against-terminal rather
    # than on the word "report". A future HTML diff document takes the mandatory
    # flag like every other document. (ADR 0008 §2)
    terminal_locale(diff_p)
    diff_p.add_argument("runs", nargs=2, metavar="RUN", help=RUN_HELP)
    # The value is **mandatory here and optional on `compare`**, and the
    # difference is forced rather than chosen. `compare` takes its run through
    # `--run`, so a bare `--json` has no positional to be confused with; `diff`
    # takes two positionals, and an optional-valued flag in front of them makes
    # argparse swallow the first run key as the flag's value — `digline diff
    # --json A B` becomes "invalid choice: A". Found by running it. A required
    # value is the one shape with no trap in it, at the cost of a shorthand.
    diff_p.add_argument(
        "--json",
        choices=("counts", "full"),
        help="emit JSON: 'counts' for the figures, 'full' to add every check",
    )
    diff_p.set_defaults(func=cmd_diff)

    list_p = subparsers.add_parser("list", help="list stored runs, newest first")
    common(list_p)
    list_p.set_defaults(func=cmd_list)

    mig_p = subparsers.add_parser(
        "migrate", help="bring stored runs and the baseline up to the current schema"
    )
    common(mig_p)
    mig_p.add_argument(
        "--dry-run",
        action="store_true",
        help="report what would change without writing anything",
    )
    mig_p.set_defaults(func=cmd_migrate)

    prom_p = subparsers.add_parser("promote", help="make a run the baseline")
    common(prom_p)
    prom_p.add_argument("--run", required=True, metavar="KEY", help=RUN_HELP)
    prom_p.add_argument(
        "--replacing",
        required=True,
        metavar="KEY",
        help=REPLACING_HELP,
    )
    prom_p.add_argument("--target", help=TARGET_HELP)
    prom_p.add_argument(
        "--accepting-pin",
        action="append",
        default=[],
        metavar="PATH",
        dest="accepting_pins",
        help=(
            "accept the drift or loss of this pinned file, once per path; "
            "the paths must be exactly the ones the comparison implicates, "
            "or the promotion is refused and the refusal names them"
        ),
    )
    prom_p.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="CASE",
        dest="excluding",
        help=(
            "leave this case out of the reference, once per case: a case the "
            "run carries, which the suite no longer declares or still declares "
            "as a case of its own, never a reviewed answer, a canary or a "
            "calibration case; the reference records it with --by and the "
            "time, and the run is not touched. Refused for every case of a run "
            "with run-level checks: an aggregate counted the case, and a "
            "reference holds no figure its own cases did not produce; run the "
            "suite again"
        ),
    )
    prom_p.add_argument(
        "--accept-contradiction",
        action="append",
        default=[],
        metavar="CASE",
        dest="accepting",
        help=(
            "accept the judge's contradiction of the person on this reviewed "
            "answer, once per case: only where the judge could not hold its "
            "verdict steady, its samples split or the suite's runs disagreed; "
            "recorded in the reference with --by and the time, for this run "
            "alone"
        ),
    )
    prom_p.add_argument(
        "--by",
        metavar="NAME",
        help=(
            "with --exclude or --accept-contradiction, mandatory: your own "
            "name, recorded beside each case; never read from git or the "
            "environment"
        ),
    )
    prom_p.add_argument(
        "--check",
        action="store_true",
        help=(
            "say what promote would write, or the refusal it would give, and "
            "write nothing: exit 0 where it would write, 1 where it would "
            "refuse. The target is loaded as promote loads it"
        ),
    )
    prom_p.add_argument(
        "--json",
        action="store_true",
        help="with --check, print the check as JSON for a program",
    )
    prom_p.set_defaults(func=cmd_promote)

    ref_p = subparsers.add_parser(
        "reference",
        help=(
            "hold the reference in force against the suite in force, from its "
            "document alone: no run is read and no target called"
        ),
    )
    common(ref_p)
    ref_p.add_argument("--target", help=TARGET_HELP)
    ref_p.add_argument(
        "--json", action="store_true", help="print the check as JSON for a program"
    )
    ref_p.set_defaults(func=cmd_reference)

    del_p = subparsers.add_parser(
        "delete",
        help="remove a run, its journal legs and its replays across the tenant",
    )
    common(del_p)
    del_p.add_argument(
        "--run",
        required=True,
        metavar="KEY",
        help=(
            "the run's key, written out; 'latest' is refused, because a delete "
            "must be repeatable on the key it started from"
        ),
    )
    del_p.set_defaults(func=cmd_delete)

    reg_p = subparsers.add_parser(
        "register",
        help="record a person's disposition about a comparison; commit the line",
    )
    common(reg_p)
    reg_p.add_argument("--run", required=True, metavar="KEY", help=RUN_HELP)
    reg_p.add_argument(
        "--disposition",
        required=True,
        choices=DISPOSITIONS,
        help="what a person decided about this run's comparison; no default",
    )
    reg_p.set_defaults(func=cmd_register)

    view_p = subparsers.add_parser(
        "view",
        help="browse stored runs and compare any two; promotes nothing",
        # `--allow-promote` is watched by name — the Claude Code plugin's hook
        # asks a person before any command carrying it — and argparse accepts
        # every unambiguous prefix of an option, so `--a` started the same
        # promoting server with no ask. Refusing abbreviations here makes the
        # full word the only spelling, which is what makes a match on the word
        # complete. On `view` only: `--loc` for `--locale` is a convenience
        # people rely on, and nothing else is guarded by a name.
        # (0.20.0 delta-pass, F-1)
        allow_abbrev=False,
    )
    # `--suite` is optional here alone: without it the server serves a
    # tenant's pages, *Where you are* first, which say the first steps before
    # any suite exists.
    common(view_p, suite_required=False)
    view_p.add_argument("--port", type=int, default=VIEW_PORT, help="bind port")
    view_p.add_argument("--target", help=TARGET_HELP)
    view_p.add_argument(
        "--allow-promote",
        action="store_true",
        help=(
            "serve the promote button and POST /promote, for the browser that "
            "opens the address it prints; without it there is neither, for "
            "every run and for as long as the server is up"
        ),
    )
    view_p.add_argument(
        "--allow-record",
        action="store_true",
        help=(
            "serve the recorder's two writes, the switch on and off and "
            "recorded answers imported, for the browser that opens the address "
            "it prints; without it the recorder's pages only read"
        ),
    )
    view_p.add_argument(
        "--allow-run",
        action="store_true",
        help=(
            "serve the form that launches a partial measurement of the suite, "
            "a few cases at the samples chosen, and POST /run, and the proposal's "
            "page, which changes the numbers in suite.proposed.toml and measures "
            "its checks, for the browser that opens the address it prints; needs "
            "--suite and --max-cost, and without it the page runs nothing"
        ),
    )
    view_p.add_argument(
        "--max-cost",
        type=float,
        metavar="USD",
        help=(
            "with --allow-run, the ceiling of every run the page launches: each "
            "stops, between two cases, once what it has measured it spent is "
            "above USD. The page's form cannot raise it"
        ),
    )
    view_p.set_defaults(func=cmd_view)

    exp_p = subparsers.add_parser(
        "explain", help="read a run back at length; compares if there is a baseline"
    )
    common(exp_p)
    # The terminal rule, like `compare` and `diff`. There is no `--out`, and
    # that is what keeps the rule honest rather than an oversight: a reading
    # written to a file has a recipient who did not choose English, and the
    # locale becomes mandatory the way `report`'s is. (ADR 0012 §7)
    terminal_locale(exp_p)
    exp_p.add_argument("--run", required=True, metavar="KEY", help=RUN_HELP)
    exp_p.add_argument(
        "--json",
        action="store_true",
        help="emit the fact list the prose is rendered from, instead of the prose",
    )
    exp_p.add_argument(
        "--show-held-out",
        action="store_true",
        help=(
            "name the held-out answers in the agreement reading, each "
            "disagreement with the judge's reason: read before the rubric is "
            "frozen, they are no longer held out"
        ),
    )
    exp_p.set_defaults(func=cmd_explain)

    log_p = subparsers.add_parser(
        "log",
        help="which model answered, read down the stored runs; never a gate",
    )
    common(log_p)
    # A terminal, so the terminal rule — like `compare`, `diff` and `explain`.
    terminal_locale(log_p)
    log_p.add_argument(
        "--since",
        metavar="WHEN",
        help="a date (2026-09-14) or an instant with a time zone; inclusive",
    )
    log_p.add_argument(
        "--until",
        metavar="WHEN",
        help="a date or an instant with a time zone; inclusive",
    )
    log_p.add_argument(
        "--json",
        action="store_true",
        help="emit the reading the lines are rendered from, instead of the lines",
    )
    log_p.set_defaults(func=cmd_log)

    rec_p = subparsers.add_parser(
        "record",
        help="switch the recorder on or off for a tenant, or read its status",
        # `--good` and `--bad` are watched by name, as `view --allow-promote`
        # is: the Claude Code plugin's hook asks a person before an import
        # that writes, and a prefix argparse took for them would pass it in
        # silence. So the full word is the only spelling. (ADR 0059 §1)
        allow_abbrev=False,
    )
    rec_p.add_argument(
        "action",
        choices=("on", "off", "status", "import", "revise", "compare", "proxy"),
        help=(
            "on and off write .digline/<tenant>/recorder.toml; status reads it "
            "and the tenant's recordings, and is never a gate; import lists a "
            "suite's recorded cases, or writes the ones named; revise writes a "
            "person's verdict after review beside the one she gave blind; "
            "compare shows a "
            "suite's recorded answers by case and by setup, and writes nothing; "
            "proxy forwards an application's calls from 127.0.0.1 and records "
            "them as the recorder in process does"
        ),
    )
    rec_p.add_argument(
        "--tenant", help="the tenant; required by on and off, every tenant for status"
    )
    rec_p.add_argument("--root", default=None, help=ROOT_HELP)
    rec_p.add_argument(
        "--production",
        action="store_true",
        help=(
            "on only: the application resolves its tenant per request; refuse "
            "the file unless it declares --sample, --redact and --ceiling"
        ),
    )
    rec_p.add_argument(
        "--sample",
        type=float,
        help="on only: the share of calls recorded, above 0 and at most 1",
    )
    rec_p.add_argument(
        "--redact", help="on only: the redaction; 'none' is the one implemented"
    )
    rec_p.add_argument(
        "--ceiling", type=int, help="on only: bytes the tenant's recordings may reach"
    )
    rec_p.add_argument(
        "--interval",
        type=float,
        help="on only: seconds between two looks at the file",
    )
    rec_p.add_argument(
        "--json",
        action="store_true",
        help=(
            "import, status and compare: emit what the lines are rendered "
            "from; for import, the listing alone, counts and shapes; for "
            "compare, digests and never the recorded text"
        ),
    )
    rec_p.add_argument(
        "--suite",
        help=(
            "import, status and compare: path/to/suite.py[:attribute]; for "
            "import and status, a suite.py that declares Suite.capture"
        ),
    )
    rec_p.add_argument(
        "--case",
        metavar="ID",
        help=(
            "compare and revise: one case, by the id compare and import print; "
            "for revise, the reviewed answer whose verdict changes"
        ),
    )
    rec_p.add_argument(
        "--since",
        metavar="WHEN",
        help=(
            "compare only: the recordings made at or after an instant, written "
            "as recorded_at is, with its offset"
        ),
    )
    rec_p.add_argument(
        "--setup",
        nargs=2,
        metavar=("A", "B"),
        help=(
            "compare only: two setups, by the eight characters compare prints, "
            "shown side by side"
        ),
    )
    rec_p.add_argument(
        "--show-setup",
        action="store_true",
        help="compare only, with --setup: the keys the two setups differ on",
    )
    rec_p.add_argument(
        "--good",
        action="append",
        nargs="?",
        const="",
        metavar="ID",
        help=(
            "import: write this recorded answer as reviewed good, by the id the "
            "listing prints, once per answer; an answer awaiting a verdict is "
            "given it. revise: the verdict after review is good, with no id"
        ),
    )
    rec_p.add_argument(
        "--bad",
        action="append",
        nargs="?",
        const="",
        metavar="ID",
        help=(
            "import: write this recorded answer as reviewed bad, by the id the "
            "listing prints, once per answer; an answer awaiting a verdict is "
            "given it. revise: the verdict after review is bad, with no id"
        ),
    )
    rec_p.add_argument(
        "--choose",
        action="append",
        metavar="ID",
        help=(
            "import only: write this recorded answer awaiting a person's "
            "verdict, to be judged first by the judge alone; once per answer"
        ),
    )
    rec_p.add_argument(
        "--carry",
        action="store_true",
        help=(
            "import only: for each answer reviewed under an earlier setup, write "
            "the setup in force's newest answer to the same question awaiting a "
            "verdict, held out where it was; no verdict is carried"
        ),
    )
    rec_p.add_argument(
        "--held-out",
        action="store_true",
        help=(
            "import only: the answers this invocation writes are held out, to "
            "test the rubric rather than tune it; held in by default"
        ),
    )
    rec_p.add_argument(
        "--held-in",
        metavar="ID",
        help=(
            "revise only: move this held-out case among the held-in answers, "
            "with --by; its verdicts then count in the held-in figures"
        ),
    )
    rec_p.add_argument(
        "--whole",
        action="store_true",
        help=(
            "import only: the verdict is about the whole answer, and every "
            "judged check runs on it, rather than about the source's check"
        ),
    )
    rec_p.add_argument(
        "--failing",
        action="append",
        metavar="CHECK",
        help=(
            "import and revise: on a no about the whole answer, a judged check "
            "the person expected to fail; once per check"
        ),
    )
    rec_p.add_argument(
        "--from",
        dest="taken_from",
        metavar="_unassigned",
        help=(
            "import only: list the calls that named no suite, `_unassigned`, "
            "as --suite's, under its capture declaration; they stay where they "
            "are"
        ),
    )
    rec_p.add_argument(
        "--by",
        metavar="NAME",
        help=(
            "import only, mandatory with --good or --bad: your own name, the "
            "mark the cases carry; never read from git or the environment"
        ),
    )
    rec_p.add_argument(
        "--app",
        help=(
            "proxy only: the app a call with no X-Digline-App is filed under (proxy)"
        ),
    )
    rec_p.add_argument(
        "--port",
        type=int,
        help="proxy only: the port on 127.0.0.1 (8787); 0 takes a free one",
    )
    rec_p.add_argument(
        "--upstream",
        action="append",
        metavar="ROUTE=URL",
        help=(
            "proxy only: where a route goes, for a gateway or a compatible "
            "endpoint, e.g. openai=https://example.test/v1; once per route"
        ),
    )
    rec_p.add_argument(
        "--episode-idle",
        type=float,
        metavar="SECONDS",
        help=(
            "proxy only: seconds without a call after which an episode off the "
            "wire is closed and written (30)"
        ),
    )
    rec_p.set_defaults(func=cmd_record)

    where_p = subparsers.add_parser(
        "where",
        help="where the project is, and the command for the next step",
    )
    where_p.add_argument(
        "--tenant", required=True, help="the tenant whose .digline/ is read"
    )
    where_p.add_argument(
        "--suite",
        help=(
            "path/to/suite.py, path/to/suite.toml or module:attribute; without "
            "it, only the states read from the recordings can hold"
        ),
    )
    where_p.add_argument("--root", default=None, help=ROOT_HELP)
    where_p.add_argument(
        "--json",
        action="store_true",
        help="the same reading for a program: the state, its counts, the next step",
    )
    terminal_locale(where_p)
    where_p.set_defaults(func=cmd_where)

    sug_p = subparsers.add_parser(
        "suggest",
        help="propose a first suite from the recordings, into suite.proposed.toml",
    )
    sug_p.add_argument(
        "--suite",
        required=True,
        help=(
            "path/to/suite.py, path/to/suite.toml or module:attribute; or the "
            "name of a suite that does not exist yet, with --tenant and "
            "--repository"
        ),
    )
    sug_p.add_argument("--root", default=None, help=ROOT_HELP)
    sug_p.add_argument(
        "--tenant",
        help=(
            "verify the suite's tenant; never overrides. Mandatory for a "
            "suite that does not exist yet"
        ),
    )
    # No default and no `choices`: the regime is the person's to say, and the
    # host refuses a missing or another value by name. (ADR 0063 §1)
    sug_p.add_argument(
        "--repository",
        metavar="private|public",
        help=(
            "the regime of the proposed [capture], for a suite that does not "
            "exist yet; refused where the suite exists"
        ),
    )
    sug_p.add_argument(
        "--model",
        metavar="PROVIDER/MODEL",
        help=(
            "the assistant that writes the rubrics, the reasons, the limits and "
            "a counterexample into the proposal; wins over [suggest] in a "
            "suite.toml. Without it or --assist, no model is called"
        ),
    )
    sug_p.add_argument(
        "--assist",
        action="store_true",
        help=(
            "ask the assistant [suggest] model names in the suite.toml; a model "
            "named there is never asked without this flag or --model"
        ),
    )
    sug_p.set_defaults(func=cmd_suggest)

    rep_p = subparsers.add_parser("report", help="render the report")
    common(rep_p)
    document_locale(rep_p)
    rep_p.add_argument("--run", required=True, metavar="KEY", help=RUN_HELP)
    rep_p.add_argument("--out", help="write here instead of stdout")
    rep_p.add_argument(
        "--redacted", action="store_true", help="redact the run before rendering"
    )
    rep_p.set_defaults(func=cmd_report)

    return parser


def entry() -> int:
    """The `digline` command: the process's own entry, which `pyproject.toml`'s
    script and `python -m digline.cli` call.

    The same command as `main()`, except that standard output is not given back
    when it ends. The process is about to exit, and what the user's code writes
    between now and then, from a thread, an `atexit` handler or a `__del__`,
    belongs on standard error with the rest of what it printed. (ADR 0043 §8,
    amended 2026-10-18)
    """
    return _command(None, give_back=False)


#: What `--root` says in `-h`, on every command that takes it.
ROOT_HELP = (
    "directory holding .digline/ (default: the root digline.toml declares, "
    "found from here up to the repository's top, else the working directory)"
)


def _settle_root(args: argparse.Namespace) -> None:
    """`--root`, settled once before the command runs: as given, or the root
    `digline.toml` declares, or the working directory where there is none.

    A root chosen by the file is written back as the path from here, so every
    command that repeats `--root` in a next step repeats what would choose
    it. `--root` given wins, and the note says so where the file declares other
    roots. With several roots, none named and none containing the working
    directory, `where` without `--suite` answers for each, and every other
    command is refused with the roots listed. (ADR 0070 §2)"""
    if not hasattr(args, "root"):
        return
    start = Path.cwd()
    try:
        chosen = choose_root(start, args.root)
    except ManyRootsError as exc:
        if exc.layout is not None and args.func is cmd_where and args.suite is None:
            args.each_root = tuple(
                os.path.relpath(one.path, start) for one in exc.layout.roots
            )
            args.layout_file = os.path.relpath(exc.layout.file, start)
            args.root = None
            return
        raise
    if chosen.note is not None:
        say(f"digline: {chosen.note}", err=True)
    if args.root is None:
        args.root = os.path.relpath(chosen.root, start)


def main(argv: Sequence[str] | None = None) -> int:
    """The command, for a caller inside its own process: standard output is
    given back when the command ends, whatever `argv` is."""
    return _command(argv, give_back=True)


def _command(argv: Sequence[str] | None, *, give_back: bool) -> int:
    # No bytecode written anywhere for the duration of this process. Running an
    # evaluation must not leave artifacts in the user's tree — new untracked
    # files make a repository dirty, and digline would then report every run
    # of its own making as unreproducible.
    sys.dont_write_bytecode = True

    args = build_parser().parse_args(argv)
    try:
        _settle_root(args)
        # From here the user's code may run, so standard output is digline's
        # alone and what that code prints goes to standard error. Around the
        # command and not around each call into the suite, so no window has to
        # be remembered. After the parser, whose `--help` is digline's answer
        # on standard output. (ADR 0043 §8, amended 2026-10-18)
        with own_stdout(give_back=give_back):
            code = int(args.func(args))
        # After the command, on standard error and never in what it wrote: a
        # command that does not call the target says so when the suite was slow
        # to import. `run` calls it, and is the one that may. (ADR 0071)
        if args.func is not cmd_run or getattr(args, "check", False):
            for note in slow_import_notes():
                say(f"digline: {note}", err=True)
        return code
    except UsageError as exc:
        say(f"digline: {exc}", err=True)
        return EXIT_USAGE
    # Every refusal digline raises on purpose, from the classification rather
    # than listed here — so a refusal type added anywhere reaches a person as
    # its sentence, not as a traceback, without this line being touched. A
    # refusal written in words is a `RefusedError`. A bare `ValueError` is not
    # one, so it is not here: it falls through to 70 below, because the type is
    # the only thing that says *on purpose* (friction 59, ADR 0041 §4.2).
    # `OSError` is where `FileNotFoundError`, one of its subclasses, was: a file
    # that could not be read is the environment, as the store's
    # `DirectoryUnreadableError` already says of a directory. (ADR 0041 §4)
    except (*REFUSALS, OSError) as exc:
        # They are the user's to fix: a crossed perimeter, a moved configuration
        # or baseline, a run that could not judge, a file that cannot be read.
        named = "" if isinstance(exc, SAID_ALONE) else f"{type(exc).__name__}: "
        say(f"digline: {named}{exc}", err=True)
        return EXIT_USAGE
    # Anything else was anticipated by nobody. It exits 70 and never 1, which
    # is "worse" and was Python's default here: a gate that measured nothing
    # must not pass, and must not report a regression either. The traceback is
    # the report, so it is printed, a line at a time through `say`, because an
    # exception's message can quote a document. `KeyboardInterrupt` is not an
    # `Exception` and keeps its behaviour: Ctrl-C is the person who owns the
    # process. (ADR 0041 §2, §5)
    except Exception:
        for line in traceback.format_exc().splitlines():
            say(line, err=True)
        say(
            "digline: the failure above was not anticipated. It is not a verdict "
            f"on the suite (exit {EXIT_INTERNAL}).",
            err=True,
        )
        return EXIT_INTERNAL
    # Code digline ran asked to end the process: a target, a check, a judge,
    # anything the suite reaches once it has loaded. The command stops, as
    # asked, but the exit code is digline's contract with whoever invoked it,
    # so it is refused with the location. `sys.exit(0)` from a target used to
    # make `run` exit 0 with no run written, and `compare --run latest` then
    # passed on the baseline alone. One raised by digline itself is left
    # alone. (ADR 0041 §4.3)
    except SystemExit as exc:
        refused = refused_exit(exc)
        if refused is None:
            raise
        say(f"digline: {refused}", err=True)
        return EXIT_USAGE


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(entry())
