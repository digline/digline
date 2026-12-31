"""How long a run took and how long its judges took. (ADR 0088)

The target and the judges here are local classes that wait a known time: no
provider and no model is called. A time is read off a clock, so what is asserted
is a floor, never an equality, except where the times are handed in.
"""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path
from time import sleep
from typing import Any

import pytest
from tests._helpers import cli, judged_under
from tests.test_journal import CREATED, LATER, launch, legs
from tests.test_projection import Table

from digline.core import (
    Contains,
    Disclosure,
    Duration,
    JudgeReply,
    JudgeTime,
    LlmRubric,
    Run,
    Usage,
    judge_time,
    project_served,
    redact,
    run_from_json,
    run_to_json,
)
from digline.host import measure, unfinished_runs
from digline.report import render_run_html
from digline.report.timings import (
    compare_duration_lines,
    duration_lines,
    judge_time_lines,
)
from digline.run import Case, Response, Suite, execute, rejudge
from digline.store import FileResultStore
from digline.targets import Completion, ModelPrice, Pricing
from digline.targets.judge import ScoreJudge
from digline.wire.compare import duration_json, judge_time_json

#: What each call waits, in milliseconds.
TARGET_MS = 4.0
JUDGE_MS = 8.0


class Judge(ScoreJudge):
    provider = "fake"
    system = "unused"

    def __init__(self) -> None:
        super().__init__(
            model="j-1", max_tokens=16, pricing=Pricing({"j-1": ModelPrice(1.0, 0.0)})
        )

    def _complete(self, system: str, prompt: str) -> Completion:
        sleep(JUDGE_MS / 1000)
        return Completion(
            text=json.dumps({"score": 1.0, "reason": "ok"}), usage=Usage(1, 0)
        )


class Target:
    """Waits, and dies at a chosen call as `test_journal.Counting` does. It
    reports no latency: the driver's clock is the one that is read."""

    def __init__(self, die_at: int | None = None) -> None:
        self.calls = 0
        self.die_at = die_at

    def __call__(self, case: Case) -> Response:
        self.calls += 1
        sleep(TARGET_MS / 1000)
        if self.calls == self.die_at:
            raise SystemExit(9)
        return Response(output="yes", input="ask", cost_usd=0.01)


def rubric(judge: Any) -> LlmRubric:
    return LlmRubric(rubric="ok?", judge=judge, threshold=0.5, tolerance=0.0)


def a_suite(*checks: Any, cases: int = 3, **extra: Any) -> Suite:
    return Suite(
        tenant="acme",
        environment="staging",
        name="demo",
        assertions=list(checks) or [rubric(Judge())],
        cases=[Case(id=f"c{n}") for n in range(1, cases + 1)],
        **extra,
    )


def ran(suite: Suite, target: Any = None) -> Run:
    return execute(suite, target or Target(), created_at=CREATED)


def took(run: Run) -> Duration:
    assert run.duration is not None
    return run.duration


# -- what is recorded -------------------------------------------------------- #


def test_a_run_records_its_phases_and_each_case_its_judges() -> None:
    suite = a_suite(samples=2, min_agreement="2/2")
    run = ran(suite)
    duration = took(run)
    assert duration.target_ms >= 6 * TARGET_MS
    assert duration.judges_ms is not None
    assert duration.judges_ms >= 6 * JUDGE_MS
    # The calls are made one after another, so the run holds both.
    assert duration.wall_ms >= duration.target_ms + duration.judges_ms
    assert (duration.legs_timed, duration.left_out) == (1, 0)
    for case in run.results:
        assert case.judge_time is not None
        assert case.judge_time.samples == 2
        assert case.judge_time.median_ms is not None
        assert case.judge_time.max_ms is not None
        assert JUDGE_MS <= case.judge_time.median_ms <= case.judge_time.max_ms


def test_two_judges_and_a_shared_one_are_each_timed_once() -> None:
    shared = Judge()
    twice = LlmRubric(rubric="b?", judge=shared, threshold=0.5, tolerance=0.0, name="b")
    other = LlmRubric(
        rubric="c?", judge=Judge(), threshold=0.5, tolerance=0.0, name="c"
    )
    run = ran(a_suite(rubric(shared), twice, other, cases=1))
    [case] = run.results
    assert case.judge_time is not None and case.judge_time.samples == 3


