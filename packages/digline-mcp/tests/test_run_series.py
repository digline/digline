"""`series` and `max_cost_series` on the `run` tool, through ADR 0011 §2's
probe. (ADR 0073 §3, as accepted 2026-12-03)

The series' finished runs are added up before the count is asked: a series
already spent is refused there and nothing is called; otherwise the probe's
refusal says what the series spent and what it leaves beside the plan, and the
run gets the remainder as its ceiling, stopping between two cases once it has
measured more. The suite is ADR 0064's test suite: 3 cases × 2 samples, every
answer judged 3 times, every call 0.01 USD, so 0.24 USD a run.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anyio
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult
from tests._helpers import cli
from tests.test_cost_estimate_and_ceiling import SUITE_PY, calls

from digline_mcp.descriptions import DESCRIPTIONS
from digline_mcp.server import build_server


def call(root: Path, **arguments: Any) -> tuple[dict[str, Any] | None, str]:
    """The tool's answer, or `None` and the refusal's sentence."""

    async def go() -> tuple[dict[str, Any] | None, str]:
        server = build_server(str(root), None, None, names="clear", table=None)
        try:
            result = await server.call_tool("run", arguments)
        except ToolError as refusal:
            return None, str(refusal)
        assert isinstance(result, CallToolResult)
        assert result.structured_content is not None
        return dict(result.structured_content), ""

    return anyio.run(go)


def suite_in(tmp_path: Path) -> Path:
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def spend_one_run(root: Path) -> None:
    done = cli(root, "run", "--suite", "suite.py", "--series", "v3")
    assert done.returncode == 0, done.stderr


def test_the_probe_says_the_series_and_the_run_carries_its_name(
    tmp_path: Path,
) -> None:
    root = suite_in(tmp_path)
    spend_one_run(root)
    suite = str(root / "suite.py")
    answer, refusal = call(root, suite=suite, series="v3", max_cost_series=1.0)
    assert answer is None
    said = (
        "series v3 has spent 0.2400 USD over 1 run of its ceiling of 1.0000 "
        "USD, which leaves 0.7600 USD: this run's ceiling is that remainder"
    )
    assert f"S{said[1:]}. Call again with acknowledge_calls=6" in refusal
    answer, refusal = call(
        root, suite=suite, series="v3", max_cost_series=1.0, acknowledge_calls=6
    )
    assert answer is not None, refusal
    assert answer["notes"][0] == said
    run_files = sorted((root / ".digline/acme/runs/support").glob("*.json"))
    newest = json.loads(run_files[-1].read_text(encoding="utf-8"))
    assert newest["metadata"] == {"series": "v3"}


def test_a_spent_series_is_refused_before_the_count(tmp_path: Path) -> None:
    root = suite_in(tmp_path)
    spend_one_run(root)
    before = len(calls(root))
    answer, refusal = call(
        root,
        suite=str(root / "suite.py"),
        series="v3",
        max_cost_series=0.2,
        acknowledge_calls=6,
    )
    assert answer is None
    assert (
        "series v3 has spent 0.2400 USD over 1 run, at or above its ceiling of "
        "0.2000 USD, which leaves 0.0000 USD: nothing was called"
    ) in refusal
    assert len(calls(root)) == before


def test_the_remainder_stops_the_run(tmp_path: Path) -> None:
    root = suite_in(tmp_path)
    spend_one_run(root)
    before = len(calls(root))
    answer, refusal = call(
        root,
        suite=str(root / "suite.py"),
        series="v3",
        max_cost_series=0.36,
        acknowledge_calls=6,
    )
    assert answer is None
    assert "stopped by the cost ceiling of 0.1200 USD after 2 of 3 cases" in refusal
    assert "that ceiling was what series v3 had left of its 0.3600 USD" in refusal
    assert len(calls(root)) == before + 4


def test_a_ceiling_without_a_series_is_refused(tmp_path: Path) -> None:
    root = suite_in(tmp_path)
    answer, refusal = call(
        root, suite=str(root / "suite.py"), max_cost_series=1.0, acknowledge_calls=6
    )
    assert answer is None
    assert "a ceiling over a series needs the series named" in refusal
    assert calls(root) == []


def test_the_description_names_both_parameters() -> None:
    assert "`series`" in DESCRIPTIONS["run"]
    assert "`max_cost_series`" in DESCRIPTIONS["run"]
