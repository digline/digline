"""A suite that is data (ADR 0007).

The whole of this module is dispatch. It decides **which class** and **with
what arguments**, and it decides nothing else: every rule about what a check
means stays in the class that implements it, every validation stays in the
`__post_init__` that already runs, and the objects that come out are the
objects `suite.py` would have built. That is ADR 0007 §9, and it is what lets a
suite be ported from one form to the other without re-baselining.

Three rules do the work, and they are all driven by the **declared type of the
constructor's field** rather than by a table of special keys:

- a field annotated `frozenset[...]` is written as an array and constructed as
  a frozenset, so the identity matches the Python form character for character;
- a field annotated `Assertion` holds a nested table, built by these same
  rules — which is how `Repeated` nests;
- a field annotated `Judge` or `ClaimJudge` holds a `provider/model`
  coordinate, resolved through the entry point registry;
- a field whose type only Python can supply is a boundary, and the error names
  the way out rather than saying "invalid".

The last one is why a new assertion needs no change here: whatever it declares,
it is either data, a nested assertion, an instrument with coordinates, or
something a TOML file cannot give — and the fourth case has a sentence ready.
"""

from __future__ import annotations

import inspect
import json
import os
import stat
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import MISSING, Field, dataclass, fields, is_dataclass
from pathlib import Path
from typing import Any, cast

from digline.core import (
    F1,
    Accuracy,
    Affix,
    Before,
    CaseKinds,
    Contains,
    CostBudget,
    Equals,
    Faithfulness,
    IsJson,
    JsonSchema,
    LatencyBudget,
    Length,
    Levenshtein,
    MaxSteps,
    NameRef,
    Never,
    NotContains,
    OneOf,
    PassRate,
    PiiAbsent,
    Precision,
    Recall,
    Regex,
    Repeated,
    Subsequence,
    TokenKind,
    ToolCalledWith,
    ToolsCalled,
    Written,
)
from digline.core import (
    LlmRubric as LlmRubricAssertion,
)
from digline.core.run import recorded_steps_from_list
from digline.host.errors import UsageError
from digline.host.layout import shared_files
from digline.host.toml_errors import (
    code_only,
    computed_body,
    listing,
    missing_parameters,
    not_a_coordinate,
    object_parameter,
    unknown_key,
    unknown_type,
)
from digline.host.unasked import no_target
from digline.run import (
    Calibration,
    CaptureSource,
    Case,
    HeldIn,
    ReviewedAnswer,
    Revised,
    Suite,
    Target,
)
from digline.run.suite import case_kinds_of
from digline.targets import (
    HttpTarget,
    ModelPrice,
    Pricing,
    ProviderNotFound,
    UnknownModelError,
    resolve,
    split_coordinate,
)
from digline.targets.judge import language_refused
from digline.targets.pricing import Usage

#: The rates a `[target.pricing]` table may declare: `ModelPrice`'s own fields,
#: in its own unit. Input and output are required; an absent cache rate means
#: the endpoint has no cached tier, which is not zero. (ADR 0022 §1)
PRICE_KEYS = frozenset(
    {"input_per_mtok", "output_per_mtok", "cache_read_per_mtok", "cache_write_per_mtok"}
)

__all__ = [
    "AGGREGATES",
    "ASSERTIONS",
    "PYTHON_ONLY",
    "REJECTED",
    "SUITE_SUFFIX",
    "assistant_of",
    "check_of",
    "NOT_READ",
    "TomlDeclaration",
    "load_toml_suite",
    "read_toml",
    "read_toml_declaration",
    "suggest_model",
]

#: What makes the CLI read a suite as data rather than import it.
SUITE_SUFFIX = ".toml"

#: The one file `digline suggest` writes, which no command of digline reads
#: as a suite: a proposal enters no gate on its own. (ADR 0063 §3)
PROPOSAL = "suite.proposed.toml"

#: The file a person writes beside the proposal, naming the checks they
#: rejected from it, with a reason: `digline suggest` reads it, and writes
#: nothing into it. (ADR 0079)
REJECTED = "suite.rejected.toml"

#: Token → class, for a check about one case. The token is the name the check
#: already carries in every report and every baseline, so a reader who has seen
#: the output can write the file (ADR 0007 §1). The two whose name is derived
#: rather than declared — `Affix` becomes `starts_with` or `ends_with`, and
#: `Repeated` takes the name of what it wraps — are keyed by their class.
ASSERTIONS: Mapping[str, type] = {
    "equals": Equals,
    "contains": Contains,
    "not_contains": NotContains,
    "affix": Affix,
    "is_json": IsJson,
    "json_schema": JsonSchema,
    "length": Length,
    "levenshtein": Levenshtein,
    "one_of": OneOf,
    "regex": Regex,
    "tool_called_with": ToolCalledWith,
    "tools_called": ToolsCalled,
    "subsequence": Subsequence,
    "before": Before,
    "never": Never,
    "max_steps": MaxSteps,
    "llm_rubric": LlmRubricAssertion,
    "faithfulness": Faithfulness,
    "pii_absent": PiiAbsent,
    "cost_budget": CostBudget,
    "latency_budget": LatencyBudget,
    "repeated": Repeated,
}

#: Token → class, for a verdict about the whole run. Written in the same list
#: as the others and routed to `Suite.run_assertions` here, so the author never
#: has to know that the object model keeps them apart (ADR 0007 §2).
AGGREGATES: Mapping[str, type] = {
    "precision": Precision,
    "recall": Recall,
    "accuracy": Accuracy,
    "f1": F1,
    "pass_rate": PassRate,
}

#: Tokens that name a real check which no data file can build, and the sentence
#: each one gets. Recognised on purpose: "there is no check called
#: `from_autoevals`" would be a lie, and it would send a reader hunting for a
#: spelling when what they need to know is that the check is code.
PYTHON_ONLY: Mapping[str, str] = {
    "from_autoevals": "`from_autoevals` needs a scorer, which is a Python object",
    "each_step": "`each_step` needs three functions, which are Python",
}

#: A constructor field whose type no data file can supply, and the sentence
#: that says so. Keyed by the annotation exactly as the dataclass declares it.
CODE_ONLY: Mapping[str, str] = {
    "AutoevalsScorer": "a scorer, which is a Python object",
    "tuple[PiiPattern, ...]": "PII patterns, which carry a checksum function",
}

#: Parameters a plugin exposes that are credentials. A suite file is a file
#: that gets committed, and ADR 0004 §5 resolves keys through the SDK's own
#: environment lookup precisely so that no digline object holds one — so the
#: format has no way to write this, and says so rather than passing it along.
CREDENTIALS = frozenset({"api_key"})

#: The two instrument protocols, and which factory on a `Provider` builds one.
#: ADR 0004 §1 makes every plugin ship both, so one coordinate answers for
#: either — `LlmRubric` wants the first, `Faithfulness` the second.
INSTRUMENTS = {"Judge": "judge", "ClaimJudge": "claim_judge"}