class HalfTimed(Judge):
    """Bills each call and keeps the time of every other one."""

    def __call__(self, prompt: str) -> JudgeReply:
        reply = super().__call__(prompt)
        if self.calls % 2 == 0:
            self.call_ms.pop()
        return reply


def test_times_short_of_the_calls_are_no_record_of_them() -> None:
    """A sum over half of the calls would read as whole."""
    run = ran(a_suite(rubric(HalfTimed()), samples=2, min_agreement="2/2", cases=1))
    [case] = run.results
    assert case.judge_time is None
    assert took(run).judges_ms is None


def test_two_runs_that_differ_in_their_times_alone_are_equal() -> None:
    """No two runs take the same time. The times are in the document, and no
    part of what a run measured. (ADR 0088 §8)"""
    run = ran(a_suite())
    slower = replace(
        run,
        duration=DURATION,
        results=tuple(
            replace(case, judge_time=JudgeTime(1, 999.0, 999.0)) for case in run.results
        ),
    )
    assert slower == run
    assert run_to_json(slower) != run_to_json(run)


def test_a_case_that_called_no_judge_is_a_zero_declared() -> None:
    """Not the same as a time nobody recorded, in the document and in a line."""
    run = ran(a_suite(Contains(needle="yes")))
    assert [case.judge_time for case in run.results] == [JudgeTime(0)] * 3
    assert took(run).judges_ms == 0.0
    written = json.loads(run_to_json(run))["results"][0]["judge_time"]
    assert written == {"samples": 0}
    assert judge_time_lines(run, locale="en") == ("No case called a judge.",)


def test_a_judge_that_keeps_no_time_is_not_recorded() -> None:
    """A judge written as a function: its calls were made and nobody timed
    them, so neither a zero nor the other judge's time stands for them."""

    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=1.0, reason="ok")

    run = ran(a_suite(rubric(judge)))
    assert [case.judge_time for case in run.results] == [None] * 3
    assert took(run).judges_ms is None
    written = json.loads(run_to_json(run))
    assert "judges_ms" not in written["duration"]
    assert "judge_time" not in written["results"][0]
    assert (
        "the judges' calls: not recorded, a judge of this run kept no time"
    ) in duration_lines(run, locale="en")
    assert judge_time_lines(run, locale="en") == (
        "Not recorded: this document carries no judges' time.",
    )


def test_a_target_call_that_raised_is_timed_too() -> None:
    def raising(case: Case) -> Response:
        sleep(TARGET_MS / 1000)
        raise RuntimeError("down")

    run = ran(a_suite(Contains(needle="yes")), raising)
    assert took(run).target_ms >= 3 * TARGET_MS
    # Its calls are on no line of the bill, and it was called all the same.
    assert "the target's calls: none" not in duration_lines(run, locale="en")


def test_a_re_judge_times_its_judges_and_no_target() -> None:
    suite = a_suite(record_responses=True)
    again = rejudge(suite, ran(suite), key="k", created_at=LATER)
    assert took(again).target_ms == 0.0
    assert (took(again).judges_ms or 0.0) >= 3 * JUDGE_MS
    assert "the target's calls: none" in duration_lines(again, locale="en")


# -- a time that is not a time ----------------------------------------------- #


