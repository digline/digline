"""File-based store: `.digline/` inside the user's repository.

    .digline/
      <tenant>/baselines/<suite>.json      versioned  <- the local comparison
      <tenant>/register/<suite>.jsonl      versioned  <- what a person decided
      <tenant>/runs/<suite>/*.json         ignored       no competitor has
      <tenant>/runs/<suite>/.pending/      ignored    <- the journal of a run in
                                                         progress, one file per leg
      <tenant>/name-table/                 ignored    <- reserved for the process
                                                         that owns the table;
                                                         digline writes nothing there
      <tenant>/recordings/<process>/*.json ignored    <- the calls an application
                                                         made, one subdirectory per
                                                         process (ADR 0058)
      <tenant>/recordings/ceiling-reached.json
                                           ignored    <- the recorder stopped at the
                                                         tenant's ceiling
      <tenant>/recorder.toml               ignored    <- the recorder's switch, written
                                                         by `digline record`
      .gitignore                           generated, contains "*/runs/",
                                           "*/name-table/", "*/recordings/" and
                                           "*/recorder.toml"
      .gitattributes                       generated, the register merges by union

This is the layout the code builds or reserves at this commit. ADR 0048 adds,
per suite, the held versions of the suite and the pointer to the one in force;
they are accepted and not implemented, so they are not drawn here.

The verdict and its history are an artifact of the project: read in a code
review, anchored to a commit, moving with the repository.

The tenant is a directory and not a field inside the file, so **addressing** is
something the filesystem enforces rather than something a document merely
describes: filing or reading one client's history as another's is a refused
mistake. It is not access control. Nothing here sets or inspects a mode, and one
OS user reads every tenant; separating access is the operator's job (fixed
decision 8).
"""

from __future__ import annotations

import errno
import fnmatch
import glob
import json
import math
import os
import re
import secrets
import threading
from collections.abc import Collection, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path
from typing import cast

from digline.core.declared import Declared
from digline.core.recording import (
    Recording,
    RecordingRefusedError,
    recording_from_dict,
    recording_to_dict,
)
from digline.core.refused import Written
from digline.core.register import (
    DISPOSITIONS,
    RecordedOutcome,
    RegisterEntry,
)
from digline.core.run import (
    NO_CALLS,
    SCHEMA_VERSION,
    AcceptedContradiction,
    CaseProgress,
    CaseResult,
    DocumentRefusedError,
    EarlierLegs,
    Exclusion,
    Run,
    SystemConfig,
    case_from_dict,
    case_to_dict,
    config_from_dict,
    config_of_both_legs,
    config_to_dict,
    declared_boolean,
    declared_integer,
    declared_number,
    declared_version,
    has_the_form_of_a_time,
    key_of,
    partial_from_dict,
    partial_to_dict,
    run_from_json,
    run_to_json,
    totals_from_dict,
    totals_to_dict,
    without_responses,
)
from digline.core.stability import reviewed_stability
from digline.core.types import Cause, canonical
from digline.store.atomic import write_whole
from digline.store.deletion import refusal_for_a_promoted_run
from digline.store.promotion import (
    accepted_at_promotion,
    accepted_pairs,
    kept_at_promotion,
    refusal_for_a_moved_baseline,
    refusal_for_acceptances,
    refusal_for_exclusions,
    refusal_for_unaccepted_pins,
    refusals_for,
)
from digline.store.protocol import (
    JOURNAL_VERSION,
    REGISTER_VERSION,
    DirectoryUnreadableError,
    Filing,
    JournalBusyError,
    JournalHeader,
    KeylessRunError,
    Listing,
    Misfiled,
    MisfiledRunError,
    NotAReferenceError,
    PathRefusedError,
    Pending,
    Register,
    RegisterRefusedError,
    Removal,
    RemovedRun,
    RunNotFoundError,
    RunRef,
    SuiteMismatchError,
    TenantMismatchError,
)

__all__ = [
    "NAME_TABLE_DIRNAME",
    "PENDING_DIRNAME",
    "REGISTER_DIRNAME",
    "FileJournal",
    "FileResultStore",
    "checked_name",
    "journal_key",
]

STORE_DIRNAME = ".digline"
#: A name that may be a segment of a path under the store. `\A` and `\Z`, not
#: `^` and `$`: `$` also matches before a final newline. Restated in
#: `digline.recorder`, which does not import the store while it is off, and
#: held equal there by `tests/test_recorder_switch.py`.
_NAME_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_GITIGNORE = (
    "# Generated by digline. Run artifacts are ephemeral;\n"
    "# baselines under <tenant>/baselines/ are meant to be committed.\n"
    "*/runs/\n"
    "# The name table is the re-identification key, and never committed.\n"
    "*/name-table/\n"
    "# Recordings are payload, and a committed switch would turn recording on\n"
    "# for whoever clones the repository. (ADR 0058)\n"
    "*/recordings/\n"
    "*/recorder.toml\n"
)
#: Two branches that each record a disposition meet at the end of the file,
#: which is the one place a line-based merge always conflicts. Git's union
#: driver keeps both sides' lines, and the reader orders by `recorded_at` rather
#: than by file order. (ADR 0021 §4)
_GITATTRIBUTES = (
    "# Generated by digline. The register is append-only, so two branches that\n"
    "# each added a line keep both when they merge.\n"
    "*/register/*.jsonl merge=union\n"
)

#: Where the register lives: beside `baselines/` and committed like it, because
#: it is a person's record. Not under `runs/` and not under `decisions/`, so the
#: generated `.gitignore` tracks it without a rule of its own. (ADR 0021 §4)
REGISTER_DIRNAME = "register"

#: The name table's place in the tenant's directory, reserved for the process
#: that owns the table. digline writes nothing under it and reads nothing from
#: it: the files inside, their format and their lock are that process's. It is a
#: directory and not a file name because a table kept in SQLite is at times
#: several files — `-journal`, `-wal` and `-shm` beside the database — and a
#: directory covers every one of them, and any other engine's, by construction.
#: Nothing digline writes can land here, because every other path in the layout
#: goes through `baselines/`, `runs/`, `register/` or `recordings/`, or is
#: `recorder.toml`, a file beside them. (ADR 0036 §2, ADR 0058 §4)
NAME_TABLE_DIRNAME = "name-table"

#: Where a tenant's recordings are filed, one subdirectory per process. Ignored
#: by git, like `runs/`: a recording is payload. (ADR 0058 §4, §5)
RECORDINGS_DIRNAME = "recordings"

#: The file that switches the recorder on for a tenant: written by `digline
#: record`, read by the recorder, and kept out of git by the generated
#: `.gitignore`. (ADR 0058 §10)
RECORDER_FILENAME = "recorder.toml"

#: The marker the recorder leaves in a tenant's `recordings/` when it stops at
#: the ceiling, for `digline record status` to read from another process. It
#: is not a recording: it sits beside the process subdirectories, never in
#: one. (ADR 0058 §10)
CEILING_MARKER_FILENAME = "ceiling-reached.json"

#: Each process's counts of what it recorded and, by reason, did not, kept in
#: its own subdirectory of `recordings/` for `digline record status` to sum.
#: JSON, named with a dot first and no `.json`, so that no reader of
#: recordings, nor a `*.json` glob, takes it for one.
COUNTS_FILENAME = ".counts"

#: How deep a recording may nest, arrays and objects counted, before it is
#: refused as unreadable rather than read. A recording carries what the
#: application sent: a tool's JSON schema nests a few dozen levels at most,
#: and Python's parser gives up near a thousand with a `RecursionError` no
#: reader catches, which ended `digline record status` with exit 70.
RECORDING_MAX_DEPTH = 200


def _depth(value: object) -> int:
    """How deep `value` nests, its arrays and objects counted, read without
    recursion."""
    deepest = 0
    pending: list[tuple[object, int]] = [(value, 0)]
    while pending:
        item, level = pending.pop()
        if isinstance(item, dict):
            children: list[object] = list(item.values())  # pyright: ignore[reportUnknownArgumentType]
        elif isinstance(item, list):
            children = list(item)  # pyright: ignore[reportUnknownArgumentType]
        else:
            continue
        deepest = max(deepest, level + 1)
        pending.extend((child, level + 1) for child in children)
    return deepest


def checked_name(value: str, kind: str) -> str:
    """`value`, where it is a single safe path segment, or a refusal that
    names the field and the value, cut to 40 characters.

    **The one check a name passes before it is a segment of a path under the
    store** (GHSA-j878-2v6m-m4vx, 0.7.2): a tenant, a suite, a run key. `..`
    and `/` are the interesting rejections: a tenant is a directory, so a name
    that could climb out of it would defeat the addressing the layout exists
    to provide. Every place that builds such a path calls it, and an entry
    that takes a name from outside calls it first, so the refusal is said
    where the name arrived.

    **Whole, with `fullmatch`.** It was `match` against `^…$`, and `$` also
    matches before a final newline: `"acme\n"` passed, and `digline view
    --allow-record` created a tenant directory with a newline in its name from
    `POST /recorder/acme%0A/`. Reproduced on `43b4ea38` and refused since.
    """
    if not isinstance(value, str) or not _NAME_RE.fullmatch(value):  # pyright: ignore[reportUnnecessaryIsInstance]
        raise PathRefusedError(
            f"invalid {kind} name: {str(value)[:40]!r} "
            "(letters, digits, dot, dash and underscore are allowed)"
        )
    return value


def joined_inside(root: Path, *parts: str) -> Path:
    """`root` joined with `parts`, normalised, and held strictly under `root`,
    or a refusal.

    **The one place a name `checked_name` let through becomes a path.** Every
    segment of the layout that is a name (a tenant, a suite, a run key) is
    joined here and nowhere else, so the check that the path stays under its
    root is made once, in one form. The form is the one CodeQL's path check
    reads as a guard: the joined path normalised with `os.path.normpath`, then
    `startswith` the normalised root and a separator.

    **Behind `checked_name`, the refusal here cannot be reached**: a name it
    lets through is one segment with no separator, and neither `.` nor `..`,
    so joined to a root it stays under that root. What this adds is that the
    containment is checked where the path is built, not inferred from a
    pattern three calls up. A part that is not a name, a literal of the layout
    or a file's suffix, passes here too. It does not resolve links: a link
    out of the store is `FileResultStore._inside`'s refusal, at the read.
    """
    base = os.path.normpath(root)
    candidate = os.path.normpath(os.path.join(base, *parts))
    # Held as absolute paths, so a root of "." holds ".digline/acme": the
    # normalised relative forms share no prefix with "./". (#934's form
    # refused every path under ".", and the proxy's default root is ".")
    if not os.path.abspath(candidate).startswith(os.path.abspath(base) + os.sep):
        raise PathRefusedError(f"{candidate} is not inside {base}")
    return Path(candidate)


def _declared_key(document: Mapping[str, object]) -> str | None:
    """`key_of` of the document's own two fields, or `None` when either is
    missing, not a string, or empty. Read from the parsed object: nothing is
    validated, and no `Run` is built. (ADR 0040 §5.2)"""
    created_at = document.get("created_at")
    config_hash = document.get("config_hash")
    if not isinstance(created_at, str) or not isinstance(config_hash, str):
        return None
    if not created_at or not config_hash:
        return None
    return key_of(created_at, config_hash)


def _misfiled(
    named_otherwise: list[tuple[str, str]], stems: set[str]
) -> tuple[Misfiled, ...]:
    """Each left-out file, with the facts about the directory its sentence
    needs: is a file named by its key there, and how many left-out files hold
    that same key where none is. (ADR 0040 §5.1, §5.3)"""
    holders: dict[str, int] = {}
    for _stem, key in named_otherwise:
        holders[key] = holders.get(key, 0) + 1
    return tuple(
        Misfiled(
            stem=stem,
            key=key,
            taken=key in stems,
            safe=bool(_NAME_RE.fullmatch(key)),
            sharing=1 if key in stems else holders[key],
        )
        for stem, key in named_otherwise
    )


