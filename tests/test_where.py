"""`digline.host.where`: one state per store, the first that holds.

Every store here is written by the writers digline uses: `RecordingWriter`
for recordings, `switch_on` and `switch_off` for the switch, `import_elect`
for the reviewed answers a person names, and `digline run` in a subprocess
for the runs. No document is written by hand, so a state is read off the
files the product writes and not off a shape this file assumed.

Each state has a test and, beside it, the control that keeps it from passing
on a store where something else holds.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from tests._helpers import cli

from digline.cli import EXIT_OK
from digline.core.recording import Recording, setup_digest_of
from digline.core.run import SCHEMA_VERSION, RecordedResponse
from digline.host import import_elect, import_listing, load_suite, where
from digline.host.importing import Shape, answer_id
from digline.host.recording import switch_off, switch_on
from digline.host.where import STATES, Where
from digline.recorder import UNASSIGNED
from digline.store.file_store import FileResultStore, RecordingWriter
from digline.wire.where import where_command, where_said

TENANT = "acme"
SETUP_1: dict[str, object] = {"model": "m", "system": "Be brief."}
SETUP_2: dict[str, object] = {"model": "m", "system": "Be brief, and kind."}

SUITE = """\
from pathlib import Path
from digline.core import JudgeReply, LlmRubric
from digline.host import read_cases
from digline.run import Case, CaptureSource, Response, Suite
HERE = Path(__file__).parent

#: What the judge scores an answer that carries each text; None raises.
SCORES = {scores!r}


def judge(prompt):
    for text, score in SCORES.items():
        if text in prompt:
            if score is None:
                raise RuntimeError("the judge did not answer")
            return JudgeReply(score=score, reason="table")
    return JudgeReply(score=1.0, reason="default")


def target(case):
    return Response(output=str(case.vars["say"]), input="q")


suite = Suite(
    tenant='acme', environment='dev', name='triage',
    assertions=[LlmRubric(rubric='right?', judge=judge, threshold=0.7, tolerance=0.05)],
    cases=[
        Case(id='by-hand', vars={{'say': {say!r}}}),
        *read_cases(HERE / 'captured.json'),
    ],
    samples=2,
    min_agreement='2/2',
    {capture}
)
"""

CAPTURE = (
    "capture=CaptureSource(cases_file='captured.json', repository='private', "
    "check='llm_rubric'),"
)


def write_suite(
    root: Path,
    *,
    capture: bool = True,
    say: str = "fine",
    scores: dict[str, float | None] | None = None,
) -> None:
    (root / "suites").mkdir(exist_ok=True)
    (root / "suites" / "suite.py").write_text(
        SUITE.format(scores=scores or {}, say=say, capture=CAPTURE if capture else ""),
        encoding="utf-8",
    )


def asked(text: str) -> dict[str, object]:
    return {"messages": [{"role": "user", "content": text}]}


def record(
    root: Path,
    *items: tuple[str, str, dict[str, object], str],
    suite: str = "triage",
) -> None:
    """Each item is a question, an answer, a setup and an instant, written by
    the recorder's own writer."""
    writer = RecordingWriter(FileResultStore(root))
    for question, answer, setup, at in items:
        writer.write(
            Recording(
                source_tenant=TENANT,
                app="support",
                suite=suite,
                case=asked(question),
                setup=setup,
                setup_digest=setup_digest_of(setup),
                response=RecordedResponse(output=answer, kind="text", input="q"),
                recorded_at=at,
            )
        )


def read(root: Path, *, with_suite: bool = True) -> Where:
    if not with_suite:
        return where(root, TENANT, suite=None, module=None)
    suite, found = load_suite(str(root / "suites" / "suite.py"), root=root)
    return where(root, TENANT, suite=suite, module=found.module)


def elect(root: Path, **names: Any) -> None:
    """A person's yes or no, written by the import."""
    suite, found = load_suite(str(root / "suites" / "suite.py"), root=root)
    listing = import_listing(root, suite, found.module, TENANT)
    import_elect(listing, by="Ada", **names)


def run(root: Path, *, exits: int = EXIT_OK) -> None:
    done = cli(root, "run", "--suite", "suites/suite.py")
    assert done.returncode == exits, done.stderr


