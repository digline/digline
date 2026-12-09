"""The target's answer under the judge's words, in `explain`'s terminal reading
alone. (ADR 0012 §4, as amended 2026-12-01; P-1742)

Found in a first use outside the project, on a Java application with a judged
suite: the judge's words said a sample was wrong, and nothing a person could
read said what that sample had answered. Four cases, as ruled: one answer
recorded; one score per answer and none errored, where the answers in the
minority are shown; scores that cannot be put against the answers, where every
answer is shown, numbered; and a case a judged check failed in every sample.
Since schema 26 the third arises only on a run written before it, because the
fold records which samples errored (ADR 0080 §3, `test_errored_at.py`).
"""

from __future__ import annotations

import itertools
import json
import shlex
from collections.abc import Iterable
from pathlib import Path

import pytest
from tests._helpers import cli

from digline.core import Judge, JudgeReply, LlmRubric, Message, Repeated, key_of, redact
from digline.report import judge_words
from digline.run import Case, Response, Suite, Target, execute
from digline.run.suite import Output

CREATED = "2026-12-01T00:00:00+00:00"


def judging(said: Iterable[float | str]) -> Judge:
    """A judge that gives these scores in turn, and raises on a string."""
    replies = itertools.cycle(list(said))

    def judge(prompt: str) -> JudgeReply:
        reply = next(replies)
        if isinstance(reply, str):
            raise ValueError(reply)
        return JudgeReply(score=reply, reason=f"MARK-{reply}")

    return judge


def answering(*outputs: Output) -> Target:
    """A target that gives these answers in turn."""
    replies = itertools.cycle(outputs)

    def target(case: Case) -> Response:
        return Response(output=next(replies), cost_usd=0.0)

    return target


def suite(
    judge: Judge,
    *,
    samples: int,
    min_agreement: str | None = None,
    record: bool = True,
    repeated: bool = False,
) -> Suite:
    rubric = LlmRubric(rubric="right?", judge=judge, threshold=0.5, tolerance=0.05)
    check = (
        Repeated(inner=rubric, samples=3, min_agreement="2/3") if repeated else rubric
    )
    return Suite(
        tenant="acme",
        environment="dev",
        name="support",
        assertions=[check],
        cases=[Case(id="c1")],
        samples=samples,
        min_agreement=min_agreement,
        record_responses=record,
    )


def lines_of(s: Suite, target: Target, *, answer_chars: int = 600) -> tuple[str, ...]:
    run = execute(s, target, created_at=CREATED)
    return judge_words(run, locale="en", answer_chars=answer_chars)


def test_one_answer_recorded_is_shown_under_the_judges_words() -> None:
    """The samples were the judge's, over one answer: that answer."""
    lines = lines_of(
        suite(judging([1.0, 0.0, 1.0]), samples=1, repeated=True),
        answering("ANSWER-ONLY"),
    )
    assert lines[:2] == (
        "What the judge said, where its samples disagreed",
        "c1 · llm_rubric",
    )
    assert lines[3:] == ("  the answer:", "    ANSWER-ONLY")


def test_aligned_scores_show_the_answer_in_the_minority() -> None:
    """Three samples, the second failed: its answer, and not the others."""
    lines = lines_of(
        suite(judging([1.0, 0.0, 1.0]), samples=3, min_agreement="2/3"),
        answering("ANSWER-1", "ANSWER-2", "ANSWER-3"),
    )
    assert lines[3:] == ("  the answer in sample 2:", "    ANSWER-2")


def test_aligned_scores_even_on_both_sides_show_every_answer() -> None:
    lines = lines_of(
        suite(judging([1.0, 0.0]), samples=2, min_agreement="1/2"),
        answering("ANSWER-1", "ANSWER-2"),
    )
    assert lines[3:] == (
        "  the answer in sample 1:",
        "    ANSWER-1",
        "  the answer in sample 2:",
        "    ANSWER-2",
    )


