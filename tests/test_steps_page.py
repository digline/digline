"""`docs/steps.md`, executed.

The page's two suites, `authorisation.py` and `pairs.py`, are files on it:
written where the page shows them, run from the top, every quoted line checked
against what the command printed. Neither calls a model. (ADR 0091)
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._docs import console_sessions, python_files, replay, run_command

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "steps.md"
TEXT = PAGE.read_text(encoding="utf-8")


def test_the_page_replays(tmp_path: Path) -> None:
    assert set(python_files(TEXT)) == {"agent.py", "authorisation.py", "pairs.py"}
    replay(TEXT, tmp_path)
    # The page says what `compare` exits, which a replay does not read.
    compared = run_command(
        "digline compare --suite authorisation.py --run latest", tmp_path
    )
    assert compared.returncode == 1, compared.stdout
    stored = sorted((tmp_path / ".digline").glob("*/runs/authorisation/*.json"))
    assert '"first_failed_step": 2' in stored[-1].read_text(encoding="utf-8")


def test_the_page_has_something_to_replay() -> None:
    assert len([s for s in console_sessions(TEXT) if s.expected]) == 2


def test_every_relative_link_resolves() -> None:
    for target in re.findall(r"\]\(([^)]+)\)", TEXT):
        if not target.startswith(("http://", "https://", "#")):
            assert (PAGE.parent / target.split("#")[0]).exists(), target
