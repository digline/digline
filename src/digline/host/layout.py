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

**The shared files.** A root may name files under test that sit outside it,
in the repository: the instructions an agent's instances share, kept once
above them. `shared = [...]` in the root's own entry names each, as a path
from the repository's top. Each must be a file, inside the repository, and
under no declared root: a file that sits in an instance is that instance's,
and declaring it shared is the crossing between instances the list exists to
refuse. A run of that root may then record it as an artifact, under a key of
its own form, `repo:/` and the path from the top, which no key of a file
under the root takes. (ADR 0070 §2, as noted 2026-12-02)

**What the list cannot see.** A path does not say what a file holds. A
shared file that carries another instance's data, because somebody put it
there, is recorded in every run of each root that names it, and nothing here
refuses it; nor is an instance that is not declared as a root seen by the
rule. Whoever adds a line to `shared` is declaring what the file holds, and
the diff that adds it is where a reviewer reads that. (ADR 0070 §2, *Risks*;
ADR 0042 §5)

Here, in `host`, because it reads the filesystem.
"""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from digline.core import Written
from digline.host.errors import UsageError

__all__ = [
    "LAYOUT_FILENAME",
    "SHARED_KEY_PREFIX",
    "ChosenRoot",
    "DeclaredRoot",
    "Layout",
    "ManyRootsError",
    "SharedFile",
    "choose_root",
    "find_layout",
    "read_layout",
    "shared_files",
]

#: The file's name, at the repository's top.
LAYOUT_FILENAME = "digline.toml"

#: The keys a `[[root]]` entry may carry.
_ROOT_KEYS = frozenset({"path", "shared"})

#: What a shared file's artifact key begins with, before its path from the
#: repository's top. ADR 0070 §2 fixes two constraints and leaves the spelling
#: here. **Never `..`**: a shared file keyed against the root would read
#: `../../agent/…`, which every exit refuses. **Distinct from every key under
#: the root**: `relpath` under the root never writes a first segment `repo:`
#: unless a directory of that name sits there, and where a `digline.toml` is
#: found such a file is refused at the read (`host.artifacts`). `repo:` is a
#: whole segment, so a reader that splits a key on `/`, digline 1.4's
#: `barred_from_crossing` among them, reads every segment after it as it reads
#: a key under the root: `.git`, `.digline` and `..` are held back by the same
#: rule, and anything else crosses as an ordinary relative key.
SHARED_KEY_PREFIX = "repo:/"


@dataclass(frozen=True)
class SharedFile:
    """One entry of a root's `shared`: the path as written, the file it names,
    and the key a run records it under."""

    declared: str
    path: Path
    key: str


@dataclass(frozen=True)
class DeclaredRoot:
    """One `[[root]]` entry: the path as written, the directory it names, and
    the shared files it names, in the file's order."""

    declared: str
    path: Path
    shared: tuple[SharedFile, ...] = ()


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
            if one is not other and _inside(one.path, other.path):
                raise UsageError(
                    f"{file} declares the root {one.declared!r} inside the root "
                    f"{other.declared!r}: a directory belongs to one root"
                )
    # Read once every root is known: a shared file is refused under **any**
    # declared root, not only under its own.
    roots = [
        DeclaredRoot(
            declared=root.declared,
            path=root.path,
            shared=_read_shared(file, top, index, entry, roots),
        )
        for index, (root, entry) in enumerate(
            zip(roots, cast("list[object]", entries), strict=True), start=1
        )
    ]
    return Layout(file=file, roots=tuple(roots))


def _inside(path: Path, directory: Path) -> bool:
    """Whether `path` is `directory` or under it, as the filesystem compares
    them.

    Both are resolved already, and `is_relative_to` compares their text,
    which is the filesystem's answer only where the filesystem compares by
    text. Where it does not, on a filesystem that folds case or normalises
    names (macOS's and Windows's by default), `Inst/B` and `inst/b` are one
    directory under two spellings, and a check on text alone let a shared file
    or a root through under the second. So where the text differs, each
    ancestor of `path` that exists is asked whether it is `directory`, by the
    filesystem itself. (The delta-pass over 1.5.0, F3)
    """
    if path.is_relative_to(directory):
        return True
    if not directory.exists():
        return False
    for ancestor in (path, *path.parents):
        try:
            if ancestor.exists() and os.path.samefile(ancestor, directory):
                return True
        except OSError:
            continue
    return False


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


def _read_shared(
    file: Path, top: Path, index: int, entry: object, roots: list[DeclaredRoot]
) -> tuple[SharedFile, ...]:
    """The shared files of root `index`, each checked, in the file's order.

    Each is refused by name: not a list of paths, absolute, outside the
    repository, under a declared root, or not a file. Absent is refused like
    a missing artifact: the file names it as under test, and a list that
    named nothing would widen nothing and say it did. (ADR 0070 §2)
    """
    where = f"{file}, root {index}"
    listed = cast("dict[str, object]", entry).get("shared")
    if listed is None:
        return ()
    if not isinstance(listed, list) or not all(
        isinstance(one, str) and one.strip() for one in cast("list[object]", listed)
    ):
        raise UsageError(
            f"{where} has shared that is not a list of paths: write shared = "
            '["<file>", …], each a path from the top of the repository'
        )
    found: dict[Path, SharedFile] = {}
    for declared in cast("list[str]", listed):
        if Path(declared).is_absolute():
            raise UsageError(
                f"{where} shares {declared!r}, an absolute path: a shared file is "
                f"written relative to {top}, where the file is"
            )
        # Resolved once, links followed, and that one path is what is checked,
        # read and keyed. (ADR 0045 §5)
        path = (top / declared).resolve()
        if not path.is_relative_to(top):
            raise UsageError(
                f"{where} shares {declared!r}, which is outside {top}: a shared "
                "file is a file of the repository the file is at the top of"
            )
        for root in roots:
            if _inside(path, root.path):
                raise UsageError(
                    f"{where} shares {declared!r}, which is under the root "
                    f"{root.declared!r}: a file inside a root is that root's, "
                    "and sharing it is the crossing between roots this list "
                    "is there to refuse"
                )
        if not path.is_file():
            raise UsageError(
                f"{where} shares {declared!r}, which is not a file at {path}"
            )
        key = SHARED_KEY_PREFIX + path.relative_to(top).as_posix()
        found.setdefault(path, SharedFile(declared=declared, path=path, key=key))
    return tuple(found.values())


def shared_files(root: Path) -> Mapping[Path, str] | None:
    """The files a run of `root` may record from outside it, each to its key.

    The file is found by climbing from `root`, as every command finds it,
    whether `root` came from `--root` or from the file: `--root` names the
    store's root, and the climb still runs from there for the shared files
    alone. `None` where no `digline.toml` is found; empty where one is and
    `root` is none of its roots, or names no shared file. (ADR 0070 §2)
    """
    root = root.resolve()
    layout = find_layout(root)
    if layout is None:
        return None
    for one in layout.roots:
        if one.path == root:
            return {shared.path: shared.key for shared in one.shared}
    return {}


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