def test_a_sample_that_errored_is_set_aside_and_the_rest_aligned() -> None:
    """A sample errored: since schema 26 the fold records which one, so the two
    judged are put against their answers, even on both sides, and the one that
    errored is not shown. A run written before 26 says which is not recorded,
    held in `test_errored_at.py`. (ADR 0080 §3)"""
    lines = lines_of(
        suite(judging([1.0, "MARK-boom", 0.0]), samples=3, min_agreement="1/3"),
        answering("ANSWER-1", "ANSWER-2", "ANSWER-3"),
    )
    assert lines[3:] == (
        "  the answer in sample 1:",
        "    ANSWER-1",
        "  the answer in sample 3:",
        "    ANSWER-3",
    )


def test_a_case_failed_in_every_sample_shows_its_reason_and_first_answer() -> None:
    lines = lines_of(
        suite(judging([0.0]), samples=3, min_agreement="2/3"),
        answering("ANSWER-1", "ANSWER-2", "ANSWER-3"),
    )
    assert lines == (
        "What the judge said, where it failed every sample",
        "c1 · llm_rubric",
        "  MARK-0.0",
        "  the answer in sample 1:",
        "    ANSWER-1",
    )


def test_a_failed_case_is_not_listed_where_no_answer_was_recorded() -> None:
    """Without the answer it would be every failed reason again, which the
    run report's Reason column already is."""
    lines = lines_of(
        suite(judging([0.0]), samples=1, record=False), answering("ANSWER-1")
    )
    assert lines == ()


def test_a_sampled_check_failed_in_every_sample_is_listed_without_answers() -> None:
    """Sampled and failed in every sample, each for its own reason: the reason
    the fold kept, with each sample's words, is listed even where no answer
    was recorded, and one line says the answer is not. A single sample stays
    out, above, and so do samples that failed for one reason, below.
    Mutation: dropping `said_each_sample` from the condition turns it red.
    (P-1795)"""
    reasons = itertools.cycle(["too long", "no refund window", "rude"])

    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=0.0, reason=next(reasons))

    lines = lines_of(
        suite(judge, samples=3, min_agreement="2/3", record=False),
        answering("ANSWER-1"),
    )
    assert lines == (
        "What the judge said, where it failed every sample",
        "c1 · llm_rubric",
        "  mean of 3 samples (0.000000, 0.000000, 0.000000); 1 sample: too long; "
        "1 sample: no refund window; 1 sample: rude",
        "  the answer is not recorded; run with record_responses to read it here",
    )


def test_samples_failed_for_one_reason_are_not_listed_without_answers() -> None:
    """Three samples, one reason: the fold kept that reason, which the run
    report's Reason column already shows, so without an answer to add this
    would be that column again. (P-1742)"""
    lines = lines_of(
        suite(judging([0.0]), samples=3, min_agreement="2/3", record=False),
        answering("ANSWER-1"),
    )
    assert lines == ()


def test_without_recording_one_line_says_so() -> None:
    lines = lines_of(
        suite(judging([1.0, 0.0, 1.0]), samples=3, min_agreement="2/3", record=False),
        answering("ANSWER-1", "ANSWER-2", "ANSWER-3"),
    )
    assert lines[3:] == (
        "  the answer is not recorded; run with record_responses to read it here",
    )


def test_an_answer_is_cut_at_the_declared_length_with_the_runs_key() -> None:
    s = suite(judging([1.0, 0.0, 1.0]), samples=1, repeated=True)
    run = execute(s, answering("0123456789ABCDEFGHIJKLMNO"), created_at=CREATED)
    key = key_of(run.created_at, run.config_hash)
    lines = judge_words(run, locale="en", answer_chars=10)
    assert lines[3:] == (
        "  the answer:",
        "    0123456789",
        f"    … (15 chars more; the whole answer: digline report --run {key})",
    )


def test_a_structured_answer_is_shown_as_compact_json() -> None:
    """A conversation, which `LlmRubric` judges and the run records as the
    compact JSON it shows."""
    s = suite(judging([1.0, 0.0, 1.0]), samples=1, repeated=True)
    said = [Message(role="user", content="hi"), Message(role="assistant", content="yo")]
    run = execute(s, answering(said), created_at=CREATED)
    [answer] = run.results[0].responses
    assert answer.kind == "conversation"
    assert answer.output is not None
    assert ", " not in answer.output and ": " not in answer.output
    assert judge_words(run, locale="en")[3:] == (
        "  the answer:",
        f"    {answer.output}",
    )


