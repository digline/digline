"""The accepted advisories, held to the page that declares them.

`.github/accepted_advisories.toml` is what the weekly dependency audit
subtracts. `SECURITY.md`'s *Advisories against a dependency* is where a reader
learns which advisories we declared, and why. They name the same advisories, in
both directions:

- a row in the file with no line in the section would be an acceptance the
  page does not tell anybody about;
- a line in the section with no row in the file would be a declaration the
  audit does not honour, and the issue would carry it every week.

"Named" is the GHSA identifier, anywhere in the section, **except in an entry
that says its locks moved**: *moved from X to Y* declares the advisory out of
range, so the audit no longer finds it, and a row for it would be one that can
go. Such an entry has no row, and the locks are held to the version it says
instead. (Decided when nltk's two rows went, on 2026-12-28.)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = ROOT / ".github" / "accepted_advisories.toml"
SECURITY = ROOT / "SECURITY.md"
HEADING = "## Advisories against a dependency"

sys.path.insert(0, str(ROOT / ".github"))
from dependency_audit import read_accepted  # noqa: E402

GHSA = re.compile(r"GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}")


def _section() -> str:
    text = SECURITY.read_text(encoding="utf-8")
    start = text.index(HEADING) + len(HEADING)
    end = text.find("\n## ", start)
    return text[start : end if end != -1 else len(text)]


def _rows() -> set[str]:
    return {row.ghsa for row in read_accepted(ACCEPTED.read_text(encoding="utf-8"))}


def disagreements(section: str, rows: set[str]) -> tuple[list[str], list[str]]:
    """(rows the section does not declare, advisories it declares with no row).

    An advisory whose entry says the locks moved is out of its range: it is
    owed no row, and a row for it is one the page does not declare accepted.
    """
    moved = {ghsa for _package, ghsa, _version in moves(section)}
    declared = set(GHSA.findall(section)) - moved
    return sorted(rows - declared), sorted(declared - rows)


def test_the_file_and_the_section_name_the_same_advisories() -> None:
    undeclared, unaccepted = disagreements(_section(), _rows())
    assert not undeclared, (
        f"accepted in {ACCEPTED.name} and not declared in SECURITY.md's "
        f"*Advisories against a dependency*: {undeclared}"
    )
    assert not unaccepted, (
        f"declared in SECURITY.md's *Advisories against a dependency* and not "
        f"accepted in {ACCEPTED.name}: {unaccepted}"
    )


ONE, TWO = "GHSA-8mgp-746c-j5xp", "GHSA-xmj3-9gf7-h52w"
STANDS = f"- **alpha, [{ONE}](https://osv.dev/{ONE}): never shipped.** Why.\n"
MOVED = (
    f"- **beta, [{TWO}](https://osv.dev/{TWO}): out of the range.** Both locks\n"
    "  moved\n  from 1.0 to 1.1 by hand.\n"
)


def test_the_comparison_sees_each_way_the_two_can_differ() -> None:
    """The file may hold no row at all, and then the test above compares two
    empty sets: this is its control."""
    assert disagreements(STANDS + MOVED, {ONE}) == ([], [])
    assert disagreements(STANDS + MOVED, set()) == ([], [ONE])
    assert disagreements(MOVED, {ONE}) == ([ONE], [])
    assert disagreements(STANDS + MOVED, {ONE, TWO}) == ([TWO], [])


def test_every_row_names_a_lock_this_repository_has() -> None:
    for row in read_accepted(ACCEPTED.read_text(encoding="utf-8")):
        assert (ROOT / row.manifest).is_file(), row


def test_the_section_names_at_least_one_advisory() -> None:
    """A section nobody could find would agree with a file with no row."""
    assert GHSA.findall(_section())


# --------------------------------------------------------------------------- #
# A version the page says the locks moved to, held to the locks (#691)
# --------------------------------------------------------------------------- #

#: An entry of the section: `- **<package>, [<GHSA>](…)…`, up to the next one.
_ENTRY = re.compile(r"^- \*\*([A-Za-z0-9_.-]+), \[(GHSA[^\]]+)\]", re.M)
#: The sentence an entry says the locks moved in, folded onto one line.
_MOVED = re.compile(r"moved from ([0-9][^ *]*) to ([0-9][^ *.]*(?:\.[0-9]+)*)")


def moves(section: str) -> list[tuple[str, str, str]]:
    """(package, GHSA, version) for every entry that says its locks moved to a
    version, read from the section."""
    starts = [match.start() for match in _ENTRY.finditer(section)]
    found: list[tuple[str, str, str]] = []
    for start, end in zip(starts, [*starts[1:], len(section)], strict=True):
        entry = section[start:end]
        head = _ENTRY.match(entry)
        assert head is not None
        moved = _MOVED.search(" ".join(entry.split()))
        if moved is not None:
            found.append((head.group(1), head.group(2), moved.group(2)))
    return found


def _locks() -> list[str]:
    """Every lock the weekly audit reads."""
    found = [ROOT / "uv.lock", *sorted((ROOT / "examples").glob("*/uv.lock"))]
    return [path.relative_to(ROOT).as_posix() for path in found]


def _locked(manifest: str, package: str) -> list[str]:
    import tomllib

    lock = tomllib.loads((ROOT / manifest).read_text(encoding="utf-8"))
    return [p["version"] for p in lock["package"] if p["name"] == package]


def test_every_lock_is_at_least_at_the_version_the_page_says_it_moved_to() -> None:
    """The page says the locks moved to a version, and the locks are held to
    it: a lock taken back below it reads the sentence false, and this is red.
    A lock above it is not a contradiction, so it passes. Every lock that holds
    the package is read, not a list written beside the sentence. (#691)"""
    from packaging.version import Version

    behind: list[str] = []
    for package, ghsa, version in moves(_section()):
        held = [(m, v) for m in _locks() for v in _locked(m, package)]
        assert held, f"no lock holds {package}, so its entry ({ghsa}) can go"
        behind += [
            f"{manifest}: {package} {locked}, below {version}"
            for manifest, locked in held
            if Version(locked) < Version(version)
        ]
    assert not behind, (
        "SECURITY.md says these locks moved to a version they are below:\n  "
        + "\n  ".join(behind)
    )


def test_the_page_says_at_least_one_lock_moved() -> None:
    """The control: a pattern that read no sentence would hold every lock."""
    assert moves(_section()), "no entry of the section says its locks moved"