def load_toml_suite(path: Path, *, root: Path | None = None) -> tuple[Suite, Target]:
    """The suite and its target, from a file that is data.

    Returns both because a TOML suite has no module for `--target` to look in:
    the target is declared in `[target]`, and that is the only one there is.
    """
    document = read_toml(path)
    where = path.name
    # The suite's own directory when no root is given: the tightest perimeter
    # that can be right, so a caller who has not thought about it is not
    # quietly handed the widest one.
    perimeter = (root or path.parent).resolve()

    _refuse_unknown(
        document,
        {"suite", "target", "assertions", "capture", "suggest"},
        f"{where}, top level",
        "table",
    )
    # Read for its refusals and dropped: the assistant is declared beside the
    # suite and is no part of it, so it enters neither `Suite` nor its
    # `config_hash`, and no run reads it. (ADR 0063 §4)
    _suggest(document, where)
    table = _table(document, "suite", where)
    assertions, aggregates, criteria = _assertions(document, where)

    suite_keys = _init_fields(Suite)
    _refuse_unknown(
        table,
        set(suite_keys) - {"assertions", "run_assertions"},
        f"{where}, [suite]",
        "key",
    )
    if "disclosure" in table:
        raise UsageError(
            f"{where}, [suite]: `disclosure` is not settable from a data file. "
            "What a Disclosure widens is what leaves the perimeter, and a "
            "suite that is data cannot widen it — that is ADR 0007 §7, and in "
            "world 3 it is a security property. A suite that genuinely needs "
            "to disclose more is a suite.py."
        )
    if "criteria" in table:
        raise UsageError(
            f"{where}, [suite]: `criteria` is a key of the composite check, "
            "written on its [[assertions]] table: "
            '`criteria = ["accurate", "polite"]` (ADR 0067 §5)'
        )
    if "capture" in table:
        raise UsageError(
            f"{where}, [suite]: `capture` is a table of its own, `[capture]`, "
            'with cases_file, repository ("private" or "public") and check '
            "(ADR 0059 §4)"
        )
    _refuse_cases_value(table, where)

    # Every key `Suite` takes with no default, named in digline's words rather
    # than in the constructor's `TypeError`. `assertions` is the file's own
    # list and `cases` was refused above with its reason. (ADR 0007 §6)
    absent = [
        name
        for name, field in suite_keys.items()
        if field.default is MISSING
        and field.default_factory is MISSING
        and name not in ("assertions", "cases")
        and name not in table
    ]
    if absent:
        raise UsageError(
            f"{where}, [suite]: no "
            + " and no ".join(f"`{name}`" for name in absent)
            + ". "
            + ("It is" if len(absent) == 1 else "Each is")
            + " mandatory, with no default (docs/declarative.md, [suite])"
        )

    declared = dict(table)
    cases, capture = _suite_cases(document, declared.pop("cases"), path, perimeter)
    declared["cases"] = cases
    if capture is not None:
        declared["capture"] = capture
    if criteria:
        declared["criteria"] = criteria
    if "artifacts" in declared:
        # An array here, `Path` there: the str-to-Path step is `Suite`'s own
        # (`__post_init__`), so the data form and the Python constructor coerce
        # by the same rule and refuse by the same sentence. What is checked
        # here is what only this layer knows — that TOML was given a list.
        # Verified joined, kept as written: `read_artifacts` resolves these
        # against the suite's directory itself, so storing the joined path here
        # would prefix it twice — and `Suite.artifacts` stays the relative thing
        # a reader typed, which is what the run records.
        entries = list(_sequence(declared["artifacts"], "artifacts", where))
        # A file the root shares in `digline.toml` is inside the perimeter,
        # for `artifacts` and `pinned` and never for `cases`. (ADR 0070 §2)
        shared = shared_files(perimeter) or {}
        for entry in entries:
            if (path.parent / str(entry)).resolve() not in shared:
                within_perimeter(
                    path.parent / str(entry), perimeter, "artifacts", where
                )
        declared["artifacts"] = entries

    if "pinned" in declared:
        # The same handling as `artifacts` one block up, and for the same
        # reasons: a list of paths, coerced by `Suite.__post_init__`, kept as
        # written because `read_pinned` resolves them itself.
        #
        # Perimeter-checked here **explicitly**, rather than left to fall out of
        # `read_pinned`'s refusal. A pin outside the perimeter would be refused
        # there anyway — for naming nothing recorded, since the artifact it would
        # have to match was itself refused — but the sentence a reader got would
        # be about a missing artifact when the mistake was reading outside the
        # repository. One refusal, one cause, one message. (ADR 0007 §6)
        pins = list(_sequence(declared["pinned"], "pinned", where))
        shared = shared_files(perimeter) or {}
        for entry in pins:
            if (path.parent / str(entry)).resolve() not in shared:
                within_perimeter(path.parent / str(entry), perimeter, "pinned", where)
        declared["pinned"] = pins

    try:
        # `cast` because a parsed document is `object` all the way down and
        # the constructor is what checks it — which is the point: the same
        # `__post_init__` the Python form runs, running here (ADR 0007 §6).
        suite = Suite(
            assertions=assertions,
            run_assertions=aggregates,
            **cast("Any", declared),
        )
    except TypeError as exc:
        raise UsageError(Written.of(exc, f"{where}, [suite]: ", named=False)) from exc
    except ValueError as exc:
        # The suite's own load-time refusals, unchanged and unduplicated: a
        # TOML suite that samples without min_agreement fails with the sentence
        # the Python form already fails with (ADR 0007 §6).
        raise UsageError(Written.of(exc, f"{where}: ", named=False)) from exc

    if "target" not in document:
        # A suite of reviewed answers and calibration cases calls no target,
        # and may declare none; one with any other case may not. (ADR 0059 §1)
        return suite, no_target(suite, f"{path.name}: no [target] table")
    return suite, _target(document, path, perimeter)


def _refuse_cases_value(table: Mapping[str, object], where: str) -> None:
    """`cases`, present and a path or an array of paths, or refused."""
    if "cases" not in table:
        raise UsageError(
            f"{where}, [suite]: no `cases`. Cases are always a file — "
            '`cases = "cases.json"` — because a suite is rules and cases are '
            "data, and a diff has to say which one moved (ADR 0007 §4)"
        )
    if not _paths(table["cases"]):
        # Said without the value: a table or an array written here holds
        # cases, and a case is the end company's payload. An array of paths
        # is files, and is read in order (ADR 0059 §4).
        raise UsageError(
            f"{where}, [suite]: `cases` must be the path of a JSON file or an "
            "array of paths, not a table or cases written in the suite"
        )


def _suite_cases(
    document: Mapping[str, object], files: object, path: Path, perimeter: Path
) -> tuple[list[Case], CaptureSource | None]:
    """The cases the files in `cases` hold, in order, and `[capture]` where
    the suite declares one. Read by `load_toml_suite` and by
    `read_toml_declaration`, so the two cannot read a suite's cases two ways.
    """
    where = path.name
    capture = (
        _capture(_table(document, "capture", where), path, perimeter, where)
        if "capture" in document
        else None
    )
    cases: list[Case] = []
    for file in _case_files(files):
        resolved = within_perimeter(path.parent / file, perimeter, "cases", where)
        # The capture file is absent until the first import writes it, and a
        # suite that names it is not broken before then: absent is no case,
        # as `read_cases` has it for a `suite.py`. Any other file is required.
        if capture is not None and resolved.absolute() == capture.cases_file:
            cases.extend(read_cases(resolved))
        else:
            cases.extend(_cases(resolved, where))
    return cases, capture


#: What `read_toml_declaration` does not read, because only building the
#: suite's objects says it. The words may grow in a minor (ADR 0087 §1's
#: rule, applied here).
NOT_READ = ("checks", "target", "judges", "config_hash", "loads")


