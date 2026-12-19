"""A check that does not apply is never a `PASSED` row. (ADR 0092 §10)

It read the answer and found nothing its rule is about, so its row is `SKIPPED`
with the verdict's own reason, whatever the reference held, and an aggregate
over it has a row like any other. Under `must_apply` the check returns a
`fail`, and its row is any failure's. The session's status is not read from
the rows: where nothing applied, digline exits 2 and the session ends 1
(ADR 0049 §7).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from _cycle import cycle

SUITE = """
import json, pathlib
from digline.core import EachStep, PassRate
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="refunds",
    assertions=[
        EachStep(
            "refund_rule",
            lambda before: any(step.tool == "ask" for step in before),
            lambda step, asked: step.tool == "refund",
            lambda step, asked: asked,
            must_apply={must_apply},
        )
    ],
    run_assertions=[PassRate(over="refund_rule", threshold=0.1, tolerance=0.0)],
    cases=[Case(id=key) for key in {cases}],
)

def target(case: Case) -> Response:
    here = pathlib.Path(__file__).parent
    tools = json.loads((here / "paths.json").read_text())[case.id]
    return Response(
        output="done",
        metadata={{
            "steps": [
                {{"index": at, "actor": "tool", "tool": tool}}
                for at, tool in enumerate(tools)
            ]
        }},
    )
"""

NONE = "the rule applied to none of the 1 step(s)"


def write(root: Path, *, must_apply: bool = False, **paths: list[str]) -> Path:
    path = root / "eval" / "suite.py"
    path.parent.mkdir(exist_ok=True)
    path.write_text(
        SUITE.format(must_apply=must_apply, cases=sorted(paths)), encoding="utf-8"
    )
    (path.parent / "paths.json").write_text(json.dumps(paths), encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def wide(monkeypatch: pytest.MonkeyPatch) -> None:
    """pytest cuts a skip's reason on the verbose line to the terminal."""
    monkeypatch.setenv("COLUMNS", "240")


def session(pytester: pytest.Pytester, path: Path) -> pytest.RunResult:
    return pytester.runpytest_subprocess(
        "-p", "no:cacheprovider", "--digline-suite", str(path), "-v", "-rs"
    )  # fmt: skip


def row(result: pytest.RunResult, where: str) -> str:
    """What pytest's verbose line says of one row, after its name."""
    nodeid = f"eval/suite.py::{where} "
    [line] = [line for line in result.stdout.lines if line.startswith(nodeid)]
    return line[len(nodeid) :]


@pytest.mark.parametrize("held", [["ask", "refund"], ["refund"], ["ask"]])
def test_a_check_that_does_not_apply_is_skipped_with_its_reason(
    pytester: pytest.Pytester, held: list[str]
) -> None:
    """Whatever the reference held: a pass, a fail, or the same."""
    kept = ["ask", "refund"]
    path = write(pytester.path, anchor=kept, turn=held)
    cycle(path, pytester.path, promote=True)
    write(pytester.path, anchor=kept, turn=["ask"])
    cycle(path, pytester.path, promote=False)
    result = session(pytester, path)
    said = row(result, "turn::refund_rule")
    assert said.startswith(f"SKIPPED ({NONE}"), result.stdout.str()
    assert row(result, "anchor::refund_rule").startswith("PASSED")
    assert any(
        line.startswith("SKIPPED [") and NONE in line for line in result.stdout.lines
    ), result.stdout.str()
    # A row skipped for this reddens nothing.
    assert result.ret == 0, result.stdout.str()


def test_a_session_where_nothing_applied_skips_every_row_and_ends_1(
    pytester: pytest.Pytester,
) -> None:
    path = write(pytester.path, turn=["ask"])
    cycle(path, pytester.path, promote=False)
    write(pytester.path, turn=["ask", "refund"])
    cycle(path, pytester.path, promote=True)
    write(pytester.path, turn=["ask"])
    cycle(path, pytester.path, promote=False)
    result = session(pytester, path)
    assert row(result, "turn::refund_rule").startswith("SKIPPED")
    aggregate = row(result, "<run>::pass_rate")
    assert aggregate.startswith("SKIPPED"), result.stdout.str()
    assert "the check it counts applied to no case" in result.stdout.str()
    assert "PASSED" not in result.stdout.str()
    assert "digline exits 2" in result.stdout.str()
    assert result.ret == 1


def test_under_must_apply_the_same_row_fails(pytester: pytest.Pytester) -> None:
    kept = ["ask", "refund"]
    path = write(pytester.path, must_apply=True, anchor=kept, turn=kept)
    cycle(path, pytester.path, promote=True)
    write(pytester.path, must_apply=True, anchor=kept, turn=["ask"])
    cycle(path, pytester.path, promote=False)
    result = session(pytester, path)
    assert row(result, "turn::refund_rule").startswith("FAILED"), result.stdout.str()
    assert result.ret == 1
