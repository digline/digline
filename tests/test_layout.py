"""`digline.toml`: the roots a repository declares, and the root a command uses.

A repository with several instances keeps one store per instance, below its
top, and somebody who opens it does not see where digline keeps its data. The
file at the top declares each root. Every command finds it by climbing from
where it was started, to the first directory holding `.git` and no further;
outside a repository it reads the launch directory alone. `--root` wins and
says so. Several roots and none chosen refuse a command that needs one, with
each root named, and `where` answers once per root. (ADR 0070 §2, with the
notes of 2026-12-02)

`.git` is made as a directory here, not by `git init`: the climb looks for it
and never calls git, which is the property held.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests._helpers import cli

from digline.cli import EXIT_OK
from digline.host.errors import UsageError
from digline.host.layout import ManyRootsError, choose_root, find_layout, read_layout
from digline.wire.contract import EXIT_USAGE

TWO_ROOTS = '[[root]]\npath = "instances/a"\n\n[[root]]\npath = "instances/b"\n'


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository with two instances, each a declared root."""
    top = tmp_path / "repo"
    (top / ".git").mkdir(parents=True)
    (top / "instances" / "a" / "deep").mkdir(parents=True)
    (top / "instances" / "b").mkdir(parents=True)
    (top / "agent").mkdir()
    (top / "digline.toml").write_text(TWO_ROOTS, encoding="utf-8")
    return top


# Found by climbing ---------------------------------------------------------- #


def test_the_file_is_found_from_a_subdirectory_of_a_root(repo: Path) -> None:
    chosen = choose_root(repo / "instances" / "a" / "deep", None)
    assert chosen.root == (repo / "instances" / "a").resolve()
    assert chosen.note is None


def test_the_command_uses_the_root_it_was_started_inside(repo: Path) -> None:
    done = cli(repo / "instances" / "a" / "deep", "where", "--tenant", "acme", "--json")
    assert done.returncode == EXIT_OK, done.stderr
    # The next step repeats the root the file chose, as a path from here.
    assert json.loads(done.stdout)["next"]["command"].endswith("--root ..")


def test_one_declared_root_is_used_from_anywhere_in_the_repository(
    tmp_path: Path,
) -> None:
    top = tmp_path / "one"
    (top / ".git").mkdir(parents=True)
    (top / "instances" / "a").mkdir(parents=True)
    (top / "agent").mkdir()
    (top / "digline.toml").write_text(
        '[[root]]\npath = "instances/a"\n', encoding="utf-8"
    )
    assert choose_root(top / "agent", None).root == (top / "instances" / "a").resolve()


def test_the_climb_stops_at_the_first_directory_holding_git(tmp_path: Path) -> None:
    # `.git` above as well, so a climb that went past the first would find a
    # file, and the stop is what keeps it out.
    outer = tmp_path / "outer"
    inner = outer / "inner"
    (inner / ".git").mkdir(parents=True)
    (outer / ".git").mkdir()
    (outer / "x").mkdir()
    (outer / "digline.toml").write_text('[[root]]\npath = "x"\n', encoding="utf-8")
    assert find_layout(inner) is None
    assert choose_root(inner, None).root == inner.resolve()


