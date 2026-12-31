"""The journal, and the run that is finished rather than started again.

ADR 0017. A 720-call run killed mid-flight used to lose everything, because
`write_run` happens once, at the end. What is tested here is the record kept as
the run goes, the rules under which a second process may finish it, and — the
one that makes the rest legitimate — that the document a resumed run produces is
the document the killed run was going to produce, byte for byte.

The boundary half is not here. A journal never crosses one: it is not a document,
`digline.wire` does not know its name, and `tests/test_wire_boundary.py` is where
that kind of negative is proved about the surface that would carry it.
"""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any, cast

import pytest
from tests._helpers import cli, judged_under

from digline.core import (
    Artifact,
    CaseProgress,
    CaseResult,
    Contains,
    Run,
)
from digline.core.run import SCHEMA_VERSION, run_to_dict
from digline.host import measure, prepare, unfinished_runs
from digline.host.measure import Prepared
from digline.run import Case, Response, Suite, execute, planned_calls
from digline.store import (
    JOURNAL_VERSION,
    PENDING_DIRNAME,
    ErroredRunError,
    FileJournal,
    FileResultStore,
    JournalBusyError,
    JournalRefusedError,
    journal_key,
)
from digline.targets import Completion, ObservedIdentity, Usage

CREATED = "2026-01-01T00:00:00+00:00"
LATER = "2026-01-02T09:30:00+00:00"
TENANT = "acme"
SUITE = "demo"


def a_suite(*, cases: int = 6, **extra: object) -> Suite:
    return Suite(
        tenant=TENANT,
        environment="staging",
        name=SUITE,
        assertions=[Contains(needle="yes", threshold=1.0)],
        cases=[Case(id=f"c{n}") for n in range(1, cases + 1)],
        **extra,  # pyright: ignore[reportArgumentType]
    )


class Counting:
    """A target that answers, counts, and can be killed at a chosen call.

    `SystemExit` rather than an ordinary exception on purpose: the driver
    contains `Exception` and errors the case, which is not what a supervisor
    does. This is the kill.
    """

    def __init__(self, *, die_at: int | None = None, model: str = "m-1") -> None:
        self.calls: list[str] = []
        self.die_at = die_at
        self.config = {"provider": "fake", "model": model}

    def __call__(self, case: Case) -> Response:
        self.calls.append(case.id)
        if self.die_at is not None and len(self.calls) == self.die_at:
            raise SystemExit(9)
        return Response(output="yes", input=f"ask {case.id}", cost_usd=0.01)


class Rolling:
    """A provider target whose alias resolves to one model and then another."""

    def __init__(self, ids: list[str]) -> None:
        self.observed = ObservedIdentity("alias")
        self.ids = ids
        self.calls = 0

    @property
    def config(self) -> dict[str, object]:
        return {
            "provider": "fake",
            "model": "alias",
            **{k: v for k, v in self.observed.values.items() if v is not None},
        }

    def __call__(self, case: Case) -> Response:
        model = self.ids[min(self.calls, len(self.ids) - 1)]
        self.calls += 1
        self.observed.see(Completion(text="yes", usage=Usage(1, 1), model=model))
        return Response(output="yes")


def launch(
    root: Path,
    suite: Suite,
    target: object,
    *,
    now: str = CREATED,
    resume_key: str | None = None,
    retry_errors: bool = True,
    commit: str | None = "deadbeef",
) -> tuple[FileResultStore, Prepared]:
    store = FileResultStore(root)
    pending = None
    if resume_key is not None:
        found = [p for p in store.pending(TENANT, SUITE) if p.key == resume_key]
        assert found, "no such pending journal"
        pending = found[0]
    prepared = prepare(
        suite,
        target,
        now=now,
        git_commit=commit,
        artifacts={},
        resume=pending,
        retry_errors=retry_errors,
    )
    return store, prepared


def killed(root: Path, suite: Suite, target: Counting, *, now: str = CREATED) -> str:
    """Run until the target kills the process, and return the journal's key."""
    store, prepared = launch(root, suite, target, now=now)
    with pytest.raises(SystemExit):
        measure(suite, target, store=store, prepared=prepared, marker_root=None)  # pyright: ignore[reportArgumentType]
    return journal_key(prepared.header)


def legs(root: Path, key: str) -> list[Path]:
    directory = Path(root) / ".digline" / TENANT / "runs" / SUITE / PENDING_DIRNAME
    return sorted(directory.glob(f"{key}.*.jsonl"))


def records(path: Path) -> list[Any]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# -- what a kill leaves ------------------------------------------------------ #


def test_a_killed_run_loses_one_case_and_not_the_others(tmp_path: Path) -> None:
    """The whole point, in one assertion: four cases were paid for and three
    are on disk. Before the journal there were none."""
    target = Counting(die_at=4)
    key = killed(tmp_path, a_suite(), target)

    assert target.calls == ["c1", "c2", "c3", "c4"]
    lines = records(legs(tmp_path, key)[0])
    assert lines[0]["kind"] == "header"
    assert [line["case"]["case_id"] for line in lines if line["kind"] == "case"] == [
        "c1",
        "c2",
        "c3",
    ]


def test_the_observation_is_written_once_and_before_the_crash(tmp_path: Path) -> None:
    """An identity learnt from the first reply has to be on disk before the
    kill, or the resume has nothing to seed and the roll is averaged away."""

    class Dying(Rolling):
        def __call__(self, case: Case) -> Response:
            if self.calls == 3:
                raise SystemExit(9)
            return super().__call__(case)

    key = killed(tmp_path, a_suite(cases=4), Dying(["m-1"]))  # pyright: ignore[reportArgumentType]
    observed = [
        line for line in records(legs(tmp_path, key)[0]) if line["kind"] == "observed"
    ]
    assert len(observed) == 1, "written when it changes, which is once"
    assert observed[0]["target_config"]["values"]["resolved_model"] == "m-1"


def test_the_journal_holds_what_the_run_file_would_hold_and_no_more(
    tmp_path: Path,
) -> None:
    """Per case, not per sample: the granularity *is* the payload rule. A suite
    that does not record its answers has none in its journal either."""
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    cases = [
        line["case"]
        for line in records(legs(tmp_path, key)[0])
        if line["kind"] == "case"
    ]
    assert all("responses" not in case for case in cases)

    key = killed(
        tmp_path / "recorded",
        a_suite(record_responses=True),
        Counting(die_at=3),
    )
    cases = [
        line["case"]
        for line in records(legs(tmp_path / "recorded", key)[0])
        if line["kind"] == "case"
    ]
    assert all(case["responses"] for case in cases)