@dataclass(frozen=True, slots=True)
class TomlDeclaration:
    """What a `suite.toml` declares, read from the file and the cases files
    it names, with no plugin imported and no target or judge built.

    `tenant`, `environment` and `name` are `[suite]`'s, as written. `kinds`
    is the cases by kind, as `Suite.case_kinds()` gives them for the loaded
    suite, and `kinds.declared` is what the exit code is read with.
    `not_read` names what only building the suite says: its checks, its
    target, its judges, its `config_hash`, and whether it loads at all.
    """

    tenant: str
    environment: str
    name: str
    kinds: CaseKinds
    not_read: tuple[str, ...] = NOT_READ


def read_toml_declaration(path: Path, *, root: Path | None = None) -> TomlDeclaration:
    """The declaration of the `suite.toml` at `path`: its tenant, environment
    and name, and its cases by kind, read without building a target or a
    judge, so no plugin is imported and no credential is looked up.

    The cases are read as `load_toml_suite` reads them, by the same function,
    held to the same perimeter, `root` or the suite's directory, and each
    refused by `Case` as it is there. **What it does not read** is
    `TomlDeclaration.not_read`: the checks, the target and the judges are
    not built, so `config_hash` is not known, and a suite that `load_suite`
    would refuse for one of them, or for a rule `Suite` holds across its
    cases, is read here without a refusal. Raises `UsageError` where the file,
    `[suite]` or a cases file cannot be read.
    """
    document = read_toml(path)
    where = path.name
    perimeter = (root or path.parent).resolve()
    table = _table(document, "suite", where)
    _refuse_cases_value(table, where)
    words: dict[str, str] = {}
    for key in ("tenant", "environment", "name"):
        value = table.get(key)
        if not isinstance(value, str) or not value:
            raise UsageError(
                f"{where}, [suite]: `{key}` is mandatory, a non-empty string "
                "(docs/declarative.md, [suite])"
            )
        words[key] = value
    cases, _ = _suite_cases(document, table["cases"], path, perimeter)
    return TomlDeclaration(
        tenant=words["tenant"],
        environment=words["environment"],
        name=words["name"],
        kinds=case_kinds_of(cases),
    )


def suggest_model(path: Path) -> str | None:
    """The assistant a `suite.toml` declares under `[suggest]`, or `None`.
    Refused by the sentences the loader refuses it with. (ADR 0063 §4)"""
    return _suggest(read_toml(path), path.name)


def _suggest(document: Mapping[str, object], where: str) -> str | None:
    if "suggest" not in document:
        return None
    table = _table(document, "suggest", where)
    _refuse_unknown(table, {"model"}, f"{where}, [suggest]", "key")
    model = table.get("model")
    if not isinstance(model, str):
        raise UsageError(
            f'{where}, [suggest]: needs `model = "anthropic/claude-haiku-4-5"`, '
            "the assistant `digline suggest` asks, by coordinates as a judge "
            "is: the provider, a slash, and the model (ADR 0063 §4)"
        )
    if "/" not in model:
        raise not_a_coordinate(model, where=f"{where}, [suggest]", key="model")
    return model


def assistant_of(coordinate: str, *, where: str, max_tokens: int) -> object:
    """The assistant of `digline suggest`, built by the code that builds a
    judge from its coordinates, with the reply allowance it needs: the
    provider plugin's own judge. (ADR 0063 §4)"""
    return _instrument(coordinate, "judge", where, "model", max_tokens=max_tokens)


@dataclass(frozen=True, slots=True)
class SuiteJudge:
    """A judge already set up, in the place of its coordinates: how a check of a
    proposal is built with the suite's own. No TOML holds one. (ADR 0081 §9)"""

    judge: object


def judges_in(checks: Sequence[object]) -> list[object]:
    """Every judge `checks` hold, read by the type each field declares, so a
    judge written as a function is found too. Once per object."""
    found: list[object] = []
    stack = list(checks)
    while stack:
        current = stack.pop(0)
        if not is_dataclass(current) or isinstance(current, type):
            continue
        for name, declared in _init_fields(type(current)).items():
            value = getattr(current, name)
            if _annotation(declared) == "Judge":
                if all(value is not seen for seen in found):
                    found.append(value)
            else:
                stack.append(value)
    return found


def check_of(entry: Mapping[str, object], where: str) -> Any:
    """One `[[assertions]]` table, built as the loader builds it."""
    built, _ = _one(entry, where)
    return built


# --------------------------------------------------------------------------- #
# The document
# --------------------------------------------------------------------------- #


