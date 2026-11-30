"""Two runs made at different commits say so: `compare` in its headline,
reference first, and `diff` in its header, in argument order. (P-1734)

Proposed by a hand-written multi-turn agent in Python, whose comparison
read the same over a run of the same code and one made after a change to
it. Nothing is said where either side recorded no commit: a commit not
recorded is not a different one.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from tests._helpers import cli, git

from digline.cli import EXIT_OK

SUITE = """
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="dev",
    name="hello",
    assertions=[Contains(needle="hello")],
    cases=[Case(id="greet")],
)


def target(case):
    return Response(output="hello world")
"""


def head(root: Path) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout.strip()


def committed(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", message)
    return head(root)


def ran(root: Path) -> str:
    done = cli(root, "run", "--suite", "suite.py")
    assert done.returncode == EXIT_OK, done.stderr
    return done.stdout.strip()


def two_runs(root: Path) -> tuple[str, str, str, str]:
    git(root, "init", "-q")
    (root / ".gitignore").write_text(".digline/\n", encoding="utf-8")
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    first = committed(root, "one")
    before = ran(root)
    promoted = cli(
        root, "promote", "--suite", "suite.py", "--run", before, "--replacing", "none"
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr
    (root / "notes.txt").write_text("a change\n", encoding="utf-8")
    second = committed(root, "two")
    after = ran(root)
    return first, second, before, after


def test_compare_says_the_two_commits_reference_first(tmp_path: Path) -> None:
    first, second, _before, _after = two_runs(tmp_path)
    done = cli(tmp_path, "compare", "--suite", "suite.py", "--run", "latest")
    assert done.returncode == EXIT_OK, done.stderr
    assert (
        f"The two runs were made at different commits ({first[:12]} → {second[:12]})."
    ) in done.stdout
    italian = cli(
        tmp_path, "compare", "--suite", "suite.py", "--run", "latest", "--locale", "it"
    )
    assert (
        f"Le due esecuzioni sono state fatte a commit diversi "
        f"({first[:12]} → {second[:12]})."
    ) in italian.stdout


def test_diff_says_the_two_commits_in_argument_order(tmp_path: Path) -> None:
    first, second, before, after = two_runs(tmp_path)
    done = cli(tmp_path, "diff", "--suite", "suite.py", after, before)
    assert done.returncode == EXIT_OK, done.stderr
    assert (
        f"The two runs were made at different commits ({second[:12]} vs {first[:12]})."
    ) in done.stdout


def test_runs_at_one_commit_say_nothing_of_commits(tmp_path: Path) -> None:
    """The control: the same commit on both sides, and no line."""
    git(tmp_path, "init", "-q")
    (tmp_path / ".gitignore").write_text(".digline/\n", encoding="utf-8")
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    committed(tmp_path, "one")
    before = ran(tmp_path)
    after = ran(tmp_path)
    done = cli(tmp_path, "diff", "--suite", "suite.py", after, before)
    assert done.returncode == EXIT_OK, done.stderr
    assert "different commits" not in done.stdout
