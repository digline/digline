"""The comparison, as rows in pytest's own report. (ADR 0013)

One item per check — one assertion on one case — because that is digline's own
unit of verdict. Anything coarser would fold several verdicts into one here, in
a front end, under a rule no record governs and no test in `digline.core` can
see.

Four states, and the fourth is the reason this is worth doing at all:

    fine              passed
    worse             FAILED
    could not judge   ERROR      (raised in setup(): an exception in runtest()
                                  is a failure whatever its type)
    suspended         SKIPPED    with the reason the suite declared

The exit code cannot express a suspension — it never fails, so it disappears
into `0`. pytest has carried exactly that idea since it was written.

**Nothing here computes a number or composes a sentence.** Every score comes
from `digline.core`, every line from `digline.report`, every file from
`digline.host`. If that stops being true this package has become a fork of the
product with a nicer report, which is the thing ADR 0013 exists to prevent.

There is no promote surface. Not disabled, not gated: absent, the way it is
absent from `digline-mcp` (ADR 0011 §1), and `tests/test_no_promote.py` sweeps
these sources to keep it that way.
"""

from __future__ import annotations

import os
import sys
import traceback
import warnings
from collections.abc import Generator, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from digline.core import AssertionDelta, Comparison, ScaleLost, Verdict
    from digline.host import Loaded
    from digline.run import Suite
    from digline.store import ResultStore

# **digline is imported inside the hooks, not here**, and the reason is
# measured rather than tidy-minded.
#
# A `pytest11` entry point is loaded at pytest startup in *every* environment
# where this package is installed, including projects that never name a suite.
# Importing digline at module level pulled 44 modules — the core, the store,
# the driver, the report, the host, and `jsonschema` behind the assertions —
# into every one of those runs: 138 ms against 88 ms for a bare collection on
# an unrelated project, a 50 ms tax on a command people press hundreds of times
# a day. ADR 0013 §8 says this plugin is inert when no suite is named, and
# inert has to mean the startup too, not only the output.
#
# So the imports live inside the four functions that actually reach for
# them, all of which run only once a suite has been named. `from __future__
# import annotations` makes every annotation in this file a string, so the
# TYPE_CHECKING block above is all a type checker needs.

__all__: list[str] = []

#: The locale of everything this plugin prints. Fixed, and not a flag.
#:
#: `CLAUDE.md` draws the line between a *document* and a *terminal*: `report
#: --locale` is mandatory because a document has a recipient who did not choose
#: English, and `compare --locale` defaults to `en` like every other terminal
#: output. pytest's report is a terminal. `digline-mcp` made the same call for
#: the same reason — a caller who wants the customer's sentence renders the
#: report, which takes a mandatory locale.
LOCALE = "en"

#: The suite-scope name a run-level verdict carries, since it belongs to no case.
RUN_SCOPE = "<run>"

#: Set by `pytest_collection_modifyitems`, read by `pytest_terminal_summary`.
#: On the config's stash rather than a module global: a module global is shared
#: by every `Config` in the process, and `pytester` runs several in one.
#: Each named suite, by the nodeid of its `DiglineSuite` node, with what was
#: opened for it: the summary prints its headline and its `latest` note, each
#: under the path pytest prints for the suite's rows.
SUITES: pytest.StashKey[list[tuple[str, _Opened]]] = pytest.StashKey()


# --------------------------------------------------------------------------- #
# The options: pointing at the suite, and nothing else
# --------------------------------------------------------------------------- #


def pytest_addoption(parser: pytest.Parser) -> None:
    """Two ways to name a suite and one flag that spends money. (ADR 0013 §5)

    No threshold, no tolerance, no locale: the committed baseline is the only
    reference this plugin has, and a flag that could move a bar would dissolve
    that in the one place it is least visible — a CI invocation line.

    An ini option rather than a `[tool.digline]` block because this *is* pytest
    configuration: it lives where the rest of a project's pytest settings live,
    and a reader who knows pytest knows where to look.
    """
    group = parser.getgroup("digline", "digline: gate on a committed baseline")
    group.addoption(
        "--digline-suite",
        action="append",
        default=[],
        metavar="PATH",
        dest="digline_suite",
        help="a digline suite to gate on; repeatable. Overrides digline_suites",
    )
    group.addoption(
        "--digline-root",
        default=None,
        metavar="DIR",
        dest="digline_root",
        help=(
            "the root holding .digline/ (default: the root digline.toml "
            "declares, found from where pytest started up to the repository's "
            "top, else pytest's rootdir)"
        ),
    )
    group.addoption(
        "--digline-run",
        action="store_true",
        default=False,
        dest="digline_run",
        help=(
            "run each suite before comparing. THIS CALLS YOUR PROVIDER AND "
            "SPENDS MONEY: the planned call count is printed before the first "
            "call. Without it, this plugin compares the latest stored run and "
            "makes no network call at all"
        ),
    )
    parser.addini(
        "digline_suites",
        type="paths",
        default=[],
        help="digline suites this repository gates on, one per line",
    )


def pytest_configure(config: pytest.Config) -> None:
    """The one refusal, and it is here rather than at collection so that it
    happens before anything can be called. (ADR 0013 §2)

    `--collect-only` exists to list test names. A plugin that spent a hundred
    model calls answering it would be the worst defect this package could ship,
    and the person who types `--co` after `--digline-run` is always doing it to
    find out what *would* happen.
    """
    config.stash[SUITES] = []
    if config.getoption("digline_run") and config.option.collectonly:
        raise pytest.UsageError(
            "--digline-run calls your provider and --collect-only exists to "
            "list test names without running anything. Drop one of the two: "
            "`--collect-only` alone lists the checks against the run already "
            "stored, and costs nothing."
        )


def pytest_report_header(config: pytest.Config) -> str | None:
    """One line, and only when a suite was named. (ADR 0013 §8)"""
    specs = _specs(config)
    if not specs:
        return None
    how = "running then comparing" if config.getoption("digline_run") else "comparing"
    return f"digline: {how} {len(specs)} suite(s) against the committed baseline"