def read_toml(path: Path) -> Mapping[str, object]:
    """The TOML document at `path`, read the one way a suite file is read:
    its bytes, as UTF-8, then `tomllib`, each refusal a `UsageError` that
    locates it. What it reads is a document and not a suite, so it refuses no
    name: `digline view` reads a proposal through it on purpose, where
    `load_suite` refuses one by its name (ADR 0063 §3)."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise UsageError(Written.of(exc, f"cannot read {path}: ", named=False)) from exc
    return toml_of(raw, path)


def toml_of(raw: bytes, path: Path) -> Mapping[str, object]:
    """The TOML document `raw` holds, as `read_toml` reads the file at `path`:
    for a reader that has the bytes already and must read nothing twice. Not
    exported."""
    # The byte offset and nothing more: `bytes.decode` is a builtin, so its
    # message would be attributed to digline by its frame, and it quotes the
    # byte it could not decode (ADR 0043 §6).
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UsageError(f"{path} is not UTF-8 at byte {exc.start}") from None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise UsageError(
            Written.of(exc, f"{path} is not valid TOML: ", named=False)
        ) from exc


def _table(
    document: Mapping[str, object], key: str, where: str
) -> Mapping[str, object]:
    found = document.get(key)
    if found is None:
        raise UsageError(f"{where}: no [{key}] table, and every suite needs one")
    if not isinstance(found, Mapping):
        raise UsageError(f"{where}: [{key}] is a {type(found).__name__}, not a table")
    return cast("Mapping[str, object]", found)


def _paths(value: object) -> bool:
    """Whether `cases` is a path, or a non-empty array of paths."""
    if isinstance(value, str):
        return True
    if not isinstance(value, list):
        return False
    files = cast("list[object]", value)
    return bool(files) and all(isinstance(f, str) and f for f in files)


def _case_files(value: object) -> list[str]:
    """`cases`: one file, or an array of files read in order, as `_paths`
    has already held it. A suite that declares `[capture]` names its capture
    file here too, as a `suite.py` loads it with `read_cases`, or it is
    refused when it is loaded."""
    return [value] if isinstance(value, str) else cast("list[str]", value)


def _capture(
    table: Mapping[str, object], path: Path, perimeter: Path, where: str
) -> CaptureSource:
    """`[capture]`: where captured cases go, under which regime, and for which
    judged check. A table in a reviewed file is the change ADR 0007 §7 asks
    for, so a data suite declares it as a `suite.py` does; `repository` has no
    default here either. `cases_file` is read from the suite file's directory
    and held to the perimeter. It is made absolute here, from the directory
    the suite was read in: a path left relative would be joined later to
    whatever directory holds `.digline/`, which `--root` moves away from the
    suite. (ADR 0059 §4)"""
    spot = f"{where}, [capture]"
    _refuse_unknown(table, set(_init_fields(CaptureSource)), spot, "key")
    if "repository" not in table:
        raise UsageError(
            f'{spot}: no `repository`. It is "private" or "public", with no '
            "default: whether third-party text may be written is declared, "
            "never looked up (ADR 0023 §8)"
        )
    if not isinstance(table.get("cases_file"), str):
        raise UsageError(f"{spot}: `cases_file` is the path of capture's own file")
    given = dict(table)
    given["cases_file"] = within_perimeter(
        path.absolute().parent / str(given["cases_file"]), perimeter, "capture", where
    )
    try:
        return CaptureSource(**cast("Any", given))
    except (TypeError, ValueError) as exc:
        raise UsageError(Written.of(exc, f"{spot}: ", named=False)) from exc


def _sequence(value: object, key: str, where: str) -> Sequence[object]:
    if not isinstance(value, list):
        raise UsageError(
            f"{where}: `{key}` is a {type(value).__name__}, and it has to be an array"
        )
    return cast("Sequence[object]", value)


# --------------------------------------------------------------------------- #
# Assertions, in one ordered list
# --------------------------------------------------------------------------- #


def _assertions(
    document: Mapping[str, object], where: str
) -> tuple[list[Any], list[Any], dict[str, object]]:
    """The checks, the aggregates, and the `criteria` each composite check
    declares on its own table, by the check's name. `criteria` is the suite's
    and not the check's constructor's: it is taken off the table here, as
    `judge_pricing` is, and handed to `Suite`, which refuses it by name.
    (ADR 0067 §5, P-1713)"""
    entries = document.get("assertions")
    if entries is None:
        raise UsageError(
            f"{where}: no [[assertions]]. A run that checks nothing passes "
            "vacuously, which is what fixed decision 3 forbids"
        )
    per_case: list[Any] = []
    per_run: list[Any] = []
    criteria: dict[str, object] = {}
    for index, entry in enumerate(_sequence(entries, "assertions", where), start=1):
        spot = f"{where}, [[assertions]] #{index}"
        if not isinstance(entry, Mapping):
            raise UsageError(f"{spot}: this entry is not a table")
        table = dict(cast("Mapping[str, object]", entry))
        listed = table.pop("criteria", None)
        built, is_aggregate = _one(table, spot)
        if listed is not None:
            if is_aggregate:
                raise UsageError(
                    f"{spot}: `criteria` is a key of a judged check, and this "
                    "is an aggregate"
                )
            criteria[built.name] = listed
        (per_run if is_aggregate else per_case).append(built)
    return per_case, per_run, criteria


def _one(entry: Mapping[str, object], where: str) -> tuple[Any, bool]:
    """One `[[assertions]]` entry: the type selects the class, everything else
    is a constructor argument."""
    token = entry.get("type")
    if token is None:
        raise UsageError(
            f"{where}: no `type`, so nothing says which check this is.\n"
            f"  per case: {listing(ASSERTIONS)}\n"
            f"  per run:  {listing(AGGREGATES)}"
        )
    if not isinstance(token, str):
        raise UsageError(f"{where}: `type` is a {type(token).__name__}, not a name")

    if (cause := PYTHON_ONLY.get(token)) is not None:
        raise code_only(cause, where=where)

    aggregate = token in AGGREGATES
    cls = AGGREGATES.get(token) or ASSERTIONS.get(token)
    if cls is None:
        raise unknown_type(token, where=where, per_case=ASSERTIONS, per_run=AGGREGATES)

    arguments = {key: value for key, value in entry.items() if key != "type"}
    # The price of the judge the check names, beside its coordinate: rates,
    # not settings, so the coordinate stays the judge's identity alone
    # (ADR 0007 §3, dated note of 2026-11-05).
    judge_pricing = arguments.pop("judge_pricing", None)
    if judge_pricing is not None and "judge" not in arguments:
        raise UsageError(
            f"{where}: `judge_pricing` prices the judge `judge` names, and this "
            "check names none"
        )
    return _construct(cls, arguments, where, token, judge_pricing), aggregate


def _construct(
    cls: type,
    arguments: Mapping[str, object],
    where: str,
    token: str,
    judge_pricing: object = None,
) -> Any:
    """Build one object: coerce what the field's type asks for, refuse what it
    cannot be given, and let the class do the rest."""
    declared = _init_fields(cls)
    _refuse_unknown(arguments, set(declared), where, "parameter", token=token)

    prepared: dict[str, object] = {}
    for key, value in arguments.items():
        prepared[key] = _value(declared[key], value, where, key, token, judge_pricing)

    missing = [
        name
        for name, field in declared.items()
        if name not in prepared
        and field.default is MISSING
        and field.default_factory is MISSING
    ]
    if missing:
        raise missing_parameters(missing, where=where, token=token)
    try:
        return cls(**prepared)
    except (TypeError, ValueError) as exc:
        raise UsageError(Written.of(exc, f"{where}, `{token}`: ", named=False)) from exc


def _value(
    field: Field[Any],
    value: object,
    where: str,
    key: str,
    token: str,
    judge_pricing: object = None,
) -> object:
    """One argument, converted to what the field declares — and nothing more."""
    annotation = _annotation(field)

    if (reason := CODE_ONLY.get(annotation)) is not None:
        raise code_only(f"`{token}` takes `{key}` as {reason}", where=where)

    if annotation.startswith("frozenset"):
        # An array in, a frozenset out. Not cosmetic: `config_hash` fingerprints
        # field values, and a list where the Python form holds a frozenset is a
        # different fingerprint for the same suite (ADR 0007 §1, §9).
        if not isinstance(value, list):
            raise UsageError(
                f"{where}: `{key}` is a {type(value).__name__}, and it has to "
                "be an array"
            )
        return frozenset(cast("list[object]", value))

    if annotation == "Assertion":
        # `Repeated.inner`. The same rules, applied again: the loader still
        # interprets nothing, it dispatches recursively (ADR 0007 §1).
        if not isinstance(value, Mapping):
            raise UsageError(
                f"{where}: `{key}` is a {type(value).__name__}, and it has to "
                f"be a table — the check to wrap, written as one:\n\n"
                f'  [assertions.{key}]\n  type = "llm_rubric"\n  ...'
            )
        inner, is_aggregate = _one(
            cast("Mapping[str, object]", value), f"{where}, [{key}]"
        )
        if is_aggregate:
            raise UsageError(
                f"{where}: `{key}` is an aggregate, which is a verdict about "
                "the whole run and cannot be wrapped in a per-case check"
            )
        return inner

    if (factory := INSTRUMENTS.get(annotation)) is not None:
        return _instrument(value, factory, where, key, judge_pricing)

    return value


def _instrument(
    value: object,
    factory: str,
    where: str,
    key: str,
    judge_pricing: object = None,
    *,
    max_tokens: int | None = None,
) -> object:
    """A judge, from its coordinates (ADR 0007 §3), or from a table of five
    keys that adds the settings it is set up with (ADR 0068 §1). `max_tokens`
    as an argument is given by `digline suggest` alone, whose assistant writes
    more than a verdict."""
    if isinstance(value, SuiteJudge):
        return value.judge
    settings: dict[str, object] = {}
    pricing_key = "judge_pricing"
    if isinstance(value, Mapping):
        if judge_pricing is not None:
            raise UsageError(
                f"{where}: `judge_pricing` beside a `{key}` table is two prices "
                f"for one judge. Write the rates as `pricing` inside `{key}`"
            )
        value, settings, judge_pricing = _judge_table(
            cast("Mapping[str, object]", value), where, key
        )
        pricing_key = f"{key}.pricing"
    if not isinstance(value, str):
        raise UsageError(
            f"{where}: `{key}` is a {type(value).__name__}. A judge is named "
            'by coordinates — provider/model, as in "anthropic/'
            'claude-haiku-4-5".'
        )
    if "/" not in value:
        raise not_a_coordinate(value, where=where, key=key)
    try:
        provider_name, model = split_coordinate(
            value, field=f"{where}: `{key}`", kind="judge_identity"
        )
    except ValueError as exc:
        raise UsageError(Written.of(exc, "", named=False)) from exc
    try:
        provider = resolve(provider_name)
    except ProviderNotFound as exc:
        raise UsageError(Written.of(exc, f"{where}: ", named=False)) from exc
    build = getattr(provider, factory)
    priced: dict[str, object] = {}
    if max_tokens is not None:
        priced["max_tokens"] = max_tokens
    accepted = _accepted(build)
    for name, setting in settings.items():
        # A plugin whose judge takes no such argument refuses the key here,
        # by name, as a price is refused below (ADR 0068 §4).
        if name not in accepted:
            raise UsageError(
                f"{where}: `{key}.{name}`: {provider_name}'s judge takes no "
                f"`{name}`, so it has nothing to set"
            )
        priced[name] = setting
    if judge_pricing is not None:
        if "pricing" not in accepted:
            raise UsageError(
                f"{where}: {provider_name}'s judge takes no price, so "
                f"`{pricing_key}` has nothing to set"
            )
        priced["pricing"] = _declared_pricing(
            judge_pricing, build, model, where, table_name=pricing_key
        )
    try:
        # By keyword, always: a plugin's factory is a class whose positional
        # order is its own business — every published target takes
        # `prompt_file` first — and `model` is the one name the contract fixes.
        judge = build(model=model, **priced)
    except (TypeError, ValueError) as exc:
        # Where the judge was set up by a table, the sentence names the table:
        # a plugin's refusal of a setting, Anthropic's of every `temperature`,
        # is read beside the entry that asked for it (ADR 0068 §1).
        entry = f", `{key}`" if settings else ""
        raise UsageError(
            Written.of(
                exc,
                f"{where}{entry}: {provider_name} could not be set up as a judge "
                f"for {model!r}: ",
                named=False,
            )
        ) from exc
    pricing = getattr(judge, "pricing", None)
    if isinstance(pricing, Pricing):
        # The same list, saying the suite's own key where a model has no
        # price: the sentence a suite.py gets, `pricing=`, has no meaning in a
        # suite.toml. Not refused at load: a plugin whose list depends on
        # where it runs, Bedrock's by region, builds a judge it may price
        # there and not here.
        judge.pricing = _TomlPricing(
            per_model=pricing.per_model, declared=pricing.declared
        )
    return judge


#: The keys a judge's table may hold, and no other (ADR 0068 §1). A plugin's
#: own words — a region, a base URL — are not among them: a judge set up
#: beyond these five is an object in a suite.py. `language` is the fifth, and
#: digline's word, not a plugin's (ADR 0068 §1, as amended 2026-12-01).
JUDGE_TABLE_KEYS = ("model", "max_tokens", "temperature", "pricing", "language")

#: The widest range any provider digline ships a plugin for takes. A plugin
#: narrower than it refuses inside it with its own reason (ADR 0068 §1).
TEMPERATURE_RANGE = (0.0, 2.0)


def _judge_table(
    table: Mapping[str, object], where: str, key: str
) -> tuple[object, dict[str, object], object]:
    """A judge's table, read: the coordinate, the settings to pass the plugin's
    judge by keyword, and the rates if it declares any. Each value is checked
    here, so a wrong one is refused by its key and not by a plugin's
    constructor in words of its own."""
    spot = f"{where}, `{key}`"
    unknown = sorted(set(table) - set(JUDGE_TABLE_KEYS))
    if unknown:
        # A boundary rather than a typo: a plugin's own words are the open
        # mapping ADR 0005 §1 keeps out of the record, so the sentence says
        # where a judge set up beyond the five goes.
        named = ", ".join(f"`{name}`" for name in unknown)
        five = ", ".join(f"`{name}`" for name in JUDGE_TABLE_KEYS)
        raise code_only(
            f"`{key}`: {named} is not a key of a judge's table, which takes "
            f"{five} and nothing else; a judge set up beyond them is an object",
            where=where,
            kind="judges",
        )
    if "model" not in table:
        raise UsageError(
            f"{spot}: no `model`. The table names its judge by coordinates, "
            f'model = "anthropic/claude-haiku-4-5", and the settings beside it'
        )
    settings: dict[str, object] = {}
    if "max_tokens" in table:
        cap = table["max_tokens"]
        # `bool` is a subclass of `int` in Python, so `true` would pass a bare
        # isinstance check as 1.
        if isinstance(cap, bool) or not isinstance(cap, int) or cap < 1:
            raise UsageError(
                f"{spot}: `max_tokens` is {cap!r}; it is a whole number of "
                "tokens, at least 1"
            )
        settings["max_tokens"] = cap
    if "temperature" in table:
        heat = table["temperature"]
        low, high = TEMPERATURE_RANGE
        if (
            isinstance(heat, bool)
            or not isinstance(heat, int | float)
            or not low <= heat <= high
        ):
            raise UsageError(
                f"{spot}: `temperature` is {heat!r}; it is a number from "
                f"{low:g} to {high:g}"
            )
        settings["temperature"] = float(heat)
    if "language" in table:
        language = table["language"]
        why = (
            "it is a name, written as a string"
            if not isinstance(language, str)
            else language_refused(language)
        )
        if why is not None:
            raise UsageError(f"{spot}: `language` is {language!r}; {why}")
        settings["language"] = language
    return table["model"], settings, table.get("pricing")


@dataclass(frozen=True, slots=True)
class _TomlPricing(Pricing):
    """A judge's price list, as a `suite.toml` gave it: a model it has no
    price for is refused naming `judge_pricing`, the key that declares one."""

    def cost(self, model: str, usage: Usage) -> float:
        if not self.knows(model):
            known = ", ".join(sorted(self.per_model)) or "none"
            raise UnknownModelError(
                f"no price for model {model!r}: a run cannot report what it "
                f"cost, and a cost of zero passes every budget. Known: {known}. "
                "In a suite.toml, declare its rates beside `judge`: "
                "judge_pricing = { input_per_mtok = …, output_per_mtok = … }"
            )
        return Pricing.cost(self, model, usage)

    def why_unpriced(self, model: str, usage: Usage) -> str | None:
        """The base's answer, stated here because `cost` is overridden: a
        model this list does not know is `None` here as there, and `cost`
        refuses it, now naming the TOML key (`Pricing.why_unpriced`'s rule
        on a subclass that overrides `cost`)."""
        return Pricing.why_unpriced(self, model, usage)


# --------------------------------------------------------------------------- #
# Cases, always a file
# --------------------------------------------------------------------------- #


def read_cases(path: str | Path) -> list[Case]:
    """A cases file, as a `suite.toml` reads its own: a JSON array of case
    objects, each refused by name where it is wrong. Public so that a
    `suite.py` loads the file its `CaptureSource` names, beside its own cases:

        cases = [*mine, *read_cases(CAPTURED)]

    A file that does not exist yet is no cases, since the import creates it
    at its first election. (ADR 0023 §7) Only that: a path that cannot be
    looked up, a link to nothing and a path that is not a regular file are
    each a `UsageError`.

    And public for a host tool that reads the cases without the suite: it
    opens this one file, imports no module of the suite, looks up no provider
    and calls nothing (`docs/api.md`, *The cases in a file*).
    """
    path = Path(path)
    if _absent(path):
        return []
    return _cases(path, str(path))


def _absent(path: Path) -> bool:
    """Whether there is no file at `path`, and nothing else.

    Not `Path.exists()`: from Python 3.14 it answers `False` for a path it
    was not allowed to look up, where 3.12 raises, and on both it answers
    `False` for a link to nothing. Any other failure is left for `_cases`,
    which asks the same question and says why.
    """
    try:
        path.stat()
    except FileNotFoundError:
        return not any(
            os.path.islink(part) and not os.path.exists(part)
            for part in (path, *path.parents)
        )
    except (OSError, ValueError):
        return False
    return False


def cases_in_text(text: str, path: Path) -> list[Case]:
    """The cases `text` holds, read as `read_cases` reads the file at `path`
    once `text` is written there: a writer asks it before it writes, so a
    file that would not read is never put in place. Not exported."""
    return _built_cases(_decoded(text, path), path)


def _cases(path: Path, where: str) -> list[Case]:
    return _built_cases(_cases_payload(path, where), path)


def _built_cases(payload: object, path: Path) -> list[Case]:
    if isinstance(payload, UsageError):
        raise payload
    if not isinstance(payload, list):
        raise UsageError(
            f"{path.name} holds a {type(payload).__name__}; the cases file is "
            "an array of case objects"
        )

    declared = _init_fields(Case)
    built: list[Case] = []
    for index, entry in enumerate(cast("list[object]", payload), start=1):
        spot = f"{path.name} #{index}"
        if not isinstance(entry, Mapping):
            raise UsageError(f"{spot}: this entry is not an object")
        arguments = cast("Mapping[str, object]", entry)
        _refuse_unknown(arguments, set(declared), spot, "field")
        if "calibration" in arguments:
            arguments = {
                **arguments,
                "calibration": _calibration(arguments["calibration"], spot),
            }
        if "reviewed_answer" in arguments:
            arguments = {
                **arguments,
                "reviewed_answer": _reviewed_answer(arguments["reviewed_answer"], spot),
            }
        try:
            built.append(Case(**cast("Any", arguments)))
        except (TypeError, ValueError) as exc:
            raise UsageError(Written.of(exc, f"{spot}: ", named=False)) from exc
    return built


def _cases_payload(path: Path, where: str) -> object:
    """The JSON a cases file holds, or the refusal of it.

    **Returned, and raised by the caller, outside every `except`.** The
    decoders' exceptions carry the whole file, `JSONDecodeError.doc` and
    `UnicodeDecodeError.object`, and an exception raised in an `except` block
    keeps the one being handled as its `__context__`, `from None` or not. A
    program that stores what a failure is chained to would store the cases.
    """
    unread = (
        f"{where}, [suite]: the cases file {path.name} could not be read at {path}: "
    )
    try:
        # Before it is opened: opening a named pipe waits for a writer.
        if not stat.S_ISREG(path.stat().st_mode):
            return UsageError(f"{unread}it is not a regular file")
        raw = path.read_text(encoding="utf-8")
    # The same refusal `read_toml` gives the suite file, and for the same reason:
    # the decoder is a builtin and quotes the byte, which here is a case's.
    # (ADR 0041 §4.2, ADR 0043 §6)
    except UnicodeDecodeError as exc:
        return UsageError(f"{path} is not UTF-8 at byte {exc.start}")
    # `ValueError` is a path no file can have, such as one with a NUL in it.
    except (OSError, ValueError) as exc:
        return UsageError(Written.of(exc, unread, named=False))
    return _decoded(raw, path)


def _decoded(raw: str, path: Path) -> object:
    """The JSON `raw` holds, or the refusal of it, returned as
    `_cases_payload` returns its own and for its reason."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        # One like it, without the file: `Written` keeps the exception it
        # quotes. This one was never raised, so it has no frame, and a message
        # with no frame is never read as digline's. (ADR 0043 §1)
        return UsageError(
            Written.of(
                json.JSONDecodeError(exc.msg, "", 0),
                f"{path.name} is not valid JSON at line {exc.lineno}, column "
                f"{exc.colno}: ",
                message=str(exc),
                named=False,
            )
        )
    except RecursionError:
        return UsageError(f"{path.name} nests its values too deep to be read")
    # What is left is an integer past `sys.get_int_max_str_digits()`.
    except ValueError:
        return UsageError(f"{path.name} holds a whole number too long to be read")


