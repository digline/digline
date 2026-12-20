"""Where a project is, before its suite gates anything: one state, read from
`.digline/`, and the facts that put it there.

The person who opens `digline view` for the first time does not know what
comes next: record, name a suite, import, run, read the judge, add a
counterexample. Each of those is a fact the store already holds, so the next
step can be read rather than remembered. `where` reads it and returns **one**
state, the first in the order below that holds, with the numbers its sentence
needs. It renders nothing: the view lays the state out, and a command can
print it from the same value tomorrow without a second reading of the store.

The states, in the order they are asked, and the predicate each one is:

1. `nothing_recorded`: the tenant has no recording and the suite has never
   run; with no suite given, no suite of the tenant has run. A suite whose
   cases were written by hand and that has run is past this, recorder or not.
1a. `suites_ran`: no suite was given, the tenant has no recording, and some
   of its suites have runs: each is listed with its runs, the newest one's
   exit code, and the newest run compared with the reference where one
   stands, read from the store without the suite's file. (#1063)
1b. `reference_only`: a suite was given, the tenant has no recording, the
   suite has no run in this store, and a reference of it is committed: a
   fresh clone, or a CI runner, where `runs/` is ignored by git and
   `baselines/` is not. Asked where `nothing_recorded` would hold, which is
   true of the store and read as untrue of a project whose suite has run
   somewhere. The reference is named, by its key and the time it was
   promoted where that is recorded, and the next step is one of two:
   `digline reference` asks whether it still stands for the suite in force,
   and `digline run`, then `digline compare`, measures. (#1175)
2. `recording_off`: the switch file is there and says off, the tenant has
   recordings, the suite has never run, and nothing it recorded is waiting to
   be imported. An absent switch is not *off*: `DIGLINE_RECORD=1` records
   without one.
3. `unassigned`: every recording of the tenant named no suite.
4. `no_suite_yet`: the suite has recordings and declares no capture source,
   so nothing reads them as cases. Their shapes are counted
   (`shape_counts`), which needs no declaration.
5. `to_import`: the suite declares a capture source and has recordings made
   after the last import, or was never imported.
6. `never_run`: the suite has never run. Asked first, before
   `nothing_recorded`, where the suite has runs and this version reads none
   of them: still `never_run`, with those runs counted by schema in
   `unread`, since nothing here read a run and `migrate` reads them.
7. `cases_changed`: the newest run's case ids are not the ones the suite
   declares now: it holds a case the suite dropped, or lacks one the suite
   added and no answer under a new setup accounts for (those are
   `new_setup`'s, whose next step is more specific). Before
   `judge_disagrees`, so a contradiction on a case the suite no longer
   declares does not hold the page there; the next step is to run the suite
   again, or to leave a dropped case out at the promotion. Read beside
   `config_hash`, which covers the checks and never the cases. (ADR 0065 §2)
8. `judge_disagrees`: the newest run has a reviewed answer the judge
   contradicted, or a calibration case outside its band.
9. `green_without_red`: the newest run exits 0 and no run of the suite ever
   failed a check. A suite that cannot fail measures nothing.
10. `new_setup`: the setup in force first answered after the newest run,
   and some cases have answers under it and under an earlier setup: what
   changed can be read across setups before the suite runs again. Not
   *answers no reviewed answer was made under*: every recording after the
   last import holds the page at `to_import`, and an import that names one
   records the setup in force, so that state could never be reached.
11. `no_reference`: the suite has runs, the newest exits 0, and no
    reference was promoted: nothing later is held to anything. The next step
    is to read the runs, pick the one at the median, and promote it. Before
    `nothing_to_do`, which read as done on a suite that gates nothing.
11a. `worse_than_reference`: the newest run exits 0, a reference stands, and
    the newest run compared with it exits 1 or 2: what `digline compare`
    would return, computed by the same `compare`, `headline` and
    `exit_code`, and written nowhere. The newest run's own exit code is kept
    beside it. Nothing here compares the target as it is now with the one
    the newest run measured: that is a question for a record of its own.
    (A34; ADR 0066 §1, as noted 2026-12-01)
12. `nothing_to_do`: the newest run exits 0, a reference stands, and the
    newest run compared with it exits 0.
13. `last_run_red`: the newest run exits 1 or 2 for a reason none of the
    states above names: `digline explain` reads it.

`cases_changed` and `new_setup` also name the cases, by id and direction:
those the suite declares and the newest run lacks, and those the run holds
and the suite no longer declares.

Never a verdict beyond the state: the numbers are counts the store holds, and
which state holds is the whole of the reading.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType

from digline.core.asked import measured_the_system, unpairable
from digline.core.calibration import scale_lost
from digline.core.capture import capture_id
from digline.core.compare import compare
from digline.core.declared import cases_changed
from digline.core.gate import CauseOfOne, causes_of_one, causes_of_one_alone
from digline.core.recording import Recording, instant_of
from digline.core.reviewed import contradicted
from digline.core.run import Run, key_of
from digline.host.importing import (
    imported_since,
    read_recordings,
    setups_in_force,
    shape_counts,
    split_recordings,
)
from digline.host.listing import suite_runs
from digline.host.proposal import found_proposal, proposal_places, relative_to_root
from digline.host.recording import recorder_status
from digline.host.series import series_of_newest
from digline.recorder import UNASSIGNED
from digline.report.render import headline
from digline.report.text import Locale
from digline.run.suite import Suite, idle_checks
from digline.store.file_store import FileResultStore
from digline.wire.contract import exit_code, run_exit_code
from digline.wire.where import STATES, State, SuiteState, Where

__all__ = [
    "RECORD_LINES",
    "STATES",
    "Compared",
    "State",
    "SuiteFound",
    "SuiteState",
    "Where",
    "compared",
    "record_lines",
    "runs_of",
    "suites_of",
    "tenants_under",
    "where",
]

#: Where a person starts recording, by the language of the application: the
#: page that says it, and three lines quoted from it as they stand there,
#: never rewritten here. `tests/test_where_page.py` holds each line to its
#: page. Java's are the writer and a hook copied into the project
#: (`record-java.md`); any other language goes through the proxy.
_PROXY: tuple[str, tuple[str, ...]] = (
    "record.md",
    (
        "$ digline record proxy --tenant acme",
        "    OPENAI_BASE_URL=http://127.0.0.1:8787/v1",
        "X-Digline-Suite: refunds",
    ),
)
RECORD_LINES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "Python",
        "record.md",
        (
            "import digline.recorder as recorder",
            'client = recorder.wrap(anthropic.Anthropic(), app="helpdesk", '
            'tenant="acme")',
            '    suite="category",',
        ),
    ),
    (
        "Java",
        "record-java.md",
        (
            'DiglineRecorder recorder = DiglineRecorder.development(root, "acme", '
            '"support");',
            "        .addInterceptor(new DiglineOkHttp(recorder))",
            'try (var suite = DiglineRecorder.suite("refunds")) {',
        ),
    ),
    (
        "Node",
        "record-node.md",
        (
            "$ digline record proxy --tenant acme",
            "$ ANTHROPIC_BASE_URL=http://127.0.0.1:8787 node app.mjs",
            '  defaultHeaders: { "X-Digline-Suite": "triage", '
            '"X-Digline-App": "node" },',
        ),
    ),
    ("any other", *_PROXY),
)


def where(
    root: Path,
    tenant: str,
    *,
    suite: Suite | None,
    module: ModuleType | None,
    suite_file: Path | None = None,
    cwd: Path | None = None,
) -> Where:
    """The first state that holds for `tenant` under `root`, and `suite` when
    one is given; the module docstring lists them. With no suite, only the
    states read from the recordings can hold, and the last is `no_suite_yet`
    for the first suite name the recordings carry, or `nothing_recorded`.
    Reads, and writes nothing.

    In `no_suite_yet` it also says whether `digline suggest` wrote a proposal
    for the suite: beside `suite_file` where there is one, in `root` and `cwd`
    otherwise (`proposal_places`), the process's own directory where `cwd`
    is not given.

    Beside the state, whichever it is, the suite's checks that no case is
    asked (`idle_checks`), and the series the newest run names with what its
    finished runs spent (ADR 0073 §3)."""
    found = _state(
        root, tenant, suite=suite, module=module, suite_file=suite_file, cwd=cwd
    )
    if suite is None:
        return found
    store = FileResultStore(root)
    runs = runs_of(store, tenant, suite)
    newest = runs[-1][1] if runs else None
    replayed_from = None if newest is None else newest.rejudged_from
    measured = None if replayed_from is None else _newest_measured(store, suite, runs)
    return replace(
        found,
        replayed_from=replayed_from,
        replayed_suite=(
            None
            if newest is None or newest.rejudged_from_suite is None
            else newest.rejudged_from_suite.suite
        ),
        measured=(None if measured is None else measured[:3]),
        measured_causes=() if measured is None else measured[3],
        # Beside the code and only where the state read one, so the two are
        # of one run. (ADR 0012 §2, as amended 2026-12-17)
        causes=(
            ()
            if newest is None or found.exit_code is None
            else causes_of_one_alone(newest)
        ),
        idle_checks=idle_checks(suite),
        series=series_of_newest(store, tenant, runs[-1][1] if runs else None),
    )


def _state(
    root: Path,
    tenant: str,
    *,
    suite: Suite | None,
    module: ModuleType | None,
    suite_file: Path | None,
    cwd: Path | None,
) -> Where:
    """The first state that holds, with the counts that put it there."""
    store = FileResultStore(root)
    everything, _unreadable = read_recordings(store, tenant)
    named = sorted({r.suite for r in everything} - {UNASSIGNED})
    runs = runs_of(store, tenant, suite)
    # Runs the suite has and this version does not read: before every state
    # that would say it never ran, which is false of it, and before the
    # recordings, because what reads them is one command away.
    if suite is not None and not runs:
        skipped = suite_runs(store, tenant, suite.name, mint=None).skipped
        if skipped:
            return Where(
                "never_run",
                tenant,
                count=sum(skipped.values()),
                suite=suite.name,
                unread=tuple(sorted(skipped.items())),
            )

    if not everything and not runs:
        ran = () if suite is not None else _suites_ran(store, tenant)
        if ran:
            return Where("suites_ran", tenant, count=len(ran), suites=ran)
        reference = None if suite is None else store.read_baseline(tenant, suite.name)
        if suite is not None and reference is not None:
            return Where(
                "reference_only",
                tenant,
                suite=suite.name,
                reference=(
                    key_of(reference.created_at, reference.config_hash),
                    reference.promoted_at or None,
                ),
            )
        return Where("nothing_recorded", tenant, suite=_name(suite))

    mine = [] if suite is None else [r for r in everything if r.suite == suite.name]
    waiting = _waiting(root, tenant, suite, module, mine)
    [status] = recorder_status(root, tenant)
    if (
        everything
        and status.switch == "valid"
        and not status.on
        and not runs
        and not waiting
    ):
        return Where("recording_off", tenant, count=len(everything), suite=_name(suite))

    if everything and not named:
        return Where(
            "unassigned",
            tenant,
            count=len(everything),
            capture=None if suite is None else suite.capture is not None,
        )

    if suite is None:
        return Where(
            "no_suite_yet",
            tenant,
            count=sum(1 for r in everything if r.suite == named[0]),
            suite=named[0],
            shapes=shape_counts(everything, named[0]),
            proposal=_proposal(root, None, cwd, named[0]),
        )
    if mine and suite.capture is None:
        return Where(
            "no_suite_yet",
            tenant,
            count=len(mine),
            suite=suite.name,
            shapes=shape_counts(everything, suite.name),
            proposal=_proposal(root, suite_file, cwd, suite.name),
        )
    if waiting:
        return Where("to_import", tenant, count=waiting, suite=suite.name)

    reviewed = [case for case in suite.cases if case.reviewed_answer is not None]
    if not runs:
        return Where("never_run", tenant, count=len(reviewed), suite=suite.name)

    key, newest = runs[-1]
    code = run_exit_code(newest, declared=suite.declared())
    moved = cases_changed(
        frozenset(case.case_id for case in newest.results),
        # A round on the reviewed answers is about the ones it holds, so no case
        # is missing from it.
        suite.declared().of(newest).every,
    )
    # A case the run holds and the suite dropped, always; a case the suite
    # added and the run lacks, unless it came from answers under a new setup,
    # whose state below has the more specific next step: compare the setups,
    # then run. Without that exception `new_setup` could never be reached,
    # since an import that elects an answer adds its case. (ADR 0065 §2)
    if moved.removed or (
        moved.added and not _answers_from_a_new_setup(everything, suite.name, newest)
    ):
        return Where(
            "cases_changed",
            tenant,
            count=len(moved.added) + len(moved.removed),
            suite=suite.name,
            run_key=key,
            exit_code=code,
            added=tuple(sorted(moved.added)),
            removed=tuple(sorted(moved.removed)),
        )
    disagreements = len(contradicted(newest)) + len(scale_lost(newest))
    if disagreements:
        return Where(
            "judge_disagrees",
            tenant,
            count=disagreements,
            suite=suite.name,
            run_key=key,
            exit_code=code,
        )

    if code == 0 and not any(_failed(run) for _, run in runs):
        return Where(
            "green_without_red",
            tenant,
            count=len(newest.results),
            suite=suite.name,
            run_key=key,
            exit_code=code,
        )

    changed = _answers_from_a_new_setup(everything, suite.name, newest)
    if changed:
        return Where(
            "new_setup",
            tenant,
            count=changed,
            suite=suite.name,
            run_key=key,
            exit_code=code,
            added=tuple(sorted(moved.added)),
            removed=tuple(sorted(moved.removed)),
        )

    if code == 0 and not store.baseline_path(tenant, suite.name).is_file():
        return Where(
            "no_reference",
            tenant,
            count=len(runs),
            suite=suite.name,
            run_key=key,
            exit_code=code,
        )

    if code != 0:
        return Where(
            "last_run_red",
            tenant,
            count=len(newest.results),
            suite=suite.name,
            last_import=_last_import(suite),
            run_key=key,
            exit_code=code,
        )
    reference = store.read_baseline(tenant, suite.name)
    # Not compared where `compare` would refuse the pair: the state is read from
    # the run alone, and the sentence says why. (ADR 0089 §4)
    unpaired = None if reference is None else unpairable(newest, reference)
    reading = (
        None
        if reference is None or unpaired is not None
        else compared(newest, reference, suite, locale="en")
    )
    against = 0 if reading is None else reading.exit_code
    if reading is not None and against != 0:
        return Where(
            "worse_than_reference",
            tenant,
            count=reading.regressed,
            suite=suite.name,
            run_key=key,
            exit_code=code,
            compared_exit_code=against,
            compared_causes=reading.causes,
        )
    return Where(
        "nothing_to_do",
        tenant,
        count=len(newest.results),
        suite=suite.name,
        last_import=_last_import(suite),
        run_key=key,
        exit_code=code,
        compared_exit_code=None if unpaired is not None else against,
        unpaired=unpaired,
    )


def _newest_measured(
    store: FileResultStore, suite: Suite, runs: list[tuple[str, Run]]
) -> tuple[str, int, bool, tuple[CauseOfOne, ...]] | None:
    """The newest run that asked the target, its exit code, whether that
    code is the one compared with the reference, `digline compare`'s, or the
    run's alone where no reference stands, and why it is 1 where it is.
    `None` where every run is a replay."""
    measured = [
        (key, run)
        for key, run in runs
        if "rejudged" not in measured_the_system(run).facts
    ]
    if not measured:
        return None
    key, run = measured[-1]
    reference = store.read_baseline(suite.tenant, suite.name)
    if reference is None or unpairable(run, reference) is not None:
        code = run_exit_code(run, declared=suite.declared())
        return key, code, False, causes_of_one_alone(run)
    reading = compared(run, reference, suite, locale="en")
    return key, reading.exit_code, True, reading.causes


@dataclass(frozen=True, slots=True)
class Compared:
    """`digline compare`'s answer for one run against the reference: its
    exit code, how many checks got worse, the sentence it prints first, in the
    locale asked for, and why the code is 1 where it is: `regressed` alone
    does not say it, since a canary that moved and a judge that contradicted
    a person exit 1 with none. (ADR 0012 §2, as amended 2026-12-17)"""

    exit_code: int
    regressed: int
    sentence: str
    causes: tuple[CauseOfOne, ...] = ()


def compared(
    run: Run, reference: Run, suite: Suite | None, *, locale: Locale
) -> Compared:
    """The exit code of `run` compared with `reference`, how many checks got
    worse, and the sentence: `digline compare`'s reading, by the functions it
    calls, written nowhere. Without a suite, read with no declaration behind
    it, as `run_exit_code` reads a run with none. Read by `where`, by the
    state of a suite, and by the comparison page and the run list of
    `digline view`, so they cannot read a pair differently. A refusal
    `compare` raises is raised. (A34; ADR 0066 §1, as noted 2026-12-01 and
    2026-12-12)"""
    declared = None if suite is None else suite.declared()
    head = headline(
        compare(run, reference), run, reference, locale=locale, declared=declared
    )
    return Compared(
        exit_code(head),
        head.counts.get("regressed", 0),
        head.sentence,
        causes_of_one(head),
    )


def _suites_ran(store: FileResultStore, tenant: str) -> tuple[SuiteState, ...]:
    """Each suite of `tenant` with a readable run, by name: what `where`
    without a suite says in place of *Nothing recorded yet*, on a project
    whose cases are written by hand. Read without the suite's file, which the
    store does not know. (#1063)"""
    runs_dir = store.tenant_dir(tenant) / "runs"
    names = sorted(
        entry.name
        for entry in (runs_dir.iterdir() if runs_dir.is_dir() else ())
        if entry.is_dir() and not entry.name.startswith(".")
    )
    found: list[SuiteState] = []
    for name in names:
        listed = suite_runs(store, tenant, name, mint=None)
        runs = sorted(listed.runs, key=lambda pair: (pair[1].created_at, pair[0]))
        if not runs:
            continue
        key, newest = runs[-1]
        reference = store.read_baseline(tenant, name)
        reading = (
            None
            if reference is None or unpairable(newest, reference) is not None
            else compared(newest, reference, None, locale="en")
        )
        found.append(
            SuiteState(
                name=name,
                runs=len(runs),
                run_key=key,
                exit_code=run_exit_code(newest, declared=None),
                reference=reference is not None,
                compared_exit_code=None if reading is None else reading.exit_code,
                causes=causes_of_one_alone(newest),
                compared_causes=() if reading is None else reading.causes,
            )
        )
    return tuple(found)


def _proposal(
    root: Path, suite_file: Path | None, cwd: Path | None, suite: str
) -> str | None:
    """The proposal written for `suite`, relative to `root`, or `None`."""
    places = proposal_places(suite_file, root, cwd if cwd is not None else Path.cwd())
    found = found_proposal(places, suite)
    return None if found is None else relative_to_root(found, root)


def _name(suite: Suite | None) -> str | None:
    return None if suite is None else suite.name


def runs_of(
    store: FileResultStore, tenant: str, suite: Suite | None
) -> list[tuple[str, Run]]:
    """The suite's readable runs, oldest first, or none without a suite: the
    newest is the last. Read by `where` and by the state of a suite in
    `digline view`, which name the same newest run. (ADR 0066 §1)

    A partial measurement is not among them: it is not a run of the suite,
    and read as one it would put the suite in `cases_changed` and send the
    person to run the suite again. A replay stays, which `where` names as
    one. (ADR 0076 §3)"""
    if suite is None:
        return []
    listed = suite_runs(store, tenant, suite.name, mint=None)
    return sorted(
        ((key, run) for key, run in listed.runs if run.partial is None),
        key=lambda pair: (pair[1].created_at, pair[0]),
    )


def _waiting(
    root: Path,
    tenant: str,
    suite: Suite | None,
    module: ModuleType | None,
    mine: list[Recording],
) -> int:
    """How many of the suite's recordings were made after its last import,
    all of them where it was never imported; 0 without a capture source,
    which has no import to be after."""
    if suite is None or suite.capture is None or not mine:
        return 0
    since, total = imported_since(root, suite, module, tenant)
    return total if since is None else since


def _answers_from_a_new_setup(
    everything: list[Recording], suite: str, newest: Run
) -> int:
    """How many answers the setup in force gave to cases that also have an
    answer under an earlier setup, where its first answer came after the
    newest run; 0 otherwise, and where a time is not recorded."""
    in_force = setups_in_force(everything, suite)
    eligible = split_recordings(everything, suite).eligible
    # Per form, as the listing reads it: an episode's setup against the
    # episodes, a single call's against the single calls.
    under = [r for r in eligible if r.setup_digest == in_force[r.id is not None]]
    dated = [r.recorded_at for r in under if r.recorded_at is not None]
    if not dated:
        return 0
    if min(instant_of(at) for at in dated) <= instant_of(newest.created_at):
        return 0
    before = {
        capture_id(r.case)
        for r in eligible
        if r.setup_digest != in_force[r.id is not None]
    }
    return sum(1 for r in under if capture_id(r.case) in before)


def _failed(run: Run) -> bool:
    """Whether any check of any case failed in `run`."""
    return any(
        verdict.status == "fail" for case in run.results for verdict in case.verdicts
    )


def _last_import(suite: Suite) -> str | None:
    marks = [
        str(case.metadata["examined_through"])
        for case in suite.cases
        if "examined_through" in case.metadata
    ]
    return max(marks, key=instant_of) if marks else None


@dataclass(frozen=True, slots=True)
class SuiteFound:
    """A suite name the tenant's store holds, with what it holds under it."""

    name: str
    recordings: int
    runs: int


def suites_of(root: Path, tenant: str) -> tuple[SuiteFound, ...]:
    """Every suite name `.digline/<tenant>/` holds, by its recordings and its
    runs, in name order: what a server started without `--suite` can offer to
    start one for. A name is what the store files a suite under; the file that
    declares it is the person's, and the store does not know where it is.
    `_unassigned` is not a suite."""
    store = FileResultStore(root)
    everything, _unreadable = read_recordings(store, tenant)
    recorded: dict[str, int] = {}
    for recording in everything:
        if recording.suite != UNASSIGNED:
            recorded[recording.suite] = recorded.get(recording.suite, 0) + 1
    runs_dir = store.tenant_dir(tenant) / "runs"
    ran = {
        entry.name: sum(1 for _ in entry.glob("*.json"))
        for entry in (runs_dir.iterdir() if runs_dir.is_dir() else ())
        if entry.is_dir()
    }
    return tuple(
        SuiteFound(name, recorded.get(name, 0), ran.get(name, 0))
        for name in sorted({*recorded, *ran})
    )


#: The words each language's lines take from the documentation's example,
#: and are shown with the page's own: the tenant, and the suite.
_EXAMPLE_TENANT = "acme"
_EXAMPLE_SUITES = ("category", "triage", "refunds")


def record_lines(
    tenant: str, suite: str | None
) -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    """`RECORD_LINES` with the documentation's example tenant and suite
    replaced by the ones the page is about, so a line copied from the page
    records where the page reads. Only those words move: each line is
    otherwise the documentation's, held to it by `RECORD_LINES`'s test. With
    no suite, the documentation's example suite stays."""
    shown: list[tuple[str, str, tuple[str, ...]]] = []
    for language, page, lines in RECORD_LINES:
        moved: list[str] = []
        for line in lines:
            line = re.sub(rf"\b{_EXAMPLE_TENANT}\b", tenant, line)
            if suite is not None:
                for example in _EXAMPLE_SUITES:
                    line = re.sub(rf"\b{example}\b", suite, line)
            moved.append(line)
        shown.append((language, page, tuple(moved)))
    return tuple(shown)


def tenants_under(root: Path) -> tuple[str, ...]:
    """The tenants `root/.digline/` holds, by name: a directory with a switch,
    recordings, runs or baselines. A server started without `--suite` serves
    one of them, and names them when it cannot tell which."""
    base = root / ".digline"
    if not base.is_dir():
        return ()
    marks = ("recorder.toml", "recordings", "runs", "baselines")
    return tuple(
        sorted(
            entry.name
            for entry in base.iterdir()
            if entry.is_dir() and any((entry / mark).exists() for mark in marks)
        )
    )