def _specs(config: pytest.Config) -> Sequence[str]:
    """The suites to gate on. The command line wins, whole, over the ini.

    Whole and not merged: a developer narrowing a run to one suite means that
    suite instead of the configured set, and a flag that added to a list would
    make narrowing impossible to express.
    """
    given: list[str] = list(config.getoption("digline_suite") or [])
    if given:
        return given
    return [str(path) for path in config.getini("digline_suites")]


# --------------------------------------------------------------------------- #
# Collection: the comparison, once per suite
# --------------------------------------------------------------------------- #


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(
    session: pytest.Session, config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Add this repository's checks to whatever pytest already collected.

    **Inert when no suite is named** (ADR 0013 §8): `_specs` is empty, the loop
    does not run, and a repository that has not asked for this plugin cannot
    tell it is installed. That is not politeness — `uv sync --all-packages`
    installs this package into digline's own development environment, so its
    entry point is active for the suite that judges it.

    `tryfirst` because `-k`, `-m` and `--last-failed` are themselves
    implementations of this hook: items appended after they have run are items
    they never saw, and selection would silently stop applying to exactly the
    rows this plugin exists to add.

    Injected here rather than by making the suite an initial path, which would
    make pytest's own python plugin collect the file as a test module and
    **import the user's suite a second time** — a module with an import-time
    side effect would perform it twice.
    """
    #: The nodeid a file had before its suites carried their attribute,
    #: mapped to the nodeids that replaced it: what a stale `--deselect` named.
    renamed: dict[str, list[str]] = {}
    specs = _specs(config)
    _refuse_the_same_suite_twice(specs)
    # The modules pytest collected as tests drove the run: they are its caller,
    # not something it called, so a suite's count leaves them out. Read before
    # this hook adds a row, so only pytest's own items are asked. (ADR 0052,
    # decision 2, amended 2026-10-26; #623)
    callers = frozenset(
        module.__name__
        for item in items
        if (module := getattr(item, "module", None)) is not None
    )
    for spec in specs:
        opened = _open(spec, config, callers=callers)
        node = _suite_node(session, spec, opened, renamed)
        items.extend(node.collect())
        config.stash[SUITES].append((node.nodeid, opened))
    _warn_on_stale_deselects(config, renamed)


def _refuse_the_same_suite_twice(specs: Sequence[str]) -> None:
    """Two specs that resolve to one suite are refused, before any suite loads.

    Naming a suite twice asks for nothing: the same rows collected twice, two
    identical `FAILED` lines, two identical summary lines (#566). Two suites
    from one file are not one suite, and stay allowed (#571). Refused before
    the first load, so that `--digline-run` has called no target by the time
    the session stops. The specs are the user's own text, so the message passes
    through `visible()`.
    """
    if len(specs) < 2:
        # Inert with no suite named: digline is not imported (ADR 0013 §8).
        return
    from digline.report import visible

    seen: dict[tuple[str, str | None], str] = {}
    for spec in specs:
        identity = _suite_identity(spec)
        if identity in seen:
            raise pytest.UsageError(
                visible(
                    f"{seen[identity]!r} and {spec!r} name the same suite. A "
                    "suite is gated once in a session: name it once."
                )
            )
        seen[identity] = spec


def _suite_identity(spec: str) -> tuple[str, str | None]:
    """The suite a spec resolves to, by the loader's rule and without loading.

    `host.loader.load_suite`: a `.toml` spec is a file and has no attribute. A
    `file.py[:attribute]` spec, or one with a path separator, is a file
    resolved from the working directory, with `SUITE_ATTR` when no attribute
    is given. Anything else is a dotted module name, compared as written: which
    file it imports is known only by importing it, and this runs before any
    import, so `pkg.mod:suite` and `pkg/mod.py:suite` are not seen as one.

    **A copy of the loader's rule, declared and pinned.** It mirrors
    `host.loader.load_suite`, `_split` and the file-or-module test in
    `_import`. If those change, this follows, and so do `_path_of` and
    `_attribute_of`. `test_spec_rule_mirrors_the_loader.py` compares all
    three with what the loader does, so a change there turns red rather than
    leaving the copies to drift. A public function in `digline.host` would
    remove the copy and raise this plugin's floor.
    """
    from digline.host import SUITE_ATTR, SUITE_SUFFIX

    if spec.endswith(SUITE_SUFFIX):
        return str(Path(spec).resolve()), None
    head, sep, tail = spec.rpartition(":")
    module_part, attribute = (
        (head, tail) if sep and tail.isidentifier() else (spec, None)
    )
    if module_part.endswith(".py") or "/" in module_part or "\\" in module_part:
        module_part = str(Path(module_part).resolve())
    return module_part, attribute or SUITE_ATTR


def _suite_node(
    session: pytest.Session, spec: str, opened: _Opened, renamed: dict[str, list[str]]
) -> DiglineSuite:
    """The suite's node, named by its attribute when the spec has one.

    Two suites from one file, `both.py:support` and `both.py:billing`, would
    otherwise be two nodes at one path with identical nodeids, and `-k`,
    `--deselect` and `--lf` could not tell their rows apart (#566). The node
    built first is the one pytest names from the path alone: its nodeid is
    pytest's rendering of that path, which this does not restate, and the
    attribute is appended to it.
    """
    node = _child(session, DiglineSuite, path=opened.path, opened=opened)
    attribute = _attribute_of(spec)
    if attribute is None:
        return node
    named = _child(
        session,
        DiglineSuite,
        path=opened.path,
        opened=opened,
        nodeid=f"{node.nodeid}:{attribute}",
        name=f"{node.name}:{attribute}",
    )
    renamed.setdefault(node.nodeid, []).append(named.nodeid)
    return named


class DiglineWarning(pytest.PytestWarning):
    """Every warning this plugin emits, and only those.

    A category of its own, so that a person or a test can ask for this
    plugin's warnings alone: `-W error::pytest_digline.plugin.DiglineWarning`
    stops a session on ours and on nobody else's. A subclass of
    `pytest.PytestWarning`, so a filter written for that, as every one was
    before this class, still takes ours. `PytestWarning` alone cannot tell the
    two apart: pytest's own deprecations derive from it, and a third party's
    plugin that imports a deprecated name of pytest's emits one at load.
    Reached by its module path and not exported, as nothing in this package
    is.
    """


def _warn_on_stale_deselects(
    config: pytest.Config, renamed: dict[str, list[str]]
) -> None:
    """One warning per `--deselect` value written for a nodeid that changed.

    pytest deselects by prefix and says nothing about a prefix that matches
    nothing, so a value naming a row by its old nodeid would let the row it
    was meant to exclude run again in silence. The warning names, for that
    value, the nodeids that replaced it. It does not honour the old form: it
    says the form changed. A `DiglineWarning`, so `-W error` stops the session,
    which is what whoever passed it asked for, as a usage error. The value is
    the user's own text, so it passes through `visible()` like every line this
    plugin prints.
    """
    if not renamed:
        # Inert unless a suite was named with an attribute: nothing to check,
        # and digline is not imported for nothing (ADR 0013 §8).
        return
    from digline.report import visible

    given: list[str] = list(config.getoption("deselect") or [])
    for value in given:
        replacements = [
            new + value[len(old) :]
            for old, news in renamed.items()
            if value.startswith(f"{old}::")
            for new in news
        ]
        if not replacements:
            continue
        stale = DiglineWarning(
            visible(
                f"--deselect {value} names a row by the nodeid it had before a "
                "suite named as file.py:attribute carried its attribute. It "
                f"deselects nothing now. Use: {', '.join(replacements)}"
            )
        )
        try:
            # The warnings summary places this at this line, in the plugin.
            # That is not a misplaced frame: there is no frame of the user's to
            # place it in, because the cause is a value on the command line,
            # not a call. No `stacklevel` reaches the user, so none is tried;
            # the message carries the value and its replacements instead.
            warnings.warn(stale, stacklevel=1)
        except DiglineWarning as exc:
            # `-W error` turned it into an exception. Refused as a usage error,
            # as every refusal of the request is here, and not let through as
            # INTERNALERROR, which reads as a crash of pytest or of this plugin.
            raise pytest.UsageError(str(exc)) from exc


def _child[N: pytest.Item | pytest.File](
    parent: pytest.Collector, cls: type[N], **kwargs: Any
) -> N:
    """`cls.from_parent(parent, **kwargs)`, with the waiver in one place.

    `from_parent` is pytest's constructor for a node — a node must never be
    instantiated directly — and its signature is `(parent, **kw)`, so under
    pyright strict every call site reports the type as partially unknown. That
    is a fact about pytest's annotations and not about this code, so the waiver
    is stated once here rather than four times where it would read as four
    separate concessions.
    """
    return cls.from_parent(parent, **kwargs)  # pyright: ignore[reportUnknownMemberType]


@dataclass(frozen=True, slots=True)
class _Opened:
    """One suite, loaded once, compared once.

    Loaded once for `digline-mcp`'s reason (ADR 0011): a suite is a Python file
    this plugin executes, so loading it twice runs the user's module twice.
    """

    path: Path
    suite: Suite
    comparison: Comparison
    #: `temperature 0.3 → 0.7`, or empty. Composed once and handed to every row,
    #: exactly as `summary_lines` composes it once for a whole listing.
    coincides: str
    headline: str
    #: What digline exits with for this suite, `exit_code()` of the same
    #: headline whose sentence is above: 0, 1 or 2, never a refusal, which
    #: stops the session before an `_Opened` exists. (ADR 0049 §7)
    exit_code: int
    #: Whether this run carries the judge's own words. False on a redacted run,
    #: where quoting a reason would be quoting something that is not there.
    reasons_available: bool
    #: The calibration cases of the run that left their band, read off the run
    #: by the report's own function. (ADR 0024 §4.7)
    lost: Sequence[ScaleLost] = ()
    #: What resolving `latest` stepped over, or empty. Its sharpest case is a
    #: baseline promoted from a run newer than the one compared: every row is
    #: then an older run held against a newer reference, and a red there is
    #: not a regression. (#433)
    note: str = ""
    #: The verdicts of the run that contradicted a person about a reviewed
    #: answer, by case and `assertion_id`: each one's row fails, and no other
    #: reviewed row does, whatever its score did against the reference. By
    #: check and not by case, because an episode's answer is asked the checks
    #: on its steps too, so one case has several rows, and a row whose check
    #: agreed with the person does not fail with the one that did not. Read
    #: off the run alone, by the core's own function. (ADR 0059 §1, amended
    #: 2026-11-05)
    contradicted: frozenset[tuple[str, str]] = frozenset()
    #: Which way each check contradicted the person, by case and check, so a
    #: failing row says the contradiction rather than how it moved against
    #: the reference, which for a reviewed answer is not what fails it.
    #: (ADR 0059 §1; P-1582)
    against: Mapping[tuple[str, str], str] = field(
        default_factory=lambda: dict[tuple[str, str], str]()
    )


def _root(config: pytest.Config) -> Path:
    """The root this session's suites use, chosen as the CLI chooses it.

    `digline.toml` is found by climbing from where pytest was started, with the
    CLI's climb and the CLI's rules, and `--digline-root` wins, saying so where
    the file declares other roots. Where no file is found the root is pytest's
    rootdir, as before the file existed. A file that declares several roots,
    with pytest started inside none and no `--digline-root`, raises the CLI's
    refusal, which `_open` turns into a usage error. (ADR 0070 §2)
    """
    from digline.host import choose_root, find_layout
    from digline.report import visible

    explicit: str | None = config.getoption("digline_root")
    started = Path(config.invocation_params.dir)
    if explicit is None and find_layout(started) is None:
        return Path(config.rootpath)
    chosen = choose_root(started, explicit)
    if chosen.note is not None:
        print(f"digline: {visible(chosen.note)}", file=sys.stderr)
    return chosen.root


def _open(
    spec: str, config: pytest.Config, *, callers: frozenset[str] = frozenset()
) -> _Opened:
    """Load, run if asked, compare. Every refusal on the way is a usage error.

    `UsageError` becomes `pytest.UsageError`, which stops the session with
    pytest's exit code 4 — the front end refusing the request that was made,
    which is what digline's own `64` means (`AGENTS.md` §6). It is loud on
    purpose: a suite with no baseline yet, or a path with a typo, must not
    collect zero rows and let a green run mean "nothing to check". That is the
    vacuously green assertion fixed decision 3 refuses.

    **Every refusal in `digline.host.REFUSALS` takes the same road**, by
    naming the tuple rather than its members, as `digline-mcp` does: a
    document the store refuses, a comparison across tenants or across the
    projection. Each is digline declining the request, and before this each
    one reached pytest as `INTERNALERROR` and exit 3, which reads as a crash of
    pytest or of this plugin. The class is named in the message, as the CLI
    names it. (Delta-pass over 0.25.1)

    **The four branches are `digline.cli.main()`'s**, mapped onto pytest's
    codes: what the CLI refuses with `64` is pytest's `4` here, and what it
    reports as not anticipated with `70` is pytest's `3` with digline's own
    sentence instead of `INTERNALERROR`, which reads as a crash of pytest or of
    this plugin. An `OSError` is the environment, as on the CLI. A `SystemExit`
    from code digline runs is refused with its location. Each sentence is the
    whole one, because the reader ran the command (ADR 0043 §3), and each passes
    through `visible()`, because a refusal can quote a document or what the
    suite's code wrote. Before #475 only the first two branches were here.
    """
    from digline.host import REFUSALS, UsageError, refused_exit
    from digline.report import visible

    try:
        root = _root(config)
        return _opened(
            spec,
            root,
            run_first=bool(config.getoption("digline_run")),
            callers=callers,
        )
    except UsageError as exc:
        raise pytest.UsageError(visible(f"digline: {exc}")) from exc
    except (*REFUSALS, OSError) as exc:
        raise pytest.UsageError(
            visible(f"digline: {type(exc).__name__}: {exc}")
        ) from exc
    except SystemExit as exc:
        # This plugin's directory is handed over so that its own frames are not
        # given as where the code was reached from. (ADR 0043 §2, amended)
        refused = refused_exit(exc, front_end=Path(__file__).parent)
        if refused is None:
            raise
        raise pytest.UsageError(visible(f"digline: {refused}")) from exc
    except Exception:
        # The traceback is the report, as on the CLI, a line at a time through
        # `visible()`. `pytest.exit` rather than a raise: a raise is pytest's
        # INTERNALERROR, the crash this replaces. (ADR 0041 §2, §5)
        for line in traceback.format_exc().splitlines():
            print(visible(line), file=sys.stderr)
        pytest.exit(
            "digline: the failure above was not anticipated. It is not a verdict "
            "on the suite, and digline's command line exits 70 for it.",
            returncode=pytest.ExitCode.INTERNAL_ERROR,
        )


def _opened(
    spec: str,
    root: Path,
    *,
    run_first: bool,
    callers: frozenset[str] = frozenset(),
) -> _Opened:
    from digline.core import compare, contradicted
    from digline.host import (
        load_suite,
        need_baseline,
        read_run,
        refuse_unreadable_baseline,
        resolve_key,
        slow_import_notes,
    )
    from digline.report import config_changes, headline, scale_lost, visible
    from digline.store import FileResultStore
    from digline.wire import exit_code

    suite, loaded = load_suite(spec, root=root)
    # A session that only compares reads the suite and never calls the
    # target, so it says a slow import as the CLI does; one that runs first
    # calls the target, and says nothing. (ADR 0071)
    notes = slow_import_notes()
    if not run_first:
        for note in notes:
            print(f"digline: {visible(note)}", file=sys.stderr)
    path = _path_of(spec)
    store = FileResultStore(str(root))

    if run_first:
        # Before the first call, and with no way to accept: this session
        # compares right after, so a run against a baseline it cannot read
        # would be paid for and refused a moment later by `need_baseline`.
        # The refusal is the same 4 either way; the spending is what moves.
        # (#621)
        refuse_unreadable_baseline(store, suite)
        _measure(suite, loaded, spec, path, store, root=root, callers=callers)

    resolved = resolve_key(store, suite, "latest")
    run = read_run(store, suite, resolved.key)
    baseline = need_baseline(store, suite)
    comparison = compare(run, baseline)
    head = headline(comparison, run, baseline, locale=LOCALE, declared=suite.declared())
    found = contradicted(run)
    return _Opened(
        path=path,
        suite=suite,
        comparison=comparison,
        coincides=config_changes(comparison.config_changes, LOCALE),
        headline=head.sentence,
        exit_code=exit_code(head),
        reasons_available=head.reasons_available,
        lost=scale_lost(run),
        note=resolved.note,
        contradicted=frozenset((c.case_id, c.assertion_id) for c in found),
        against={(c.case_id, c.check): c.direction for c in found},
    )


def _measure(
    suite: Suite,
    loaded: Loaded,
    spec: str,
    path: Path,
    store: ResultStore,
    *,
    root: Path,
    callers: frozenset[str] = frozenset(),
) -> None:
    """`--digline-run`: the run, and the count said out loud before it.

    The sentence on stderr is `AGENTS.md` §7 and ADR 0006 §8, unchanged and not
    optional. Sampling multiplies spend, the multiplication is the part that
    surprises people, and a pytest invocation is a thing people run on a
    keystroke.

    The clock and git are read here and passed down as values, so the run is a
    function of them rather than of when it happened to look.
    """
    from digline.host import (
        around_target,
        git_commit,
        load_target,
        read_artifacts,
        read_pinned,
        unignored,
        unignored_notes,
        utc_now_iso,
    )
    from digline.recorder import running
    from digline.report import visible
    from digline.run import execute, planned_calls, suite_notes

    target = load_target(None, loaded, spec)
    plan = planned_calls(suite)
    # Through `visible()`, like every other sentence this plugin prints. The
    # sentence names the model the suite configured, which is a string out of a
    # file somebody else may have written, and this was the one direct terminal
    # write left in any front end when the rule was widened past `digline.cli`.
    # (from the release delta-pass over 0.15.0)
    print(f"digline: {visible(plan.sentence())}", file=sys.stderr)
    # Beside the count, as `digline run` says them: whoever writes a suite in
    # pytest may never run the CLI, and is the one these lines are for. Until
    # #396 the plugin said neither, under a rule against raising its floor for
    # a line on stderr; that rule was withdrawn on 2026-10-07. (ADR 0024 §6.4)
    for note in suite_notes(suite):
        print(f"digline: {visible(note)}", file=sys.stderr)
    commit = git_commit(root)
    created_at = utc_now_iso()
    artifacts = read_artifacts(suite, target, path.parent, root=root)
    # As `digline run` measures (`digline.host.measure`): inside `running()`,
    # so that with the recorder on none of the target's or the judges' calls
    # is written as the application's traffic, and with `around_target`, so the
    # calls the target makes through a wrapped client are read into its
    # response. (ADR 0060 §3)
    with running():
        run = execute(
            suite,
            target,
            created_at=created_at,
            git_commit=commit,
            artifacts=artifacts,
            # Read here as the CLI reads them: `execute` refuses a suite that
            # pins while being handed no pin set, so a front end that skipped
            # this would be refused rather than silently recording no control.
            # (ADR 0029 §4)
            pinned=read_pinned(suite, path.parent, root=root, artifacts=artifacts),
            # A test module importing the application the suite imports is the
            # normal arrangement here, and the run says so. (ADR 0052,
            # decision 2) The test modules themselves are the caller and are
            # left out (#623).
            modules_unchecked=tuple(
                n for n in loaded.modules_unchecked if n not in callers
            ),
            around_target=around_target(target),
        )
    store.write_run(run)
    # After the write, as `digline run` asks it, so a fresh repository's first
    # run has written the generated rules: whoever runs the suite only from
    # pytest commits the repository too. (#523)
    for note in unignored_notes(suite.tenant, unignored(root, suite.tenant)):
        print(f"digline: {visible(note)}", file=sys.stderr)


def _attribute_of(spec: str) -> str | None:
    """The `:attribute` a spec ends with, by `_path_of`'s rule, or None."""
    _head, sep, tail = spec.rpartition(":")
    return tail if sep and tail.isidentifier() else None


def _path_of(spec: str) -> Path:
    """The file a spec names, dropping a trailing `:attribute`.

    The loader's own rule (`host.loader._split`): only a trailing `:name`
    counts, and only when `name` is an identifier — so a Windows path like
    `C:\\suites\\qa.py` keeps its drive letter. A copy, pinned with
    `_suite_identity`'s: see there.
    """
    head, sep, tail = spec.rpartition(":")
    return Path(head if sep and tail.isidentifier() else spec).resolve()


# --------------------------------------------------------------------------- #
# The nodes
# --------------------------------------------------------------------------- #


class DiglineSuite(pytest.File):
    """One suite. Its children are its checks and its set-aside cases."""

    def __init__(self, *, opened: _Opened, **kwargs: Any) -> None:
        super().__init__(**kwargs)  # pyright: ignore[reportUnknownMemberType]
        self.opened = opened

    def collect(self) -> Iterator[pytest.Item]:
        for delta in self.opened.comparison.deltas:
            name = _name_of(delta)
            # The nodeid is written out, and it is the string pytest would
            # build: `<suite>::<case>::<check>`. Left to pytest, a row's
            # structured id is built from its parent's id and its own name, so
            # the suite's plus the one name `case::check`, while `--lf` reads
            # its cache back by splitting that same string on every `::`: the
            # two did not match, and `--lf` reran every row. Given as a string,
            # the id is parsed the way the cache is, and the string, the name
            # and every line a person reads stay as they were. pytest accepts
            # an explicit nodeid "for now", and its error for a wrong one says
            # not to pass it; which pytest moved what, and when, is in
            # `_from_where_pytest_started`. The other shape, a node per
            # case with its checks as children, needs no explicit nodeid; it
            # changes `reportinfo`, so the FAILURES headers, and what `-k`
            # matches on, and it was not measured.
            yield _child(
                self,
                Check,
                name=name,
                nodeid=f"{self.nodeid}::{name}",
                delta=delta,
                opened=self.opened,
            )
        # Suspended cases come from the *run*, not from the comparison: a case
        # set aside produces no verdicts, so it produces no deltas, so the
        # comparison cannot report it at all. `SECTIONS` feeds the report's
        # suspended section the same way, from the same asymmetry.
        for case_id, reason in _suspensions(self.opened):
            yield _child(self, Suspended, name=case_id, reason=reason)


def _name_of(delta: AssertionDelta) -> str:
    """`how-do-i-return::llm_rubric`, or `<run>::precision`.

    A run-level verdict belongs to no case and says so, rather than opening the
    name with an empty field — the convention `summary_lines` already follows.
    """
    return f"{delta.case_id if delta.scope == 'case' else RUN_SCOPE}::{delta.assertion}"


def _suspensions(opened: _Opened) -> Sequence[tuple[str, str]]:
    """The set-aside cases of the suite, with the reason each declared.

    Read off the declared suite rather than off the run, so that a case
    suspended *since* the stored run was produced is still reported as the
    decision it is instead of vanishing between the two.
    """
    return tuple(
        (case.id, case.suspended)
        for case in opened.suite.cases
        if case.suspended is not None
    )


class Check(pytest.Item):
    """One assertion on one case, in the state the comparison found it."""

    def __init__(self, *, delta: AssertionDelta, opened: _Opened, **kwargs: Any):
        super().__init__(**kwargs)  # pyright: ignore[reportUnknownMemberType]
        self.delta = delta
        self.opened = opened
        #: Why this row is skipped, when it is: set in `setup`. (#574)
        self.skipped_because = ""

    def setup(self) -> None:
        """The unjudged half, and it has to be here.

        An exception raised in `runtest()` is a FAILURE whatever its type;
        only setup and teardown produce pytest's error state. ADR 0001 §1 says
        an error is neither green nor a regression, so a check that could not be
        judged has to raise from here or stop being distinguishable.

        Tested **after** the regression below, which is `exit_code()`'s
        precedence per row: a check that both regressed and errored is reported
        as the regression, because that is the louder fact.
        """
        if _failing(self.delta, self.opened):
            return
        if self.delta.outcome == "missing":
            # Judged in the baseline, absent from this run: nothing judged it
            # here, so it is not a pass. Skipped, with why. (#574)
            # The suspension's reason is a developer's sentence out of the
            # suite, and it reaches a terminal: made visible, as for a
            # suspended case. (0.10.1)
            from digline.report import visible

            self.skipped_because = visible(_why_missing(self.delta, self.opened.suite))
            pytest.skip(self.skipped_because)
        if _errored(self.delta.current) or self._lost():
            raise CouldNotJudge(self)
        current = self.delta.current
        if current is not None and current.status == "not_applicable":
            # The check read the answer and found nothing its rule is about, so
            # it is not a pass, whatever the reference held: skipped, with the
            # check's own words, which reach a terminal. (ADR 0092 §10)
            from digline.report import visible

            self.skipped_because = visible(current.reason)
            pytest.skip(self.skipped_because)

    def _lost(self) -> Sequence[ScaleLost]:
        """This row's calibration case, if it left its band.

        A lost scale is the plugin's unjudged state and not a failure: the
        numbers exist and are not measurements, which is what ERROR already
        says, and `exit_code()` returns 2 for it. (ADR 0024 §4.7)
        """
        if not self.delta.calibration:
            return ()
        return tuple(
            item
            for item in self.opened.lost
            if item.case_id == self.delta.case_id and item.check == self.delta.assertion
        )

    def runtest(self) -> None:
        if _failing(self.delta, self.opened):
            raise GotWorse(self)

    def reportinfo(self) -> tuple[Path, int | None, str]:
        return self.path, None, self.name

    def repr_failure(
        self, excinfo: pytest.ExceptionInfo[BaseException], style: Any = None
    ) -> str:  # noqa: E501, ARG002
        """The report's own sentence, and no traceback.

        There is no Python frame worth showing: the exception was raised one
        line from where the message was composed, and a stack trace through
        `_pytest/runner.py` says nothing about a rubric score.

        This covers the FAILED rows only — pytest consults `repr_failure` for
        the `call` phase alone (`_pytest/reports.py:_format_failed_longrepr`).
        The ERROR rows are covered by `pytest_runtest_makereport` below, and
        both halves are needed: either alone leaves one of the two states
        printing a traceback.
        """
        return self.message()

    def message(self) -> str:
        """What moved, in the words the report and `digline compare` use.

        `check_line` is the report's own function (ADR 0013 §6). Composing this
        sentence here instead would be a fourth prose rendering of one
        comparison, bound to the other three by nothing.
        """
        from digline.report import calibration_fact, check_line, phrase, visible

        where = f"{self.delta.case_id or RUN_SCOPE} · {self.delta.assertion}"
        lost = self._lost()
        # A reviewed answer's row fails on the person's verdict, never on a
        # movement against the reference: said as the contradiction, and not
        # as *"Checked here, not present in the reference"* where the case is
        # new. (ADR 0059 §1; P-1582)
        went = self.opened.against.get((self.delta.case_id, self.delta.assertion))
        line = (
            calibration_fact(lost, LOCALE)
            if lost
            else phrase(LOCALE, f"detail.reviewed.{went}", check=self.delta.assertion)
            if self.delta.reviewed and went is not None
            else check_line(self.delta, locale=LOCALE, coincides=self.opened.coincides)
        )
        parts = [f"digline: {where}", f"  {line}"]
        if self.opened.reasons_available and (reason := _reason(self.delta)):
            parts.append(f"  reason: {reason}")
        # Every line of this lands in a terminal, and every line of it is built
        # from a stored document — a case id, an assertion name, and a judge's
        # `reason`, which quotes what a **model** answered. That last one is the
        # shortest path in the product from somebody else's text to a
        # developer's screen: no hostile document is needed, only an answer with
        # `\x1b[2K\r` in it, and the forged line reads as digline's own.
        # `report.visible()` is the same rule the CLI applies at its own sink.
        # Per part, not over the join: these three lines are *ours*, and the
        # newlines between them are layout. A newline inside one of them is a
        # line somebody else wrote, and `visible()` shows it as one.
        # (0.10.1, from the release delta-pass)
        return "\n".join(visible(part) for part in parts)


class Suspended(pytest.Item):
    """A case somebody set aside, with the reason they gave.

    A decision rather than an outcome, which is why it is a skip and not a pass:
    the run is smaller than the suite, and a reader has to be able to see that.
    """

    def __init__(self, *, reason: str, **kwargs: Any):
        super().__init__(**kwargs)  # pyright: ignore[reportUnknownMemberType]
        self.reason = reason

    def runtest(self) -> None:
        # The stated reason is a developer's sentence out of the run document,
        # and it reaches a terminal through pytest's SKIPPED line. (0.10.1)
        from digline.report import visible

        pytest.skip(visible(self.reason))

    def reportinfo(self) -> tuple[Path, int | None, str]:
        return self.path, None, self.name


class DiglineOutcome(Exception):
    """Raised by an item about itself, and never printed as itself.

    It carries the item rather than a string so that the message is composed
    once, by `Check.message()`, whichever of the two phases the exception was
    raised in.
    """

    def __init__(self, item: Check) -> None:
        super().__init__(item.name)
        self.item = item


class GotWorse(DiglineOutcome):
    """A check that regressed against the approved reference."""


class CouldNotJudge(DiglineOutcome):
    """A check the suite could not judge. Neither green nor a regression."""


def _failing(delta: AssertionDelta, opened: _Opened) -> bool:
    """Whether this row is the one that fails the report.

    A regression, **or a canary that moved** — including one whose `Outcome` is
    `improved`, which is the one place this mapping cannot be read straight off
    `outcome == "regressed"`. A canary's score is a fingerprint rather than a
    quality: it moved, so the model behind the alias probably changed, and that
    is a reason to stop whichever way the number went.

    The rule is `exit_code()`'s, per row instead of per run, and it is written
    as one predicate so the two cannot drift: a front end that decided this for
    itself would be a second answer to what fails a release. (ADR 0016 §5, §8)
    """
    if delta.reviewed:
        # A reviewed answer's gate is the person's verdict, read off the run
        # alone: its row fails where the judge contradicted the person, and
        # never on a movement against the reference, which for a no that the
        # judge agreed with is a judge agreeing harder. By its own check: an
        # episode's other rows say what they measured. `exit_code()` reads
        # the same contradictions off the headline. (ADR 0059 §1)
        current = delta.current
        return (
            current is not None
            and (delta.case_id, current.assertion_id) in opened.contradicted
        )
    if delta.calibration:
        # Its only gate is its band, which `setup()` reads. A calibration case
        # that moved inside its band is not a check of the system that got
        # worse, so it never fails a row. (ADR 0024 §4.4)
        return False
    if delta.denominator_moved:
        # Two aggregates computed over different numbers of cases, which
        # `Comparison.counts` leaves out of every outcome — so `exit_code()`
        # cannot read one, and this must not either. That is the drift the
        # docstring above forbids, and digline 0.15.2 opened it: a plugin still
        # reading `outcome == "regressed"` fails a row that the run it is
        # reporting on calls incomparable, which is one fact answered twice.
        #
        # The row passes and the fact is still said, which is why passing is
        # honest here rather than merely consistent: the suite's headline —
        # printed once by `pytest_terminal_summary`, byte for byte, and carrying
        # "N run-level checks were measured over a different number of cases"
        # since digline 0.15.2 — says it for the listing the way `summary_lines`
        # says it for the terminal. (ADR 0012 §3, amended 2026-09-18)
        #
        # From digline 1.6 the outcome of such a delta is `not_compared`, and
        # the flag is still true on it, so this line reads both. (ADR 0012 §3,
        # as amended 2026-12-07)
        return False
    if delta.outcome == "regressed":
        return True
    return delta.canary and delta.outcome == "improved"


def _why_missing(delta: AssertionDelta, suite: Suite) -> str:
    """Why the baseline has a verdict for this check and the run has none.

    Three causes are recognised, from the suite as it is declared now: the
    case was suspended (its own reason), the case is no longer in the suite,
    the check is no longer in the suite. **Everything else is the remainder**,
    and the remainder is an `else`, not a fourth condition: a cause nobody
    foresaw gets an honest skip that says the stored run has no verdict,
    instead of a pass. The usual one is a suite edited after the run it reads,
    when `--digline-run` was not passed. (#574)

    Every sentence is digline's own, from `digline.report`, as this package's
    docstring requires; only the suspension's reason is the suite's.
    """
    from digline.core import split_grouped_name
    from digline.report import phrase

    if delta.scope == "case":
        case = next((c for c in suite.cases if c.id == delta.case_id), None)
        if case is None:
            return phrase(LOCALE, "fact.row_missing.case")
        if case.suspended is not None:
            return case.suspended
        if delta.assertion not in {a.name for a in suite.assertions}:
            return phrase(LOCALE, "fact.row_missing.check")
    else:
        # A slice is declared when its aggregate is and, for a grouped one,
        # when some case still carries its group. (ADR 0010 §1: membership is
        # declared on the cases.)
        aggregate, group = split_grouped_name(delta.assertion)
        declared = aggregate in {a.name for a in suite.run_assertions} and (
            group is None or group in {c.group for c in suite.cases}
        )
        if not declared:
            return phrase(LOCALE, "fact.row_missing.check")
    return phrase(LOCALE, "fact.row_missing.unrecorded")


def _errored(verdict: Verdict | None) -> bool:
    """Whether this check could not be judged.

    **Not** `outcome == "errored"`, and the difference is a trap worth naming:
    rule 1 of `compare()` classifies an absent counterpart as `new` before rule
    2 can call it `errored`, so a case added since the baseline that fails on
    its first day is `new` *and* unjudged. `report._summarized()` holds the
    same rule, and the two must agree or the headline would count a case the
    rows do not.
    """
    return verdict is not None and verdict.status == "error"


def _reason(delta: AssertionDelta) -> str:
    """The judge's own words, from whichever side of the comparison has them."""
    source = delta.current if delta.current is not None else delta.baseline
    return "" if source is None else source.reason


# --------------------------------------------------------------------------- #
# Reporting
# --------------------------------------------------------------------------- #


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """Keep the ERROR and SKIPPED rows honest, which `repr_failure` cannot.

    Two things pytest does that this undoes for this plugin's items alone:

    **A setup-phase exception prints a traceback.** `repr_failure` is consulted
    for the `call` phase only; setup and teardown go through `_repr_failure_py`
    with the `--tb` style. Since a check that could not be judged *must* raise
    in setup to be an error at all, without this every ERROR row would carry a
    stack trace through pytest's internals.

    **A skip is located where `pytest.skip()` was called**, which is this file.
    A reader looking at `SKIPPED [1] plugin.py:412` learns nothing; the suite
    that declared the suspension is what they want.
    """
    report = yield
    if not isinstance(item, (Check, Suspended)):
        return report
    if isinstance(item, Check) and report.skipped:
        # A check the run has no verdict for, located at the suite like a
        # suspended case, for the reason below. (#574)
        report.longrepr = (str(item.path), 1, item.skipped_because)
        return report
    if isinstance(item, Check) and call.excinfo is not None:
        if isinstance(call.excinfo.value, DiglineOutcome):
            report.longrepr = item.message()
        return report
    if isinstance(item, Suspended) and report.skipped:
        # `(path, line, reason)` is the shape pytest's own skip reports use, so
        # `-rs` renders this like any other skip. The line is the file's first:
        # the suspension is declared in the suite, and pointing at a line inside
        # it would be a guess — a `.toml` suite reads its cases from a third
        # file. What matters is that it names the suite and not this plugin.
        report.longrepr = (str(item.path), 1, item.reason)
    return report


def pytest_terminal_summary(
    terminalreporter: pytest.TerminalReporter, exitstatus: int, config: pytest.Config
) -> None:
    """The headline sentence, once per suite. (ADR 0013 §6)

    Once, and not stamped on every failing row: it is a statement about the
    *run* — how many checks got worse, how many cases could not be judged,
    whether the rules moved — and forty copies of one sentence is forty lines a
    reader learns to skip, taking the row detail beside it.

    It is `headline().sentence`, byte for byte the sentence `digline compare`
    prints and the report shows, because a gate and a document must never say
    two different things about one run.

    Each line starts with the path pytest prints for the suite's rows, so with
    several suites a sentence is joined to its rows by name and not by order.

    Under it, the note `latest` left, as `<path>: note: …`, the line `digline
    compare` prints on stderr. Here and not as a warning: under `-W error` a warning
    fails the session, and a note is not a verdict. (#433)
    """
    none: list[tuple[str, _Opened]] = []
    suites = config.stash.get(SUITES, none)
    if not suites:
        return
    from digline.report import phrase, visible
    from digline.wire import EXIT_OK

    terminalreporter.write_sep("=", "digline")
    for nodeid, opened in suites:
        # Named the way pytest names the suite's rows: its path relative to
        # the directory pytest was started from, which is what
        # `_from_where_pytest_started` computes and what the progress lines and
        # the short test summary print. A path, and not the suite's name: the
        # name appears nowhere in pytest's report, and the path is the string the
        # reader already has beside every row. Every line carries it, one
        # suite or several, so a line is always joined to its rows by name.
        # Two suites from one file are told apart by the attribute their
        # nodeid carries, so the prefix carries it too: `both.py:support`.
        prefix = _from_where_pytest_started(
            config.rootpath, config.invocation_params.dir, nodeid
        )
        # A line at a time, as `digline compare` prints it: the unpaired
        # clause lists its pairs one to a line.
        lines = opened.headline.split("\n")
        if opened.note:
            lines.append(f"note: {opened.note}")
        for line in lines:
            # Sanitised at the sink like every other line this plugin writes:
            # the sentence is built from a stored document — configuration
            # values, an artifact tally, a canary's case id. (0.10.1)
            terminalreporter.write_line(visible(f"{prefix}: {line}"))
        if opened.exit_code != EXIT_OK:
            # Why this session does not end green, for this suite: digline's
            # code, in digline's words, named by the same prefix as the sentence
            # that says the cause. (ADR 0049 §7)
            terminalreporter.write_line(
                visible(
                    phrase(
                        LOCALE,
                        "fact.session_not_green",
                        suite=prefix,
                        code=opened.exit_code,
                    )
                )
            )


def _from_where_pytest_started(
    rootpath: PurePath, started: PurePath, nodeid: str
) -> str:
    """`nodeid`, a path from `rootpath`, as a path from where pytest started.

    Unchanged when pytest started at its rootdir. Otherwise the path from
    `started` to `rootpath / nodeid`, and the destination as it is where no
    relative path exists: `os.path.relpath` raises for two drives on Windows,
    where pytest's own `bestrelpath` gives the destination, so this does too.

    **Computed here rather than asked of `Config.cwd_relative_nodeid`,** which
    computes the same path and whose contract has moved under this plugin. As
    read in pytest 8.0.0 it took a `str` and joined the whole of it to the
    rootdir; in 9.1.1 a `str`, split on `::` first; in 9.2.0 a `NodeId`, with
    no deprecation in between, and `NodeId` lives in `_pytest.nodeid`, a
    private module the `pytest` namespace does not export. Passed the `str`
    this plugin holds, the 9.2.0 contract ended a session that compared a suite
    and started away from its rootdir in `AttributeError`, with this summary
    empty and a green suite exiting 1. A path relative to another is the
    standard library's to compute, and does not move.
    """
    if started == rootpath:
        return nodeid
    destination = rootpath / nodeid
    try:
        return os.path.relpath(destination, started)
    except ValueError:
        return str(destination)


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session) -> None:
    """A session digline did not say green does not end green. (ADR 0049 §7)

    When the session would end `0` and any suite's code is not `0`, it ends
    `1`, pytest's *tests failed*: pytest's `2` is *interrupted*, which would be
    false. One rule for every cause, because the code is `exit_code()`'s and
    not a rule of this plugin's. A status that is already not `0` is left as
    it is: `1`, `3`, `4`, `5` already say the session is not green.

    `session.exitstatus` is read, not the `exitstatus` the hook is called with:
    that argument is the same for every implementation, so it cannot show what
    a plugin before this one set. `trylast` so that this reads after them.
    pytest returns `session.exitstatus` after this hook (`wrap_session` in
    `_pytest/main.py`, read at the locked pytest and at the floor this
    package declares), so what is
    written here is what the process exits with.
    """
    none: list[tuple[str, _Opened]] = []
    suites = session.config.stash.get(SUITES, none)
    if not suites or session.exitstatus != pytest.ExitCode.OK:
        return
    from digline.wire import EXIT_OK

    if any(opened.exit_code != EXIT_OK for _, opened in suites):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