def _calibration(raw: object, spot: str) -> Calibration:
    """`"calibration": {"output": …, "check": …, "low": …, "high": …}`.

    The one case field that is an object, so the one that has to be built here
    rather than passed through: an unknown key inside it is refused by name for
    the reason one outside it is. (ADR 0024 §4.2)
    """
    where = f"{spot}, calibration"
    if not isinstance(raw, Mapping):
        raise UsageError(
            f"{where}: this is an object — output, check, low, high, and input "
            "where the check shows the judge the question"
        )
    given = cast("Mapping[str, object]", raw)
    _refuse_unknown(given, set(_init_fields(Calibration)), where, "field")
    try:
        return Calibration(**cast("Any", given))
    except (TypeError, ValueError) as exc:
        raise UsageError(Written.of(exc, f"{where}: ", named=False)) from exc


def _reviewed_answer(raw: object, spot: str) -> ReviewedAnswer:
    """`"reviewed_answer": {"output": …, "check": …, "good": …, "input": …}`.

    Built here for `calibration`'s reason: an object inside a case, whose
    unknown key is refused by name. `good` is JSON's `true` or `false`, and the
    type refuses anything else. (ADR 0059 §1)
    """
    where = f"{spot}, reviewed_answer"
    if not isinstance(raw, Mapping):
        raise UsageError(
            f"{where}: this is an object — output, check, good and input: the "
            "recorded answer, the judged check it was reviewed for, the "
            "person's true or false, and the question it replies to"
        )
    given = cast("Mapping[str, object]", raw)
    _refuse_unknown(given, set(_init_fields(ReviewedAnswer)), where, "field")
    # `check` and `good` are optional on load: absent `check` is a verdict
    # about the whole answer, absent `good` an answer awaiting the person's.
    # Written as `null` they are refused, as no digline writes one.
    # (ADR 0067 §1 (a), §4)
    for key in ("check", "good"):
        if key in given and given[key] is None:
            raise UsageError(
                f"{where}: `{key}` is null; leave it out instead, which says "
                + (
                    "the verdict is about the whole answer"
                    if key == "check"
                    else "the answer awaits the person's verdict"
                )
            )
    given = {"check": None, "good": None, **given}
    try:
        if "steps" in given:
            # An episode's trajectory, in the run document's form, read by the
            # run document's reader. (ADR 0059 §1, amended 2026-11-05)
            given = {**given, "steps": recorded_steps_from_list(given["steps"])}
        if "revised" in given:
            given = {**given, "revised": _revised(given["revised"], where)}
        if "held_in" in given:
            given = {**given, "held_in": _held_in(given["held_in"], where)}
        return ReviewedAnswer(**cast("Any", given))
    except (TypeError, ValueError) as exc:
        raise UsageError(Written.of(exc, f"{where}: ", named=False)) from exc


