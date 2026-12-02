"""A passage marked as arriving with a version, and the day that version ships.

A page documents a change before the release that carries it, and says so with
a mark: *Arrives with digline 1.5.* The mark is a claim about now, true until
the cut and false the day after. Two of them, written for 1.4, were still on
the pages after v1.4.0 was tagged, and no test noticed. Each was written as
`arrives with digline 1.4`, in lower case and inside a parenthesis, and one of
them sat in a table row. A search line by line also misses a mark whose words
a paragraph wraps across two lines.

So this file holds two things over every Markdown file the repository tracks,
with each file's lines joined before the search:

- **no mark names a released version**, which is any version up to the one
  `pyproject.toml` declares, as `tests/test_versions.py::current` reads it.
  The release pull request moves that number, so every mark of the version
  being cut turns red there, in the pull request that has to take it off;
- **every other mark names the version in progress, in one form**:
  `Arrives with digline <major>.<minor>`, the minor after the current one. One
  spelling is what a search for the marks can trust to find them all.

A major is not foreseen here. A cut that chooses one edits `in_progress()`,
and this file says so rather than guessing at it.
"""

from __future__ import annotations

import bisect
import re
import subprocess
from pathlib import Path

import pytest
from tests.test_versions import ROOT, current

#: The words of a mark, in any case, and the version that follows. Two
#: components or three: a mark names a minor, and a mark that names a patch
#: must still be read, so that it can be refused.
MARK = re.compile(
    r"arrives with digline (\d+)\.(\d+)(?:\.(\d+))?(?!\.?\d)", re.IGNORECASE
)


def in_progress() -> str:
    major, minor, _ = (int(part) for part in current().split("."))
    return f"{major}.{minor + 1}"


def joined(text: str) -> tuple[str, list[int]]:
    """The text as one line, whitespace collapsed, and where each line starts.

    A paragraph wraps where it likes, so the words of a mark can sit on two
    lines; read one line at a time, that mark is invisible.
    """
    starts: list[int] = []
    pieces: list[str] = []
    offset = 0
    for line in text.splitlines():
        piece = " ".join(line.split())
        starts.append(offset)
        pieces.append(piece)
        offset += len(piece) + 1
    return " ".join(pieces), starts


def marks(text: str) -> list[tuple[int, str, tuple[int, int, int]]]:
    """Each mark in the text: the line it begins on, its words, its version."""
    one_line, starts = joined(text)
    found: list[tuple[int, str, tuple[int, int, int]]] = []
    for match in MARK.finditer(one_line):
        line = bisect.bisect_right(starts, match.start())
        major, minor, patch = match.group(1), match.group(2), match.group(3)
        found.append((line, match.group(0), (int(major), int(minor), int(patch or 0))))
    return found


def markdown() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--", "*.md"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [ROOT / name for name in listed.split("\0") if name]


def released(version: tuple[int, int, int]) -> bool:
    major, minor, patch = (int(part) for part in current().split("."))
    return version <= (major, minor, patch)


def every_mark() -> list[tuple[str, int, str, tuple[int, int, int]]]:
    return [
        (path.relative_to(ROOT).as_posix(), line, words, version)
        for path in markdown()
        for line, words, version in marks(path.read_text(encoding="utf-8"))
    ]


def test_the_search_reads_the_pages() -> None:
    names = {path.relative_to(ROOT).as_posix() for path in markdown()}
    assert {"README.md", "docs/api.md", "docs/explain.md", "docs/view.md"} <= names


def test_a_mark_wrapped_across_two_lines_is_found_on_the_line_it_begins() -> None:
    text = "One.\n\n**`--flag`** *(arrives with\n  digline 1.4)* names what\n"
    assert marks(text) == [(3, "arrives with digline 1.4", (1, 4, 0))]


@pytest.mark.parametrize(
    ("version", "expected"),
    [((1, 4, 0), True), ((1, 3, 9), True), ((1, 4, 1), False), ((1, 5, 0), False)],
)
def test_released_is_up_to_the_declared_version(
    monkeypatch: pytest.MonkeyPatch, version: tuple[int, int, int], expected: bool
) -> None:
    monkeypatch.setattr(f"{__name__}.current", lambda: "1.4.0")
    assert released(version) is expected


def test_no_page_marks_a_released_version_as_arriving() -> None:
    stale = [
        f"{name}:{line}: {words!r}"
        for name, line, words, version in every_mark()
        if released(version)
    ]
    assert not stale, (
        f"digline {current()} is released, and these pages still say a passage "
        "arrives with it. Take each mark off; the passage is now what digline "
        "does:\n" + "\n".join(stale)
    )


def test_every_mark_of_the_version_in_progress_has_one_form() -> None:
    form = f"Arrives with digline {in_progress()}"
    other = [
        f"{name}:{line}: {words!r}"
        for name, line, words, version in every_mark()
        if not released(version) and words != form
    ]
    assert not other, f"a mark is written {form!r} and nothing else:\n" + "\n".join(
        other
    )
