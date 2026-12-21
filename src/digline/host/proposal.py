"""The file `digline suggest` writes, read back for a person to look at.
(ADR 0063, the read-only view ruled 2026-11-09)

`digline view` shows a suite's proposal, and `digline where` names it in the
state `no_suite_yet`: both find it here and read it here. Nothing here loads the
proposal as a suite: `load_suite` refuses the file by its name (ADR 0063 §3),
and a proposal would not build one anyway, its judge being a placeholder.

**Two acts under `view --allow-run`** (ADR 0081 §8, §9): `change_numbers` writes
the numbers of a check the file already holds, and the digest line above it,
and nothing else; `proposed_suite` asks some of its checks of a partial
measurement's cases, with the suite's target and judge.

**Where it is looked for**, by `suggest`'s own rule, and nowhere else:

- for a suite that exists, beside its file, where `suggest_for` writes it;
- for a suite that does not exist yet, in the store's root and in the
  directory the process runs in, where `suggest_new` writes it when run from
  there. The tree is not walked: a walk is a read with no bound, and could
  cross into another perimeter. A proposal elsewhere is not found, and the
  page says where it looked.

**How it is read.** The values by `read_toml`, the reader a suite file is read
with. What `tomllib` drops, the comments, carries what the file says of each
value: why a check is there, which value is a placeholder, which one the
assistant wrote and no run measured, the counterexample and the calibration
skeleton. Those are read from the text, line by line, in the form `suggest`
writes them (`_check`, `_placeholder`, `_toml` in `host/suggest.py`). A line
the reader cannot place, as after an edit by hand, is kept in `unread` and
shown as it stands, never guessed at.

**What it never adds.** Under `repository = "public"` the file holds no
recorded text, and what is read back is the file's text alone: no recording
is read here.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from types import ModuleType
from typing import Any, Literal, cast

from digline.core import HasConfig
from digline.core.refused import RefusedError, Written
from digline.core.run import ProposalMeasured
from digline.core.suggest import DIGEST_CHARS, Proposed, check_name, params_digest
from digline.host.errors import UsageError
from digline.host.toml_suite import (
    AGGREGATES,
    PROPOSAL,
    SuiteJudge,
    check_of,
    judges_in,
    toml_of,
)
from digline.run import Suite
from digline.store.atomic import write_whole

__all__ = [
    "MODEL_TO_CHOOSE",
    "NUMBERS",
    "change_numbers",
    "proposed_suite",
    "Mark",
    "ProposalFile",
    "ProposedBlock",
    "ProposedParam",
    "found_proposal",
    "proposal_places",
    "proposed_for",
    "read_proposal",
    "relative_to_root",
    "suggest_lines",
    "suite_file_of",
]

#: The first line `suggest` writes, which names the suite and the tenant.
_FIRST_LINE = re.compile(
    r'^# \S+, written by `digline suggest` for suite ("(?:[^"\\]|\\.)*")'
    r'(?: of tenant ("(?:[^"\\]|\\.)*"))?'
)

#: The comment `suggest` writes on each check, its digest. (ADR 0079 §3)
_DIGEST = "params_digest = "

#: The marks `suggest` puts after a value, by what they say of it.
MarkKind = Literal["placeholder", "assistant", "draft"]
_MARKS: tuple[tuple[str, MarkKind], ...] = (
    ("# placeholder: yours to write", "placeholder"),
    ("# from the assistant, not measured", "assistant"),
    ("# from the assistant: a draft, yours to read", "draft"),
)

_HEADER = re.compile(r"^\s*\[(\[?)\s*([A-Za-z0-9_.\-]+)\s*\]\]?\s*$")
_KEY = re.compile(r'^\s*("(?:[^"\\]|\\.)*"|[A-Za-z0-9_\-]+)\s*=')


def suite_file_of(spec: str, module: ModuleType | None) -> Path:
    """The file a suite was loaded from: its module's file where it is code,
    the path `--suite` named where it is data. The one rule `digline suggest`
    writes its proposal beside, and every reader of the proposal finds it by."""
    module_file = getattr(module, "__file__", None)
    return Path(module_file) if module_file else Path(spec.split(":")[0])


def proposal_places(suite_file: Path | None, root: Path, cwd: Path) -> tuple[Path, ...]:
    """Where the proposal of a suite is looked for: beside its file where it
    has one; otherwise in `root` and in `cwd`, once each. Never a walk."""
    if suite_file is not None:
        return (suite_file.parent / PROPOSAL,)
    places: list[Path] = []
    for directory in (root, cwd):
        place = directory / PROPOSAL
        if all(place.resolve() != seen.resolve() for seen in places):
            places.append(place)
    return tuple(places)


def proposed_for(target: Path) -> str | None:
    """The suite a proposal was written for, read from its first line, or
    `None` where that line is not the one digline writes."""
    found = _first(target)
    return None if found is None else found[0]


def _first(target: Path) -> tuple[str, str | None] | None:
    try:
        with target.open(encoding="utf-8", errors="replace") as handle:
            first = handle.readline()
    except OSError:
        return None
    return _first_of(first)


def _first_of(first: str) -> tuple[str, str | None] | None:
    found = _FIRST_LINE.match(first)
    if found is None:
        return None
    try:
        name = json.loads(found.group(1))
        tenant = None if found.group(2) is None else json.loads(found.group(2))
    except ValueError:
        return None
    if not isinstance(name, str) or not isinstance(tenant, str | None):
        return None
    return name[:40], tenant


def found_proposal(places: Sequence[Path], suite: str) -> Path | None:
    """The first of `places` that holds a proposal written for `suite`. A file
    of the name written for another suite is not this one's."""
    for place in places:
        if place.is_file() and proposed_for(place) == suite:
            return place
    return None