def _revised(raw: object, where: str) -> Revised:
    """`"revised": {"good": …, "by": …, "at": …, "failing": […]}`, the person's
    verdict after review, each unknown key refused by name. (ADR 0067 §2)"""
    spot = f"{where}, revised"
    if not isinstance(raw, Mapping):
        raise UsageError(
            f"{spot}: this is an object — good, by and at, and failing on a no "
            "about the whole answer"
        )
    given = cast("Mapping[str, object]", raw)
    _refuse_unknown(given, set(_init_fields(Revised)), spot, "field")
    try:
        return Revised(**cast("Any", given))
    except (TypeError, ValueError) as exc:
        raise UsageError(Written.of(exc, f"{spot}: ", named=False)) from exc


def _held_in(raw: object, where: str) -> HeldIn:
    """`"held_in": {"by": …, "at": …}`, a held-out answer moved among the
    held-in ones, each unknown key refused by name. (ADR 0067 §1 (e), P-1719)"""
    spot = f"{where}, held_in"
    if not isinstance(raw, Mapping):
        raise UsageError(f"{spot}: this is an object — by and at")
    given = cast("Mapping[str, object]", raw)
    _refuse_unknown(given, set(_init_fields(HeldIn)), spot, "field")
    try:
        return HeldIn(**cast("Any", given))
    except (TypeError, ValueError) as exc:
        raise UsageError(Written.of(exc, f"{spot}: ", named=False)) from exc


