"""Where digline lives in a repository: `digline.toml`, and the root a command uses.

A repository can hold several stores, one `.digline/` per root, each below the
repository's top. Somebody who opens the repository does not see where digline
keeps its data. `digline.toml`, versioned at the repository's top, says it: it
declares each root by its path. (ADR 0070 §2)

The file is found by climbing from the directory a command was started in, to
the first directory that holds `.git`, a directory or a file, and no further.
Outside a repository there is no climb: only the directory the command was
started in is read. A climb that went on to the filesystem's root would read a
file left in a home directory, which is global state by another name (fixed
decision 2). git is not called: `.git` is looked for, so a machine without git
finds the same file. (ADR 0070 §2, as noted 2026-12-02)

`--root`, given, wins. The root it names is used as before, and where the file
found from the launch directory declares other roots, the command says so.
Without `--root`, a command started inside a declared root uses that root, and
a file that declares one root names it wherever the command was started.
Started outside every root of a file that declares several, a command is
refused with each root named: choosing one would be a guess, and a run filed
under the wrong root is filed in the wrong store. `digline where` is the
exception, and answers once per root.

Here, in `host`, because it reads the filesystem.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from digline.core import Written
from digline.host.errors import UsageError

__all__ = [
    "LAYOUT_FILENAME",
    "ChosenRoot",
    "DeclaredRoot",
    "Layout",
    "ManyRootsError",
    "choose_root",
    "find_layout",
    "read_layout",
]

#: The file's name, at the repository's top.
LAYOUT_FILENAME = "digline.toml"

#: The keys a `[[root]]` entry may carry. `shared` is the form ADR 0070 fixes
#: for the files under test a root shares with the repository; this version
#: does not read them, and refuses the key rather than ignoring it.
_ROOT_KEYS = frozenset({"path", "shared"})


@dataclass(frozen=True)
class DeclaredRoot:
    """One `[[root]]` entry: the path as written, and the directory it names."""

    declared: str
    path: Path


@dataclass(frozen=True)
class Layout:
    """A `digline.toml` that was read: where it is, and the roots it declares,
    in the file's order."""

    file: Path
    roots: tuple[DeclaredRoot, ...]


@dataclass(frozen=True)
class ChosenRoot:
    """The root a command uses, the file that chose it if one did, and what
    the command says about the choice, if anything."""

    root: Path
    layout: Layout | None
    note: str | None


class ManyRootsError(UsageError):
    """A command that needs one root, started outside every root of a file
    that declares several, with no `--root`. Built from its sentence, like
    every refusal; `layout` is the file read, for `where`, which answers once
    per root instead of refusing."""

    def __init__(self, message: str, *, layout: Layout | None = None) -> None:
        super().__init__(message)
        self.layout = layout


def _many_roots(layout: Layout, start: Path) -> ManyRootsError:
    named = ", ".join(_shown(root.path, start) for root in layout.roots)
    return ManyRootsError(
        f"{_shown(layout.file, start)} declares {len(layout.roots)} roots and "
        f"this command needs one: {named}. Start it inside one of them, or "
        "name one with --root",
        layout=layout,
    )


def _shown(path: Path, start: Path) -> str:
    """A path as the person who started the command would type it."""
    return os.path.relpath(path, start)


def _climb(start: Path) -> tuple[Path, ...]:
    """The directories read for the file, nearest first: from `start` to the
    first one holding `.git`, or `start` alone where none does."""
    seen: list[Path] = []
    for directory in (start, *start.parents):
        seen.append(directory)
        if (directory / ".git").exists():
            return tuple(seen)
    return (start,)


def find_layout(start: Path) -> Layout | None:
    """The `digline.toml` nearest `start`, read, or `None` where there is none."""
    for directory in _climb(start.resolve()):
        candidate = directory / LAYOUT_FILENAME
        if candidate.is_file():
            return read_layout(candidate)
    return None