def test_a_time_that_is_not_one_is_left_out_and_counted() -> None:
    """NaN, a negative and an infinite: never an error, never a zero."""

    class Broken(Judge):
        odd = (math.nan, -3.0, math.inf)

        def _complete(self, system: str, prompt: str) -> Completion:
            found = super()._complete(system, prompt)
            return found

    judge = Broken()
    suite = a_suite(rubric(judge), samples=2, min_agreement="2/2")

    class Stepping(list[float]):
        """The clock steps back on the first call of each case."""

        def append(self, ms: float) -> None:
            super().append(Broken.odd[len(self) // 2] if len(self) % 2 == 0 else ms)

    judge.call_ms = Stepping()
    run = ran(suite)
    assert [c.judge_time.samples for c in run.results if c.judge_time] == [1, 1, 1]
    assert took(run).left_out == 3
    assert (took(run).judges_ms or 0.0) >= 3 * JUDGE_MS
    assert "3 calls' times were not a time, and are in none of these" in (
        duration_lines(run, locale="en")
    )
    # A case whose every time was left out has none, and no zero.
    assert judge_time([None, None]) is None
    assert judge_time([]) == JudgeTime(0)
    assert judge_time(None) is None
    assert judge_time([None, 10.0, 30.0]) == JudgeTime(2, 20.0, 30.0)


@pytest.mark.parametrize(
    "wrong",
    [
        {"wall_ms": -1.0},
        {"wall_ms": math.nan},
        {"target_ms": -1.0},
        {"judges_ms": math.inf},
        {"legs_timed": 0},
        {"left_out": -1},
    ],
)
def test_the_value_refuses_what_is_not_a_duration(wrong: dict[str, Any]) -> None:
    whole: dict[str, Any] = {"wall_ms": 1.0, "target_ms": 1.0, "judges_ms": 1.0}
    with pytest.raises(ValueError, match="Duration"):
        Duration(**{**whole, **wrong})


@pytest.mark.parametrize(
    "wrong", [(-1,), (0, 1.0), (0, None, 1.0), (1,), (1, 1.0), (1, 5.0, 2.0)]
)
def test_the_value_refuses_what_is_not_a_judge_time(wrong: tuple[Any, ...]) -> None:
    with pytest.raises(ValueError):
        JudgeTime(*wrong)


def test_a_negative_count_of_calls_is_named() -> None:
    with pytest.raises(ValueError, match="samples must not be negative"):
        JudgeTime(-1)


# -- the document ------------------------------------------------------------ #


DURATION = Duration(wall_ms=81234.0, target_ms=60010.0, judges_ms=19020.0)


def handed(
    *times: JudgeTime | None,
    duration: Duration | None = DURATION,
    resumed_at: tuple[str, ...] = (),
) -> Run:
    """A run whose times are the ones handed in, so a line can be read whole."""
    base = ran(a_suite(Contains(needle="yes"), cases=len(times) or 1))
    return replace(
        base,
        results=tuple(
            replace(case, judge_time=time)
            for case, time in zip(base.results, times or (None,), strict=True)
        ),
        duration=duration,
        resumed_at=resumed_at,
    )


def test_the_times_survive_the_document_the_redaction_and_the_projection() -> None:
    run = handed(JudgeTime(2, 410.0, 1200.0), JudgeTime(0), None)
    written = json.loads(run_to_json(run))
    assert written["duration"] == {
        "wall_ms": 81234.0,
        "target_ms": 60010.0,
        "judges_ms": 19020.0,
        "legs_timed": 1,
        "left_out": 0,
    }
    assert written["results"][0]["judge_time"] == {
        "samples": 2,
        "median_ms": 410.0,
        "max_ms": 1200.0,
    }
    for other in (
        run_from_json(run_to_json(run)),
        redact(run, Disclosure()),
        project_served(run, Table()),
    ):
        assert other.duration == run.duration
        assert [c.judge_time for c in other.results] == [
            c.judge_time for c in run.results
        ]


@pytest.mark.parametrize(
    ("at", "value"),
    [
        (("duration",), None),
        (("duration",), []),
        (("duration", "wall_ms"), "1"),
        (("duration", "target_ms"), True),
        (("duration", "judges_ms"), None),
        (("duration", "legs_timed"), 1.0),
        (("results", 0, "judge_time"), None),
        (("results", 0, "judge_time", "samples"), "2"),
        (("results", 0, "judge_time", "median_ms"), None),
        (("results", 0, "judge_time", "max_ms"), 1.0),
    ],
)
def test_a_document_that_declares_another_shape_is_refused(
    at: tuple[Any, ...], value: object
) -> None:
    document = json.loads(run_to_json(handed(JudgeTime(2, 410.0, 1200.0))))
    inside = document
    for step in at[:-1]:
        inside = inside[step]
    inside[at[-1]] = value
    with pytest.raises(ValueError):
        run_from_json(json.dumps(document))


# -- a run finished by another process --------------------------------------- #


def finish(root: Path, suite: Suite, key: str) -> Run:
    store, prepared = launch(root, suite, Target(), resume_key=key, now=LATER)
    return measure(
        suite, Target(), store=store, prepared=prepared, marker_root=None
    ).run


def stopped(root: Path, *, outright: bool) -> tuple[Suite, str]:
    """A run whose third case never came back. `outright` is a process killed
    with no unwinding, which writes no end for its leg."""
    suite = a_suite()
    store, prepared = launch(root, suite, Target(die_at=3))
    with pytest.raises(SystemExit):
        measure(
            suite, Target(die_at=3), store=store, prepared=prepared, marker_root=None
        )
    [item] = store.pending("acme", "demo")
    [leg] = legs(root, item.key)
    lines = leg.read_text(encoding="utf-8").splitlines()
    assert json.loads(lines[-1])["kind"] == "ended"
    if outright:
        leg.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    return suite, item.key


def test_the_journal_holds_each_call_of_each_case(tmp_path: Path) -> None:
    """Whatever the suite records: this one records no answer."""
    _, key = stopped(tmp_path, outright=False)
    [leg] = legs(tmp_path, key)
    cases = [
        record
        for record in map(json.loads, leg.read_text(encoding="utf-8").splitlines())
        if record["kind"] == "case"
    ]
    assert [(len(r["target_ms"]), len(r["judge_ms"])) for r in cases] == [(1, 1)] * 2
    assert [r["judge_usage"]["calls"] for r in cases] == [1, 1]


@pytest.mark.parametrize("outright", [False, True])
def test_a_resumed_run_sums_every_leg_and_names_the_one_it_lacks(
    tmp_path: Path, outright: bool
) -> None:
    suite, key = stopped(tmp_path, outright=outright)
    run = finish(tmp_path, suite, key)
    duration = took(run)
    # The calls of every case, whichever leg made them.
    assert duration.target_ms >= 3 * TARGET_MS
    assert (duration.judges_ms or 0.0) >= 3 * JUDGE_MS
    assert [c.judge_time.samples for c in run.results if c.judge_time] == [1, 1, 1]
    # One entry per leg after the first, the time that leg was handed.
    assert run.resumed_at == (LATER,)
    assert duration.legs_timed == (1 if outright else 2)
    [said] = [x for x in duration_lines(run, locale="en") if x.startswith("the run")]
    assert (
        "at least" in said and "; 1 of 2 legs did not record its time" in said
    ) is outright
    if not outright:
        assert duration.wall_ms >= duration.target_ms + (duration.judges_ms or 0.0)
    assert duration_lines(run, locale="en")[-2:] == (
        f"leg 1 of 2 began at {CREATED}",
        f"leg 2 of 2 began at {LATER}",
    )


def test_a_run_resumed_without_its_earlier_times_records_no_duration() -> None:
    """A library caller that kept `done` and no more: the last leg's time is not
    presented as the run's."""
    suite = a_suite()
    first = ran(suite)
    done = {case.case_id: case for case in first.results[:2]}
    assert first.usage is not None
    run = execute(
        suite,
        Target(),
        created_at=CREATED,
        done=done,
        spent=first.usage.target,
        judged_under=judged_under(suite, Target()),
    )
    assert run.duration is None
    assert duration_lines(run, locale="en") == (
        "Not recorded: this document carries no duration.",
    )


def test_a_leg_that_ends_after_the_run_is_written_brings_no_journal_back(
    tmp_path: Path,
) -> None:
    suite = a_suite()
    store, prepared = launch(tmp_path, suite, Target())
    journal = store.open_journal(prepared.header)
    journal.complete()
    journal.leg_ended(1.0)
    assert store.pending("acme", "demo") == ()


def test_what_ended_the_leg_is_what_is_raised_when_its_time_cannot_be_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`complete()` closes the leg's file and then fails to remove it: the
    error raised is that failure, and not the one a time written to a closed
    file would raise in its place. (ADR 0088 §2)"""
    from time import perf_counter

    from digline.host.measure import _leg_timed  # pyright: ignore[reportPrivateUsage]

    store, prepared = launch(tmp_path, a_suite(), Target())
    journal = store.open_journal(prepared.header)

    def refused(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "unlink", refused)
    with pytest.raises(PermissionError) as raised, _leg_timed(journal, perf_counter()):
        journal.complete()
    assert raised.value.__context__ is None


def test_a_closed_leg_left_on_disk_takes_no_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The file `complete()` closed and could not remove: its time is not
    written, and asking for it raises nothing."""
    store, prepared = launch(tmp_path, a_suite(), Target())
    journal = store.open_journal(prepared.header)

    def refused(self: Path, missing_ok: bool = False) -> None:
        raise PermissionError(13, "Permission denied", str(self))

    with monkeypatch.context() as patched:
        patched.setattr(Path, "unlink", refused)
        with pytest.raises(PermissionError):
            journal.complete()
    kept = journal.path.read_bytes()
    journal.leg_ended(1.0)
    assert journal.path.read_bytes() == kept


def test_a_journal_of_ones_own_that_refuses_the_time_hides_nothing(
    tmp_path: Path,
) -> None:
    from time import perf_counter

    from digline.host.measure import _leg_timed  # pyright: ignore[reportPrivateUsage]

    class Refusing:
        def leg_ended(self, wall_ms: float) -> None:
            raise ValueError("no time here")

    with pytest.raises(KeyboardInterrupt), _leg_timed(Refusing(), perf_counter()):
        raise KeyboardInterrupt


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("target_ms", None),
        ("target_ms", "x"),
        ("target_ms", [True]),
        ("target_ms", [-1.0]),
        ("judge_ms", [math.inf]),
        ("judge_ms", ["1"]),
        ("judge_usage", None),
    ],
)
def test_a_journal_whose_times_are_not_times_is_refused(
    tmp_path: Path, name: str, value: object
) -> None:
    _, key = stopped(tmp_path, outright=False)
    [leg] = legs(tmp_path, key)
    lines = [json.loads(x) for x in leg.read_text(encoding="utf-8").splitlines()]
    case = next(record for record in lines if record["kind"] == "case")
    case[name] = value
    leg.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    [item] = FileResultStore(tmp_path).pending("acme", "demo")
    assert "is malformed at line" in item.refusal
    [row] = unfinished_runs(FileResultStore(tmp_path), "acme", "demo")
    assert (row.usage, row.series) == (None, None)


