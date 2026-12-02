"""`docs/repository.md`, executed.

The page shows a repository with two instances, a `digline.toml` at its top
and the instructions the instances share. Replayed the way the guide is: every
file written where its first line says, every command run from the top, every
printed line checked. The page says it runs at the top of a git repository,
with an empty directory for instance b, and this test makes both before the
first block, with `git init` and a `mkdir`: a page may show `digline` and
`python` and nothing else. (ADR 0070)
"""

from __future__ import annotations

import re
from pathlib import Path

from tests._docs import console_sessions, python_snippets, replay
from tests._helpers import git

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "repository.md"
TEXT = PAGE.read_text(encoding="utf-8")


def test_the_page_replays(tmp_path: Path) -> None:
    git(tmp_path, "init", "-q")
    (tmp_path / "instances" / "b").mkdir(parents=True)
    sessions = replay(TEXT, tmp_path)
    assert [session.command.split()[1] for session in sessions] == [
        "where",
        "run",
        "where",
        "run",
        "promote",
        "run",
        "compare",
    ]
    # The files went where the page says, and the instructions are the last
    # version the page showed.
    assert (tmp_path / "instances" / "a" / "suite.py").is_file()
    instructions = (tmp_path / "agent" / "instructions.md").read_text("utf-8")
    assert instructions == "Answer with the capital in one word.\n"


def test_no_code_block_is_a_loose_snippet() -> None:
    assert python_snippets(TEXT) == []
    assert console_sessions(TEXT)


def test_the_risk_between_instances_is_on_the_page() -> None:
    """The page's warning is the reason `shared` is a declaration, and it
    stays a section of its own a reader can find."""
    headings = re.findall(r"^## (.+)$", TEXT, re.MULTILINE)
    assert "The risk between instances" in headings
    assert headings.index("The risk between instances") > headings.index(
        "A file the instances share"
    )


def test_every_relative_link_resolves() -> None:
    for target in re.findall(r"\]\(([^)]+)\)", TEXT):
        if target.startswith(("http://", "https://", "#")):
            continue
        assert (PAGE.parent / target.split("#", 1)[0]).exists(), target
