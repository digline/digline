"""`docs/api.md`, held to the code where a host program reads it.

Two values a program that shows runs is handed were named on the page and not
described: what `AssertionDelta.false_worse` holds, and what `contradicted`
returns. And the page said `output_version` was 5 while digline wrote 8: a test
of version 5 held that number, so each bump left it behind. The number, and a
paragraph for every version, are read from `OUTPUT_VERSION` here.
"""

from __future__ import annotations

import re
from dataclasses import fields
from pathlib import Path
from typing import get_args

import pytest

from digline.core import (
    AssertionDelta,
    Contradiction,
    Equals,
    EvaluatorInputs,
    FalseWorse,
    FloorAbsence,
    JudgeReply,
    LlmRubric,
    Run,
    contradicted,
)
from digline.run import Case, Response, ReviewedAnswer, Suite, execute
from digline.wire import OUTPUT_VERSION

PAGE = (Path(__file__).resolve().parents[1] / "docs" / "api.md").read_text(
    encoding="utf-8"
)
CONTRADICTION = "### Where the judge contradicted a person: `contradicted`"
FALSE_WORSE = "#### `FalseWorse`: what a check's noise floor says"


def section(heading: str) -> str:
    assert PAGE.count(heading) == 1
    start = PAGE.index(heading)
    end = re.compile(r"^#{2,4} ", re.MULTILINE).search(PAGE, start + len(heading))
    assert end is not None
    return PAGE[start : end.start()]


def rows(heading: str) -> list[str]:
    """The first column of the section's table."""
    return re.findall(r"^\| `(\w+)` \|", section(heading), re.MULTILINE)


def test_every_field_of_a_false_worse_is_on_the_page() -> None:
    assert sorted(rows(FALSE_WORSE)) == sorted(f.name for f in fields(FalseWorse))
    assert "false_worse" in {f.name for f in fields(AssertionDelta)}


def test_every_reason_for_no_rate_is_on_the_page() -> None:
    words = get_args(FloorAbsence.__value__)
    assert len(words) > 1
    [row] = [x for x in section(FALSE_WORSE).splitlines() if x.startswith("| `absent`")]
    assert [w for w in words if f"`{w}`" not in row] == []


def test_every_field_of_a_contradiction_is_on_the_page() -> None:
    named = [f.name for f in fields(Contradiction)]
    assert sorted(rows(CONTRADICTION)) == sorted([*named, "direction"])


QUESTION = "Where is my order?"


def ran(*good: bool, score: float) -> Run:
    """One reviewed answer per `good`, all judged at `score`."""
    rubric = LlmRubric(
        rubric="says where the order is",
        judge=lambda prompt: JudgeReply(score=score, reason="read"),
        threshold=0.5,
        tolerance=0.1,
        name="answers",
    )
    suite = Suite(
        tenant="acme",
        environment="local",
        name="support",
        samples=2,
        min_agreement=0.5,
        assertions=[rubric],
        cases=[
            Case(
                id=f"answer-{at}",
                reviewed_answer=ReviewedAnswer(
                    output="It left today.", check="answers", good=said, input=QUESTION
                ),
            )
            for at, said in enumerate(good)
        ],
    )
    return execute(
        suite, lambda case: Response(output=""), created_at="2026-12-18T00:00:00Z"
    )


@pytest.mark.parametrize(
    ("score", "case", "direction"), [(0.0, 0, "failed_yes"), (1.0, 1, "passed_no")]
)
def test_the_pages_function_names_the_case_from_the_run_alone(
    score: float, case: int, direction: str
) -> None:
    """The block on the page, run: no reference and no comparison."""
    [block] = re.findall(r"```python\n(.*?)```", section(CONTRADICTION), re.DOTALL)
    space: dict[str, object] = {}
    exec(block, space)  # the page's own code, which is what is tested
    said = space["said"]
    assert callable(said)
    run = ran(True, False, score=score)
    assert said(run) == [f"answer-{case}: answers {direction}"]
    [found] = contradicted(run)
    [held] = [r for r in run.results if r.case_id == found.case_id]
    assert found.assertion_id in {v.assertion_id for v in held.verdicts}
    assert found.score == score


def test_a_judge_that_agrees_contradicts_nobody() -> None:
    assert contradicted(ran(True, score=1.0)) == ()
    # The control that a check reads at all here.
    assert Equals()(EvaluatorInputs(output="a", expected="a")).passed


def test_the_page_says_the_output_version_digline_writes() -> None:
    assert re.findall(r"`output_version`, currently `(\d+)`", PAGE) == [
        str(OUTPUT_VERSION)
    ]


def test_every_output_version_has_its_paragraph_newest_first() -> None:
    told = [int(n) for n in re.findall(r"^\*\*Version (\d+) ", PAGE, re.MULTILINE)]
    assert told == list(range(OUTPUT_VERSION, 1, -1))


def test_no_sentence_says_a_past_version_is_the_one_in_force() -> None:
    """*`OUTPUT_VERSION` is 7 for it* reads as today's number once 8 is out."""
    assert re.findall(r"`OUTPUT_VERSION` is \d+", PAGE) == []
