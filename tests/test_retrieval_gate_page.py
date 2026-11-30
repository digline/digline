"""`docs/retrieval-gate.md`, executed.

Replayed the way `docs/selection.md` is (`tests/test_selection_page.py`):
every file written where the page shows it, every command run in the page's
order, every printed line checked, with a run's key and time compared by
identity (`tests/_docs.py`). The replay does not read exit codes, so the one
the page states, `compare`'s `1`, is held here on its own.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._docs import (
    console_sessions,
    python_files,
    python_snippets,
    replay,
    run_command,
)

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "retrieval-gate.md"
TEXT = PAGE.read_text(encoding="utf-8")


def test_the_page_replays_and_compare_exits_as_it_says(tmp_path: Path) -> None:
    sessions = replay(TEXT, tmp_path)
    assert [s.command for s in sessions] == [
        "digline run --suite suite.py",
        "digline promote --suite suite.py --run latest --replacing none",
        "digline run --suite suite.py",
        "digline compare --suite suite.py --run latest",
    ]
    assert "`compare` exits `1`" in TEXT
    again = run_command("digline compare --suite suite.py --run latest", tmp_path)
    assert again.returncode == 1, (again.stdout, again.stderr)


def test_no_model_is_priced_and_the_cost_is_zero() -> None:
    """The page's claim of cost zero rests on the run's own line, which the
    replay checks; this holds that the line is on the page at all."""
    printed = [line for s in console_sessions(TEXT) for line in s.expected]
    assert "digline: target: 2 calls · counts: none · cost: 0.000000 USD" in printed


def test_every_code_block_is_a_file_the_page_runs() -> None:
    assert python_snippets(TEXT) == []
    files = python_files(TEXT)
    reachable = " ".join(session.command for session in console_sessions(TEXT))
    reachable += " " + " ".join(files.values())
    for name in files:
        assert Path(name).stem in reachable, f"{name} is shown but never used"


def test_every_relative_link_resolves() -> None:
    links = re.findall(r"\]\(([^)]+)\)", TEXT)
    assert links, "a pattern that matched nothing would pass every page"
    for target in links:
        if target.startswith(("http://", "https://", "#")):
            continue
        assert (PAGE.parent / target.split("#", 1)[0]).exists(), target