def read_layout(file: Path) -> Layout:
    """The roots a `digline.toml` declares, every one checked, or a
    `UsageError` that names the file and what is wrong with it."""
    file = file.resolve()
    top = file.parent
    try:
        raw = tomllib.loads(file.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        # The parser's message is handed over, not quoted into the sentence:
        # who wrote it is read from the frame that raised it. (ADR 0043 §2)
        raise UsageError(
            Written.of(exc, f"{file} is not TOML digline can read: ", named=False)
        ) from exc
    unknown = sorted(set(raw) - {"root"})
    if unknown:
        raise UsageError(
            f"{file} has keys digline does not know: {', '.join(unknown)}. It "
            "declares roots, each as a [[root]] table with a path"
        )
    entries = raw.get("root")
    if not isinstance(entries, list) or not entries:
        raise UsageError(
            f"{file} declares no root: write one [[root]] table for each "
            'directory that holds a .digline/, with path = "<directory>"'
        )
    roots: list[DeclaredRoot] = []
    for index, entry in enumerate(cast("list[object]", entries), start=1):
        roots.append(_read_root(file, top, index, entry))
    for one in roots:
        for other in roots:
            if one is not other and one.path.is_relative_to(other.path):
                raise UsageError(
                    f"{file} declares the root {one.declared!r} inside the root "
                    f"{other.declared!r}: a directory belongs to one root"
                )
    return Layout(file=file, roots=tuple(roots))


def _read_root(file: Path, top: Path, index: int, entry: object) -> DeclaredRoot:
    where = f"{file}, root {index}"
    if not isinstance(entry, dict):
        raise UsageError(f"{where} is not a table: write it as [[root]]")
    # `tomllib` gives a table as a `dict` of `str` keys; the cast says so to
    # the checker, which cannot read it from `isinstance`.
    table = cast("dict[str, object]", entry)
    unknown = sorted(set(table) - _ROOT_KEYS)
    if unknown:
        raise UsageError(
            f"{where} has keys digline does not know: {', '.join(unknown)}. A "
            "root has a path"
        )
    if "shared" in table:
        raise UsageError(
            f"{where} declares shared files, and this version of digline does "
            "not read them (ADR 0070 §2): take the key out"
        )
    declared = table.get("path")
    if not isinstance(declared, str) or not declared.strip():
        raise UsageError(f'{where} has no path: write path = "<directory>"')
    if Path(declared).is_absolute():
        raise UsageError(
            f"{where} names {declared!r}, an absolute path: a root is written "
            f"relative to {top}, where the file is"
        )
    path = (top / declared).resolve()
    if not path.is_relative_to(top):
        raise UsageError(
            f"{where} names {declared!r}, which is outside {top}: a root is a "
            "directory of the repository the file is at the top of"
        )
    if not path.is_dir():
        raise UsageError(f"{where} names {declared!r}, which is not a directory")
    return DeclaredRoot(declared=declared, path=path)


def choose_root(start: Path, explicit: str | None) -> ChosenRoot:
    """The root a command started in `start` uses.

    `explicit` is `--root` as typed, or `None` where it was not given. Given, it
    is the root, and the note says so where the file found from `start`
    declares roots it is not one of. Not given: the root `start` is inside, the
    one root a file declares, or `start` itself where no file is found, which
    is what `--root` defaulted to before the file existed. A file declaring
    several, with `start` inside none, raises `ManyRootsError`.
    """
    start = start.resolve()
    layout = find_layout(start)
    if explicit is not None:
        root = (start / explicit).resolve()
        note = None
        if layout is not None and all(root != one.path for one in layout.roots):
            named = ", ".join(_shown(one.path, start) for one in layout.roots)
            note = (
                f"--root {explicit} is used: {_shown(layout.file, start)} "
                f"declares {named}, and --root wins"
            )
        return ChosenRoot(root=root, layout=layout, note=note)
    if layout is None:
        return ChosenRoot(root=start, layout=None, note=None)
    for one in layout.roots:
        if start.is_relative_to(one.path):
            return ChosenRoot(root=one.path, layout=layout, note=None)
    if len(layout.roots) == 1:
        return ChosenRoot(root=layout.roots[0].path, layout=layout, note=None)
    raise _many_roots(layout, start)