def test_a_redacted_run_says_nothing() -> None:
    s = suite(judging([1.0, 0.0, 1.0]), samples=1, repeated=True)
    run = execute(s, answering("ANSWER-ONLY"), created_at=CREATED)
    assert judge_words(run, locale="en")
    assert judge_words(redact(run), locale="en") == ()


def test_italian() -> None:
    s = suite(judging([1.0, 0.0, 1.0]), samples=3, min_agreement="2/3", record=False)
    run = execute(s, answering("A"), created_at=CREATED)
    assert judge_words(run, locale="it")[3] == (
        "  la risposta non è registrata; esegui con record_responses per leggerla qui"
    )


SUITE_PY = """\
import itertools

from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, Suite

SAID = itertools.cycle([1.0, 0.0, 1.0])
ANSWERS = itertools.cycle(["MARK-ANSWER-1", "MARK-ANSWER-2", "MARK-ANSWER-3"])


def judge(prompt):
    return JudgeReply(score=next(SAID), reason="judged")


def target(case):
    return Response(output=next(ANSWERS), cost_usd=0.0)


suite = Suite(
    tenant="acme", environment="dev", name="support",
    assertions=[
        LlmRubric(rubric="right?", judge=judge, threshold=0.5, tolerance=0.05)
    ],
    cases=[Case(id="torn")],
    samples=3,
    min_agreement="2/3",
    record_responses=True,
)
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    done = cli(tmp_path, "run", "--suite", "suite.py")
    assert done.returncode == 0, done.stderr
    return tmp_path


def test_explain_prints_the_answer_and_json_does_not_carry_it(root: Path) -> None:
    said = cli(root, "explain", "--suite", "suite.py", "--run", "latest")
    assert said.returncode == 0, said.stderr
    assert "    MARK-ANSWER-2" in said.stdout.splitlines()
    assert "MARK-ANSWER-1" not in said.stdout
    parsed = cli(root, "explain", "--suite", "suite.py", "--run", "latest", "--json")
    assert parsed.returncode == 0, parsed.stderr
    json.loads(parsed.stdout)
    for mark in ("MARK-ANSWER", "the answer"):
        assert mark not in parsed.stdout


LONG_PY = """\
from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, Suite


def judge(prompt):
    return JudgeReply(score=0.0, reason="wrong")


def target(case):
    return Response(output="x" * 700, cost_usd=0.0)


suite = Suite(
    tenant="acme", environment="dev", name="support",
    assertions=[
        LlmRubric(rubric="right?", judge=judge, threshold=0.5, tolerance=0.05)
    ],
    cases=[Case(id="long")],
    record_responses=True,
)
"""


def test_the_cut_names_the_whole_report_command(tmp_path: Path) -> None:
    """`report --run <key>` is not a command a shell completes: `report`
    needs the suite and the locale too. The cut names it as `run`'s next
    line names `report`, with the suite, the key, the locale this reading
    is in, and the root it looked under. (P-1790)"""
    (tmp_path / "suite.py").write_text(LONG_PY, encoding="utf-8")
    done = cli(tmp_path, "run", "--suite", "suite.py")
    assert done.returncode == 0, done.stderr
    key = done.stdout.strip()
    said = cli(tmp_path, "explain", "--suite", "suite.py", "--run", "latest")
    assert said.returncode == 0, said.stderr
    assert (
        "    … (100 chars more; the whole answer: digline report --suite suite.py "
        f"--run {key} --locale en --out report.html)"
    ) in said.stdout.splitlines()
    italian = cli(
        tmp_path.parent,
        "explain",
        "--suite",
        str(tmp_path / "suite.py"),
        "--run",
        "latest",
        "--locale",
        "it",
        "--root",
        str(tmp_path),
    )
    assert italian.returncode == 0, italian.stderr
    expected = shlex.join(
        [
            "digline",
            "report",
            "--suite",
            str(tmp_path / "suite.py"),
            "--run",
            key,
            "--locale",
            "it",
            "--out",
            "report.html",
            "--root",
            str(tmp_path),
        ]
    )
    assert (
        f"    … (altri 100 caratteri; la risposta intera: {expected})"
    ) in italian.stdout.splitlines()