# --------------------------------------------------------------------------- #
# The target: two forms, and there is no third
# --------------------------------------------------------------------------- #


def _target(document: Mapping[str, object], path: Path, root: Path) -> Target:
    where = f"{path.name}, [target]"
    table = _table(document, "target", path.name)
    kind = table.get("type")
    if kind is None:
        raise UsageError(
            f'{where}: no `type`. It is either "http" — an endpoint digline '
            'posts to — or "provider", a model named by coordinates'
        )
    arguments = {key: value for key, value in table.items() if key != "type"}
    if kind == "http":
        return _http(arguments, where, path.parent, root)
    if kind == "provider":
        return _provider(arguments, where, path.parent, root)
    raise UsageError(
        f'{where}: `type` is {kind!r}, and there are two forms — "http" and '
        '"provider". A target that is a function is a suite.py: there is no '
        "third form, deliberately (ADR 0007 §5)."
    )


def _http(
    arguments: Mapping[str, object], where: str, base: Path, root: Path
) -> Target:
    if "request" in arguments:
        raise computed_body(where)
    if "pricing" in arguments:
        raise UsageError(
            f"{where}: an http target reads what a call cost out of the response "
            "through `cost_path`, so there is nothing for a declared price to "
            "multiply. Drop [target.pricing], or declare the price on a "
            '`type = "provider"` target (ADR 0022 §1).'
        )
    _refuse_credentials(arguments, where)
    # Checked here rather than left to the constructor: a `TypeError` about an
    # unexpected keyword argument is the bare Python error every other position
    # in this format is careful not to show.
    _refuse_unknown(
        arguments, _accepted(HttpTarget) - {"request"}, where, "parameter", "http"
    )
    try:
        return HttpTarget(
            **cast("Any", _resolve_paths(arguments, HttpTarget, base, root, where))
        )
    except (TypeError, ValueError) as exc:
        raise UsageError(Written.of(exc, f"{where}: ", named=False)) from exc


def _provider(
    arguments: Mapping[str, object], where: str, base: Path, root: Path
) -> Target:
    coordinate = arguments.get("provider")
    if not isinstance(coordinate, str):
        raise UsageError(
            f'{where}: a provider target needs `provider = "anthropic/'
            'claude-haiku-4-5"` — the provider, a slash, and the model'
        )
    try:
        provider_name, model = split_coordinate(
            coordinate, field=f"{where}: `provider`", kind="target_config_value"
        )
        provider = resolve(provider_name)
    except ValueError as exc:
        raise UsageError(Written.of(exc, "", named=False)) from exc
    except ProviderNotFound as exc:
        raise UsageError(Written.of(exc, f"{where}: ", named=False)) from exc

    rest = {key: value for key, value in arguments.items() if key != "provider"}
    if "model" in rest:
        raise UsageError(
            Written.said(
                f"{where}: `model` is the second half of `provider`, so writing it "
                'again would be two sources for one fact. It is "',
                NameRef("target_config_value", provider_name, quoted=False),
                '/<model>" and nothing else.',
            )
        )
    _refuse_credentials(rest, where)
    if "client" in rest:
        raise object_parameter("client", where=where, provider=provider_name)
    # `pricing` used to be refused here with `client`, as an object. The object
    # stays out; four per-million rates are declared numbers, and they come in
    # (ADR 0007 §5 as amended, ADR 0022 §1).
    declared = rest.pop("pricing", None)
    price_list: Pricing | None = None
    if declared is not None:
        if "pricing" not in _accepted(provider.target):
            raise UsageError(
                f"{where}: {provider_name} takes no price, so [target.pricing] "
                "has nothing to replace"
            )
        price_list = _declared_pricing(declared, provider.target, model, where)
    # Against what the plugin *names*, so a plugin with a `**kwargs` bucket
    # does not quietly swallow a misspelling. ADR 0007 §5 admits "only the
    # parameters the plugin already exposes as declarative configuration", and
    # a bucket exposes nothing.
    _refuse_unknown(
        rest,
        _accepted(provider.target) - {"model", "client", "pricing", *CREDENTIALS},
        where,
        "parameter",
        provider_name,
        owner_kind="target_config_value",
    )
    try:
        settled = _resolve_paths(rest, provider.target, base, root, where)
        if price_list is not None:
            # Added after the key check and the path resolution, both of which
            # read declarative values: the price list is an object built from
            # declared numbers, and neither step has anything to say about it.
            settled["pricing"] = price_list
        return provider.target(model=model, **cast("Any", settled))
    except (TypeError, ValueError) as exc:
        raise UsageError(
            Written.of(
                exc, f"{where}: {provider_name} refused this set-up: ", named=False
            )
        ) from exc


def _declared_pricing(
    table: object, factory: object, model: str, where: str, *, table_name: str = ""
) -> Pricing:
    """`[target.pricing]`, as the `Pricing` a suite.py would pass.

    The plugin's own list, with this model's entry **overridden** — the same
    call a Python suite makes, so the two forms carry an equal declared price
    and hash equal (ADR 0007 §9, ADR 0022 §2). Numbers only, and each one is
    checked here rather than left to a dataclass that would accept a string.
    """
    name = table_name or "pricing"
    shown = f"`{table_name}`" if table_name else "[target.pricing]"
    where = f"{where}.{name}"
    if not isinstance(table, Mapping):
        raise UsageError(
            f"{where}: `{name}` is a table of per-million rates — "
            f"{shown} with `input_per_mtok` and `output_per_mtok` — "
            f"and {table!r} is not one. A Python `Pricing` object belongs in a "
            "suite.py."
        )
    given = cast(Mapping[str, object], table)
    _refuse_unknown(given, set(PRICE_KEYS), where, "rate")
    rates: dict[str, float | None] = {}
    for name in sorted(PRICE_KEYS):
        value = given.get(name)
        if value is None:
            if name in ("input_per_mtok", "output_per_mtok"):
                raise UsageError(
                    f"{where}: `{name}` is missing. A price that cannot price "
                    "every token a call uses is not a price, and a rate nobody "
                    "wrote is not zero."
                )
            rates[name] = None
            continue
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise UsageError(
                f"{where}: `{name}` is {value!r}; a rate is a number of USD per "
                "million tokens"
            )
        if value < 0:
            raise UsageError(f"{where}: `{name}` is {value}; a rate is not negative")
        rates[name] = float(value)
    price = ModelPrice(
        input_per_mtok=float(cast(float, rates["input_per_mtok"])),
        output_per_mtok=float(cast(float, rates["output_per_mtok"])),
        cache_read_per_mtok=rates["cache_read_per_mtok"],
        cache_write_per_mtok=rates["cache_write_per_mtok"],
    )
    return _shipped_pricing(factory).override(model, price)