# -- what is printed --------------------------------------------------------- #


def test_compare_prints_one_line_for_the_judges_and_one_for_the_run() -> None:
    before = handed(JudgeTime(20, 410.0, 1200.0), JudgeTime(40, 430.0, 900.0))
    now = handed(
        JudgeTime(20, 980.0, 3100.0),
        JudgeTime(40, 1000.0, 2000.0),
        duration=replace(DURATION, wall_ms=90000.0),
        resumed_at=(LATER, LATER),
    )
    assert compare_duration_lines(now, before, locale="en") == (
        "judges: the median case 420.0 ms → 990.0 ms, worst call 1200.0 → 3100.0 "
        "ms (calls: 60 and 60)",
        "the run took: 81234.0 ms → at least 90000.0 ms; 2 of 3 legs did not "
        "record their time",
    )
    assert compare_duration_lines(now, before, locale="it") == (
        "giudici: il caso mediano 420.0 ms → 990.0 ms, chiamata peggiore 1200.0 → "
        "3100.0 ms (chiamate: 60 e 60)",
        "durata dell'esecuzione: 81234.0 ms → almeno 90000.0 ms; 2 tratte su 3 "
        "non hanno registrato il loro tempo",
    )


def test_compare_says_a_reference_that_records_none() -> None:
    now = handed(JudgeTime(1, 5.0, 5.0))
    silent = handed(None, duration=None)
    assert compare_duration_lines(now, silent, locale="en") == (
        "judges: the median case 5.0 ms, worst call 5.0 ms (calls: 1); the "
        "reference records no judges' time",
        "the run took: 81234.0 ms; the reference records no duration",
    )
    # One that recorded that it called none is not one that recorded nothing.
    [line, _] = compare_duration_lines(now, handed(JudgeTime(0)), locale="en")
    assert line.endswith("; the reference called no judge")
    # And a run that records neither has nothing to say.
    assert compare_duration_lines(silent, now, locale="en") == ()


