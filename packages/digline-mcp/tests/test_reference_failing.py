"""What the reference itself does not pass, and the cases added that fail,
reach the agent over `compare` with the keys the command line prints.
(ADR 0072 §6)

The server's `compare` and `digline compare --json full` are one rendering
(ADR 0011 §6), so the agent's document is held equal to the terminal's, and
the new keys are read in it by name, with a reference that passes as the
control.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import anyio
from mcp.types import CallToolResult
from tests._helpers import cli

from digline_mcp.server import build_server

SUITE = """\
from digline.core import Contains
from digline.run import Case, Response, Suite


def target(case):
    return Response(output="no" if case.id.startswith("bad") else "yes", cost_usd=0.0)


suite = Suite(
    tenant="acme", environment="dev", name="support",
    assertions=[Contains(needle="yes", name="agrees")],
    cases=[{cases}],
)
"""


def write(root: Path, *ids: str) -> None:
    cases = ", ".join(f'Case(id="{case}")' for case in ids)
    (root / "suite.py").write_text(SUITE.format(cases=cases), encoding="utf-8")


def ran(root: Path) -> str:
    done = cli(root, "run", "--suite", "suite.py")
    assert done.returncode in (0, 1, 2), done.stderr
    return done.stdout.strip().splitlines()[-1]


def call(root: Path, tool: str, **arguments: Any) -> dict[str, Any]:
    async def go() -> dict[str, Any]:
        result = await build_server(
            str(root), None, None, names="clear", table=None
        ).call_tool(tool, arguments)
        assert isinstance(result, CallToolResult)
        assert result.structured_content is not None
        return dict(result.structured_content)

    return anyio.run(go)


def compared(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """The agent's answer, and the terminal's document beside it."""
    answered = call(root, "compare", suite=str(root / "suite.py"), run="latest")
    done = cli(
        root,
        "compare",
        *("--suite", "suite.py", "--run", "latest", "--json", "full"),
    )
    return answered, json.loads(done.stdout)


def promoted(root: Path) -> None:
    done = cli(
        root,
        "promote",
        *("--suite", "suite.py", "--run", ran(root), "--replacing", "none"),
    )
    assert done.returncode == 0, done.stderr


def test_the_agent_reads_what_the_reference_does_not_pass(tmp_path: Path) -> None:
    write(tmp_path, "ok", "bad")
    promoted(tmp_path)
    write(tmp_path, "ok", "bad", "bad-added")
    ran(tmp_path)
    answered, printed = compared(tmp_path)
    assert answered == printed
    assert (
        answered["reference_failing_cases"],
        answered["reference_failing_checks"],
        answered["added_failing"],
        answered["exit_code"],
    ) == (1, 0, 1, 0)
    assert answered["reference_failing"] == {
        "cases": [{"case_id": "bad", "checks": ["agrees"]}],
        "run_level": [],
    }
    assert answered["added_failing_cases"] == ["bad-added"]
    assert (
        "The reference itself does not pass 1 case and 0 run-level checks: "
        "bad (agrees)." in answered["sentence"]
    )


def test_a_reference_that_passes_carries_nothing(tmp_path: Path) -> None:
    write(tmp_path, "ok")
    promoted(tmp_path)
    ran(tmp_path)
    answered, printed = compared(tmp_path)
    assert answered == printed
    assert answered["reference_failing"] == {"cases": [], "run_level": []}
    assert (answered["reference_failing_cases"], answered["added_failing"]) == (0, 0)
    assert "does not pass" not in answered["sentence"]