def _shipped_pricing(factory: object) -> Pricing:
    """The price list the plugin's target defaults to, or an empty one.

    Read off the constructor's signature, because the loader already knows a
    plugin only through what it names. A plugin whose default is not a
    `Pricing` contributes nothing, and the declared entry is the whole list.
    """
    try:
        signature = inspect.signature(cast("Any", factory))
    except (TypeError, ValueError):  # pragma: no cover - a C-level callable
        return Pricing(per_model={})
    parameter = signature.parameters.get("pricing")
    default = None if parameter is None else parameter.default
    return default if isinstance(default, Pricing) else Pricing(per_model={})


# --------------------------------------------------------------------------- #
# Shared
# --------------------------------------------------------------------------- #


def within_perimeter(path: Path, root: Path, field: str, where: str) -> Path:
    """A path a data file named, verified to stay inside the perimeter.

    ADR 0007 §5 closed the **code** boundary — no `python =`, no `import =`, no
    dotted path to a callable — and that boundary held. What was never drawn is
    the **read** boundary: `artifacts = ["/etc/passwd"]` in a file with no
    Python in it read the file and recorded its contents in the run, and
    `cases = "../../elsewhere.json"` did the same for cases. A format whose
    whole claim is that it is data has to be unable to reach outside the
    repository it sits in.

    The perimeter is the **repo root**, not the suite's own directory. A suite
    in `eval/` naming `../prompts/system.md` is reading a file its own project
    owns, and that is the ordinary layout of a repository that keeps its
    evaluation beside what it evaluates — decision 2's perimeter, not a
    directory boundary invented here.
    """
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise UsageError(
            f"{where}: `{field}` names {resolved}, which is outside {root}. "
            "A suite that is data reads inside its own repository and nowhere "
            "else: the file would be recorded in every run, and a data file "
            "that can name any path on the machine is a read no reviewer of "
            "that file could see coming. Move it into the project, or write a "
            "suite.py, which is code and says so."
        )
    return path


def _resolve_paths(
    arguments: Mapping[str, object], factory: object, base: Path, root: Path, where: str
) -> dict[str, object]:
    """A relative path in a suite file is relative to **the suite file**.

    `cases` already works this way and so do `Suite.artifacts`: the CLI resolves
    them against the suite's own directory, because that is where a prompt sits
    next to the suite that names it. Resolving against the working directory
    instead would make a suite runnable from one place only — and CI, the
    container and a colleague's checkout are all somewhere else.

    Driven by the parameter's declared type, like every other conversion here: a
    `str | Path` is a path, and a plugin that adds one gets this for free.

    **And a parameter that is not a file must not say `Path`, because the test
    below is the word and not the type.** `"Path" in declared` reads the
    annotation as a string, so anything spelled with it — `str | Path`,
    `Path | None`, a `PurePath` — is resolved against the suite's directory and
    perimeter-checked. That is right for a prompt file and wrong for every other
    kind of path: `HttpTarget`'s `output_path`, `cost_path` and `config_path`
    are **dotted paths into a JSON body**, and `data.answer` resolved against
    the suite directory is a filename nobody wrote and a refusal nobody can
    read. They are annotated `str | None` for that reason, and a fourth one
    added later has to be too. The name ending in `_path` is not what decides
    it; the annotation is.
    """
    try:
        signature = inspect.signature(cast("Any", factory))
    except (TypeError, ValueError):  # pragma: no cover - a C-level callable
        return dict(arguments)
    resolved = dict(arguments)
    for name, parameter in signature.parameters.items():
        annotation = parameter.annotation
        declared = (
            annotation
            if isinstance(annotation, str)
            else getattr(annotation, "__name__", "")
        )
        given = resolved.get(name)
        if "Path" in declared and isinstance(given, str):
            candidate = Path(given)
            if not candidate.is_absolute():
                candidate = base / candidate
            # Every path a data suite can write, which is ADR 0007 §6's own
            # phrase for the resolution rule — a prompt file a target names
            # reaches the run exactly as a declared artifact does.
            resolved[name] = within_perimeter(candidate, root, name, where)
    return resolved


def _accepted(factory: object) -> set[str]:
    """The parameter names a callable names, `self` and `**kwargs` aside.

    A `**kwargs` bucket is deliberately not treated as "anything goes": what it
    would buy is a plugin quietly accepting `temperture`, and what it would
    cost is the guarantee that a key in a suite file reaches the model.
    """
    try:
        signature = inspect.signature(cast("Any", factory))
    except (TypeError, ValueError):  # pragma: no cover - a C-level callable
        return set()
    return {
        name
        for name, parameter in signature.parameters.items()
        if name != "self" and parameter.kind is not parameter.VAR_KEYWORD
    }


def _refuse_credentials(arguments: Mapping[str, object], where: str) -> None:
    """A key never appears in a suite file, and this is the one place that
    could have let one in."""
    for key in arguments:
        if key in CREDENTIALS:
            raise UsageError(
                f"{where}: `{key}` is a credential, and a suite file is a file "
                "that gets committed. Leave it out: the provider's own SDK "
                "reads it from the environment, which is why no digline object "
                "holds one (ADR 0004 §5). A key is the one payload no "
                "Disclosure can release."
            )


def _init_fields(cls: type) -> dict[str, Field[Any]]:
    """The constructor's own parameters.

    `init=False` fields are excluded, which is what makes `threshold` on a
    `repeated` entry an unknown parameter rather than a silent no-op: `Repeated`
    copies its threshold from what it wraps, and a file that set one would be
    stating something that cannot be true.
    """
    return {f.name: f for f in fields(cast("Any", cls)) if f.init}


def _annotation(field: Field[Any]) -> str:
    """The field's declared type, as written.

    A string, because every module here uses `from __future__ import
    annotations` — which is the reason this reads the annotation rather than
    resolving it: resolution would need every name in scope at runtime, to
    answer a question the text already answers.
    """
    return (
        field.type
        if isinstance(field.type, str)
        else getattr(field.type, "__name__", "")
    )


def _refuse_unknown(
    given: Mapping[str, object],
    allowed: set[str],
    where: str,
    noun: str,
    token: str | None = None,
    *,
    owner_kind: TokenKind | None = None,
) -> None:
    """An unknown key is a load error, never a warning and never ignored.

    A silently dropped `treshold` is a check running on its default — and for a
    threshold, the default a typo falls back to is the one that passes. That is
    fixed decision 3's vacuously green assertion in configuration form.

    The message is built in `toml_errors`; what is decided here is only that
    there is no third option beside "known" and "refused".
    """
    if error := unknown_key(
        given, allowed, where=where, noun=noun, owner=token, owner_kind=owner_kind
    ):
        raise error