def test_a_line_per_case_where_the_cases_differ() -> None:
    run = handed(JudgeTime(2, 10.0, 12.0), JudgeTime(1, 7.0, 7.0), JudgeTime(0), None)
    assert judge_time_lines(run, locale="en") == (
        "c1: median 10.0 ms, worst 12.0 ms (2 calls)",
        "c2: 7.0 ms (1 call)",
        "c3: no judge call",
        "c4: not recorded",
    )
    assert judge_time_json(run) == [
        {"case_id": "c1", "judges": {"samples": 2, "median_ms": 10.0, "max_ms": 12.0}},
        {"case_id": "c2", "judges": {"samples": 1, "median_ms": 7.0, "max_ms": 7.0}},
        {"case_id": "c3", "judges": {"samples": 0, "median_ms": None, "max_ms": None}},
        {"case_id": "c4", "judges": None},
    ]
    assert duration_json(run) == {
        "wall_ms": 81234.0,
        "target_ms": 60010.0,
        "judges_ms": 19020.0,
        "legs": 1,
        "legs_timed": 1,
        "left_out": 0,
    }
    assert duration_json(handed(None, duration=None)) is None
    short = duration_json(handed(None, resumed_at=(LATER,)))
    assert short is not None and (short["legs"], short["legs_timed"]) == (2, 1)