def promote(root: Path) -> None:
    done = cli(
        root,
        "promote",
        "--suite",
        "suites/suite.py",
        "--run",
        "latest",
        "--replacing",
        "none",
    )
    assert done.returncode == EXIT_OK, done.stderr


#: Two answers to one question, under the first setup, before any run.
EARLY = (
    ("refund?", "in 14 days", SETUP_1, "2026-11-03T08:01:00+00:00"),
    ("hours?", "nine to five", SETUP_1, "2026-11-03T08:02:00+00:00"),
)
REFUND_ID = answer_id(asked("refund?"), "in 14 days")
HOURS_ID = answer_id(asked("hours?"), "nine to five")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write_suite(tmp_path)
    return tmp_path


def test_the_states_are_sixteen_in_order() -> None:
    """Sixteen since `reference_only` (#1175); fifteen since `suites_ran` and
    `worse_than_reference` (#1063, A34); thirteen since `no_reference`;
    twelve since ADR 0065 §2 added `cases_changed`, which read eleven."""
    assert STATES[0] == "nothing_recorded" and STATES[-1] == "last_run_red"
    assert STATES.index("suites_ran") == 1
    assert STATES.index("reference_only") == 2
    assert STATES.index("no_reference") == STATES.index("worse_than_reference") - 1
    assert STATES.index("worse_than_reference") == STATES.index("nothing_to_do") - 1
    assert len(STATES) == len(set(STATES)) == 16


# 1 ------------------------------------------------------------------------ #


def test_nothing_recorded_and_never_run(root: Path) -> None:
    assert read(root).state == "nothing_recorded"
    assert read(root, with_suite=False).state == "nothing_recorded"


def test_a_suite_that_has_run_is_past_nothing_recorded(root: Path) -> None:
    """Cases written by hand, a run, and no recorder: not the first state."""
    run(root)
    assert read(root).state != "nothing_recorded"


def test_without_a_suite_the_suites_with_runs_are_listed(root: Path) -> None:
    """#1063: cases written by hand, a run, no recording, and no suite named:
    not *Nothing recorded yet*, but each suite with runs and its state, read
    from the store without the suite's file."""
    run(root)
    found = read(root, with_suite=False)
    assert (found.state, found.count) == ("suites_ran", 1)
    [triage] = found.suites
    assert (triage.name, triage.runs, triage.exit_code) == ("triage", 1, 0)
    assert (triage.reference, triage.compared_exit_code) == (False, None)
    # The same newest run the suite's own reading names.
    assert triage.run_key == read(root).run_key
    # Promoted, the newest run is compared with the reference.
    promote(root)
    [triage] = read(root, with_suite=False).suites
    assert (triage.reference, triage.compared_exit_code) == (True, 0)


def test_where_without_a_suite_prints_the_suites_and_not_nothing_recorded(
    root: Path,
) -> None:
    run(root)
    done = cli(root, "where", "--tenant", TENANT)
    assert done.returncode == EXIT_OK, done.stderr
    assert "Nothing recorded yet" not in done.stdout
    assert "Suite triage: 1 run(s), the newest exits 0, and no reference" in (
        " ".join(done.stdout.split())
    )


# 2 ------------------------------------------------------------------------ #


def test_recording_off_with_everything_imported_and_no_run(root: Path) -> None:
    record(root, *EARLY)
    elect(root, good=[REFUND_ID])
    switch_off(root, TENANT)
    found = read(root)
    assert found.state == "recording_off"
    assert found.count == 2


def test_the_same_store_switched_on_has_not_run(root: Path) -> None:
    record(root, *EARLY)
    elect(root, good=[REFUND_ID])
    switch_on(root, TENANT, production=False)
    assert read(root).state == "never_run"


def test_an_absent_switch_is_not_off(root: Path) -> None:
    """`DIGLINE_RECORD=1` records with no file: no file is not *off*."""
    record(root, *EARLY)
    elect(root, good=[REFUND_ID])
    assert read(root).state == "never_run"


# 3 ------------------------------------------------------------------------ #


def test_calls_that_named_no_suite(root: Path) -> None:
    record(root, *EARLY, suite=UNASSIGNED)
    found = read(root)
    assert found.state == "unassigned"
    assert found.count == 2


