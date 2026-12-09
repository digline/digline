"""A partial measurement through the MCP server. (ADR 0076 §5)

`run` takes `cases` and `samples`, and the count of calls a caller types back
is the partial measurement's; `compare` refuses it as the command line does.
The server runs in this process, and the target is a function: nothing is
called but it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult

from digline_mcp.server import build_server

SUITE_PY = """\
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="part",
    assertions=[Contains(needle="yes")],
    cases=[Case(id="c1"), Case(id="c2"), Case(id="c3"), Case(id="c4")],
    samples=3,
    min_agreement="2/3",
)


def target(case):
    return Response(output="yes")
"""


def _call(root: Path, tool: str, arguments: dict[str, Any]) -> dict[str, Any]:
    async def go() -> dict[str, Any]:
        result = await build_server(
            str(root), None, None, names="clear", table=None
        ).call_tool(tool, arguments)
        assert isinstance(result, CallToolResult)
        assert result.structured_content is not None
        return dict(result.structured_content)

    return anyio.run(go)


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return tmp_path


PARTIAL = {"suite": "suite.py", "cases": ["c1"], "samples": 10, "min_agreement": "7/10"}


def test_the_count_to_acknowledge_is_the_partial_measurements(root: Path) -> None:
    """Ten calls, one case at ten samples, where the suite would ask twelve."""
    with pytest.raises(ToolError, match="acknowledge_calls=10"):
        _call(root, "run", PARTIAL)
    written = _call(root, "run", {**PARTIAL, "acknowledge_calls": 10})
    assert written["partial"]["cases"] == ["c1"]
    assert written["partial"]["samples"] == 10
    assert written["partial"]["suite_samples"] == 3


def test_a_floor_the_count_cannot_reach_is_refused_before_the_count(
    root: Path,
) -> None:
    arguments = {"suite": "suite.py", "cases": ["c1"], "samples": 10}
    with pytest.raises(ToolError, match="give --min-agreement"):
        _call(root, "run", arguments)


def test_compare_refuses_it_naming_diff(root: Path) -> None:
    written = _call(root, "run", {**PARTIAL, "acknowledge_calls": 10})
    with pytest.raises(ToolError, match="digline diff"):
        _call(root, "compare", {"suite": "suite.py", "run": written["key"]})