# -- the resumed run --------------------------------------------------------- #


def less_the_times(run: Run) -> str:
    """`run`'s document without the keys ADR 0088 §4 names, by name: any other
    key is still compared, byte for byte."""
    document = run_to_dict(run)
    document.pop("duration", None)
    document.pop("resumed_at", None)
    for case in cast(list[dict[str, object]], document["results"]):
        case.pop("judge_time", None)
    return json.dumps(document)


def test_the_resumed_run_is_the_document_the_kill_prevented(tmp_path: Path) -> None:
    """Byte for byte less three named keys, key included. This is the assertion
    that makes ADR 0017 §10 true rather than intended. A time differs between two
    executions whether or not one was killed, and `resumed_at` is the one mark a
    resumed run carries. (ADR 0088 §4)"""
    whole = tmp_path / "whole"
    store, prepared = launch(whole, a_suite(), Counting())
    uninterrupted = measure(
        a_suite(), Counting(), store=store, prepared=prepared, marker_root=None
    )  # pyright: ignore[reportArgumentType]

    broken = tmp_path / "broken"
    key = killed(broken, a_suite(), Counting(die_at=4))
    store, prepared = launch(broken, a_suite(), Counting(), now=LATER, resume_key=key)
    resumed = measure(
        a_suite(), Counting(), store=store, prepared=prepared, marker_root=None
    )  # pyright: ignore[reportArgumentType]

    assert resumed.ref.key == uninterrupted.ref.key
    assert less_the_times(resumed.run) == less_the_times(uninterrupted.run)
    # And the three names are the whole of what differs: each is there to drop.
    assert resumed.run.resumed_at == (LATER,)
    assert uninterrupted.run.resumed_at == ()
    assert resumed.run.duration is not None
    assert resumed.run.created_at == CREATED, "the original, not the rescue"


def test_a_resume_can_itself_be_killed_and_resumed(tmp_path: Path) -> None:
    """Three legs. Every leg but the last ended in a kill, so every leg but the
    last may end in a torn line — and the run they add up to is still one run."""
    suite = a_suite(cases=6)
    key = killed(tmp_path, suite, Counting(die_at=3))

    store, prepared = launch(tmp_path, suite, Counting(die_at=2), resume_key=key)
    second = Counting(die_at=2)
    store, prepared = launch(tmp_path, suite, second, resume_key=key, now=LATER)
    with pytest.raises(SystemExit):
        measure(suite, second, store=store, prepared=prepared, marker_root=None)  # pyright: ignore[reportArgumentType]
    assert len(legs(tmp_path, key)) == 2

    third = Counting()
    store, prepared = launch(tmp_path, suite, third, resume_key=key, now=LATER)
    measured = measure(suite, third, store=store, prepared=prepared, marker_root=None)  # pyright: ignore[reportArgumentType]

    assert measured.ref.key == key, "still the run the first leg started"
    assert measured.run.resumed_at == (LATER, LATER), "one per leg after the first"
    assert measured.run.created_at == CREATED
    assert [case.case_id for case in measured.run.results] == [
        f"c{n}" for n in range(1, 7)
    ]
    assert third.calls == ["c4", "c5", "c6"], "neither leg re-called what was done"
    assert legs(tmp_path, key) == []


def test_the_order_of_the_results_comes_from_the_suite(tmp_path: Path) -> None:
    key = killed(tmp_path, a_suite(), Counting(die_at=4))
    # Journalled c1..c3; the resume calls c4..c6 and must not append them.
    store, prepared = launch(tmp_path, a_suite(), Counting(), resume_key=key)
    run = measure(
        a_suite(), Counting(), store=store, prepared=prepared, marker_root=None
    ).run  # pyright: ignore[reportArgumentType]
    assert [case.case_id for case in run.results] == [
        "c1",
        "c2",
        "c3",
        "c4",
        "c5",
        "c6",
    ]


def test_a_resume_with_nothing_left_to_call_still_writes_the_run(
    tmp_path: Path,
) -> None:
    """A process killed between the last case and `write_run` is the cheapest
    resume there is."""
    suite = a_suite(cases=3)
    store = FileResultStore(tmp_path)
    _, prepared = launch(tmp_path, suite, Counting())
    journal = store.open_journal(prepared.header)
    run = execute(suite, Counting(), created_at=CREATED, on_case=journal.append)
    assert len(run.results) == 3

    target = Counting()
    store, prepared = launch(tmp_path, suite, target, resume_key=journal.key, now=LATER)
    assert prepared.plan.target_calls == 0
    measured = measure(suite, target, store=store, prepared=prepared, marker_root=None)  # pyright: ignore[reportArgumentType]
    assert target.calls == []
    assert len(measured.run.results) == 3
    assert legs(tmp_path, journal.key) == []


def test_the_journal_is_deleted_only_once_the_run_exists(tmp_path: Path) -> None:
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    assert legs(tmp_path, key), "a killed run keeps its journal"
    store, prepared = launch(tmp_path, a_suite(), Counting(), resume_key=key)
    measured = measure(
        a_suite(), Counting(), store=store, prepared=prepared, marker_root=None
    )  # pyright: ignore[reportArgumentType]
    assert store.run_path(measured.ref).exists()
    assert legs(tmp_path, key) == []


# -- the refusals ------------------------------------------------------------ #


def test_every_asserted_fact_refuses_and_costs_nothing(tmp_path: Path) -> None:
    """One case per row of ADR 0017 §6, and each one asserts that **no call was
    made**: a refused resume that had already paid for something would be the
    failure this feature exists to prevent."""
    key = killed(tmp_path, a_suite(), Counting(die_at=3))

    def refuse(suite: Suite, target: Counting, **kw: object) -> str:
        with pytest.raises(JournalRefusedError) as caught:
            launch(tmp_path, suite, target, resume_key=key, **kw)  # pyright: ignore[reportArgumentType]
        assert target.calls == []
        return str(caught.value)

    # the rules
    assert "config_hash" in refuse(a_suite(samples=3, min_agreement="2/3"), Counting())
    # the questions
    assert "cases_digest" in refuse(a_suite(cases=7), Counting())
    # the system under test
    assert "target_config" in refuse(a_suite(), Counting(model="m-2"))
    # the code around it
    assert "git_commit" in refuse(a_suite(), Counting(), commit="cafe")
    # what the document will record of the answers
    assert "record_responses" in refuse(a_suite(record_responses=True), Counting())