def test_one_call_that_named_a_suite_is_past_unassigned(root: Path) -> None:
    record(root, *EARLY, suite=UNASSIGNED)
    record(root, EARLY[0])
    assert read(root).state != "unassigned"


# 4 ------------------------------------------------------------------------ #


def test_recordings_no_suite_reads_yet_with_their_shapes(root: Path) -> None:
    write_suite(root, capture=False)
    record(root, *EARLY)
    found = read(root)
    assert found.state == "no_suite_yet"
    assert (found.suite, found.count) == ("triage", 2)
    assert found.shapes == ((Shape(episode=False, kind="text"), 2),)


def test_without_a_suite_the_recordings_name_one(root: Path) -> None:
    record(root, *EARLY)
    found = read(root, with_suite=False)
    assert (found.state, found.suite, found.count) == ("no_suite_yet", "triage", 2)


def test_a_capture_declaration_is_past_no_suite_yet(root: Path) -> None:
    record(root, *EARLY)
    assert read(root).state != "no_suite_yet"


# 5 ------------------------------------------------------------------------ #


def test_recordings_never_imported(root: Path) -> None:
    record(root, *EARLY)
    found = read(root)
    assert (found.state, found.count) == ("to_import", 2)


def test_recordings_after_the_last_import(root: Path) -> None:
    record(root, *EARLY)
    elect(root, good=[REFUND_ID])
    record(root, ("parcel?", "found it", SETUP_1, "2026-11-03T09:00:00+00:00"))
    found = read(root)
    assert (found.state, found.count) == ("to_import", 1)


# 6 ------------------------------------------------------------------------ #


def test_reviewed_and_never_run(root: Path) -> None:
    record(root, *EARLY)
    elect(root, good=[REFUND_ID], bad=[HOURS_ID])
    found = read(root)
    assert (found.state, found.count) == ("never_run", 2)


# 7 ------------------------------------------------------------------------ #


def test_the_judge_contradicts_a_person(root: Path) -> None:
    record(root, *EARLY)
    elect(root, good=[REFUND_ID], bad=[HOURS_ID])
    run(root)  # the judge passes everything, the no included
    found = read(root)
    assert (found.state, found.count) == ("judge_disagrees", 1)
    assert found.exit_code == 1


def test_a_judge_that_agrees_is_past_disagreement(root: Path) -> None:
    write_suite(root, scores={"nine to five": 0.0})
    record(root, *EARLY)
    elect(root, good=[REFUND_ID], bad=[HOURS_ID])
    run(root)
    assert read(root).state != "judge_disagrees"


# 8 ------------------------------------------------------------------------ #


def test_green_without_a_red(root: Path) -> None:
    record(root, *EARLY)
    elect(root, good=[REFUND_ID])
    run(root)
    found = read(root)
    assert found.state == "green_without_red"
    assert found.exit_code == 0 and found.run_key is not None


def test_one_failed_check_in_an_older_run_is_past_green_without_red(
    root: Path,
) -> None:
    """The newest run fails nothing, and the one before it failed a check:
    the suite has shown it can fail."""
    write_suite(root, scores={"fine": 0.0})
    record(root, *EARLY)
    elect(root, good=[REFUND_ID])
    run(root)
    write_suite(root)
    run(root)
    promote(root)
    assert read(root).state == "nothing_to_do"


# 9 ------------------------------------------------------------------------ #


def test_answers_from_a_setup_that_came_after_the_newest_run(root: Path) -> None:
    write_suite(root, scores={"nine to five": 0.0})
    record(root, *EARLY)
    elect(root, good=[REFUND_ID], bad=[HOURS_ID])
    run(root)
    record(
        root,
        ("refund?", "in fourteen days", SETUP_2, "2099-01-01T08:00:00+00:00"),
        ("hours?", "nine to six", SETUP_2, "2099-01-01T08:01:00+00:00"),
    )
    elect(root, good=[answer_id(asked("refund?"), "in fourteen days")])
    found = read(root)
    assert (found.state, found.count) == ("new_setup", 2)