@dataclass(frozen=True, slots=True)
class Mark:
    """What the file says of a value after it: a placeholder, a value the
    assistant wrote and no run measured, or the assistant's draft rubric."""

    kind: MarkKind
    text: str


@dataclass(frozen=True, slots=True)
class ProposedParam:
    """One key of a check, as the file holds it: `inner.threshold` for a key
    of the inner table of a `repeated`."""

    key: str
    value: object
    mark: Mark | None


@dataclass(frozen=True, slots=True)
class ProposedBlock:
    """One `[[assertions]]` of the file, in the file's order: its type, its
    name where it has one, why it is there, what the assistant said of it,
    and its keys."""

    type: str
    name: str | None
    why: tuple[str, ...]
    said: tuple[str, ...]
    params: tuple[ProposedParam, ...]
    #: The digest of its type and its parameters as they stand, which the
    #: comment above it says too until a person edits a value by hand.
    digest: str = ""
    #: What the check is called among a suite's, by `check_name`.
    check: str = ""

    @property
    def numbers(self) -> tuple[ProposedParam, ...]:
        """The parameters the page may change: the threshold, the tolerance and
        the limits the file already gives as numbers. (ADR 0081 §8)"""
        return tuple(
            param
            for param in self.params
            if param.key.removeprefix("inner.") in NUMBERS
            and isinstance(param.value, int | float)
            and not isinstance(param.value, bool)
        )


@dataclass(frozen=True, slots=True)
class ProposalFile:
    """A proposal as it stands on disk. `declaration` is its `[suite]` and
    `[capture]` as read; `notes` the comments beside them; `checks` in the
    file's order, nothing ranked (ADR 0037 §6); the counterexample and the
    calibration skeleton as the file words them; `unread` every comment line
    the reader could not place."""

    path: Path
    suite: str
    tenant: str | None
    header: tuple[str, ...]
    declaration: Mapping[str, Mapping[str, object]]
    notes: tuple[str, ...]
    checks: tuple[ProposedBlock, ...]
    counterexample: str | None
    calibration: str | None
    unread: tuple[str, ...]
    #: The file's digest, which a form carries back so that a file edited since
    #: is not written over. (ADR 0031's rule, for this file)
    digest: str = ""