def test_the_prompt_that_moved_refuses(tmp_path: Path) -> None:
    """Artifacts are digested in the header for one reason: the prompt is the
    thing under test, and half a run under one of them is not a run."""
    suite = a_suite()
    store = FileResultStore(tmp_path)
    prepared = prepare(
        suite,
        Counting(),
        now=CREATED,
        git_commit=None,
        artifacts={"p.md": _artifact("one")},
    )
    journal = store.open_journal(prepared.header)
    journal.append(CaseProgress(result=CaseResult(case_id="c1")))

    pending = store.pending(TENANT, SUITE)[0]
    with pytest.raises(JournalRefusedError, match="artifacts"):
        prepare(
            suite,
            Counting(),
            now=LATER,
            git_commit=None,
            artifacts={"p.md": _artifact("two")},
            resume=pending,
        )


def _artifact(text: str) -> Artifact:
    return Artifact(sha=sha256(text.encode()).hexdigest(), text=text)


def test_a_journalled_case_the_suite_does_not_declare_is_refused_before_anything(
    tmp_path: Path,
) -> None:
    """The 0.11.0 delta-pass finding, as a regression.

    `execute()` has always refused a `done` naming a case the suite does not
    declare, and that refusal is correct — but it arrives after the journal has
    been opened, so a forged record cost an empty leg file per attempt and
    answered in a `ValueError`. Both halves of ADR 0017 §6 are asserted here:
    the refusal is named and typed, and the journal is exactly as it was.
    """
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    leg = legs(tmp_path, key)[0]
    leg.write_text(
        leg.read_text(encoding="utf-8")
        + json.dumps(
            {
                "kind": "case",
                "cause": "",
                "case": {"case_id": "ghost", "suspended": False, "verdicts": []},
                # A well-formed line at this journal format, so what is refused
                # below is the forged *case* and not a missing bill.
                "usage": {"calls": 1, "counted": 0, "spent_usd": 0.0},
                "judge_usage": {"calls": 0, "counted": 0, "spent_usd": 0.0},
                "target_ms": [1.0],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    before = [path.name for path in legs(tmp_path, key)]
    target = Counting()

    with pytest.raises(JournalRefusedError, match="ghost") as caught:
        launch(tmp_path, a_suite(), target, resume_key=key)

    assert "two case sets" in str(caught.value)
    assert "ValueError" not in str(caught.value), "a refusal, not a type name"
    assert target.calls == []
    assert [path.name for path in legs(tmp_path, key)] == before, (
        "a refused resume opens no journal: an empty leg per attempt is the "
        "cost ADR 0017 §6 says a refusal does not have"
    )


def test_a_journalled_case_with_no_verdict_and_no_suspension_is_refused(
    tmp_path: Path,
) -> None:
    """ADR 0027 §5, beside the refusal above and asserted the same way.

    A declared case this time, so it passes the check above. What is wrong is
    the entry: it answers nothing and was not set aside, and no suite can ask a
    case nothing. Refused before the first call, the journal left as it was,
    and the case named.
    """
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    leg = legs(tmp_path, key)[0]
    leg.write_text(
        leg.read_text(encoding="utf-8")
        + json.dumps(
            {
                "kind": "case",
                "cause": "",
                "case": {"case_id": "c5", "suspended": False, "verdicts": []},
                "usage": {"calls": 1, "counted": 0, "spent_usd": 0.0},
                "judge_usage": {"calls": 0, "counted": 0, "spent_usd": 0.0},
                "target_ms": [1.0],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    before = [path.name for path in legs(tmp_path, key)]
    target = Counting()

    with pytest.raises(JournalRefusedError, match=r"\(c5\)") as caught:
        launch(tmp_path, a_suite(), target, resume_key=key)

    assert "no verdict and no suspension" in str(caught.value)
    assert target.calls == []
    assert [path.name for path in legs(tmp_path, key)] == before


def test_a_finished_journal_is_not_resumable(tmp_path: Path) -> None:
    """Killed between `write_run` and the delete: the run exists, so there is
    nothing to finish."""
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    store, prepared = launch(tmp_path, a_suite(), Counting(), resume_key=key)
    journal = store.open_journal(prepared.header)
    run = execute(
        a_suite(),
        Counting(),
        created_at=CREATED,
        done=prepared.done,
        spent=prepared.spent,
        judged_under=judged_under(a_suite(), Counting()),
    )
    store.write_run(run)
    journal._handle.close()  # pyright: ignore[reportPrivateUsage]

    pending = [p for p in store.pending(TENANT, SUITE) if p.key == key]
    assert pending and pending[0].finished
    with pytest.raises(JournalRefusedError, match="already written"):
        prepare(
            a_suite(),
            Counting(),
            now=LATER,
            git_commit="deadbeef",
            artifacts={},
            resume=pending[0],
        )
    store.drop_pending(TENANT, SUITE, key)
    assert legs(tmp_path, key) == []


def test_two_processes_cannot_resume_one_run(tmp_path: Path) -> None:
    """The whole concurrency story, and it needs no lock file."""
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    store, prepared = launch(tmp_path, a_suite(), Counting(), resume_key=key)
    first = store.open_journal(prepared.header)
    with pytest.raises(JournalBusyError, match="another digline"):
        FileJournal(first.path, prepared.header)
    assert records(first.path)[0]["kind"] == "header", "untouched by the loser"


# -- the seam ---------------------------------------------------------------- #


def test_an_alias_that_rolled_across_the_seam_errors_instead_of_averaging(
    tmp_path: Path,
) -> None:
    """The in-process rule, unchanged by the crash: one case errors, the run is
    still written, it exits unjudged and it cannot be promoted."""
    suite = a_suite(cases=4)
    store = FileResultStore(tmp_path)

    class Dying(Rolling):
        def __call__(self, case: Case) -> Response:
            if self.calls == 2:
                raise SystemExit(9)
            return super().__call__(case)

    first = Dying(["m-1"])
    _, prepared = launch(tmp_path, suite, first)
    with pytest.raises(SystemExit):
        measure(suite, first, store=store, prepared=prepared, marker_root=None)  # pyright: ignore[reportArgumentType]

    second = Rolling(["m-2"])
    pending = store.pending(TENANT, SUITE)[0]
    assert pending.observed_target.values["resolved_model"] == "m-1"
    prepared = prepare(
        suite, second, now=LATER, git_commit="deadbeef", artifacts={}, resume=pending
    )
    run = measure(suite, second, store=store, prepared=prepared, marker_root=None).run  # pyright: ignore[reportArgumentType]

    errored = [
        case.case_id
        for case in run.results
        if any(verdict.status == "error" for verdict in case.verdicts)
    ]
    assert errored, "the roll has to error a case, not be averaged into one model"
    reason = run.results[2].verdicts[0].reason
    assert "m-1" in reason and "m-2" in reason and "pin the model id" in reason
    ref = FileResultStore(tmp_path).write_run(run)
    with pytest.raises(ErroredRunError):
        store.promote_baseline(
            ref,
            run.config_hash,
            expected_baseline=None,
            promoted_at=LATER,
            declared=None,
        )


def test_a_target_that_observes_nothing_is_seeded_with_nothing(
    tmp_path: Path,
) -> None:
    """A plain function has no identity to average, so nothing has to happen."""
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    store, prepared = launch(tmp_path, a_suite(), Counting(), resume_key=key)
    run = measure(
        a_suite(), Counting(), store=store, prepared=prepared, marker_root=None
    ).run  # pyright: ignore[reportArgumentType]
    assert run.target_config.values["model"] == "m-1"


# -- errored cases ----------------------------------------------------------- #


class Weather:
    """Raises on a named case until told to stop."""

    def __init__(self, *, failing: set[str]) -> None:
        self.failing = failing
        self.calls: list[str] = []
        self.config = {"provider": "fake", "model": "m-1"}

    def __call__(self, case: Case) -> Response:
        self.calls.append(case.id)
        if case.id in self.failing:
            raise TimeoutError("the provider did not answer")
        return Response(output="yes")


def test_a_resume_retries_an_errored_case_by_default(tmp_path: Path) -> None:
    """An errored verdict exits 2 and cannot be promoted, so a resume that kept
    it would finish a run nobody can use."""
    suite = a_suite(cases=4)
    store = FileResultStore(tmp_path)
    flaky = Weather(failing={"c2"})
    _, prepared = launch(tmp_path, suite, flaky)
    journal = store.open_journal(prepared.header)
    execute(suite, flaky, created_at=CREATED, on_case=journal.append)
    journal._handle.close()  # pyright: ignore[reportPrivateUsage]

    pending = store.pending(TENANT, SUITE)[0]
    assert pending.errored == {"c2"}
    assert pending.causes == {"c2": "target"}

    better = Weather(failing=set())
    prepared = prepare(
        suite, better, now=LATER, git_commit="deadbeef", artifacts={}, resume=pending
    )
    assert prepared.plan.target_calls == 1
    assert prepared.plan.retried == 1
    run = measure(suite, better, store=store, prepared=prepared, marker_root=None).run  # pyright: ignore[reportArgumentType]
    assert better.calls == ["c2"]
    assert all(
        verdict.status != "error" for case in run.results for verdict in case.verdicts
    )


def test_keep_errors_keeps_them(tmp_path: Path) -> None:
    suite = a_suite(cases=4)
    store = FileResultStore(tmp_path)
    flaky = Weather(failing={"c2"})
    _, prepared = launch(tmp_path, suite, flaky)
    journal = store.open_journal(prepared.header)
    execute(suite, flaky, created_at=CREATED, on_case=journal.append)
    journal._handle.close()  # pyright: ignore[reportPrivateUsage]

    better = Weather(failing=set())
    pending = store.pending(TENANT, SUITE)[0]
    prepared = prepare(
        suite,
        better,
        now=LATER,
        git_commit="deadbeef",
        artifacts={},
        resume=pending,
        retry_errors=False,
    )
    assert prepared.plan.target_calls == 0
    assert prepared.retrying == {}
    run = measure(suite, better, store=store, prepared=prepared, marker_root=None).run  # pyright: ignore[reportArgumentType]
    assert better.calls == []
    assert run.results[1].verdicts[0].status == "error"


def test_the_cause_is_recorded_for_each_layer(tmp_path: Path) -> None:
    """Recorded so a reader can tell the target's weather from a bug of their
    own — and never acted on, which is what the retry default means."""
    suite = Suite(
        tenant=TENANT,
        environment="staging",
        name=SUITE,
        assertions=[Contains(needle="yes", threshold=1.0)],
        cases=[Case(id="c1"), Case(id="c2")],
    )
    store = FileResultStore(tmp_path)
    _, prepared = launch(tmp_path, suite, Counting())
    journal = store.open_journal(prepared.header)

    def mapper(response: Response, case: Case) -> object:
        raise RuntimeError("no")

    execute(
        suite,
        Counting(),
        created_at=CREATED,
        mapper=mapper,  # pyright: ignore[reportArgumentType]
        on_case=journal.append,
    )
    journal._handle.close()  # pyright: ignore[reportPrivateUsage]
    assert store.pending(TENANT, SUITE)[0].causes == {"c1": "mapper", "c2": "mapper"}


# -- the file ---------------------------------------------------------------- #


def test_a_torn_last_line_is_the_one_the_kill_interrupted(tmp_path: Path) -> None:
    key = killed(tmp_path, a_suite(), Counting(die_at=4))
    path = legs(tmp_path, key)[0]
    path.write_text(path.read_text() + '{"kind": "case", "ca', encoding="utf-8")
    pending = FileResultStore(tmp_path).pending(TENANT, SUITE)[0]
    assert not pending.refusal
    assert sorted(pending.done) == ["c1", "c2", "c3"]


def test_a_corrupt_line_in_the_middle_is_refused_by_name(tmp_path: Path) -> None:
    key = killed(tmp_path, a_suite(), Counting(die_at=4))
    path = legs(tmp_path, key)[0]
    lines = path.read_text(encoding="utf-8").splitlines()
    lines[2] = "{not json"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    pending = FileResultStore(tmp_path).pending(TENANT, SUITE)[0]
    assert "corrupt at line 3" in pending.refusal


def test_an_unknown_journal_format_is_named_and_left_on_disk(tmp_path: Path) -> None:
    """A work file has a version and no migration. What it does not have is a
    digline willing to delete it on a guess."""
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    path = legs(tmp_path, key)[0]
    lines = path.read_text(encoding="utf-8").splitlines()
    header = json.loads(lines[0])
    header["journal_version"] = JOURNAL_VERSION + 1
    lines[0] = json.dumps(header)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    pending = FileResultStore(tmp_path).pending(TENANT, SUITE)[0]
    assert "journal format" in pending.refusal
    # Newer than this digline reads, so the way through is an upgrade.
    assert "Upgrade digline to finish this run, or start it again" in pending.refusal
    assert path.exists()
    with pytest.raises(JournalRefusedError, match="journal format"):
        prepare(
            a_suite(),
            Counting(),
            now=LATER,
            git_commit="deadbeef",
            artifacts={},
            resume=pending,
        )


def test_the_journal_is_invisible_to_everything_that_reads_documents(
    tmp_path: Path,
) -> None:
    """A journal is not a run: nothing lists it, scans it or migrates it."""
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    store = FileResultStore(tmp_path)
    assert legs(tmp_path, key), "the journal is there to be overlooked"
    assert store.list_runs(TENANT, SUITE) == ()
    assert store.scan_runs(TENANT, SUITE).runs == ()
    assert store.scan_runs(TENANT, SUITE).unreadable == ()
    assert store.run_paths(TENANT, SUITE) == ()


def test_the_generated_gitignore_already_covers_the_journal(tmp_path: Path) -> None:
    """`*/runs/` ignores the directory and everything beneath it, so a journal
    cannot reach a commit and no new rule was needed."""
    killed(tmp_path, a_suite(), Counting(die_at=3))
    ignore = (tmp_path / ".digline" / ".gitignore").read_text(encoding="utf-8")
    assert "*/runs/" in ignore
    assert PENDING_DIRNAME not in ignore


# -- what did not move ------------------------------------------------------- #


def test_the_schema_did_not_move(tmp_path: Path) -> None:
    """ADR 0017's own condition. A resumed run carries no marker, so the
    document has exactly the keys it had — asserted as a set, so a field added
    by accident fails here rather than in somebody's baseline.

    The constant moved to 11 under ADR 0018, and this test is unchanged in what
    it asserts: that condition was never *the schema stands still forever*, it
    was **the journal adds nothing to it**. `resumed_at` boards there as a
    declared passenger of somebody else's bump (ADR 0018 §3), which is exactly
    the shape ADR 0017 §11 wrote the brief for — so the key-set comparison below
    is still the thing worth checking, and it still passes for the journal's own
    reason. It moved to 12 under ADR 0024 for `CaseResult.calibration`, and the
    same holds a second time. It moved to 13 under ADR 0018 §1's 2026-09-17
    amendment for the tool call nobody named, and holds a third — with one
    thing this test does not see and `test_nameless_tool_call.py` does: the
    journal's own version did not move with it, so an older digline reading a
    journal line is kept honest by refusing the omitted `tool` by name.

    It moved to 14 under ADR 0025 for `Run.usage`, and the condition holds a
    fourth time — but this is the first bump where the **journal's own version
    moved too**, to 2, so the sentence has to be said more carefully than
    before. `usage` is on the document as a declared passenger of ADR 0025, not
    because a resume needs it: an uninterrupted run carries exactly the same
    key. What the journal gained is a *bill line of its own*, which lives in the
    journal file and in no run document — so the key set below is unchanged by
    it, which is the whole claim.

    The two versions moving in one release is a coincidence of one train and not
    a coupling: `JOURNAL_VERSION` is independent of `SCHEMA_VERSION` by design
    (ADR 0017 §2) and stood still through 11, 12 and 13. Here it moves for its
    own reason — a 0.15.x reader that ignored a bill line would resume and write
    a document under-billing every leg it did not run, so it must refuse by
    name, the way `sample_means` had to.
    """
    # It moved to 15 under ADR 0026 for `Usage.thinking_tokens`, and the
    # condition holds a fifth time: the journal's own version did **not** move
    # with it, which is the independence ADR 0017 §2 states and 0.16.0's
    # coincidence did not create. It moved to 17 under ADR 0024 §4.7's
    # 2026-09-26 amendment, and holds a sixth: the band's `assertion_id` is on
    # every calibration case, resumed or not, and the journal version stands.
    # It moved to 18 under ADR 0034 §8 for `projected`, and holds a seventh:
    # the flag is the run's, and the journal records cases and configurations,
    # which do not write it. It moved to 19 under ADR 0052 for
    # `modules_unchecked`, and holds an eighth: the loader's finding is handed
    # to the run by its launcher, and the journal records none of it. It moved
    # to 20 under ADR 0050 for `floor_standard_errors`, and holds a ninth: the
    # width rides inside the verdicts a leg already records, absent where none
    # is declared, so a leg written before it reads as declaring none. It
    # moved to 21 for two markers on a line of the bill (#563) and
    # `error_kind` on a case (#425), and holds a tenth: the markers ride in the
    # bill line a leg already records and the word in its case record, each
    # absent where not recorded, so a leg written before it reads as not
    # recorded rather than misread. It moved to 22 for `origin` on a verdict
    # and `named` on a configuration (ADR 0034 §17), and holds an eleventh:
    # both ride in the case and configuration records a leg already writes
    # with the document's own serializer, each absent where not recorded. It
    # moved to 23 for `finish` and `tools` on a recorded response (ADR 0057),
    # which a leg carries inside the response it already writes, each absent
    # where not recorded. The journal's version stands by its own rule, as it
    # did for `pid` and `host`. It moved to 24 for `excluded_at_promotion`
    # (ADR 0065 §1), which only a reference carries and no leg writes. It
    # moved to 25 for a reviewed answer's record in its new shape (ADR 0067),
    # which a leg carries inside the case it already writes, each key absent
    # where it says nothing, as at 23. At 26 both move, and the journal's for
    # its own reason, not the schema's: a reader at 3 that ignored `partial` in
    # a header would resume a partial measurement as a whole one (ADR 0076 §2,
    # ADR 0080 §5). That is a coincidence of one train again, as at 14. And at
    # 27: a reader at 4 that ignored `judge_usage` on a case would write a
    # judges' bill short of the earlier legs (ADR 0085 §3).
    assert (SCHEMA_VERSION, JOURNAL_VERSION) == (27, 5)
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    store, prepared = launch(tmp_path, a_suite(), Counting(), resume_key=key)
    resumed = measure(
        a_suite(), Counting(), store=store, prepared=prepared, marker_root=None
    ).run  # pyright: ignore[reportArgumentType]
    plain = Run(
        tenant=TENANT,
        environment="staging",
        suite=SUITE,
        config_hash=a_suite().config_hash(),
        created_at=CREATED,
    )
    # Both extras are things the **driver** stamps and a hand-built `Run` does
    # not: which digline wrote the document, and what the run consumed. An
    # uninterrupted run carries the same two, which is the claim being made —
    # the journal adds nothing of its own to the document. `duration` is the
    # driver's too; `resumed_at`, since 27, is the one mark of the resume.
    # (ADR 0088 §4)
    assert set(run_to_dict(resumed)) - set(run_to_dict(plain)) == {
        "digline_version",
        "duration",
        "resumed_at",
        "usage",
    }


def test_planned_calls_subtracts_what_it_will_not_call() -> None:
    suite = a_suite()
    assert (
        planned_calls(suite)
        .sentence()
        .startswith(f"tenant {TENANT!r} · 6 cases × 1 sample = 6 calls")
    )
    plan = planned_calls(suite, done={"c1", "c2"}, retried=1)
    assert plan.target_calls == 4
    assert plan.reused == 2
    assert "4 of 6 cases" in plan.sentence()
    assert "2 cases already judged" in plan.sentence()
    assert "1 case retried after an error" in plan.sentence()


# -- the command line -------------------------------------------------------- #


JOURNALLED_SUITE = """\
import os
from pathlib import Path

from digline.core import Contains
from digline.run import Case, Response, Suite

STATE = Path(__file__).parent / "calls.txt"

suite = Suite(
    tenant="acme",
    environment="staging",
    name="demo",
    assertions=[Contains(needle="yes", threshold=1.0)],
    cases=[Case(id="c1"), Case(id="c2"), Case(id="c3")],
)


def target(case):
    seen = STATE.read_text().split()
    STATE.write_text(" ".join([*seen, case.id]))
    if len(seen) + 1 == int((Path(__file__).parent / "die.txt").read_text()):
        # What a kill does: the process ends with no unwinding. A `SystemExit`
        # stood in for it until ADR 0041 §4.3, and a front end now stops on one
        # and refuses it.
        os._exit(9)
    return Response(output="yes")
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "suite.py").write_text(JOURNALLED_SUITE, encoding="utf-8")
    (tmp_path / "calls.txt").write_text("", encoding="utf-8")
    (tmp_path / "die.txt").write_text("2", encoding="utf-8")
    return tmp_path


def test_the_cli_finishes_a_killed_run(project: Path) -> None:
    first = cli(project, "run", "--suite", "suite.py")
    assert first.returncode == 9

    (project / "die.txt").write_text("99", encoding="utf-8")
    done = cli(project, "run", "--suite", "suite.py", "--resume")
    assert done.returncode == 0, done.stderr
    assert "2 of 3 cases" in done.stderr
    assert "1 case already judged" in done.stderr
    key = done.stdout.strip()
    stored = json.loads(
        (project / ".digline" / "acme" / "runs" / "demo" / f"{key}.json").read_text()
    )
    assert [case["case_id"] for case in stored["results"]] == ["c1", "c2", "c3"]
    assert (project / "calls.txt").read_text().split() == ["c1", "c2", "c2", "c3"]


def test_resume_with_nothing_pending_refuses_rather_than_starting_a_run(
    project: Path,
) -> None:
    """Somebody who typed `--resume` believed there was something to finish,
    and starting the whole suite instead is the surprise this flag must not
    spring."""
    (project / "die.txt").write_text("99", encoding="utf-8")
    done = cli(project, "run", "--suite", "suite.py", "--resume")
    assert done.returncode == 64
    assert "does not start one" in done.stderr
    assert (project / "calls.txt").read_text().strip() == ""


def test_a_plain_run_names_the_journal_it_is_leaving_behind(project: Path) -> None:
    """Silently abandoning paid calls is the same surprise pointed the other
    way, so the note says what would finish them."""
    assert cli(project, "run", "--suite", "suite.py").returncode == 9
    (project / "die.txt").write_text("99", encoding="utf-8")
    done = cli(project, "run", "--suite", "suite.py")
    assert done.returncode == 0, done.stderr
    assert "was started and never written" in done.stderr
    assert "--resume" in done.stderr


def test_run_json_says_what_this_launch_did(project: Path) -> None:
    assert cli(project, "run", "--suite", "suite.py").returncode == 9
    (project / "die.txt").write_text("99", encoding="utf-8")
    done = cli(project, "run", "--suite", "suite.py", "--json", "--resume")
    payload = json.loads(done.stdout)
    assert payload["resumed"] is True
    assert payload["reused"] == 1
    assert (
        json.loads(cli(project, "run", "--suite", "suite.py", "--json").stdout)[
            "resumed"
        ]
        is False
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("journal_version", str(JOURNAL_VERSION)),
        ("journal_version", float(JOURNAL_VERSION)),
        ("journal_version", JOURNAL_VERSION + 0.9),
        ("leg", True),
        ("leg", "1"),
    ],
)
def test_a_header_whose_integer_is_not_one_is_refused_by_name(
    tmp_path: Path, field: str, value: object
) -> None:
    """`int()` read `"3"` and `3.9` as journal format 3, and `true` as leg 1:
    a header that declares neither was resumed as if it had. The refusal names
    the field and never echoes what the file holds. (#350)"""
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    path = legs(tmp_path, key)[0]
    lines = path.read_text(encoding="utf-8").splitlines()
    header = json.loads(lines[0])
    header[field] = value
    lines[0] = json.dumps(header)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    pending = FileResultStore(tmp_path).pending(TENANT, SUITE)[0]

    assert f"{field!r} is a JSON " in pending.refusal, pending.refusal
    assert "not an integer" in pending.refusal
    assert path.exists()


# -- a refusal names a place, never what the file holds (#350) --------------- #

#: What a corrupted leg holds, and what no refusal of it may repeat.
HELD = "held-7f3a"


def _corrupt(record: dict[str, Any], how: str) -> None:
    """One way, of twenty, to make a `case` record hold `HELD` where the
    reader looks. A response is written in where the mutation needs one: this
    suite's cases record none."""
    case = record["case"]
    verdict = case["verdicts"][0]
    if how == "case_id_object":
        case["case_id"] = {"x": HELD}
    elif how == "verdicts_string":
        case["verdicts"] = HELD
    elif how == "verdict_status":
        verdict["status"] = HELD
    elif how == "verdict_score_string":
        verdict["score"] = HELD
    elif how == "verdict_name_object":
        verdict["assertion"] = {HELD: 1}
    elif how == "verdict_floor_string":
        verdict["floor_standard_errors"] = HELD
    elif how == "verdict_metadata_key":
        verdict["metadata"] = {HELD: [HELD]}
    elif how == "responses_string":
        case["responses"] = [HELD]
    elif how == "response_kind_string":
        case["responses"] = [{"output": "x", "kind": HELD}]
    elif how == "response_cost_string":
        case["responses"] = [{"output": "x", "cost_usd": HELD}]
    elif how == "response_latency_array":
        case["responses"] = [{"output": "x", "latency_ms": [HELD]}]
    elif how == "response_tool_call_tool":
        case["responses"] = [{"output": "x", "tool_calls": [{"tool": {HELD: 1}}]}]
    elif how == "suspended_string":
        case["suspended"] = HELD
    elif how == "error_kind_string":
        case["error_kind"] = HELD
    elif how == "calibration_string":
        case["calibration"] = HELD
    elif how == "usage_string":
        record["usage"] = HELD
    elif how == "usage_line_strings":
        record["usage"] = {field: HELD for field in record["usage"]}
    elif how == "case_missing":
        del record["case"]
        record[HELD] = 1
    elif how == "kind_string":
        record["kind"] = HELD
    else:
        raise AssertionError(how)


def _corrupted_refusal(root: Path, how: str) -> str:
    key = killed(root, a_suite(), Counting(die_at=4))
    path = legs(root, key)[0]
    lines = path.read_text(encoding="utf-8").splitlines()
    at = next(i for i, line in enumerate(lines) if json.loads(line)["kind"] == "case")
    record = json.loads(lines[at])
    _corrupt(record, how)
    lines[at] = json.dumps(record)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return FileResultStore(root).pending(TENANT, SUITE)[0].refusal


@pytest.mark.parametrize(
    "how",
    [
        # Read without a refusal: `str()` makes an object a `case_id` and a
        # verdict's name, and a verdict's metadata keys are free. For these
        # three the assertion holds because there is nothing to read.
        "case_id_object",
        "verdict_name_object",
        "verdict_metadata_key",
        "verdicts_string",
        "verdict_status",
        "verdict_score_string",
        "verdict_floor_string",
        pytest.param(
            "responses_string",
            marks=pytest.mark.xfail(
                raises=AttributeError,
                strict=True,
                reason="a crash, not repaired here: the reader calls .get on a "
                "response that is a string, and the AttributeError leaves "
                "`pending` uncaught instead of refusing the leg",
            ),
        ),
        "response_kind_string",
        "response_cost_string",
        "response_latency_array",
        "response_tool_call_tool",
        "suspended_string",
        "error_kind_string",
        "calibration_string",
        "usage_string",
        "usage_line_strings",
        "case_missing",
        "kind_string",
    ],
)
def test_a_corrupted_leg_is_refused_without_repeating_what_it_holds(
    tmp_path: Path, how: str
) -> None:
    """A refusal names the field and never echoes what the file holds (#350),
    on every way of corrupting a record measured for it. The twentieth way,
    a byte that is not UTF-8, is the codec's message and is below."""
    refusal = _corrupted_refusal(tmp_path, how)

    assert HELD not in refusal, refusal


@pytest.mark.parametrize(
    ("how", "field"),
    [
        ("verdict_status", "'status'"),
        ("usage_string", "'usage'"),
        ("kind_string", "'kind'"),
        ("response_kind_string", "'kind'"),
        ("verdict_floor_string", "'floor_standard_errors'"),
    ],
)
def test_the_refusal_still_names_the_record_and_the_field(
    tmp_path: Path, how: str, field: str
) -> None:
    """The five that repeated a value now name where it is: which line of
    which leg, and which field. That is what makes a refusal one a person can
    act on."""
    refusal = _corrupted_refusal(tmp_path, how)

    assert refusal.startswith("leg 1 of "), refusal
    assert "at line 3" in refusal, refusal
    assert field in refusal, refusal


def test_a_byte_that_is_not_utf8_keeps_the_codecs_message(tmp_path: Path) -> None:
    """The codec's message stays: it reaches only the standard error of the
    person who ran the command, which is their perimeter (ADR 0043), and the
    store never resumes a journal for anybody else (ADR 0017 §11)."""
    key = killed(tmp_path, a_suite(), Counting(die_at=4))
    path = legs(tmp_path, key)[0]
    data = path.read_bytes()
    cut = data.index(b'"case_id"') + 3
    path.write_bytes(data[:cut] + b"\xe9" + data[cut:])

    refusal = FileResultStore(tmp_path).pending(TENANT, SUITE)[0].refusal

    assert refusal.startswith("leg 1 of "), refusal
    assert "can't decode byte 0xe9" in refusal, refusal


# -- a leg that is not one digline wrote ------------------------------------- #
#
# Each is refused in the words of a malformed leg, as the line that does not
# parse is, and never raises: a record before the header, a line that is JSON
# and not an object, a header whose times are not times.

ENDED = '{"kind": "ended", "wall_ms": 1}'


def _unwritten_header(lines: list[str]) -> list[str]:
    return [ENDED, *lines]


def _not_an_object(lines: list[str]) -> list[str]:
    return [lines[0], "[1]", *lines[1:]]


def _started_at_not_a_time(lines: list[str]) -> list[str]:
    header = json.loads(lines[0])
    header["started_at"] = "\u001b[2Jnot a time"
    return [json.dumps(header), *lines[1:]]


def _created_at_not_a_time(lines: list[str]) -> list[str]:
    header = json.loads(lines[0])
    header["created_at"] = "yesterday"
    return [json.dumps(header), *lines[1:]]


UNWRITTEN = {
    "a record before the header": (_unwritten_header, "line 1"),
    "a line that is not an object": (_not_an_object, "line 2"),
    "started_at that is not a time": (_started_at_not_a_time, "line 1"),
    "created_at that is not a time": (_created_at_not_a_time, "line 1"),
}


@pytest.mark.parametrize("how", list(UNWRITTEN))
def test_a_leg_digline_did_not_write_is_refused_as_malformed(
    tmp_path: Path, how: str
) -> None:
    change, where = UNWRITTEN[how]
    key = killed(tmp_path, a_suite(), Counting(die_at=4))
    [path] = legs(tmp_path, key)
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(change(lines)) + "\n", encoding="utf-8")
    [pending] = FileResultStore(tmp_path).pending(TENANT, SUITE)
    assert f"is malformed at {where}" in pending.refusal, pending.refusal
    assert "\u001b" not in pending.refusal


def test_a_second_legs_start_that_is_not_a_time_never_reaches_the_run(
    tmp_path: Path,
) -> None:
    """The time a second leg started is the run's `resumed_at`: held to a
    time where the journal is read, so the journal is refused and no run
    carries it to be refused at projection."""
    key = killed(tmp_path, a_suite(), Counting(die_at=4))
    [first] = legs(tmp_path, key)
    lines = first.read_text(encoding="utf-8").splitlines()
    second = first.with_name(first.name.replace(".1.jsonl", ".2.jsonl"))
    assert second != first
    second.write_text(
        "\n".join(_started_at_not_a_time(lines[:1])) + "\n", encoding="utf-8"
    )
    [pending] = FileResultStore(tmp_path).pending(TENANT, SUITE)
    assert "leg 2" in pending.refusal and "is malformed at line 1" in pending.refusal
    assert pending.resumed_at == ()


@pytest.mark.parametrize("how", list(UNWRITTEN))
def test_the_command_refuses_it_as_it_refuses_every_journal_and_raises_nothing(
    tmp_path: Path, how: str
) -> None:
    """`digline run --resume` over such a leg: the sentence of a malformed
    journal and the exit code of the other refusals, where it used to end in
    a traceback. The leg stays on disk, as every refused journal does."""
    from tests.test_schema_train_27 import interrupted

    from digline.cli.main import EXIT_USAGE

    change, where = UNWRITTEN[how]
    root = tmp_path / "project"
    journal = interrupted(None, root)
    lines = journal.read_text(encoding="utf-8").splitlines()
    journal.write_text("\n".join(change(lines)) + "\n", encoding="utf-8")
    kept = journal.read_bytes()
    refused = cli(root, "run", "--suite", "suite.py", "--resume")
    assert refused.returncode == EXIT_USAGE, refused.stdout + refused.stderr
    assert f"is malformed at {where}" in refused.stderr, refused.stderr
    assert "Traceback" not in refused.stderr, refused.stderr
    assert journal.read_bytes() == kept


# -- what the run was launched with ------------------------------------------ #


def _leg(root: Path, target: Counting, now: str, meta: dict[str, object]) -> Any:
    """One leg of a run launched with `meta`: the run, or `None` if killed."""
    store = FileResultStore(root)
    found = store.pending(TENANT, SUITE)
    prepared = prepare(
        a_suite(),
        target,
        now=now,
        git_commit="deadbeef",
        artifacts={},
        resume=found[0] if found else None,
    )
    try:
        return measure(
            a_suite(),
            target,
            store=store,
            prepared=prepared,
            run_metadata=meta,
            marker_root=None,
        ).run
    except SystemExit:
        return None


def test_a_resumed_run_keeps_what_it_was_launched_with(tmp_path: Path) -> None:
    """A resume that names nothing kept the series and dropped the rest, so the
    document no longer said which prompt version it measured."""
    given: dict[str, object] = {"prompt": "v7", "series": "s1", "note": "a", "n": 0.5}
    assert _leg(tmp_path, Counting(die_at=2), CREATED, given) is None
    # Two resumes: what the third leg reads is the second leg's journal.
    assert _leg(tmp_path, Counting(die_at=2), LATER, {"note": "b"}) is None
    run = _leg(tmp_path, Counting(), LATER, {"reviewer": "c"})
    assert run is not None
    assert run.metadata == {**given, "note": "b", "reviewer": "c"}
    # And what is stored is what a run never killed would have stored.
    whole = _leg(tmp_path / "whole", Counting(), CREATED, dict(run.metadata))
    store = FileResultStore(tmp_path)
    (ref,) = store.scan_runs(TENANT, SUITE).runs
    assert store.read_run(ref).metadata == whole.metadata


def test_a_journal_that_records_no_metadata_is_still_finished(tmp_path: Path) -> None:
    assert _leg(tmp_path, Counting(die_at=2), CREATED, {"prompt": "v7"}) is None
    (pending,) = FileResultStore(tmp_path).pending(TENANT, SUITE)
    (leg,) = legs(tmp_path, pending.key)
    first, *rest = leg.read_text(encoding="utf-8").splitlines()
    header = json.loads(first)
    assert header.pop("metadata") == {"prompt": "v7"}
    leg.write_text("\n".join([json.dumps(header), *rest]) + "\n", encoding="utf-8")
    run = _leg(tmp_path, Counting(), LATER, {})
    assert run is not None and run.metadata == {}


@pytest.mark.parametrize("held", [[], ["prompt"], "prompt", None])
def test_metadata_that_is_not_an_object_refuses_the_leg(
    tmp_path: Path, held: object
) -> None:
    assert _leg(tmp_path, Counting(die_at=2), CREATED, {"prompt": "v7"}) is None
    (pending,) = FileResultStore(tmp_path).pending(TENANT, SUITE)
    (leg,) = legs(tmp_path, pending.key)
    first, *rest = leg.read_text(encoding="utf-8").splitlines()
    header = {**json.loads(first), "metadata": held}
    leg.write_text("\n".join([json.dumps(header), *rest]) + "\n", encoding="utf-8")
    (pending,) = FileResultStore(tmp_path).pending(TENANT, SUITE)
    assert "malformed at line 1" in pending.refusal


# -- a journal of another format --------------------------------------------- #


def _rewritten(root: Path, key: str, **header: object) -> Path:
    (leg,) = legs(root, key)
    first, *rest = leg.read_text(encoding="utf-8").splitlines()
    held = {**json.loads(first), **header}
    leg.write_text("\n".join([json.dumps(held), *rest]) + "\n", encoding="utf-8")
    return leg


@pytest.mark.parametrize("version", [4, JOURNAL_VERSION + 1])
def test_a_journal_of_another_format_still_says_when_it_started(
    tmp_path: Path, version: int
) -> None:
    key = killed(tmp_path, a_suite(), Counting(die_at=2))
    _rewritten(tmp_path, key, journal_version=version, digline_version="1.10.0")
    store = FileResultStore(tmp_path)
    (row,) = unfinished_runs(store, TENANT, SUITE)
    assert f"journal format {version}" in row.refusal
    assert (row.key, row.created_at) == (key, CREATED)
    # What such a journal does not say, it still does not.
    assert row.series is None and row.usage is None
    (pending,) = store.pending(TENANT, SUITE)
    assert pending.header is None and pending.created_at == CREATED


def test_a_start_that_is_not_a_time_is_not_said(tmp_path: Path) -> None:
    key = killed(tmp_path, a_suite(), Counting(die_at=2))
    _rewritten(tmp_path, key, journal_version=4, created_at="<b>yesterday</b>")
    (row,) = unfinished_runs(FileResultStore(tmp_path), TENANT, SUITE)
    assert row.refusal and row.created_at is None


def test_a_journal_that_is_readable_says_the_first_leg_s_start(
    tmp_path: Path,
) -> None:
    key = killed(tmp_path, a_suite(), Counting(die_at=2))
    assert _leg(tmp_path, Counting(die_at=2), LATER, {}) is None
    (row,) = unfinished_runs(FileResultStore(tmp_path), TENANT, SUITE)
    assert (row.legs, row.created_at, row.refusal) == (2, CREATED, "")
    # Damaged in its second leg, it is refused and the first one still said it.
    second = legs(tmp_path, key)[1]
    second.write_text("not a record\n{}\n", encoding="utf-8")
    (row,) = unfinished_runs(FileResultStore(tmp_path), TENANT, SUITE)
    assert row.refusal and row.created_at == CREATED