def test_a_new_setup_before_the_newest_run_is_past_it(root: Path) -> None:
    """The same answers under a new setup, recorded before the newest run: the
    run has read that setup, and the state is the next one. A failed check
    in the run keeps it past `green_without_red`, so this one is asked."""
    write_suite(root, scores={"fine": 0.0})
    record(
        root,
        *EARLY,
        ("refund?", "in fourteen days", SETUP_2, "2026-11-03T09:00:00+00:00"),
    )
    elect(root, good=[answer_id(asked("refund?"), "in fourteen days")])
    run(root)
    promote(root)
    assert read(root).state == "nothing_to_do"


# 10 ----------------------------------------------------------------------- #


def test_no_reference_yet(root: Path) -> None:
    """Runs, the newest green, and nothing promoted: `nothing_to_do` would
    read as done on a suite that gates nothing. The step is to read the runs
    and promote one; the command lists them."""
    write_suite(root, scores={"nine to five": 0.0})
    record(root, *EARLY)
    elect(root, good=[REFUND_ID], bad=[HOURS_ID])
    run(root)
    run(root)
    found = read(root)
    assert (found.state, found.count, found.exit_code) == ("no_reference", 2, 0)
    # The control: the same store with a reference promoted is past it.
    promote(root)
    assert read(root).state == "nothing_to_do"


def test_cases_changed_names_the_cases_and_which_way(root: Path) -> None:
    """A case renamed after the run is one added and one dropped, and the
    state names both, not only a count of two."""
    run(root, exits=EXIT_OK)
    path = root / "suites" / "suite.py"
    path.write_text(
        path.read_text(encoding="utf-8").replace("id='by-hand'", "id='by-hand-2'"),
        encoding="utf-8",
    )
    found = read(root)
    assert found.state == "cases_changed"
    assert (found.added, found.removed, found.count) == (
        ("by-hand-2",),
        ("by-hand",),
        2,
    )


def worse_than_the_reference(root: Path) -> None:
    """A green run promoted, then a run whose one check fails: the run alone
    exits 0, and compared with the reference it exits 1."""
    run(root)
    promote(root)
    write_suite(root, scores={"fine": 0.0})
    done = cli(root, "run", "--suite", "suites/suite.py")
    assert done.returncode in (0, 1), done.stderr


def test_a_run_worse_than_the_reference(root: Path) -> None:
    """A34: the newest run exits 0, and `digline compare` would exit 1, one
    check worse. Read by the same functions, written nowhere."""
    worse_than_the_reference(root)
    found = read(root)
    assert (found.state, found.exit_code) == ("worse_than_reference", 0)
    assert (found.compared_exit_code, found.count) == (1, 1)
    assert (found.causes, found.compared_causes) == ((), ("worse",))
    compared = cli(root, "compare", "--suite", "suites/suite.py", "--run", "latest")
    assert compared.returncode == found.compared_exit_code


def test_nothing_to_do(root: Path) -> None:
    write_suite(root, scores={"nine to five": 0.0})
    record(root, *EARLY)
    elect(root, good=[REFUND_ID], bad=[HOURS_ID])
    run(root)
    promote(root)
    found = read(root)
    assert found.state == "nothing_to_do"
    assert found.compared_exit_code == 0
    assert found.count == 3  # the case by hand and the two reviewed
    assert found.last_import == "2026-11-03T08:02:00+00:00"


# 11 ----------------------------------------------------------------------- #


def test_a_red_run_no_state_above_names(root: Path) -> None:
    write_suite(root, scores={"nine to five": 0.0, "fine": None})
    record(root, *EARLY)
    elect(root, good=[REFUND_ID], bad=[HOURS_ID])
    run(root, exits=2)  # the one measured case could not be judged
    found = read(root)
    assert (found.state, found.exit_code) == ("last_run_red", 2)


# P-1790 ------------------------------------------------------------------- #


def test_nothing_to_do_on_a_suite_never_imported_says_no_import(root: Path) -> None:
    """A project that does not record has no import to read the recordings up
    to, and the sentence said *up to no import yet*, in both languages."""
    write_suite(root, capture=False, scores={"fine": 0.0})
    run(root)
    write_suite(root, capture=False)
    run(root)
    promote(root)
    found = read(root)
    assert (found.state, found.last_import) == ("nothing_to_do", None)
    assert where_said(found, suite_named=True, locale="en") == (
        "1 case(s), and the newest run exits 0. Come back when the application changes."
    )
    assert where_said(found, suite_named=True, locale="it") == (
        "1 caso/i, e l'esecuzione più recente esce 0. Torna quando "
        "l'applicazione cambia."
    )