def test_the_report_carries_the_sections_in_both_languages() -> None:
    run = handed(JudgeTime(2, 10.0, 12.0), resumed_at=(LATER,))
    for locale, lines in (
        (
            "en",
            (
                "How long the run took",
                "the run: at least 81234.0 ms; 1 of 2 legs did not record its time",
                "the target&#x27;s calls: 60010.0 ms",
                f"leg 2 of 2 began at {LATER}",
                "c1: median 10.0 ms, worst 12.0 ms (2 calls)",
            ),
        ),
        (
            "it",
            (
                "Quanto è durata l&#x27;esecuzione",
                "le chiamate ai giudici: 19020.0 ms",
                f"tratta 2 di 2, iniziata alle {LATER}",
                "c1: mediana 10.0 ms, peggiore 12.0 ms (2 chiamate)",
            ),
        ),
    ):
        page = render_run_html(run, locale=locale)  # type: ignore[arg-type]
        for line in lines:
            assert line in page


SUITE = """\
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(tenant="acme", environment="dev", name="qa",
              assertions=[Contains(needle="yes")], cases=[Case(id="one")])


def target(case):
    return Response(output="yes")
"""


def test_the_commands_say_it_and_no_exit_code_moves(tmp_path: Path) -> None:
    """A reference keeps the times, so `compare` has both sides from documents
    digline wrote."""
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    at = ("--suite", "suite.py")
    key = cli(tmp_path, "run", *at).stdout.strip()
    promoted = cli(tmp_path, "promote", *at, "--run", key, "--replacing", "none")
    assert promoted.returncode == 0, promoted.stderr
    newer = cli(tmp_path, "run", *at).stdout.strip()
    compared = cli(tmp_path, "compare", *at, "--run", newer)
    assert compared.returncode == 0, compared.stderr
    [line] = [x for x in compared.stdout.splitlines() if x.startswith("the run took")]
    assert "→" in line
    explained = cli(tmp_path, "explain", *at, "--run", newer)
    assert "How long the run took\n  the run: " in explained.stdout
    assert "Time per case, the judges'\n  No case called a judge." in explained.stdout
    for command in ("compare", "explain"):
        document = json.loads(
            cli(tmp_path, command, *at, "--run", newer, "--json").stdout
        )
        duration, times = document["duration"], document["judge_time"]
        if command == "compare":
            assert duration["before"]["wall_ms"] > 0
            duration, times = duration["now"], times["now"]
        assert duration["wall_ms"] > 0 and duration["legs"] == 1
        assert [one["case_id"] for one in times] == ["one"]