def _comment(line: str) -> str | None:
    stripped = line.strip()
    if not stripped.startswith("#"):
        return None
    return stripped[1:].removeprefix(" ")


def _mark(line: str) -> Mark | None:
    for text, kind in _MARKS:
        at = line.rfind("  " + text)
        if at != -1:
            return Mark(kind, line[at:].strip().removeprefix("# "))
    return None


@dataclass
class _Block:
    why: list[str]
    said: list[str]
    marks: dict[str, Mark]
    after: list[str]
    keyed: bool = False


def read_proposal(path: Path) -> ProposalFile:
    """The proposal at `path`, its values read by `read_toml` and what the
    comments say of them read from the text. Writes nothing; a refusal of
    `read_toml` (not UTF-8, not TOML) is a `UsageError` that locates it.

    **The file is read once**, and its values, its comments and its digest
    all come from those bytes: a file replaced while it is read gives one
    proposal or the other, never the values of one under the digest of the
    other. (ADR 0081 §8, §9)"""
    return _proposal_of(path, _bytes_of(path))[0]


def _bytes_of(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as exc:
        raise UsageError(Written.of(exc, f"cannot read {path}: ", named=False)) from exc


def _proposal_of(path: Path, raw: bytes) -> tuple[ProposalFile, Mapping[str, object]]:
    """The proposal `raw` holds, read from `path`, and its TOML document."""
    document = toml_of(raw, path)
    text = raw.decode("utf-8")
    lines = text.splitlines()
    first = _first_of(lines[0] if lines else "")

    header: list[str] = []
    notes: list[str] = []
    blocks: list[_Block] = []
    table = ""
    prefix = ""
    for line in lines:
        said = _comment(line)
        heading = _HEADER.match(line)
        if heading is not None:
            name = heading.group(2)
            if heading.group(1) and name == "assertions":
                blocks.append(_Block([], [], {}, []))
                table, prefix = "assertions", ""
            elif name.startswith("assertions.") and blocks:
                prefix = name.removeprefix("assertions.") + "."
            else:
                table, prefix = name, ""
            continue
        if not line.strip():
            if blocks and blocks[-1].keyed:
                blocks[-1].after.append("")
            continue
        if said is not None:
            if not table:
                header.append(said)
            elif table != "assertions":
                notes.append(said)
            else:
                block = blocks[-1]
                if said.startswith(_DIGEST) and not block.keyed:
                    # What a person copies into the memo, not why the check
                    # is there. (ADR 0079 §3)
                    continue
                if block.keyed:
                    block.after.append(said)
                elif said.startswith("the assistant: ") or block.said:
                    block.said.append(said.strip())
                else:
                    block.why.append(said)
            continue
        key = _KEY.match(line)
        if key is not None and table == "assertions" and blocks:
            block = blocks[-1]
            block.keyed = True
            word = key.group(1)
            if word.startswith('"'):
                word = json.loads(word)
            mark = _mark(line)
            if mark is not None:
                block.marks[prefix + word] = mark
            continue
        if key is not None and table != "assertions" and _mark(line) is not None:
            notes.append(line.strip())

    trailing = blocks[-1].after if blocks else []
    counterexample, calibration, unread = _paragraphs(trailing)
    # A file that is not the one suggest writes keeps its comments, unread.
    if first is None:
        unread = [*header, *unread]
        header = []

    assertions = document.get("assertions")
    values: list[Mapping[str, object]] = []
    if isinstance(assertions, list):
        for item in cast(list[object], assertions):
            if isinstance(item, Mapping):
                values.append(cast(Mapping[str, object], item))
    checks = tuple(
        _block(value, blocks[index] if index < len(blocks) else None)
        for index, value in enumerate(values)
    )
    declaration = {
        name: cast(Mapping[str, object], document[name])
        for name in ("suite", "capture")
        if isinstance(document.get(name), Mapping)
    }
    return ProposalFile(
        path=path,
        suite=first[0] if first is not None else str(_named(document) or path.name),
        tenant=first[1] if first is not None else None,
        header=tuple(header),
        declaration=declaration,
        notes=tuple(notes),
        checks=checks,
        counterexample=counterexample,
        calibration=calibration,
        unread=tuple(unread),
        digest=_file_digest(raw),
    ), document


def _file_digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()[:DIGEST_CHARS]


def _named(document: Mapping[str, object]) -> object:
    suite = document.get("suite")
    return (
        cast(Mapping[str, object], suite).get("name")
        if isinstance(suite, Mapping)
        else None
    )


def _paragraphs(lines: Sequence[str]) -> tuple[str | None, str | None, list[str]]:
    """The comment paragraphs after the last check: the counterexample, the
    calibration skeleton, and what is neither."""
    paragraphs: list[list[str]] = [[]]
    for line in lines:
        if line == "":
            if paragraphs[-1]:
                paragraphs.append([])
            continue
        paragraphs[-1].append(line)
    counterexample: list[str] = []
    calibration: str | None = None
    unread: list[str] = []
    for paragraph in (p for p in paragraphs if p):
        opening = paragraph[0]
        if opening.startswith("The counterexample"):
            counterexample.extend(paragraph)
        elif opening.startswith("The calibration skeleton"):
            calibration = "\n".join(paragraph)
        else:
            unread.extend(paragraph)
    return ("\n".join(counterexample) or None), calibration, unread


def _block(value: Mapping[str, object], block: _Block | None) -> ProposedBlock:
    marks = {} if block is None else block.marks
    params: list[ProposedParam] = []
    for key, item in value.items():
        if key in ("type", "name"):
            continue
        if key == "inner" and isinstance(item, Mapping):
            for inner, deeper in cast(Mapping[str, object], item).items():
                where = f"inner.{inner}"
                params.append(ProposedParam(where, deeper, marks.get(where)))
            continue
        params.append(ProposedParam(key, item, marks.get(key)))
    said = () if block is None else tuple(block.said)
    proposed = _as_proposed(value)
    return ProposedBlock(
        type=str(value.get("type", "")),
        name=None if value.get("name") is None else str(value.get("name")),
        why=() if block is None else tuple(block.why),
        said=said,
        params=tuple(params),
        digest=params_digest(proposed),
        check=check_name(proposed),
    )


def _as_proposed(value: Mapping[str, object]) -> Proposed:
    """A check of the file as the rules hold one, so its digest is theirs."""
    return Proposed(
        type=str(value.get("type", "")),
        params={key: item for key, item in value.items() if key != "type"},
        why="",
    )


# A proposal's numbers, and its checks measured. (ADR 0081 Part B)

#: The parameters whose number the page may change, also under `inner.`: the
#: threshold, the tolerance and every limit a check takes. Any other value of
#: the file, a rubric or a judge, is written in an editor.
NUMBERS = frozenset(
    {
        "threshold",
        "tolerance",
        "minimum",
        "maximum",
        "limit",
        "max_usd",
        "max_ms",
    }
)

#: One number on one line, as `suggest` writes it: what stands before it, the
#: number, and the rest of the line, its mark included, which is kept.
_NUMBER_LINE = re.compile(
    r"^(\s*[A-Za-z0-9_\-]+\s*=\s*)([+\-]?[0-9][0-9_.eE+\-]*)(\s*(?:#.*)?(?:\r?\n)?)$"
)
_DIGEST_LINE = re.compile(r'^(\s*# params_digest = ")[0-9a-f]+(".*(?:\r?\n)?)$')
_TYPED = re.compile(r"[+\-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+\-]?[0-9]+)?")

#: Two presses on two threads write one after the other: the second then finds
#: a file that is not the one its page was drawn from, and is refused.
_WRITING = threading.Lock()


def change_numbers(
    path: Path, *, check: int, values: Mapping[str, str], drawn: str
) -> tuple[str, ...]:
    """Write `values` into check number `check` of the proposal at `path`, and
    the digest line above it, and return the keys that changed.

    Every other byte stays as it was, the comments beside the values among
    them. `drawn` is the digest of the file the page showed: a file edited
    since is refused. So are a key the check does not give as a number, a
    number its check would refuse, and a line this cannot place, as after an
    edit by hand: the text written is read back first, and it has to differ
    from the file in those numbers and in nothing else. (ADR 0081 §8)

    A refusal writes nothing, and its message does not say so: the page that
    shows it says it once, before the reason.
    """
    with _WRITING:
        if path.is_symlink():
            raise RefusedError(
                f"{path} is a link: the file it names is edited where it is"
            )
        raw = _bytes_of(path)
        if _file_digest(raw) != drawn:
            raise RefusedError(
                f"{path.name} changed since this page read it: read it again"
            )
        found, document = _proposal_of(path, raw)
        block = _numbered(found, check)
        standing = {param.key: param.value for param in block.numbers}
        wanted: dict[str, int | float] = {}
        for key, typed in values.items():
            if key not in standing:
                raise RefusedError(
                    f"check {check} gives no number {key[:40]!r}: the page "
                    "changes a number the file holds, and adds none"
                )
            number = _typed(key, typed)
            if number != standing[key]:
                wanted[key] = number
        if not wanted:
            raise RefusedError("no number differs from the file's: nothing to write")
        before = raw.decode("utf-8")
        expected = _with_numbers(document, check, wanted)
        entry = expected["assertions"][check - 1]
        # Built before anything is written, so a number the check refuses is
        # refused in the check's own words.
        _built(entry, _NoJudge(), f"{path.name}, check {check}")
        text = _edited(before, check, wanted, params_digest(_as_proposed(entry)))
        try:
            same = text is not None and tomllib.loads(text) == expected
        except tomllib.TOMLDecodeError:
            same = False
        if text is None or not same:
            raise RefusedError(
                f"{path.name}: the line of a number of check {check} is not the "
                "form digline suggest writes, so it is edited by hand"
            )
        write_whole(path, text, keep_mode=True)
        return tuple(wanted)


def _numbered(found: ProposalFile, check: int) -> ProposedBlock:
    if not 1 <= check <= len(found.checks):
        raise RefusedError(f"{found.path.name} holds no check {check}")
    return found.checks[check - 1]


def _typed(key: str, typed: str) -> int | float:
    """The number a person typed: whole where they typed it whole, and held
    whole for a count."""
    said = typed.strip()
    if not _TYPED.fullmatch(said):
        raise RefusedError(f"{key}: {typed[:40]!r} is not a number")
    whole = said.lstrip("+-").isdigit()
    if key.removeprefix("inner.") in ("minimum", "maximum", "limit") and not whole:
        raise RefusedError(f"{key} counts, so it is a whole number: {typed[:40]!r}")
    number = int(said) if whole else float(said)
    if number in (float("inf"), float("-inf")):
        raise RefusedError(f"{key}: {typed[:40]!r} is not a finite number")
    if number < 0:
        raise RefusedError(f"{key}: {typed[:40]!r} is below zero")
    if number == 0 and key.removeprefix("inner.") in ("threshold", "minimum"):
        # Fixed decision 3: a floor of zero is a check that cannot fail.
        raise RefusedError(f"{key}: at zero the check could not fail")
    return number


def _with_numbers(
    document: Mapping[str, object], check: int, wanted: Mapping[str, int | float]
) -> dict[str, Any]:
    """The document with those numbers in that check, and nothing else moved."""
    entries = [dict(e) for e in cast("list[dict[str, Any]]", document["assertions"])]
    entry = entries[check - 1]
    for key, number in wanted.items():
        if key.startswith("inner."):
            entry["inner"] = {
                **entry["inner"],
                key.removeprefix("inner."): number,
            }
        else:
            entry[key] = number
    return {**document, "assertions": entries}


def _edited(
    text: str, check: int, wanted: Mapping[str, int | float], digest: str
) -> str | None:
    """`text` with the numbers and the digest line of check `check` written, or
    `None` where a number is on no line of the form `suggest` writes."""
    at = 0
    prefix = ""
    placed: set[str] = set()
    out: list[str] = []
    for line in text.splitlines(keepends=True):
        heading = _HEADER.match(line)
        if heading is not None:
            name = heading.group(2)
            if heading.group(1) and name == "assertions":
                at, prefix = at + 1, ""
            elif name.startswith("assertions."):
                prefix = name.removeprefix("assertions.") + "."
            else:
                prefix = "?"
        elif at == check:
            marked = _DIGEST_LINE.match(line)
            number = _NUMBER_LINE.match(line)
            if marked is not None:
                line = f"{marked.group(1)}{digest}{marked.group(2)}"
            elif number is not None:
                key = prefix + number.group(1).split("=")[0].strip()
                if key in wanted:
                    placed.add(key)
                    line = f"{number.group(1)}{wanted[key]!r}{number.group(3)}"
        out.append(line)
    return "".join(out) if placed == set(wanted) else None


class _NoJudge:
    """In a judge's place where a check is only built, never asked."""

    def __call__(self, prompt: str) -> Any:
        raise AssertionError("a proposal's check was built and not asked")


def _built(entry: Mapping[str, object], judge: object, where: str) -> Any:
    """The check `entry` declares, built as a suite's is, with `judge` in the
    place of the judge it names, which in a proposal is a placeholder."""
    if entry.get("type") in AGGREGATES:
        raise RefusedError(
            f"{where} is an aggregate, which reads the whole run's verdicts: the "
            "page measures the checks asked of a case"
        )
    table = _with_judge(entry, judge)
    inner = table.get("inner")
    if isinstance(inner, Mapping):
        table["inner"] = _with_judge(cast("Mapping[str, object]", inner), judge)
    return check_of(table, where)


def _with_judge(entry: Mapping[str, object], judge: object) -> dict[str, object]:
    table = {key: value for key, value in entry.items() if key != "judge_pricing"}
    if "judge" in table:
        table["judge"] = SuiteJudge(judge)
    return table


def _asks_a_judge(entry: Mapping[str, object]) -> Mapping[str, object] | None:
    """The table of `entry` that names a judge, its own or its inner one's."""
    inner = entry.get("inner")
    for table in (entry, inner):
        if isinstance(table, Mapping) and "judge" in table:
            return cast("Mapping[str, object]", table)
    return None


def proposed_suite(
    chosen: Suite,
    path: Path,
    *,
    drawn: str,
    checks: Sequence[int] | None = None,
    digests: Sequence[str] = (),
) -> Suite:
    """`chosen`, a partial measurement of the suite, asking the checks of the
    proposal at `path` in the place of the suite's. (ADR 0081 §9)

    The cases, the samples and the target are the suite's, and so is the judge:
    the one the proposal names is a placeholder. The checks are named by their
    number in the file, or by `digests` where a journalled measurement is
    finished. `drawn` is the file's digest when it was read, and a file that
    has changed is refused: what was measured would be in no file.

    **The proposal's checks alone**, so that every verdict of the run is one of
    theirs and the mark on the run holds for all of it. The suite's aggregates
    read the suite's checks, so they are not asked either.

    Refused by name, before any call: a proposal of another suite, no check
    chosen, an aggregate, a rubric still to be written, and a judged check
    where the suite has no judge, or more than one.
    """
    mark = chosen.partial_of
    if mark is None:
        raise RefusedError("a proposal is measured as a partial measurement")
    found, document = _proposal_of(path, _bytes_of(path))
    if found.digest != drawn:
        raise RefusedError(
            f"{path.name} changed since it was read, so the checks measured would "
            "not be the ones chosen. Nothing was called"
        )
    if found.suite != chosen.name:
        raise RefusedError(f"{path.name} proposes checks for another suite")
    if checks is None:
        checks = [
            number
            for number, block in enumerate(found.checks, start=1)
            if block.digest in digests
        ]
        if sorted(found.checks[n - 1].digest for n in checks) != sorted(digests):
            raise RefusedError(
                f"{path.name} does not hold the checks this run was measuring"
            )
    if not checks:
        raise RefusedError("choose the checks to measure: none was chosen")
    entries = cast("list[Mapping[str, object]]", document["assertions"])
    blocks = [_numbered(found, number) for number in sorted(set(checks))]
    built: list[Any] = []
    for number in sorted(set(checks)):
        entry = entries[number - 1]
        where = f"{path.name}, check {number}"
        judged = _asks_a_judge(entry)
        judge: object = None
        if judged is not None:
            rubric = judged.get("rubric")
            if isinstance(rubric, str) and rubric.startswith("WRITE"):
                raise RefusedError(
                    f"{where}: its rubric is still to be written, so its judge "
                    "would be asked nothing"
                )
            judge = _the_judge(mark.whole, where)
        built.append(_built(entry, judge, where))
    try:
        return replace(
            chosen,
            assertions=tuple(built),
            run_assertions=(),
            criteria=None,
            capture=None,
            partial_of=replace(
                mark,
                proposal=ProposalMeasured(
                    digest=drawn, checks=tuple(block.digest for block in blocks)
                ),
            ),
        )
    except RefusedError as exc:
        raise RefusedError(
            Written.of(
                exc,
                "the proposal's checks cannot be asked of the cases chosen: ",
                named=False,
            )
        ) from exc


def _the_judge(suite: Suite, where: str) -> object:
    """The suite's judge, which a proposal's judged check is measured by."""
    found = judges_in(suite.assertions)
    distinct: list[object] = []
    for judge in found:
        config = judge.config if isinstance(judge, HasConfig) else None
        if config is None or all(
            type(other) is not type(judge)
            or not isinstance(other, HasConfig)
            or other.config != config
            for other in distinct
        ):
            distinct.append(judge)
    if len(distinct) == 1:
        return distinct[0]
    raise RefusedError(
        f"{where} asks a judge, and the suite has "
        + ("none" if not distinct else f"{len(distinct)}")
        + ": a proposal's check is measured by the suite's one judge, and the one "
        "the proposal names is a placeholder"
    )


# What writes a proposal.


#: What `--model` is given in the line to copy: the person's to choose.
MODEL_TO_CHOOSE = "<provider/model>"


def suggest_lines(
    found: ProposalFile | None,
    *,
    suite_arg: str | None,
    suite: str,
    tenant: str,
    root: Sequence[str],
) -> tuple[list[str], list[str]]:
    """`digline suggest` for this suite, without and with `--model`, as a
    person types them: shown, never run, because what a model costs is said
    before its call (ADR 0063 §4). For a suite that does not exist yet, the
    regime is the proposal's where there is one, and the person's to write
    where there is none. `suggest` never overwrites a proposal: the page says
    so where one is there."""
    if suite_arg is not None:
        plain = ["digline", "suggest", "--suite", suite_arg, *root]
    else:
        capture: Mapping[str, object] = (
            {} if found is None else found.declaration.get("capture", {})
        )
        regime = capture.get("repository")
        plain = [
            "digline",
            "suggest",
            "--suite",
            suite,
            "--tenant",
            tenant,
            "--repository",
            regime if isinstance(regime, str) else "<private|public>",
            *root,
        ]
    return plain, [*plain, "--model", MODEL_TO_CHOOSE]


def relative_to_root(place: Path, root: Path) -> str:
    """`place` as `digline where` says it: relative to the store's root."""
    return os.path.relpath(place.resolve(), root.resolve())