def test_nothing_to_do_after_an_import_still_names_it(root: Path) -> None:
    """The control: where an import read the recordings, the sentence says
    up to when."""
    write_suite(root, scores={"nine to five": 0.0})
    record(root, *EARLY)
    elect(root, good=[REFUND_ID], bad=[HOURS_ID])
    run(root)
    promote(root)
    said = where_said(read(root), suite_named=True, locale="en")
    assert "read the recordings up to 2026-11-03T08:02:00+00:00" in said


def test_runs_at_an_older_schema_are_counted_and_migrate_is_the_step(
    root: Path,
) -> None:
    """A suite whose every run is at an older schema has run: *never run* sent
    a person with seventy of them to run it. The runs are counted by schema
    and `migrate` is the command. The older document is made by rewriting
    the version a run declares, which is what a store written by the
    release before looks like to this one's scan."""
    write_suite(root, capture=False)
    run(root)
    [written] = (root / ".digline" / TENANT / "runs" / "triage").glob("*.json")
    document = json.loads(written.read_text(encoding="utf-8"))
    document["schema_version"] = SCHEMA_VERSION - 1
    written.write_text(json.dumps(document), encoding="utf-8")
    found = read(root)
    assert (found.state, found.unread) == ("never_run", ((SCHEMA_VERSION - 1, 1),))
    assert where_command(found, "suites/suite.py", ()) == [
        "digline",
        "migrate",
        "--suite",
        "suites/suite.py",
    ]
    said = where_said(found, suite_named=True, locale="en")
    assert said == (
        f"Suite triage has 1 stored run(s), 1 at schema {SCHEMA_VERSION - 1}, "
        f"and this version reads schema {SCHEMA_VERSION}, so none of them is "
        "read here. digline migrate brings the older ones up to date."
    )
    shown = cli(root, "where", "--tenant", TENANT, "--suite", "suites/suite.py")
    assert shown.returncode == EXIT_OK, shown.stderr
    assert shown.stdout.splitlines()[0] == (
        "The suite's runs are not at this version's schema"
    )
    # The control: the same store migrated is past it.
    migrated = cli(root, "migrate", "--suite", "suites/suite.py")
    assert migrated.returncode == EXIT_OK, migrated.stderr
    assert read(root).unread == ()


def test_a_replay_newest_says_what_the_newest_measurement_exits(root: Path) -> None:
    """A red run, then `rejudge` of it under a judge that passes: the replay
    is the newest run and reads *nothing to do*. The sentence says beside it
    that the replay asked the target nothing and what the newest run that
    did exits against the reference."""
    path = root / "suites" / "suite.py"
    recording = "record_responses=True,"

    def suite_with(scores: dict[str, float | None]) -> None:
        path.write_text(
            SUITE.format(scores=scores, say="fine", capture=recording),
            encoding="utf-8",
        )

    suite_with({})
    run(root)
    promote(root)
    suite_with({"fine": 0.0})
    red = cli(root, "run", "--suite", "suites/suite.py")
    assert red.returncode in (0, 1), red.stderr
    red_key = red.stdout.strip()
    suite_with({})
    replayed = cli(root, "rejudge", "--suite", "suites/suite.py", "--run", red_key)
    assert replayed.returncode == EXIT_OK, replayed.stderr
    found = read(root)
    assert found.state == "nothing_to_do"
    assert (found.replayed_from, found.measured) == (red_key, (red_key, 1, True))
    said = where_said(found, suite_named=True, locale="en")
    assert said.endswith(
        f"The newest run is a replay of {red_key}, which asked the target "
        f"nothing; the newest run that did, {red_key}, exits 1 (a check got "
        "worse) compared with the reference."
    )


def test_no_replay_says_nothing_of_one(root: Path) -> None:
    """The control: a newest run that measured carries no replay sentence."""
    write_suite(root, capture=False)
    run(root)
    found = read(root)
    assert (found.replayed_from, found.measured) == (None, None)
    assert "replay" not in where_said(found, suite_named=True, locale="en")
