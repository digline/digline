"""Under `--names project`, the declared cases a run lacks are named by token.
(ADR 0054 §7)

`compare` and `explain` list the cases the suite declares and the run does not
carry, read from the declaration and not from the run. So projecting the run
is not enough: a declaration left in clear beside it would list its ids. Here a
suite is run and promoted, and then declares one case more.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anyio
import pytest
from _names import RecordingTable
from mcp.types import CallToolResult
from tests._helpers import cli

from digline_mcp.server import build_server

SUITE = """\
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="caps",
    assertions=[Contains(needle="Rome")],
    cases=[{cases}],
)


def target(case):
    return Response(output="Rome")
"""

RUN, LATER = "case-run-one", "case-declared-later"


def cases(*ids: str) -> str:
    return ", ".join(f'Case(id="{case}")' for case in ids)


def grown(root: Path) -> Path:
    (root / "suite.py").write_text(SUITE.format(cases=cases(RUN)))
    for step in (
        ("run", "--suite", "suite.py"),
        ("promote", "--suite", "suite.py", "--run", "latest", "--replacing", "none"),
    ):
        done = cli(root, *step)
        assert done.returncode == 0, done.stderr
    (root / "suite.py").write_text(SUITE.format(cases=cases(RUN, LATER)))
    return root


def answer(root: Path, tool: str, table: RecordingTable | None) -> dict[str, Any]:
    async def go() -> dict[str, Any]:
        server = build_server(
            str(root),
            None,
            None,
            names="project" if table is not None else "clear",
            table=table,
        )
        result = await server.call_tool(
            tool, {"suite": str(root / "suite.py"), "run": "latest"}
        )
        assert isinstance(result, CallToolResult)
        assert result.structured_content is not None
        return dict(result.structured_content)

    return anyio.run(go)


def absent(tool: str, said: dict[str, Any]) -> list[str]:
    if tool == "compare":
        return list(said["absent_cases"])
    [fact] = [fact for fact in said["facts"] if fact["kind"] == "absent"]
    return list(fact["absent_cases"])


@pytest.mark.parametrize("tool", ["compare", "explain"])
def test_under_project_an_absent_case_is_its_token(tmp_path: Path, tool: str) -> None:
    table = RecordingTable()
    said = answer(grown(tmp_path), tool, table)
    assert absent(tool, said) == [table.mint("case_id", LATER)]
    text = json.dumps(said)
    assert LATER not in text and RUN not in text
    # One table for the two: in clear beside a projected run, the case that
    # was run would be absent too, and the code 2.
    assert said["exit_code"] == 0


@pytest.mark.parametrize("tool", ["compare", "explain"])
def test_in_clear_the_same_answer_names_it(tmp_path: Path, tool: str) -> None:
    said = answer(grown(tmp_path), tool, None)
    assert absent(tool, said) == [LATER]
    assert said["exit_code"] == 0