def test_a_git_file_stops_the_climb_too(tmp_path: Path) -> None:
    # A linked worktree's `.git` is a file. The repository above has its own
    # `.git` directory, so a climb that took only a directory for a stop
    # would reach the file at the top.
    outer = tmp_path / "outer"
    worktree = outer / "worktree"
    worktree.mkdir(parents=True)
    (outer / ".git").mkdir()
    (worktree / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    (outer / "x").mkdir()
    (outer / "digline.toml").write_text('[[root]]\npath = "x"\n', encoding="utf-8")
    assert find_layout(worktree) is None


def test_outside_a_repository_only_the_launch_directory_is_read(
    tmp_path: Path,
) -> None:
    top = tmp_path / "no-git"
    (top / "x" / "child").mkdir(parents=True)
    (top / "digline.toml").write_text('[[root]]\npath = "x"\n', encoding="utf-8")
    assert find_layout(top / "x" / "child") is None
    found = find_layout(top)
    assert found is not None
    assert [one.declared for one in found.roots] == ["x"]


def test_without_a_file_the_root_is_the_launch_directory(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    assert choose_root(tmp_path, None).root == tmp_path.resolve()


# --root wins, and says so ----------------------------------------------------- #


def test_root_given_wins_and_says_so(repo: Path) -> None:
    done = cli(repo, "where", "--tenant", "acme", "--root", "agent", "--json")
    assert done.returncode == EXIT_OK, done.stderr
    assert (
        "--root agent is used: digline.toml declares instances/a, instances/b, "
        "and --root wins"
    ) in done.stderr
    assert json.loads(done.stdout)["next"]["command"].endswith("--root agent")


def test_root_given_that_the_file_declares_says_nothing(repo: Path) -> None:
    chosen = choose_root(repo, "instances/b")
    assert chosen.root == (repo / "instances" / "b").resolve()
    assert chosen.note is None


# Several roots, none chosen ------------------------------------------------------ #


def test_several_roots_refuse_a_command_that_needs_one(repo: Path) -> None:
    done = cli(repo, "list", "--suite", "suite.py", "--tenant", "acme")
    assert done.returncode == EXIT_USAGE
    assert (
        "digline.toml declares 2 roots and this command needs one: "
        "instances/a, instances/b"
    ) in done.stderr


def test_several_roots_refuse_where_that_names_a_suite(repo: Path) -> None:
    # Each root is named as a path from where the command started.
    with pytest.raises(ManyRootsError, match=r"\.\./instances/a, \.\./instances/b"):
        choose_root(repo / "agent", None)
    done = cli(repo, "where", "--tenant", "acme", "--suite", "suite.py")
    assert done.returncode == EXIT_USAGE
    assert "instances/a, instances/b" in done.stderr


def test_where_answers_once_per_root(repo: Path) -> None:
    done = cli(repo, "where", "--tenant", "acme")
    assert done.returncode == EXIT_OK, done.stderr
    assert "In instances/a, one of the roots digline.toml declares:" in done.stdout
    assert "In instances/b, one of the roots digline.toml declares:" in done.stdout
    assert "digline record on --tenant acme --root instances/b" in done.stdout


def test_where_json_answers_once_per_root(repo: Path) -> None:
    done = cli(repo, "where", "--tenant", "acme", "--json")
    assert done.returncode == EXIT_OK, done.stderr
    document = json.loads(done.stdout)
    assert document["file"] == "digline.toml"
    assert [one["path"] for one in document["roots"]] == ["instances/a", "instances/b"]
    assert [one["where"]["state"] for one in document["roots"]] == [
        "nothing_recorded",
        "nothing_recorded",
    ]


# What the file may say -------------------------------------------------------- #


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("", "declares no root"),
        ('roots = "x"\n', "keys digline does not know: roots"),
        ('[[root]]\npath = "x"\nname = "a"\n', "keys digline does not know: name"),
        ('[[root]]\npath = "x"\nshared = ["agent/i.md"]\n', "declares shared files"),
        ("[[root]]\n", "has no path"),
        ('[[root]]\npath = "/x"\n', "an absolute path"),
        ('[[root]]\npath = "../elsewhere"\n', "which is outside"),
        ('[[root]]\npath = "missing"\n', "which is not a directory"),
        ('[[root]]\npath = "x"\n\n[[root]]\npath = "x/y"\n', "inside the root"),
        ("[[root]\n", "is not TOML digline can read"),
    ],
    ids=[
        "empty",
        "unknown-top",
        "unknown-in-root",
        "shared",
        "no-path",
        "absolute",
        "outside",
        "not-a-directory",
        "nested",
        "not-toml",
    ],
)
def test_the_file_is_refused_by_what_is_wrong(
    tmp_path: Path, text: str, said: str
) -> None:
    (tmp_path / "x" / "y").mkdir(parents=True)
    (tmp_path / "elsewhere").mkdir()
    top = tmp_path
    file = top / "digline.toml"
    file.write_text(text, encoding="utf-8")
    with pytest.raises(UsageError, match=said):
        read_layout(file)


def test_a_refused_file_refuses_the_command(repo: Path) -> None:
    (repo / "digline.toml").write_text('[[root]]\npath = "nowhere"\n', encoding="utf-8")
    done = cli(repo, "where", "--tenant", "acme")
    assert done.returncode == EXIT_USAGE
    assert "which is not a directory" in done.stderr
