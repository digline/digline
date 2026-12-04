"""A slow suite, said once per server process, and never by `run`.

Every tool loads the suite again (ADR 0052), so a line per call would put the
same fact in the client's log on every call. The server says it the first time
a tool that does not call the target loads a slow suite, on its standard error
through its logger, and never in a tool's answer. (ADR 0071 §4, as ruled
2026-12-03)
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import anyio
import pytest
from mcp.types import CallToolResult

from digline.host import loader as loader_module
from digline_mcp.server import build_server

SUITE = """\
import time

from digline.core import Contains
from digline.run import Case, Response, Suite

time.sleep(0.2)

suite = Suite(
    tenant="acme",
    environment="staging",
    name="qa",
    assertions=[Contains(needle="Rome")],
    cases=[Case(id="capital-it")],
)


def target(case):
    return Response(output="Rome", cost_usd=0.001)
"""

SAID = "suite.py took "


@pytest.fixture
def slow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    monkeypatch.setattr(loader_module, "SLOW_IMPORT_SECONDS", 0.05)
    return tmp_path


def _calls(root: Path, *tools: tuple[str, dict[str, Any]]) -> list[dict[str, Any]]:
    async def go() -> list[dict[str, Any]]:
        server = build_server(str(root), None, None, names="clear", table=None)
        answers: list[dict[str, Any]] = []
        for tool, arguments in tools:
            result = await server.call_tool(tool, arguments)
            assert isinstance(result, CallToolResult)
            assert result.structured_content is not None
            answers.append(dict(result.structured_content))
        return answers

    return anyio.run(go)


def _said(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [r.getMessage() for r in caplog.records if SAID in r.getMessage()]


def test_a_reading_tool_says_it_once_per_process(
    slow: Path, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.WARNING, logger="digline_mcp")
    suite = str(slow / "suite.py")
    answers = _calls(
        slow, ("list_runs", {"suite": suite}), ("list_runs", {"suite": suite})
    )
    assert len(_said(caplog)) == 1, _said(caplog)
    assert all(SAID not in str(answer) for answer in answers)


def test_run_says_nothing(slow: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING, logger="digline_mcp")
    _calls(slow, ("run", {"suite": str(slow / "suite.py"), "acknowledge_calls": 1}))
    assert _said(caplog) == []


def test_the_note_shows_a_control_character_in_the_file_s_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """The note names the suite's file, and a name is text the person who
    wrote it chose: an escape in it is shown in the log, never obeyed by the
    terminal that reads it. (The delta-pass over 1.5.0, F4)"""
    name = "s\x1b[31mRED\x1b[0m.py"
    (tmp_path / name).write_text(SUITE, encoding="utf-8")
    monkeypatch.setattr(loader_module, "SLOW_IMPORT_SECONDS", 0.05)
    caplog.set_level(logging.WARNING, logger="digline_mcp")
    _calls(tmp_path, ("list_runs", {"suite": str(tmp_path / name)}))
    said = [r.getMessage() for r in caplog.records if "took " in r.getMessage()]
    assert len(said) == 1, said
    assert "\x1b" not in said[0]
    assert "RED" in said[0]
