"""A series and what it spent reach the agent over `where` and `explain` in
clear, with the keys the command line prints, and not under `project`, where
the run's metadata that names it is dropped. (ADR 0073 §3)"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anyio
from mcp.types import CallToolResult
from tests._helpers import cli
from tests.test_cost_estimate_and_ceiling import SUITE_PY

from digline_mcp.server import build_server


def call(root: Path, tool: str, *, project: bool, **arguments: Any) -> dict[str, Any]:
    from _names import RecordingTable

    async def go() -> dict[str, Any]:
        server = build_server(
            str(root),
            None,
            None,
            names="project" if project else "clear",
            table=RecordingTable() if project else None,
        )
        result = await server.call_tool(tool, arguments)
        assert isinstance(result, CallToolResult)
        assert result.structured_content is not None
        return dict(result.structured_content)

    return anyio.run(go)


def three_runs(tmp_path: Path) -> Path:
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    for _ in range(3):
        done = cli(tmp_path, "run", "--suite", "suite.py", "--series", "v3")
        assert done.returncode == 0, done.stderr
    return tmp_path


def printed(root: Path, *command: str) -> dict[str, Any]:
    done = cli(root, *command, "--suite", "suite.py", "--json")
    return json.loads(done.stdout)


def test_where_and_explain_carry_the_series_in_clear(tmp_path: Path) -> None:
    root = three_runs(tmp_path)
    suite = str(root / "suite.py")
    where = call(root, "where", project=False, tenant="acme", suite=suite)
    explain = call(root, "explain", project=False, suite=suite)
    assert where["series"] == printed(root, "where", "--tenant", "acme")["series"]
    assert explain["series"] == printed(root, "explain", "--run", "latest")["series"]
    for answer in (where, explain):
        assert answer["series"]["name"] == "v3"
        assert answer["series"]["runs"] == 3


def test_under_project_no_series_is_named(tmp_path: Path) -> None:
    root = three_runs(tmp_path)
    suite = str(root / "suite.py")
    assert (
        call(root, "where", project=True, tenant="acme", suite=suite)["series"] is None
    )
    assert call(root, "explain", project=True, suite=suite)["series"] is None