def write_atomic(path: Path, payload: str) -> None:
    """Write through a temporary file and `os.replace`, which is atomic on the
    same filesystem: an interruption never leaves a half-written document.

    Public to the store's own modules, not exported: `migrate` rewrites runs
    and baselines in place and goes through here too (#668)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    write_whole(path, payload, mode=0o600, durable=True)


#: The errors that mean a path is not there, as `Path.exists` read them on 3.12
#: and 3.13. Python 3.14 reads *every* `OSError` as "not there", so a baseline
#: inside a directory that cannot be searched became no baseline. (#365)
_ABSENT = frozenset({errno.ENOENT, errno.ENOTDIR, errno.EBADF, errno.ELOOP})


def _document_text(path: Path) -> str:
    """A stored run or baseline as text, or a refusal naming the byte that is
    not UTF-8.

    Bare, the `UnicodeDecodeError` is a `ValueError`, and since ADR 0041 §4.2 a
    bare `ValueError` that reaches a front end exits 70, *"not anticipated"*.
    A file somebody edited or corrupted is the document's fault, so it is named
    at the read, where it happens, and not by a rule in `main()` that would also
    catch a decode error inside digline itself.
    """
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise DocumentRefusedError(
            f"{path} is not UTF-8 at byte {exc.start}: digline writes a run "
            "document as UTF-8, so these bytes are not one"
        ) from None


def _read_as(role: str, path: Path) -> Run:
    """The document at `path`, refused with its role and its path in front.

    `compare`, `explain`, `register` and `report` printed *"schema_version 21
    is not supported (expected 20)"*, which names neither the file nor whether
    it was the run or the baseline (#672). The refusal keeps its own words
    behind that, its `declared_schema`, and a quoted message as a quoted
    message (ADR 0043 §2). Where the schema is why, it ends with the advice in
    the direction the schema differs, as `Listing.advice()` and
    `refuse_unreadable_baseline` give it (ADR 0014 §5).
    """
    try:
        try:
            return run_from_json(_document_text(path))
        except RecursionError:
            raise DocumentRefusedError(
                "the document nests its values too deep to be read"
            ) from None
    except DocumentRefusedError as exc:
        declared = exc.declared_schema
        before = f"the {role} at {path} could not be read: "
        after = ""
        if declared is not None:
            after = (
                ". Upgrade digline to one that reads it"
                if declared > SCHEMA_VERSION
                else ". Run `digline migrate` to bring it up to date"
            )
        said = exc.args[0] if exc.args else ""
        argument: object = (
            said.around(before, after)
            if isinstance(said, Written)
            else f"{before}{said}{after}"
        )
        raise DocumentRefusedError(
            argument, declared_schema=declared, role=role
        ) from exc


def _exists(path: Path) -> bool:
    """`path.exists()`, except that "could not look" is a refusal, not `False`.

    On 3.12 and 3.13 that case raised a bare `PermissionError`, which reached a
    person as a traceback. On 3.14 it returned `False`, and nothing at all
    reached anyone.
    """
    try:
        path.stat()
    except OSError as exc:
        if exc.errno in _ABSENT:
            return False
        raise DirectoryUnreadableError(
            f"cannot tell whether {path} exists: "
            f"{exc.strerror or f'errno {exc.errno}'}. It was not read, so this is "
            "not a missing file"
        ) from exc
    return True


def _listed(directory: Path, pattern: str) -> list[Path]:
    """The entries of `directory` matching `pattern`, sorted, or a refusal.

    `directory.glob(pattern)` returned the same entries, and returned none when
    the directory could not be opened: its own `os.scandir` raised and glob
    caught it. Listing through `os.scandir` here keeps the `OSError` it raises.
    `fnmatch.filter` matches the way `Path.glob` does, case included.

    An absent directory is an empty list, as it was. It replaces an `is_dir()`
    check that answered `False` on 3.14 for a directory nobody could search.
    (#365)
    """
    try:
        with os.scandir(directory) as entries:
            names = [entry.name for entry in entries]
    except OSError as exc:
        if exc.errno in _ABSENT:
            return []
        raise DirectoryUnreadableError(
            f"cannot list {directory}: {exc.strerror or f'errno {exc.errno}'}. "
            "Nothing in it was read, so this is not an empty directory"
        ) from exc
    return sorted(directory / name for name in fnmatch.filter(names, pattern))


def _suite_dirs(runs: Path) -> list[Path]:
    """Every suite directory under a tenant's `runs/`, sorted, or a refusal.

    `_listed`'s rule for a directory that cannot be opened: a tenant whose
    `runs/` could not be listed was not looked at, which is not a tenant with
    no runs. An entry whose name is not one safe segment is no suite any
    reader can address, so it is not one here either. (ADR 0044 §3.4)
    """
    try:
        with os.scandir(runs) as entries:
            names = [entry.name for entry in entries if entry.is_dir()]
    except OSError as exc:
        if exc.errno in _ABSENT:
            return []
        raise DirectoryUnreadableError(
            f"cannot list {runs}: {exc.strerror or f'errno {exc.errno}'}. "
            "Nothing in it was read, so this is not a tenant with no runs"
        ) from exc
    return sorted(
        joined_inside(runs, name) for name in names if _NAME_RE.fullmatch(name)
    )


def _keyless(document: Mapping[str, object]) -> str:
    """Why `_declared_key` found no key, field by field, or empty when it did.

    Named rather than summed up, because a person repairs a field: *"it lacks
    created_at"* says what to put back, *"it has no key"* does not."""
    why: list[str] = []
    for name in ("created_at", "config_hash"):
        value = document.get(name, _MISSING)
        if value is _MISSING:
            why.append(f"it lacks {name}")
        elif not isinstance(value, str):
            why.append(f"its {name} is {_kind(value)}, not a string")
        elif not value:
            why.append(f"its {name} is empty")
    return " and ".join(why)


def _declared(document: Mapping[str, object], name: str, filed: str) -> str:
    """The tenant or suite a document declares, or the directory it was filed
    in when it declares none that is a string: there is then no other address
    to name it by. `filed_as` still records the filing, because a declaration
    that is missing is a malformed document. (ADR 0044 §3.4)"""
    value = document.get(name)
    return value if isinstance(value, str) and value else filed


def _shown(value: object) -> str:
    """A declared value in a refusal: quoted when it is a string, named by its
    JSON kind when not, and never longer than a reader needs."""
    return repr(value[:60]) if isinstance(value, str) else _kind(value)


def _rejudged_from(document: Mapping[str, object]) -> str | None:
    """The key a document says it replays, or `None`. A value that is not a
    string names no key, so it puts the document on no chain."""
    value = document.get("rejudged_from")
    return value if isinstance(value, str) else None


def _replays_one_of(
    document: Mapping[str, object], chain: set[tuple[str, str]]
) -> bool:
    """Whether a document replays a run on `chain`, the `(suite, key)` pairs of
    what goes. Where it names the suite its answers came from, the pair decides,
    because two suites can hold a run under one key; where it does not, the key
    does, as it always has. (ADR 0083 §5)"""
    key = _rejudged_from(document)
    named = document.get("rejudged_from_suite")
    held = cast("dict[str, object]", named if isinstance(named, dict) else {})
    suite = held.get("suite")
    if isinstance(suite, str):
        return key is not None and (suite, key) in chain
    return any(key == on_chain for _, on_chain in chain)


def _header_created_at(leg: Path) -> str | None:
    """The `created_at` a leg's header carries, or `None` where it cannot be
    read: a run a delete removes as legs alone has nowhere else to say when it
    was born. Read, never trusted further than that. (ADR 0044 §6)"""
    try:
        with leg.open(encoding="utf-8") as handle:
            raw = json.loads(handle.readline())
    except (OSError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    header = cast(Mapping[str, object], raw)
    created_at = header.get("created_at")
    if header.get("kind") != "header" or not isinstance(created_at, str):
        return None
    return created_at or None


@dataclass(frozen=True, slots=True)
class _Doomed:
    """One run on a delete's plan: what the caller is told, and the paths that
    go. The paths are the names found in the directories, never the files
    they resolve to, so a link inside the store is removed and its target is
    not."""

    removed: RemovedRun
    legs: tuple[Path, ...]
    document: Path | None


class FileResultStore:
    """The default `ResultStore` implementation."""

    def __init__(self, project_root: Path | str) -> None:
        self.root = Path(project_root).resolve() / STORE_DIRNAME

    def _inside(self, path: Path, kind: str) -> Path:
        """The file a checked name led to, verified to be inside the store.

        `checked_name` proves a *name* is one safe segment. It cannot prove
        where that name leads, and until 0.7.2 nothing did: a symlink placed
        inside `.digline/` under a perfectly legal key —
        `planted-key.json -> ../../../../outside/evil.json` — passed every
        check, and `digline view`, `digline compare` and the MCP `get_run` all
        read it and rendered what came back.

        Both sides are resolved, so a `.digline` that is *itself* a symlink —
        a store kept on another volume — stays legitimate: what is refused is
        leaving the store, not reaching it by a link.
        """
        resolved = path.resolve()
        if not resolved.is_relative_to(self.root.resolve()):
            raise PathRefusedError(
                f"the {kind} at {path.name} resolves to {resolved}, which is "
                f"outside {self.root}. A name that passes the segment check can "
                "still be a link out of the store, so the file it reaches is "
                "checked too — the run documents digline reads are the ones it "
                "wrote, inside the perimeter that owns them."
            )
        return resolved

    def tenant_dir(self, tenant: str) -> Path:
        return joined_inside(self.root, checked_name(tenant, "tenant"))

    def name_table_dir(self, tenant: str) -> Path:
        """The directory the process that owns this tenant's name table keeps
        it in: `.digline/<tenant>/name-table/`.

        The one path in the layout digline hands out and never uses. It is not
        created and not resolved here, and nothing under it is read: whether it
        exists, what is in it and whether it is a link are the owning process's.
        The tenant is checked as every tenant is, so a name that could climb out
        of the store is refused before a path is built. (ADR 0036 §2)
        """
        return self.tenant_dir(tenant) / NAME_TABLE_DIRNAME

    def baselines_dir(self, tenant: str) -> Path:
        return self.tenant_dir(tenant) / "baselines"

    def runs_dir(self, tenant: str) -> Path:
        return self.tenant_dir(tenant) / "runs"

    def recordings_dir(self, tenant: str) -> Path:
        """`.digline/<tenant>/recordings/`: where the recordings made for this
        tenant are filed. Not created here: a process's subdirectory is created
        at its first write (`RecordingWriter`). (ADR 0058 §4)"""
        return self.tenant_dir(tenant) / RECORDINGS_DIRNAME

    def recorder_path(self, tenant: str) -> Path:
        """`.digline/<tenant>/recorder.toml`, the recorder's switch. Ignored by
        git. (ADR 0058 §10)"""
        return self.tenant_dir(tenant) / RECORDER_FILENAME

    def ceiling_marker_path(self, tenant: str) -> Path:
        """`.digline/<tenant>/recordings/ceiling-reached.json`, where the
        recorder says it stopped at the tenant's ceiling. (ADR 0058 §10)"""
        return self.recordings_dir(tenant) / CEILING_MARKER_FILENAME

    def read_recording(self, path: Path) -> Recording:
        """One recording, read back from inside this store, or a refusal by
        name.

        Checked twice beyond its own reader: the file must resolve inside the
        store, as every document digline reads must, and the recording must say
        it was made for the tenant whose directory it sits in. A recording is
        filed under the tenant it was made for, and one found under another is
        a misfiling, not a recording of that tenant. (ADR 0058 §4, decision 8)
        """
        resolved = self._inside(path, "recording")
        try:
            text = resolved.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise RecordingRefusedError(f"{path} is not UTF-8 text") from None
        except OSError as exc:
            raise RecordingRefusedError(
                f"{path} cannot be read (errno {exc.errno})"
            ) from None
        deeper = (
            f"{path} nests deeper than the {RECORDING_MAX_DEPTH} levels a "
            "recording may, so it is not read"
        )
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise RecordingRefusedError(
                f"{path} is not JSON (line {exc.lineno}, column {exc.colno})"
            ) from None
        except RecursionError:
            raise RecordingRefusedError(deeper) from None
        if _depth(raw) > RECORDING_MAX_DEPTH:
            raise RecordingRefusedError(deeper)
        recording = recording_from_dict(raw, where=str(path))
        tenant = resolved.relative_to(self.root.resolve()).parts[0]
        if recording.source_tenant != tenant:
            raise RecordingRefusedError(
                f"{path} is filed under tenant {tenant!r} and says it was made for "
                f"{recording.source_tenant!r}: a recording is filed under the "
                "tenant it was made for, so this one is misfiled"
            )
        return recording

    def ensure_layout(self, tenant: str) -> None:
        """Create the structure for one perimeter and the shared `.gitignore`
        and `.gitattributes`. Idempotent, and it overwrites neither file when the
        user has one. A link at either name is refused, and nothing is written
        through it."""
        self.baselines_dir(tenant).mkdir(parents=True, exist_ok=True)
        self.runs_dir(tenant).mkdir(parents=True, exist_ok=True)
        for name, text in (
            (".gitignore", _GITIGNORE),
            (".gitattributes", _GITATTRIBUTES),
        ):
            _ensure_file(self.root / name, text)

    def baseline_path(self, tenant: str, suite: str) -> Path:
        return joined_inside(
            self.baselines_dir(tenant), f"{checked_name(suite, 'suite')}.json"
        )

    def run_path(self, ref: RunRef) -> Path:
        # The key is checked like the other two segments, and for a sharper
        # reason: tenant and suite come from a suite the developer wrote, while
        # the key is the one segment that arrives from outside — `--run` on the
        # command line, `?run=` in the view's query string. It was once the only
        # part of this path taken verbatim, and `?run=../../../elsewhere` then
        # read a file outside `.digline/` and the view rendered it.
        return joined_inside(
            self.runs_dir(ref.tenant),
            checked_name(ref.suite, "suite"),
            f"{checked_name(ref.key, 'run')}.json",
        )

    def write_run(self, run: Run) -> RunRef:
        self.ensure_layout(run.tenant)
        ref = RunRef(
            tenant=checked_name(run.tenant, "tenant"),
            suite=checked_name(run.suite, "suite"),
            key=key_of(run.created_at, run.config_hash),
        )
        write_atomic(self.run_path(ref), run_to_json(run))
        return ref

    def list_runs(self, tenant: str, suite: str) -> Sequence[RunRef]:
        """Every stored run of this suite in this perimeter, key-ordered.

        The key begins with the slugged timestamp, so key order is chronological
        order — but a caller that wants to *show* a date should read the run and
        use its `created_at`, which is the recorded fact rather than a filename.
        """
        directory = joined_inside(self.runs_dir(tenant), checked_name(suite, "suite"))
        return tuple(
            RunRef(tenant=tenant, suite=suite, key=path.stem)
            for path in _listed(directory, "*.json")
        )

    def scan_runs(self, tenant: str, suite: str) -> Listing:
        """`list_runs`, but reading only each file's declared schema version.

        Ordered by filename, which is chronological because the key begins with
        the slugged timestamp — and, more to the point here, because ordering
        by `created_at` would mean building a `Run` from every file, including
        the ones this version cannot build a `Run` from at all.

        Only `schema_version`, `created_at` and `config_hash` are read from
        each document. A file is opened, but nothing is constructed from it:
        that is what lets a foreign schema be counted instead of raising.

        **A file whose name is not its run's key is left out first**, before
        its schema is looked at: a file at an old schema with the wrong name
        still has the wrong name, and `migrate` would rewrite it under that
        name. Its key is `key_of` of the two fields, and no `Run` is built
        from it. A document that lacks either field is not checked here and
        goes on as it did before, to be refused by the read. (ADR 0040 §4,
        §5; the last case is open there, and left as it was by ruling.)
        """
        directory = joined_inside(self.runs_dir(tenant), checked_name(suite, "suite"))
        keep: list[RunRef] = []
        skipped: dict[int, int] = {}
        unreadable: list[str] = []
        named_otherwise: list[tuple[str, str]] = []
        paths = _listed(directory, "*.json")
        for path in paths:
            try:
                # The same rule as `read_run`, and here it decides whether a
                # file is *opened* at all: a linked-out run is counted
                # unreadable rather than parsed.
                raw = json.loads(self._inside(path, "run").read_text(encoding="utf-8"))
            except (OSError, ValueError, json.JSONDecodeError):
                unreadable.append(path.name)
                continue
            if not isinstance(raw, dict):
                # Valid JSON, but not a document: a list or a bare number is as
                # unusable here as a truncated file.
                unreadable.append(path.name)
                continue
            # `json.loads` returns `Any`; narrowing once here is what keeps the
            # rest of the loop checkable.
            document = cast(Mapping[str, object], raw)
            key = _declared_key(document)
            if key is not None and key != path.stem:
                named_otherwise.append((path.stem, key))
                continue
            if "schema_version" not in document:
                # Damaged, not old: under `skipped` it would be advised to
                # `migrate`, which has no step for it.
                unreadable.append(path.name)
                continue
            try:
                version = declared_version(document)
            except ValueError:
                # A version that is not an integer has no schema to be counted
                # under and nothing that recovers it, so `skipped` — whose
                # advice points at `migrate` or an upgrade — would be false.
                # It is a document this version cannot place. (#350)
                unreadable.append(path.name)
                continue
            if version == SCHEMA_VERSION:
                keep.append(RunRef(tenant=tenant, suite=suite, key=path.stem))
            else:
                skipped[version] = skipped.get(version, 0) + 1
        return Listing(
            runs=tuple(keep),
            skipped=skipped,
            unreadable=tuple(unreadable),
            misfiled=_misfiled(named_otherwise, {path.stem for path in paths}),
        )

    def run_paths(self, tenant: str, suite: str) -> tuple[Path, ...]:
        """Every stored run file of a suite, readable or not — and every one
        proved to lead inside the store.

        Migration needs the files themselves, not the runs: a document this
        version cannot parse is exactly the one that has to be migrated.

        **The one lister that had no `_inside`, and the one whose caller
        writes.** `scan_runs` beside it counts a linked-out file as unreadable;
        this returned it, and `migrate` read the document through the link and
        wrote the upgraded one back through it — outside the repository, exit
        0, reported as an ordinary "migrated". So a link that leaves the store
        refuses the listing, by name, before anything is read or written:
        unlike a document that will not parse, it is not one file of two
        hundred to skip, it is somebody's planted path. (Security pass of
        2026-09-23, finding 3.)
        """
        directory = joined_inside(self.runs_dir(tenant), checked_name(suite, "suite"))
        paths = tuple(_listed(directory, "*.json"))
        for path in paths:
            self._inside(path, "run")
        return paths

    def stored_paths(self, tenant: str, suite: str) -> tuple[Path, ...]:
        """Every stored document of a suite — its runs, then its baseline — as
        `migrate` rewrites them, each proved to lead inside the store.

        The baseline is here and not left to the caller because it had the
        same gap: `migrate` appended `baseline_path` after only an `exists()`.
        """
        paths = list(self.run_paths(tenant, suite))
        baseline = self.baseline_path(tenant, suite)
        if _exists(baseline):
            paths.append(self._inside(baseline, "baseline"))
        return tuple(paths)

    def read_run(self, ref: RunRef) -> Run:
        path = self.run_path(ref)
        if not _exists(path):
            raise RunNotFoundError(f"run not found: {path}")
        path = self._inside(path, "run")
        run = _read_as("run", path)
        if run.tenant != ref.tenant:
            raise TenantMismatchError(
                f"the run stored at {path} declares tenant {run.tenant!r} but "
                f"was addressed as {ref.tenant!r}"
            )
        if run.suite != ref.suite:
            raise SuiteMismatchError(
                f"the run stored at {path} declares suite {run.suite!r} but is "
                f"filed under {ref.suite!r}. Promoting it would write "
                f"{run.suite!r}'s baseline, which is the suite the document "
                "names and not the one it was addressed through"
            )
        if key_of(run.created_at, run.config_hash) != ref.key:
            self._refuse_misfiled(ref)
        return run

    def _refuse_misfiled(self, ref: RunRef) -> None:
        """Raise `MisfiledRunError` with the scan's own sentence for this file.

        The scan is read again rather than the sentence rebuilt here, because
        two of its facts are about the directory and not about this file: is a
        file named by the key there, and is the key held by another left-out
        file too. Only a refusal pays for it. (ADR 0040 §5.3)
        """
        listing = self.scan_runs(ref.tenant, ref.suite)
        listed = {other.key for other in listing.runs}
        for misfiled in listing.misfiled:
            if misfiled.stem == ref.key:
                raise MisfiledRunError(
                    f"run {ref.key!r} is filed under a name that is not its "
                    f"key: {misfiled.sentence(listed=misfiled.key in listed)}"
                )
        # The file changed between the read and the scan.
        raise MisfiledRunError(
            f"run {ref.key!r} is filed under a name that is not its key"
        )

    def read_baseline(self, tenant: str, suite: str) -> Run | None:
        path = self.baseline_path(tenant, suite)
        if not _exists(path):
            return None
        path = self._inside(path, "baseline")
        run = _read_as("baseline", path)
        if run.tenant != tenant:
            raise TenantMismatchError(
                f"the baseline at {path} declares tenant {run.tenant!r} but was "
                f"read as {tenant!r}"
            )
        if run.suite != suite:
            raise SuiteMismatchError(
                f"the baseline at {path} declares suite {run.suite!r} but was "
                f"read as {suite!r}"
            )
        # An empty `promoted_at` in a document that names no writer is read
        # as a reference; a writer named and no stamp is a served projection.
        # What is checked is only that the document names no writer, not when
        # it was written. (ADR 0084 §1)
        if run.projected and (
            (not run.promoted_at and run.digline_version)
            or any(case.responses for case in run.results)
        ):
            raise NotAReferenceError(
                f"the baseline at {path} is a projection that is not of the "
                "reference promote_baseline returned: it carries answers, or "
                "it was written by a digline that stamps every promotion and "
                "carries no stamp. A served projection is for a page, and what "
                "stands here is the projection of that reference"
            )
        return run

    def promote_baseline(
        self,
        ref: RunRef,
        expected_config_hash: str,
        *,
        expected_baseline: str | None,
        declared: Declared | None,
        promoted_at: str,
        accepting_pins: Collection[str] = frozenset(),
        excluding: Collection[str] = frozenset(),
        excluded_by: str = "",
        accepting_contradictions: Collection[str] = frozenset(),
    ) -> Run:
        reference = self._prepared_reference(
            ref,
            expected_config_hash,
            expected_baseline=expected_baseline,
            declared=declared,
            promoted_at=promoted_at,
            accepting_pins=accepting_pins,
            excluding=excluding,
            excluded_by=excluded_by,
            accepting_contradictions=accepting_contradictions,
        )
        self.ensure_layout(reference.tenant)
        write_atomic(
            self.baseline_path(reference.tenant, reference.suite),
            run_to_json(reference),
        )
        return reference

    def check_promotion(
        self,
        ref: RunRef,
        expected_config_hash: str,
        *,
        expected_baseline: str | None,
        declared: Declared | None,
        accepting_pins: Collection[str] = frozenset(),
        excluding: Collection[str] = frozenset(),
        excluded_by: str = "",
        accepting_contradictions: Collection[str] = frozenset(),
    ) -> Run:
        """See the protocol. `promote_baseline` less its write: the same
        preparation, every condition in its order, and nothing created,
        written or moved under `.digline/`."""
        return self._prepared_reference(
            ref,
            expected_config_hash,
            expected_baseline=expected_baseline,
            declared=declared,
            promoted_at="",
            accepting_pins=accepting_pins,
            excluding=excluding,
            excluded_by=excluded_by,
            accepting_contradictions=accepting_contradictions,
        )

    def _prepared_reference(
        self,
        ref: RunRef,
        expected_config_hash: str,
        *,
        expected_baseline: str | None,
        declared: Declared | None,
        promoted_at: str,
        accepting_pins: Collection[str],
        excluding: Collection[str],
        excluded_by: str,
        accepting_contradictions: Collection[str],
    ) -> Run:
        """The reference a promotion of `ref` writes, every condition asked
        and the first refusal raised; it writes nothing. One body
        for `promote_baseline` and `check_promotion`, so a check cannot come
        to ask a condition the promotion does not, or skip one it does."""
        # `read_run` already refuses a run addressed through the wrong tenant,
        # and a document that declares another suite — conditions 1 and 7, made
        # as the run is read.
        stored = self.read_run(ref)

        # Before any condition, because what the conditions read is the run
        # less the cases a person left out by name; the run file itself is
        # never touched. (ADR 0065 §1)
        excluded = refusal_for_exclusions(
            stored, excluding, excluded_by, declared=declared
        )
        if excluded is not None:
            raise excluded
        run = kept_at_promotion(stored, excluding)

        # Condition 14, beside the exclusions and for the same reason: what
        # condition 12 reads is the run less the contradictions a person
        # accepted by name. Stability is read across the suite's other stored
        # runs, and only where something is to be accepted. (ADR 0067 §6)
        accepted: tuple[AcceptedContradiction, ...] = ()
        if accepting_contradictions:
            stability = reviewed_stability(run, self._runs_beside(run))
            refused = refusal_for_acceptances(
                run, accepting_contradictions, excluded_by, stability=stability
            )
            if refused is not None:
                raise refused
            accepted = accepted_at_promotion(
                run,
                frozenset(accepting_contradictions),
                excluded_by,
                promoted_at,
                stability=stability,
            )

        # The conditions that answer from the document alone, in the order
        # they are owed. The first is raised and the rest are not looked at, which is
        # what the body this replaced did; the tuple leaves that choice here
        # rather than making it for every backend.
        refusals = refusals_for(
            run,
            expected_config_hash,
            declared=declared,
            accepted=accepted_pairs(run, accepted),
            excluded=excluding,
        )
        if refusals:
            raise refusals[0]

        # Last, and beside the write: every refusal above is about the run and
        # holds whatever the reference, and this one is about what happened to
        # the reference since somebody compared against it. This store has no
        # lock, so the window ADR 0031 leaves open is still open here — what is
        # narrow is the distance between this read and the rename below.
        # (ADR 0031 §2)
        current = self._refuse_a_moved_baseline(run, expected_baseline)

        # After 8, against the baseline 8 just read: a pin that drifted or lost
        # its path is a cause of 2, and is accepted only by naming exactly the
        # paths it implicates. Here and not in `refusals_for`, because it is a
        # relation and the reference it is read against exists only here.
        # (ADR 0053)
        unaccepted = refusal_for_unaccepted_pins(
            run, current, accepting_pins, declared=declared
        )
        if unaccepted is not None:
            raise unaccepted

        # The answers do not go into git. `baselines/` is committed, and a
        # baseline is an approved reference of verdicts — promoting a recorded
        # run would put the model's output in somebody's history as a side
        # effect of the most routine action in the product. (ADR 0015 §5)
        # And the signature gets its own time. `created_at` is when the run was
        # measured; a promotion happens once somebody has read it, commonly days
        # later, and until now the document could not tell the two apart.
        # Stamped from what the caller passed — the store reads no clock.
        # (ADR 0014 §3)
        reference = replace(
            without_responses(run),
            promoted_at=promoted_at,
            # Who left which case out, and when: the reference says it, and
            # every comparison against it says it again. (ADR 0065 §1)
            excluded_at_promotion=tuple(
                Exclusion(case_id=case_id, by=excluded_by, at=promoted_at)
                for case_id in sorted(set(excluding))
            ),
            # Who accepted which contradiction, and on how many judgements:
            # said by every comparison against this reference, and carried to
            # no later run. (ADR 0067 §6)
            accepted_contradictions=accepted,
        )
        return reference

    def _runs_beside(self, run: Run) -> tuple[Run, ...]:
        """The suite's other stored runs this version can read, for the
        stability of `run`'s reviewed answers. A scan, so a file of a foreign
        schema is passed over rather than refused, as `--run latest` passes
        it over. (ADR 0067 §3, as noted 2026-11-22)"""
        listing = self.scan_runs(run.tenant, run.suite)
        own = key_of(run.created_at, run.config_hash)
        return tuple(self.read_run(ref) for ref in listing.runs if ref.key != own)

    def _refuse_a_moved_baseline(self, run: Run, expected: str | None) -> Run | None:
        """Read the baseline present and raise condition 8's refusal if it is
        not the one the caller compared against. Returns the baseline it read,
        which condition 11 is asked against (ADR 0053).

        The reading is this store's, and so is the window around it; the
        sentence is `refusal_for_a_moved_baseline`'s. What this adds to it is
        the one clause only a file store can write: the path a reader runs
        `git log` against to see what removed a reference.
        """
        current = self.read_baseline(run.tenant, run.suite)
        moved = refusal_for_a_moved_baseline(
            run,
            current,
            expected,
            removed_by=(
                f"git log -- {self.baseline_path(run.tenant, run.suite)} says which"
            ),
        )
        if moved is not None:
            raise moved
        return current

    # -- the delete ----------------------------------------------------------- #

    def delete_run(self, ref: RunRef) -> Removal:
        """See the protocol. A plan that only reads, then a removal that raises
        no refusal. (ADR 0044)"""
        # 1. The address, first: without valid names the baseline cannot be read.
        checked_name(ref.tenant, "tenant")
        checked_name(ref.suite, "suite")
        checked_name(ref.key, "run")

        # 2. The baseline. One that cannot be read raises here, with the error
        # its reading raised: could not look is not "not under the baseline".
        self._refuse_a_promoted_run(ref)

        # 3. The run asked for, then 4. the tenant.
        target = self._plan_target(ref)
        replays, unread = self._plan_replays(ref, target)

        # The removal. Leaves first, so an interruption leaves every replay not
        # yet removed chained to `ref` through the ones that survive, and the
        # same call finds it again. Legs before the document, so a run cut off
        # between the two is a finished run with no legs. (ADR 0044 §4)
        doomed = (*replays, target)
        for item in doomed:
            for leg in item.legs:
                leg.unlink(missing_ok=True)
            if item.document is not None:
                item.document.unlink(missing_ok=True)
        for journal in {leg.parent for item in doomed for leg in item.legs}:
            # Only when nothing else is pending, as `complete` does it.
            with suppress(OSError):
                journal.rmdir()
        return Removal(
            run=target.removed,
            replays=tuple(item.removed for item in replays),
            unread=unread,
        )

    def _refuse_a_promoted_run(self, ref: RunRef) -> None:
        """Read the baseline and raise the delete's refusal if it rests on
        `ref.key`. The read is this store's, the sentence is
        `refusal_for_a_promoted_run`'s. (ADR 0044 §3.2)"""
        promoted = refusal_for_a_promoted_run(
            ref, self.read_baseline(ref.tenant, ref.suite)
        )
        if promoted is not None:
            raise promoted

    def _raw_document(self, path: Path) -> Mapping[str, object]:
        """The document under the key asked for, as the scan reads it: parsed,
        and nothing built from it.

        Raises `DocumentRefusedError` for what is not a JSON object, and
        `PathRefusedError` for a link out of the store."""
        text = _document_text(self._inside(path, "run"))
        try:
            raw = json.loads(text)
        except ValueError:
            raise DocumentRefusedError(
                f"{path} is not JSON, so it cannot be shown to be the run its name "
                "says. Removing it by name could remove the wrong document, so "
                "nothing was removed"
            ) from None
        if not isinstance(raw, dict):
            raise DocumentRefusedError(
                f"{path} is JSON but not a document, so it cannot be shown to be "
                "the run its name says. Removing it by name could remove the "
                "wrong document, so nothing was removed"
            )
        return cast(Mapping[str, object], raw)

    def _plan_target(self, ref: RunRef) -> _Doomed:
        """The document under `ref.key`, verified to be that run with the
        scan's light reading so an older schema can be removed, and its legs,
        removed by name. (ADR 0044 §3.3)"""
        path = self.run_path(ref)
        document: Path | None = None
        created_at: str | None = None
        if _exists(path):
            raw = self._raw_document(path)
            tenant, suite = raw.get("tenant"), raw.get("suite")
            if tenant != ref.tenant:
                raise TenantMismatchError(
                    f"the run stored at {path} declares tenant {_shown(tenant)} "
                    f"but was addressed as {ref.tenant!r}, so nothing was removed"
                )
            if suite != ref.suite:
                raise SuiteMismatchError(
                    f"the run stored at {path} declares suite {_shown(suite)} but "
                    f"is filed under {ref.suite!r}, so nothing was removed"
                )
            key = _declared_key(raw)
            if key is None:
                raise KeylessRunError(
                    f"the file filed as run {ref.key} at {path} has no key of its "
                    f"own: {_keyless(raw)}. It cannot be shown to be run "
                    f"{ref.key}, and removing it by name could remove the wrong "
                    "document, so nothing was removed"
                )
            if key != ref.key:
                self._refuse_misfiled(ref)
            created_at = cast(str, raw["created_at"])
            document = path
        legs = self._legs_to_remove(self.journal_dir(ref.tenant, ref.suite), ref.key)
        if created_at is None:
            created_at = next(
                (found for leg in legs if (found := _header_created_at(leg))), None
            )
        return _Doomed(
            removed=RemovedRun(
                ref=ref,
                created_at=created_at,
                legs=len(legs),
                document=document is not None,
            ),
            legs=legs,
            document=document,
        )

    def _legs_to_remove(self, journal: Path, key: str) -> tuple[Path, ...]:
        """Every leg of `key`, by name, each proved to lead inside the store.

        Not verified beyond its name: a leg's name is its key, and a leg nobody
        can read is still that run's. (ADR 0044 §3.3)"""
        legs = tuple(path for _, path in self._legs(journal, key))
        for leg in legs:
            self._inside(leg, "journal")
        return legs

    def _plan_replays(self, ref: RunRef, target: _Doomed) -> tuple[list[_Doomed], int]:
        """Every document of the tenant read for its `rejudged_from`, the chain
        followed down from `ref.key`, and the replays on it in the order they
        go, leaves first. Returned with the count of documents that could not
        be read.

        **The plan trusts neither a file's name nor the address a document
        declares.** What identifies a document is its key and its
        `rejudged_from`, so a replay filed under another name, or declaring
        another tenant or suite than the directory it sits in, is on the chain
        like any other and is removed, with `filed_as` saying where it was. A
        document that puts itself on the chain and has no key cannot be named,
        and refuses the delete. (ADR 0044 §3.4, ruled 2026-10-07)
        """
        read: list[tuple[Path, Mapping[str, object]]] = []
        unread = 0
        for directory in _suite_dirs(self.runs_dir(ref.tenant)):
            for path in _listed(directory, "*.json"):
                if path == target.document:
                    continue
                try:
                    # `scan_runs`' rule: a linked-out file is counted, never
                    # opened.
                    raw = json.loads(
                        self._inside(path, "run").read_text(encoding="utf-8")
                    )
                except (OSError, ValueError):
                    unread += 1
                    continue
                if not isinstance(raw, dict):
                    unread += 1
                    continue
                read.append((path, cast(Mapping[str, object], raw)))

        # Breadth first, one level of the chain per pass: a document joins at
        # the first pass whose chain holds the key its `rejudged_from` names.
        chain = {(ref.suite, ref.key)}
        levels: list[list[tuple[Path, RemovedRun]]] = []
        on_plan: set[Path] = set()
        while True:
            level = [
                (path, raw)
                for path, raw in read
                if path not in on_plan and _replays_one_of(raw, chain)
            ]
            if not level:
                break
            found = [self._plan_replay(ref, path, raw) for path, raw in level]
            on_plan.update(path for path, _ in found)
            # By the suite it declares and by the one it is filed under: which of
            # the two a re-judge of it read is not known where they differ.
            chain |= {
                (suite, removed.ref.key)
                for path, removed in found
                for suite in (removed.ref.suite, path.parent.name)
            }
            levels.append(found)

        # Legs last, once the whole plan is known, because whose they are
        # depends on it. Legs are named by a key, so they belong to the
        # document filed under that key. Where such a document stays — a
        # misfiled replay of `K` holds the key of a run that is not on the
        # chain — its legs stay with it: the legs of the document removed would
        # be under the same name, and nothing tells the two apart. Two
        # documents under one key that both go take the legs once. (ADR 0044
        # §5, ruled 2026-10-07)
        doomed: list[_Doomed] = []
        taken: set[Path] = set()
        for path, removed in (pair for level in reversed(levels) for pair in level):
            directory = path.parent
            owner = joined_inside(directory, f"{removed.ref.key}.json")
            legs: tuple[Path, ...] = ()
            if owner in on_plan or not _exists(owner):
                legs = tuple(
                    leg
                    for leg in self._legs_to_remove(
                        directory / PENDING_DIRNAME, removed.ref.key
                    )
                    if leg not in taken
                )
                taken.update(legs)
            doomed.append(
                _Doomed(
                    removed=replace(removed, legs=len(legs)),
                    legs=legs,
                    document=path,
                )
            )
        return doomed, unread

    def _plan_replay(
        self, ref: RunRef, path: Path, raw: Mapping[str, object]
    ) -> tuple[Path, RemovedRun]:
        """One document on the chain: its own key, the address it declares,
        and how it was filed whenever the file's name, that address and its
        key do not all agree. Its legs are counted once the plan is whole.
        (ADR 0044 §1, §3.4)"""
        key = _declared_key(raw)
        if key is None:
            raise KeylessRunError(
                f"{path} is on the chain of run {ref.key}, through its "
                f"rejudged_from, and has no key of its own: {_keyless(raw)}. "
                "What cannot be named is not removed, so nothing was removed"
            )
        filing = Filing(tenant=ref.tenant, suite=path.parent.name, name=path.stem)
        declared = RunRef(
            tenant=_declared(raw, "tenant", filing.tenant),
            suite=_declared(raw, "suite", filing.suite),
            key=key,
        )
        agree = (
            raw.get("tenant") == filing.tenant
            and raw.get("suite") == filing.suite
            and key == filing.name
        )
        return path, RemovedRun(
            ref=declared,
            created_at=cast(str, raw["created_at"]),
            legs=0,
            document=True,
            filed_as=None if agree else filing,
        )

    # -- the register --------------------------------------------------------- #

    def register_path(self, tenant: str, suite: str) -> Path:
        return joined_inside(
            self.tenant_dir(tenant),
            REGISTER_DIRNAME,
            f"{checked_name(suite, 'suite')}.jsonl",
        )

    def read_register(self, tenant: str, suite: str) -> Register:
        """Every recorded disposition, in `recorded_at` order.

        The journal's rule for a damaged file (ADR 0017 §3), applied to a
        committed one: an incomplete last line is the one an interrupted write
        leaves, so it is not read and `torn` says so; a line that does not parse
        anywhere else is a corrupt register and is refused by name. Nothing here
        repairs anything — a committed record's bytes are not a command's to
        change. (ADR 0021 §5)

        **A committed register is a hostile document**: anyone who lands a pull
        request writes it, and `log`, `register` and the MCP `log` all read it.
        So a line that parses into something no writer produces is refused by
        name, wherever it sits — `Infinity`, an integer no count could be,
        nesting, a duplicate key, a field of the wrong type, a byte-order mark.
        None of those is a tear, so none of them is forgiven as one, and none of
        them may reach a caller as anything but a `RegisterRefusedError`: a
        traceback there is a bug report handed to whoever reads the log.
        (0.13.0 delta-pass)
        """
        path = self.register_path(tenant, suite)
        if not _exists(path):
            return Register()
        data = self._inside(path, "register").read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise RegisterRefusedError(
                f"{path} is not UTF-8 at byte {exc.start}: digline writes a "
                "register as UTF-8, so these bytes are not one. It is a committed "
                "record, so it is named rather than repaired — restore it from git"
            ) from None
        if text.startswith("﻿"):
            raise RegisterRefusedError(
                f"{path} line 1 begins with a byte-order mark, which digline never "
                "writes: an editor saved the file. A mark is not a torn write, so "
                "it is not forgiven as one — remove it in a commit of its own"
            )
        # `\n` and nothing else. `str.splitlines()` also breaks at NEL (U+0085)
        # and the Unicode line and paragraph separators, which the writer puts
        # down raw inside a string (`ensure_ascii=False`) — so it cut lines
        # digline itself wrote, and read them back as corrupt. (0.13.0 delta-pass)
        lines = text.split("\n")
        if lines and not lines[-1]:
            lines.pop()
        seen: set[str] = set()
        entries: list[RegisterEntry] = []
        torn = False
        for index, line in enumerate(lines):
            if not line.strip():
                continue
            number = index + 1
            try:
                raw = _parse_register_line(line)
            except _MalformedLine as exc:
                raise RegisterRefusedError(
                    Written.of(exc, *_malformed(path, number), named=False)
                ) from None
            except ValueError:
                if index == len(lines) - 1:
                    torn = True
                    break
                raise RegisterRefusedError(
                    f"{path} is corrupt at line {number}: a register may only "
                    "be incomplete at its last line, which is the one an "
                    "interrupted write leaves. It is a committed record, so it is "
                    "named rather than repaired — restore the line from git"
                ) from None
            if not isinstance(raw, dict):
                raise RegisterRefusedError(
                    f"{path} line {number} is not a register entry"
                )
            document = cast(Mapping[str, object], raw)
            version = document.get("register_version")
            # Exactly the integer: `True == 1` in Python, and a line claiming
            # format `true` is not a line in format 1.
            if type(version) is not int or version != REGISTER_VERSION:
                raise RegisterRefusedError(
                    f"{path} line {number} is register format {repr(version)[:40]} "
                    f"and this digline reads {REGISTER_VERSION}: a register is a "
                    "format, not a document, so nothing migrates it. Upgrade "
                    "digline to read it"
                )
            if line in seen:
                # A union merge of two branches that both carried this line.
                continue
            seen.add(line)
            try:
                entries.append(_entry_from_dict(document))
            except _MalformedLine as exc:
                raise RegisterRefusedError(
                    Written.of(exc, *_malformed(path, number), named=False)
                ) from None
        entries.sort(key=lambda entry: entry.recorded_at)
        return Register(entries=tuple(entries), torn=torn)

    def append_register(self, tenant: str, suite: str, entry: RegisterEntry) -> None:
        """One line after every line already there, flushed and synced.

        Read first, so a register that cannot be read is refused before a byte
        is written. An incomplete last line is refused too: appending after it
        would turn the one damage a reader forgives into the one it refuses. And
        a last line that parses but has lost its newline gets one, so the new
        entry never joins it — the bytes already there stay a prefix of the
        bytes after. (ADR 0021 §5)

        **Containment is established here, unconditionally, and on its own
        line.** It used to be a side effect of a different question: `_inside`
        was reached only inside `if joined:`, where it had been called to read
        the last byte rather than to check anything — and `joined` needs the
        file to already exist. `read_register` above
        returns early on `not path.exists()` for the same reason. Both guards
        therefore hung off `exists()`, which follows a link, so a **dangling**
        symlink at `register/<suite>.jsonl` skipped both and the `O_CREAT` below
        created the file it named, anywhere the user could write.

        The write that creates the register is the ordinary first use of
        `digline register`, so the one write nobody checked was the one
        everybody makes; every later write was checked correctly. That is why
        this survived from the feature's first commit — it is invisible to
        anyone testing an established register.
        """
        path = self.register_path(tenant, suite)
        if self.read_register(tenant, suite).torn:
            raise RegisterRefusedError(
                f"the last line of {path} is incomplete, and a new entry written "
                "after it would leave a corrupt line in the middle of a committed "
                "record. Restore or remove that line in a commit of its own, then "
                "record again"
            )
        self.ensure_layout(tenant)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Checked resolved, and opened by its own name with `O_NOFOLLOW`: a
        # directory above it may be a link (a store kept on another volume),
        # the register itself not, even one that stays in the store, through
        # which a line would land in another of the store's files.
        inside = self._inside(path, "register")
        joined = _exists(inside) and inside.stat().st_size > 0
        if joined:
            joined = not inside.read_bytes().endswith(b"\n")
        line = json.dumps(
            _entry_to_dict(entry),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        try:
            descriptor = os.open(
                path,
                os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
                0o644,
            )
        except OSError as exc:
            if exc.errno == errno.ELOOP:
                raise RegisterRefusedError(
                    f"{path} is a link, where digline keeps the register "
                    "itself: replace it with the file, or remove it. Nothing "
                    "was written"
                ) from None
            raise
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(("\n" if joined else "") + line + "\n")
            handle.flush()
            os.fsync(handle.fileno())

    # -- the journal ---------------------------------------------------------- #

    def journal_dir(self, tenant: str, suite: str) -> Path:
        return joined_inside(
            self.runs_dir(tenant), checked_name(suite, "suite"), PENDING_DIRNAME
        )

    def open_journal(self, header: JournalHeader) -> FileJournal:
        """Begin a leg of this run, and refuse if another process holds it.

        The leg number is the first free one, taken with `O_CREAT|O_EXCL` and
        **never retried**: a second resumer that found leg 2 taken and quietly
        wrote leg 3 would call every case the first one has not finished yet, in
        parallel and at the user's expense. Losing the race is a refusal.
        """
        self.ensure_layout(checked_name(header.tenant, "tenant"))
        directory = self.journal_dir(header.tenant, header.suite)
        directory.mkdir(parents=True, exist_ok=True)
        key = checked_name(journal_key(header), "run")
        legs = [leg for leg, _ in self._legs(directory, key)]
        stamped = replace(header, leg=max(legs, default=0) + 1)
        return FileJournal(
            joined_inside(directory, f"{key}.{stamped.leg}.jsonl"), stamped
        )

    def pending(self, tenant: str, suite: str) -> tuple[Pending, ...]:
        """Every run of this suite that was started and never written.

        Ordered by key, which is chronological because the key begins with the
        slugged `created_at` of the run that started it.
        """
        directory = self.journal_dir(tenant, suite)
        grouped: dict[str, list[tuple[int, Path]]] = {}
        foreign: list[Pending] = []
        for path in _listed(directory, "*.jsonl"):
            match = _LEG_RE.fullmatch(path.stem)
            if match is None:
                # Named, never deleted: this directory is digline's, but a file
                # in it holds somebody's paid work until proven otherwise.
                foreign.append(
                    Pending(
                        key=path.name,
                        refusal=(
                            f"{path.name} is not a journal leg: a leg is named "
                            "<run key>.<leg>.jsonl"
                        ),
                    )
                )
                continue
            grouped.setdefault(match["key"], []).append((int(match["leg"]), path))
        found = [
            self._read_journal(tenant, suite, key, sorted(legs))
            for key, legs in sorted(grouped.items())
        ]
        return tuple(sorted([*found, *foreign], key=lambda item: item.key))

    def drop_pending(self, tenant: str, suite: str, key: str) -> None:
        """Remove every leg of one journal. See the protocol for when."""
        directory = self.journal_dir(tenant, suite)
        for _, path in self._legs(directory, key):
            self._inside(path, "journal").unlink(missing_ok=True)
        with suppress(OSError):
            directory.rmdir()

    def _legs(self, directory: Path, key: str) -> list[tuple[int, Path]]:
        legs: list[tuple[int, Path]] = []
        for path in _listed(directory, f"{glob.escape(key)}.*.jsonl"):
            match = _LEG_RE.fullmatch(path.stem)
            if match is not None and match["key"] == key:
                legs.append((int(match["leg"]), path))
        return sorted(legs)

    def _read_journal(
        self, tenant: str, suite: str, key: str, legs: Sequence[tuple[int, Path]]
    ) -> Pending:
        """One run's legs, in order, folded into what a resume needs.

        A journal that cannot be read is **returned rather than raised**: the
        caller is surveying, and a survey names what it could not use instead of
        stopping at it — `Listing`'s rule, for the same reason.
        """
        header: JournalHeader | None = None
        newest: JournalHeader | None = None
        done: dict[str, CaseResult] = {}
        causes: dict[str, str] = {}
        # The line of no call, so the fold's completeness is the legs': a leg
        # written before 21 carries no marker and makes it *not recorded*,
        # unless a leg already said a call was missed. (#563)
        spent = NO_CALLS
        # The judges' bill over the same records, and every call's time, of the
        # last record per case. (ADR 0085 §3, ADR 0088 §5)
        judged = NO_CALLS
        target_ms: dict[str, tuple[float | None, ...]] = {}
        judge_ms: dict[str, tuple[float | None, ...] | None] = {}
        walls: list[float | None] = []
        resumed_at: list[str] = []
        timed: dict[str, tuple[Mapping[str, float], ...]] = {}
        observed_target = SystemConfig()
        observed_judge = SystemConfig()

        started: str | None = None

        def refused(reason: str) -> Pending:
            return Pending(key=key, created_at=started, refusal=reason, legs=len(legs))

        for leg, path in legs:
            try:
                lines = (
                    self._inside(path, "journal")
                    .read_text(encoding="utf-8")
                    .splitlines()
                )
            except (OSError, ValueError) as exc:
                return refused(f"leg {leg} of {key} cannot be read: {exc}")
            for index, line in enumerate(lines):
                try:
                    loaded: object = json.loads(line)
                except (ValueError, TypeError):
                    if index == len(lines) - 1:
                        # The line the kill interrupted. Every leg of a resumed
                        # run ended in one, so this is expected at the end of
                        # any of them — and only there. (ADR 0017 §3)
                        break
                    return refused(
                        f"leg {leg} of {key} is corrupt at line {index + 1}: a "
                        "journal may only be truncated at its last line, which "
                        "is the one a kill interrupted"
                    )
                # Each refused in the words of a malformed leg, never left to
                # raise: a record that is not an object, and a leg that does
                # not begin with its header, before which nothing it records
                # has a leg to belong to.
                if not isinstance(loaded, dict):
                    return refused(
                        f"leg {leg} of {key} is malformed at line {index + 1}: "
                        "a record is a JSON object"
                    )
                raw = cast(Mapping[str, object], loaded)
                kind = raw.get("kind")
                if index == 0 and kind != "header":
                    return refused(
                        f"leg {leg} of {key} is malformed at line 1: a leg "
                        "begins with its header"
                    )
                try:
                    if kind == "header":
                        parsed = _header_from_dict(raw)
                        # Before the format is asked about: every format has
                        # recorded it, under this name and in this form.
                        if started is None:
                            started = parsed.created_at
                        if parsed.journal_version != JOURNAL_VERSION:
                            # In the direction the format differs: a newer
                            # digline cannot finish an older journal, so
                            # *upgrade* is the advice for a newer one alone.
                            # `!r`, because the header is a file's word.
                            finish = (
                                "Upgrade digline to finish this run"
                                if parsed.journal_version > JOURNAL_VERSION
                                else "Finish this run with digline "
                                f"{parsed.digline_version!r}, which wrote it"
                            )
                            return refused(
                                f"{key} was written in journal format "
                                f"{parsed.journal_version} and this digline "
                                f"reads {JOURNAL_VERSION}: a journal is a work "
                                "file, not a document, so nothing migrates it. "
                                f"{finish}, or start it again"
                            )
                        # The newest leg's process, read past every leg: the
                        # one that may still be running. (#478)
                        newest = parsed
                        walls.append(None)
                        if header is not None:
                            resumed_at.append(parsed.started_at)
                        if header is None:
                            header = parsed
                        elif parsed.differences(header):
                            return refused(
                                f"leg {leg} of {key} disagrees with leg 1 on "
                                f"{', '.join(parsed.differences(header))}"
                            )
                    elif kind == "observed":
                        observed_target = config_of_both_legs(
                            observed_target,
                            config_from_dict(
                                cast(
                                    Mapping[str, object], raw.get("target_config") or {}
                                ),
                                "target_config",
                            ),
                        )
                        observed_judge = config_from_dict(
                            cast(Mapping[str, object], raw.get("judge_config") or {}),
                            "judge_config",
                        )
                    elif kind == "case":
                        result = case_from_dict(
                            cast(Mapping[str, object], raw["case"]), redacted=False
                        )
                        # Last record wins: a case appears twice only when it was
                        # retried, and the file is append-only.
                        done[result.case_id] = result
                        causes[result.case_id] = str(raw.get("cause") or "")
                        # Last record wins, as `done` does. (ADR 0077 §3)
                        timed[result.case_id] = _journalled_timings(
                            raw.get("timings", [])
                        )
                        # And **every** record counts towards the bill, not the
                        # last one per case: `done` keeps one outcome because a
                        # case has one, while a case that was paid for twice
                        # cost twice. Mandatory at journal format 2 — a `case`
                        # line without it is malformed and the leg is refused,
                        # rather than resumed with a leg's money missing.
                        spent = spent + totals_from_dict(
                            raw["usage"], "journal 'usage'"
                        )
                        # Mandatory at format 5, for `usage`'s reason.
                        judged = judged + totals_from_dict(
                            raw["judge_usage"], "journal 'judge_usage'"
                        )
                        target_ms[result.case_id] = _journalled_times(
                            raw["target_ms"], "target_ms"
                        )
                        judge_ms[result.case_id] = (
                            _journalled_times(raw["judge_ms"], "judge_ms")
                            if "judge_ms" in raw
                            else None
                        )
                    elif kind == "ended":
                        # Absent from a leg that was killed: its time is not
                        # recorded, and the run's is then *at least*.
                        walls[-1] = declared_number(raw, "wall_ms", "journal 'ended'")
                    else:
                        # The place, never the word: what the file holds
                        # stays out of the refusal. (#350)
                        return refused(
                            f"leg {leg} of {key} holds a record at line "
                            f"{index + 1} whose 'kind' this digline does not "
                            "know"
                        )
                except (KeyError, ValueError, TypeError) as exc:
                    return refused(
                        f"leg {leg} of {key} is malformed at line {index + 1}: {exc}"
                    )
        if header is None:
            return refused(f"{key} has no header: the first line of leg 1 is one")
        errored = frozenset(
            case_id
            for case_id, result in done.items()
            if any(verdict.status == "error" for verdict in result.verdicts)
        )
        return Pending(
            key=key,
            header=header,
            created_at=started,
            legs=len(legs),
            spent=spent,
            done=done,
            timed=timed,
            earlier=EarlierLegs(
                judge=judged,
                target_ms=target_ms,
                judge_ms=judge_ms,
                walls=tuple(walls),
            ),
            resumed_at=tuple(resumed_at),
            series=newest.series if newest is not None else None,
            metadata=newest.metadata if newest is not None else {},
            errored=errored,
            causes={
                case_id: cast(Cause, causes.get(case_id, "")) for case_id in errored
            },
            observed_target=observed_target,
            observed_judge=observed_judge,
            pid=newest.pid if newest is not None else None,
            host=newest.host if newest is not None else "",
            finished=_exists(
                self.run_path(RunRef(tenant=tenant, suite=suite, key=key))
            ),
        )


def _journalled_times(raw: object, name: str) -> tuple[float | None, ...]:
    """A case record's `target_ms` or `judge_ms`: one entry per call, a finite,
    non-negative number, or `null` for a time that was not one. (ADR 0088 §3)"""
    if not isinstance(raw, list):
        raise ValueError(f"'{name}' is not a list")
    read: list[float | None] = []
    for value in cast("list[object]", raw):
        if value is None:
            read.append(None)
        elif (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not math.isfinite(value)
            or value < 0
        ):
            raise ValueError(f"an entry of '{name}' is not a non-negative number")
        else:
            read.append(float(value))
    return tuple(read)


def _journalled_timings(raw: object) -> tuple[Mapping[str, float], ...]:
    """A case record's `timings`: a list of objects from a name to a finite,
    non-negative number. Anything else is a malformed record, and the leg is
    refused rather than resumed with a summary that is not the run's.
    (ADR 0077 §3)"""
    if not isinstance(raw, list):
        raise ValueError("'timings' is not a list")
    read: list[Mapping[str, float]] = []
    for entry in cast("list[object]", raw):
        if not isinstance(entry, Mapping):
            raise ValueError("an entry of 'timings' is not an object")
        timings: dict[str, float] = {}
        for name, value in cast("Mapping[object, object]", entry).items():
            if (
                not isinstance(name, str)
                or isinstance(value, bool)
                or not isinstance(value, int | float)
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError("a timing is not a name and a non-negative number")
            timings[name] = float(value)
        read.append(timings)
    return tuple(read)


_OUTCOME_FIELDS = (
    "regressed",
    "improved",
    "unchanged",
    "new",
    "missing",
    "errored",
    "unjudged",
    "suspended",
    "within_noise",
    "on_the_line",
)
_OUTCOME_FLAGS = (
    "worse",
    "canary_moved",
    "config_changed",
    "artifacts_changed",
    "target_config_changed",
    "judge_config_changed",
    "rejudged",
)


def _entry_to_dict(entry: RegisterEntry) -> dict[str, object]:
    """The register's line: ADR 0021 §3's shape, and nothing else it could hold."""
    outcome = entry.outcome
    return {
        "register_version": REGISTER_VERSION,
        "recorded_at": entry.recorded_at,
        "digline_version": entry.digline_version,
        "disposition": entry.disposition,
        "run": {
            "key": entry.run_key,
            "created_at": entry.run_created_at,
            "config_hash": entry.run_config_hash,
            "environment": entry.run_environment,
            "digline_version": entry.run_digline_version,
            "rejudged": entry.run_rejudged,
        },
        "baseline": {
            "key": entry.baseline_key,
            "config_hash": entry.baseline_config_hash,
            # Null where it was not recorded, never a date filled in from git.
            "promoted_at": entry.baseline_promoted_at or None,
        },
        "outcome": {
            **{name: int(getattr(outcome, name)) for name in _OUTCOME_FIELDS},
            **{name: bool(getattr(outcome, name)) for name in _OUTCOME_FLAGS},
            # Absent where it is not declared, never written as `false`: the
            # absence is what a line from before ADR 0049 already says, and
            # the reader below reads it back as `None`. (ADR 0049 §4)
            **(
                {}
                if outcome.nothing_judged is None
                else {"nothing_judged": outcome.nothing_judged}
            ),
            # The same rule, for the count #642 added.
            **({} if outcome.unpaired is None else {"unpaired": outcome.unpaired}),
            # And for the word 1.6 added, under `REGISTER_VERSION` 1: a reader
            # of format 1 misses it and does not misread it. (ADR 0012 §3, as
            # amended 2026-12-07)
            **(
                {}
                if outcome.not_compared is None
                else {"not_compared": outcome.not_compared}
            ),
            # And for the two counts of a judge that contradicted a person,
            # the one cause of an exit 1 a line did not carry.
            **(
                {}
                if outcome.reviewed_passed_no is None
                else {"reviewed_passed_no": outcome.reviewed_passed_no}
            ),
            **(
                {}
                if outcome.reviewed_failed_yes is None
                else {"reviewed_failed_yes": outcome.reviewed_failed_yes}
            ),
        },
        "exit_code": entry.exit_code,
    }


class _MalformedLine(Exception):
    """A register line that parses into something no writer produces.

    **Deliberately not a `ValueError`.** `read_register` forgives a `ValueError`
    on the last line as a torn write, and nothing raised as this is a tear: an
    `Infinity` on the last line is a hostile line, not an interrupted one.
    """


#: Wider than any count or exit code a register holds, and far short of the
#: thousands of digits Python refuses to convert — which it refuses with a
#: `ValueError`, so a line carrying them read as torn. (0.13.0 delta-pass)
_MAX_DIGITS = 18


def _refuse_constant(name: str) -> object:
    raise _MalformedLine(f"{name} is not a value a register line can hold")


def _bounded_int(digits: str) -> int:
    length = len(digits.lstrip("-"))
    if length > _MAX_DIGITS:
        raise _MalformedLine(
            f"it holds an integer of {length} digits, which is no count"
        )
    return int(digits)


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Last-wins is `json.loads`'s default, and it let one line say both
    `accepted` and `rejected` and be read as whichever came second."""
    found: dict[str, object] = {}
    for key, value in pairs:
        if key in found:
            raise _MalformedLine(f"it has a duplicate key {key[:40]!r}")
        found[key] = value
    return found


def _parse_register_line(line: str) -> object:
    """`json.loads`, held to what a writer produces.

    A `ValueError` still means the line does not parse — which is what a torn
    tail is. Everything a hostile line can do *besides* not parsing raises
    `_MalformedLine` instead, including the `RecursionError` deep nesting drives
    the decoder into.
    """
    try:
        return json.loads(
            line,
            parse_constant=_refuse_constant,
            parse_int=_bounded_int,
            object_pairs_hook=_no_duplicate_keys,
        )
    except RecursionError:
        raise _MalformedLine("it is nested deeper than any register line") from None


def _malformed(path: Path, number: int) -> tuple[str, str]:
    """Digline's words before and after the reason a line is malformed."""
    return (
        f"{path} line {number} is malformed: ",
        ". It is a committed record, so it is named rather than repaired — "
        "restore the line from git",
    )


_MISSING = object()


def _kind(value: object) -> str:
    """What a field held, in JSON's words, and never the value itself: a refusal
    is printed, and the value is text a stranger wrote."""
    if value is _MISSING:
        return "nothing"
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, int):
        return "a whole number"
    if isinstance(value, float):
        return "a decimal number"
    if isinstance(value, str):
        return "a string"
    if isinstance(value, list):
        return "a list"
    return "an object"


def _where(section: str, key: str) -> str:
    return f"{section}.{key}" if section else key


def _section(raw: Mapping[str, object], name: str) -> Mapping[str, object]:
    found = raw.get(name, _MISSING)
    if not isinstance(found, dict):
        raise _MalformedLine(f"{name} must be an object, got {_kind(found)}")
    return cast(Mapping[str, object], found)


def _text(
    fields: Mapping[str, object], key: str, section: str = "", *, optional: bool = False
) -> str:
    value = fields.get(key, _MISSING)
    if optional and (value is _MISSING or value is None):
        return ""
    if not isinstance(value, str):
        raise _MalformedLine(
            f"{_where(section, key)} must be a string, got {_kind(value)}"
        )
    return value


def _flag(fields: Mapping[str, object], key: str, section: str) -> bool:
    value = fields.get(key, _MISSING)
    if not isinstance(value, bool):
        raise _MalformedLine(
            f"{_where(section, key)} must be true or false, got {_kind(value)}"
        )
    return value


def _declared_flag(fields: Mapping[str, object], key: str, section: str) -> bool | None:
    """A flag a line may not carry: `None` where it is absent, *not declared*.

    **Never `False` for an absent key.** A line written before the flag existed
    does not say the fact was false; it says the digline that wrote it did not
    record it, and nothing is inferred from that. Present, it is held to the
    type like every other flag. (ADR 0049 §4, ADR 0014's rule within one
    version)
    """
    if key not in fields:
        return None
    return _flag(fields, key, section)


def _declared_whole(fields: Mapping[str, object], key: str, section: str) -> int | None:
    """A count a line may not carry: `None` where it is absent, *not declared*,
    on `_declared_flag`'s rule. Never `0` for an absent key. (#642)"""
    if key not in fields:
        return None
    return _whole(fields, key, section)


def _whole(fields: Mapping[str, object], key: str, section: str = "") -> int:
    value = fields.get(key, _MISSING)
    # `bool` is an `int` in Python, and `true` is not a count.
    if isinstance(value, bool) or not isinstance(value, int):
        raise _MalformedLine(
            f"{_where(section, key)} must be a whole number, got {_kind(value)}"
        )
    return value


def _entry_from_dict(raw: Mapping[str, object]) -> RegisterEntry:
    """A line held to the types `_entry_to_dict` writes: refused, never coerced.

    `bool("false")` is `True` and `int(2.9)` is `2`, so a reader that converts
    reads a different record than the bytes hold — which is the one thing a
    committed record must never do, and what ADR 0021 §5 already said: a line
    this digline cannot read is refused by name. (0.13.0 delta-pass)
    """
    run = _section(raw, "run")
    baseline = _section(raw, "baseline")
    outcome = _section(raw, "outcome")
    disposition = raw.get("disposition", _MISSING)
    if disposition not in DISPOSITIONS:
        # A string is named as one and not quoted: the refusal is printed, and
        # the value is text a stranger wrote.
        got = "another string" if isinstance(disposition, str) else _kind(disposition)
        raise _MalformedLine(
            f"disposition must be one of {', '.join(DISPOSITIONS)}, got {got}"
        )
    return RegisterEntry(
        recorded_at=_text(raw, "recorded_at"),
        digline_version=_text(raw, "digline_version", optional=True),
        disposition=disposition,
        run_key=_text(run, "key", "run"),
        run_created_at=_text(run, "created_at", "run"),
        run_config_hash=_text(run, "config_hash", "run"),
        run_environment=_text(run, "environment", "run"),
        run_digline_version=_text(run, "digline_version", "run", optional=True),
        run_rejudged=_flag(run, "rejudged", "run"),
        baseline_key=_text(baseline, "key", "baseline"),
        baseline_config_hash=_text(baseline, "config_hash", "baseline"),
        baseline_promoted_at=_text(baseline, "promoted_at", "baseline", optional=True),
        outcome=RecordedOutcome(
            **{name: _whole(outcome, name, "outcome") for name in _OUTCOME_FIELDS},
            **{name: _flag(outcome, name, "outcome") for name in _OUTCOME_FLAGS},
            nothing_judged=_declared_flag(outcome, "nothing_judged", "outcome"),
            unpaired=_declared_whole(outcome, "unpaired", "outcome"),
            not_compared=_declared_whole(outcome, "not_compared", "outcome"),
            reviewed_passed_no=_declared_whole(
                outcome, "reviewed_passed_no", "outcome"
            ),
            reviewed_failed_yes=_declared_whole(
                outcome, "reviewed_failed_yes", "outcome"
            ),
        ),
        exit_code=_whole(raw, "exit_code"),
    )


#: Where journals live: a dot-directory under the suite's runs, so the generated
#: `.gitignore` already covers it (`*/runs/` ignores the directory and
#: everything beneath it) and every `*.json` listing in this module steps over it.
#: A journal is not a document: nothing lists it, compares it, migrates it or
#: renders it. (ADR 0017 §2)
PENDING_DIRNAME = ".pending"

_LEG_RE = re.compile(r"\A(?P<key>.+)\.(?P<leg>[0-9]+)\Z")


def journal_key(header: JournalHeader) -> str:
    """The key a journal — and therefore the run it becomes — is named after.

    `key_of` again, over the header instead of the run — the same rule
    `write_run` is held to — and that is the point: a resumed run keeps the
    original `created_at` (ADR 0017 §8), so it is written to exactly the file
    the killed run was always going to write.
    """
    return key_of(header.created_at, header.config_hash)


def _header_to_dict(header: JournalHeader) -> dict[str, object]:
    return {
        "kind": "header",
        "journal_version": header.journal_version,
        "leg": header.leg,
        "tenant": header.tenant,
        "environment": header.environment,
        "suite": header.suite,
        "config_hash": header.config_hash,
        "cases_digest": header.cases_digest,
        "created_at": header.created_at,
        "started_at": header.started_at,
        "digline_version": header.digline_version,
        "record_responses": header.record_responses,
        "git_commit": header.git_commit,
        "artifacts": dict(sorted(header.artifacts.items())),
        "pinned": sorted(header.pinned),
        "target_config": config_to_dict(header.target_config),
        "judge_config": config_to_dict(header.judge_config),
        "pid": header.pid,
        "host": header.host,
        # Absent for a run of the suite. A reader at journal format 3 that
        # ignored it would resume a partial measurement as a whole one, which
        # is why the format moved. (ADR 0076 §4, ADR 0080 §5)
        **(
            {
                "partial": {
                    **partial_to_dict(header.partial),
                    "min_agreement": header.partial_min_agreement,
                }
            }
            if header.partial is not None
            else {}
        ),
        # Absent for a run in no series, which at format 5 is a fact and no
        # longer *not recorded*. (ADR 0085 §3)
        **({} if header.series is None else {"series": header.series}),
        # Written as the run document writes it, so a resumed run carries what
        # the run would have carried.
        **({} if not header.metadata else {"metadata": canonical(header.metadata)}),
    }


def _ensure_file(path: Path, text: str) -> None:
    """`text` at `path` where nothing stands there, and nothing where a file
    does. Created exclusively, `O_CREAT | O_EXCL`, which fails on any entry at
    the name, a link included, dangling or not, and never follows one: an
    entry that is a link is refused by name, the file it names left as it is,
    rather than read as *the user has one*.

    Not through `write_whole`, which would put the file in place by a hard
    link where it must not write over one, and a store on a filesystem with
    none must still be laid out. The file is a few lines, written once."""
    if path.is_symlink():
        raise PathRefusedError(
            f"{path} is a link, where digline keeps a file of its own: replace "
            "it with the file, or remove it. Nothing was written"
        )
    if path.exists():
        return
    try:
        descriptor = os.open(
            path,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o666,
        )
    except FileExistsError:
        if path.is_symlink():
            raise PathRefusedError(
                f"{path} is a link, where digline keeps a file of its own: "
                "replace it with the file, or remove it. Nothing was written"
            ) from None
        # Made by another process between the two looks: theirs stands.
        return
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)


def _header_from_dict(raw: Mapping[str, object]) -> JournalHeader:
    commit = raw.get("git_commit")
    # The two times become the resumed run's `created_at` and `resumed_at`:
    # held to the form digline writes here, where the journal is read, so a
    # leg that holds anything else is refused as malformed and never reaches
    # a run. Named and not quoted: the value is the file's.
    for name in ("created_at", "started_at"):
        if not has_the_form_of_a_time(str(raw[name])):
            raise ValueError(f"its header's {name} is not a time")
    return JournalHeader(
        tenant=str(raw["tenant"]),
        environment=str(raw["environment"]),
        suite=str(raw["suite"]),
        config_hash=str(raw["config_hash"]),
        cases_digest=str(raw["cases_digest"]),
        created_at=str(raw["created_at"]),
        started_at=str(raw["started_at"]),
        digline_version=str(raw["digline_version"]),
        # Declared, not converted: `bool("false")` is true, and a resumed run
        # would have recorded answers the run it continues did not. (#379)
        record_responses=declared_boolean(raw, "record_responses", "journal header"),
        git_commit=None if commit is None else str(commit),
        pinned=tuple(
            sorted(
                str(path) for path in cast("Sequence[object]", raw.get("pinned") or ())
            )
        ),
        artifacts={
            str(path): str(sha)
            for path, sha in cast(
                Mapping[str, object], raw.get("artifacts") or {}
            ).items()
        },
        target_config=config_from_dict(
            cast(Mapping[str, object], raw.get("target_config") or {}), "target_config"
        ),
        judge_config=config_from_dict(
            cast(Mapping[str, object], raw.get("judge_config") or {}), "judge_config"
        ),
        # Declared, not converted: `int()` read "3" and 3.9 as format 3. (#350)
        journal_version=declared_integer(raw, "journal_version"),
        leg=declared_integer(raw, "leg"),
        # Read when present and of its kind, and absent otherwise: a journal an
        # older digline wrote records neither, and is still finished. (#478)
        pid=_recorded_pid(raw.get("pid")),
        host=host if isinstance(host := raw.get("host"), str) else "",
        partial=(
            None
            if "partial" not in raw
            else partial_from_dict(raw["partial"], "journal header")
        ),
        partial_min_agreement=_journalled_agreement(raw.get("partial")),
        series=_journalled_series(raw),
        metadata=_journalled_metadata(raw),
    )


def _journalled_metadata(raw: Mapping[str, object]) -> dict[str, object]:
    found = raw.get("metadata", {})
    if not isinstance(found, dict):
        raise ValueError("journal header: 'metadata' is not an object")
    return dict(cast("Mapping[str, object]", found))


def _journalled_series(raw: Mapping[str, object]) -> str | None:
    if "series" not in raw:
        return None
    found = raw["series"]
    if not isinstance(found, str) or not found:
        raise ValueError("journal header: 'series' is not a name")
    return found


def _journalled_agreement(raw: object) -> str | None:
    """The `min_agreement` a partial measurement's header recorded, as given,
    or `None`: a string or nothing, never coerced. (ADR 0076 §4)"""
    if not isinstance(raw, Mapping):
        return None
    given = cast("Mapping[str, object]", raw).get("min_agreement")
    if given is None:
        return None
    if not isinstance(given, str):
        raise ValueError("journal header: 'partial.min_agreement' is not a string")
    return given


def _recorded_pid(value: object) -> int | None:
    """A header's `pid`, or `None` for one that records none or not an integer:
    `True` is an `int` to Python and is not a process. (#478)"""
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _line(payload: Mapping[str, object]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n"


class FileJournal:
    """One leg of a run, appended to as the run goes.

    Opened with `O_CREAT|O_EXCL`, which is the entire concurrency story: a
    second process resuming the same run finds the leg taken and is refused by
    name. No lock file — the process this exists for is one that was killed, and
    a lock it could not release would block the rescue. (ADR 0017 §5)
    """

    def __init__(self, path: Path, header: JournalHeader) -> None:
        self._path = path
        self._header = header
        try:
            descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError as exc:
            raise JournalBusyError(
                f"leg {header.leg} of run {journal_key(header)} is already being "
                f"written at {path}: another digline is resuming this run. Wait "
                "for it, or look at what it is doing before starting a second "
                "one — two processes resuming one run would both call the cases "
                "neither has finished"
            ) from exc
        self._handle = os.fdopen(descriptor, "w", encoding="utf-8")
        # Distinct from `SystemConfig()`, which is a legitimate observation:
        # *nothing observed yet* must not compare equal to *observed nothing*,
        # or the first case of a run that declares no configuration would write
        # an observation record saying so.
        self._seen: tuple[SystemConfig, SystemConfig] | None = None
        self._write(_header_to_dict(header))

    @property
    def key(self) -> str:
        return journal_key(self._header)

    @property
    def leg(self) -> int:
        return self._header.leg

    @property
    def path(self) -> Path:
        return self._path

    def _write(self, payload: Mapping[str, object]) -> None:
        """One record, on disk before this returns.

        `flush` would survive a kill; `fsync` is here because the incident that
        produced this feature was memory pressure on a whole machine, and the
        syscall costs microseconds against a case that cost a network call. The
        one thing this file may not do is be fast and empty. (ADR 0017 §3)
        """
        self._handle.write(_line(payload))
        self._handle.flush()
        os.fsync(self._handle.fileno())

    def append(self, progress: CaseProgress) -> None:
        observed = (progress.observed_target, progress.observed_judge)
        if observed != self._seen:
            # Written when it changes, which in an uninterrupted run means once:
            # after the first case that revealed an identity. It is what a
            # resume seeds the target from, so an alias that rolls across the
            # seam raises instead of being averaged. (ADR 0017 §7)
            self._seen = observed
            self._write(
                {
                    "kind": "observed",
                    "target_config": config_to_dict(progress.observed_target),
                    "judge_config": config_to_dict(progress.observed_judge),
                }
            )
        self._write(
            {
                "kind": "case",
                "cause": progress.cause,
                "case": case_to_dict(progress.result, redacted=False),
                # What this case's calls consumed, written whatever the suite
                # records. It is the journal's own fact about work already paid
                # for, not a recording of the answer: a resume that could not
                # add up the legs it did not run would write a document whose
                # bill omits them, and omit them in silence. (ADR 0025 §11)
                "usage": totals_to_dict(progress.usage),
                # And the declared timings of its answers, whatever the suite
                # records, for the bill's reason: a resumed run summarises
                # every leg. Absent where none was reported. (ADR 0077 §3)
                **(
                    {"timings": [dict(sorted(t.items())) for t in progress.timings]}
                    if progress.timings
                    else {}
                ),
                # The judges' bill and each call's time, for the same reason.
                # `judge_ms` is absent where a judge kept no time, and a `null`
                # in either is a time that was not one. (ADR 0085 §3, ADR 0088)
                "judge_usage": totals_to_dict(progress.judge_usage),
                "target_ms": list(progress.target_ms),
                **(
                    {}
                    if progress.judge_ms is None
                    else {"judge_ms": list(progress.judge_ms)}
                ),
            }
        )

    def leg_ended(self, wall_ms: float) -> None:
        """This leg's time, for a leg that ends and leaves the run unwritten.
        A process killed outright writes none. (ADR 0088 §2)"""
        # Never after `complete()`: a write would bring the journal back, and
        # a handle `complete()` closed takes no write, though its leg may
        # still be on disk where removing it failed.
        if not self._handle.closed and self.path.exists():
            self._write({"kind": "ended", "wall_ms": wall_ms})

    def complete(self) -> None:
        """The run is written; every leg goes."""
        self._handle.close()
        directory = self._path.parent
        # `glob`, not `_listed`, and on purpose: the run file is already
        # written, so a refusal here would report a finished run as failed.
        # A leg this cannot see stays on disk, and `pending` names it as
        # finished and removes it once the directory can be read. (#365)
        for leg in sorted(directory.glob(f"{glob.escape(self.key)}.*.jsonl")):
            leg.unlink(missing_ok=True)
        # Only when nothing else is pending: another run of the same suite may
        # be journalling right now.
        with suppress(OSError):
            directory.rmdir()


def _held_in(store: Path, path: Path) -> None:
    """`path`, resolved, inside the store, or a refusal by name: the rule
    `FileResultStore._inside` holds the readers to, for a directory the
    recordings writer is about to write in. Both sides are resolved, so a
    `.digline` that is itself a link, a store on another volume, stays
    legitimate."""
    resolved = path.resolve()
    if not resolved.is_relative_to(store.resolve()):
        raise PathRefusedError(
            f"the recordings directory {path.name} resolves to {resolved}, which "
            f"is outside {store}: a recording is written inside the store, never "
            "through a link out of it"
        )


class RecordingWriter:
    """Files recordings under `.digline/<tenant>/recordings/<process>/`, where
    `<tenant>` is the recording's `source_tenant`. (ADR 0058 §4, §5)

    **The process's subdirectory is chosen at the first write**, not when the
    writer is built, and chosen again whenever the process id has changed since:
    a process forked after the writer was built writes into a subdirectory of
    its own, never into its parent's. It is named `p<pid>-<8 hex>`, and the
    random half keeps apart two processes that were given the same id at
    different times.

    **The layout is made before the first recording of a tenant**, with
    `ensure_layout`, as a run's is: the generated `.gitignore` keeps
    `*/recordings/` out of git, and without it a repository whose `.digline/`
    was never laid out would offer the recordings to `git add`.

    **Each recording is `<n>.json`**, `n` counting from 1 inside its
    subdirectory, six digits wide so that a listing sorts in the order written.
    It is written to a temporary file and linked into place with `os.link`,
    which is atomic and fails rather than replace: a reader never sees half a
    recording, and a name already taken is refused, never overwritten. The same
    rule as a journal leg's `O_CREAT|O_EXCL`, for a file that must be whole
    before anybody sees it.

    **A recording is never `fsync`ed.** It is durable at the operating
    system's pace, and a crash of the machine may lose the last recordings
    written before it. A recording is a sample, not a ledger: losing one to a
    crash is accepted, and holding every call while the disk syncs is not.
    Measured on a CI Linux runner on 2026-11-03, writing one recording with
    its `fsync` took 21 to 117 ms, where the layout and the link together took
    under 1 ms. Only the recording's own file is concerned: the
    temporary file and `os.link` stay, so a reader still never sees half of
    one. (ADR 0058 §10)

    One writer may be shared by threads: choosing a subdirectory and a number
    happens under a lock.
    """

    def __init__(self, store: FileResultStore) -> None:
        self._store = store
        self._lock = threading.Lock()
        #: Per tenant: the process id it was chosen in, the subdirectory, and
        #: the last number used there.
        self._places: dict[str, tuple[int, Path, int]] = {}

    def place(self, tenant: str) -> Path:
        """This process's subdirectory for `tenant`, chosen now if it was not:
        where its recordings and its counts go."""
        with self._lock:
            return self._choose(checked_name(tenant, "tenant"))[1]

    def _next_path(self, tenant: str) -> Path:
        with self._lock:
            place = self._choose(tenant)
            number = place[2] + 1
            self._places[tenant] = (place[0], place[1], number)
            return place[1] / f"{number:06d}.json"

    def _choose(self, tenant: str) -> tuple[int, Path, int]:
        """The place for `tenant` in this process; the caller holds the lock."""
        pid = os.getpid()
        place = self._places.get(tenant)
        if place is None or place[0] != pid:
            # Before the first recording lands: the generated `.gitignore` is
            # what keeps `*/recordings/` out of git, and a recording is
            # payload. `run` lays it out the same way.
            self._store.ensure_layout(tenant)
            # Held inside the store before anything is created, and again once
            # it is: a `recordings` or tenant directory that is a link out of
            # the store, which a clone can carry, would otherwise take the
            # application's prompts and answers wherever it points. The
            # readers have refused such a link since 0.7.2; the writer is held
            # to the same rule.
            recordings = self._store.recordings_dir(tenant)
            _held_in(self._store.root, recordings)
            directory = recordings / f"p{pid}-{secrets.token_hex(4)}"
            directory.mkdir(parents=True, exist_ok=False)
            _held_in(self._store.root, directory)
            place = (pid, directory, 0)
            self._places[tenant] = place
        return place

    def write(self, recording: Recording) -> Path:
        """Write one recording where it belongs, and say where."""
        payload = (
            json.dumps(
                recording_to_dict(recording),
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )
            + "\n"
        )
        path = self._next_path(checked_name(recording.source_tenant, "tenant"))
        try:
            # Closed, which flushes it, and never `fsync`ed: see the class.
            write_whole(path, payload, mode=0o600, over=False)
        except FileExistsError:
            raise RecordingRefusedError(
                f"{path} already exists: a recording is never written over another"
            ) from None
        return path
