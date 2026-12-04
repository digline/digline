"""Under `--names project`, `where` names the cases that moved by their tokens.
(ADR 0054 §7, §8; the delta-pass over 1.5.0, F1)

1.5.0 added `cases_added` and `cases_removed` to `where`, and the sentence in
`next.say` that lists them. Under `project` they were case ids in clear: the
table was asked to mint nothing. Here a suite runs, then drops one case and
declares another, so `where` reads `cases_changed`, and the answer is walked
for both ids: under `project` neither appears anywhere, and each list holds
the token the table minted for its id; in clear both appear, the control.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anyio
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

KEPT, DROPPED, ADDED = "case-kept-one", "case-dropped-two", "case-added-three"


def cases(*ids: str) -> str:
    return ", ".join(f'Case(id="{case}")' for case in ids)


def moved(tmp_path: Path) -> Path:
    (tmp_path / "suite.py").write_text(SUITE.format(cases=cases(KEPT, DROPPED)))
    done = cli(tmp_path, "run", "--suite", "suite.py")
    assert done.returncode == 0, done.stderr
    (tmp_path / "suite.py").write_text(SUITE.format(cases=cases(KEPT, ADDED)))
    return tmp_path


def where(root: Path, table: RecordingTable | None) -> dict[str, Any]:
    async def go() -> dict[str, Any]:
        server = build_server(
            str(root),
            None,
            None,
            names="project" if table is not None else "clear",
            table=table,
        )
        result = await server.call_tool(
            "where", {"tenant": "acme", "suite": str(root / "suite.py")}
        )
        assert isinstance(result, CallToolResult)
        assert result.structured_content is not None
        return dict(result.structured_content)

    return anyio.run(go)


def test_under_project_no_case_id_is_in_the_answer(tmp_path: Path) -> None:
    root = moved(tmp_path)
    table = RecordingTable()
    answer = where(root, table)
    assert answer["state"] == "cases_changed"
    text = json.dumps(answer)
    for case in (DROPPED, ADDED):
        assert case not in text
    assert answer["cases_added"] == [table.mint("case_id", ADDED)]
    assert answer["cases_removed"] == [table.mint("case_id", DROPPED)]
    assert table.mint("case_id", ADDED) in answer["next"]["say"]
    assert table.mint("case_id", DROPPED) in answer["next"]["say"]


def test_in_clear_the_same_answer_names_the_cases(tmp_path: Path) -> None:
    root = moved(tmp_path)
    answer = where(root, None)
    assert answer["cases_added"] == [ADDED]
    assert answer["cases_removed"] == [DROPPED]
    assert ADDED in answer["next"]["say"] and DROPPED in answer["next"]["say"]
