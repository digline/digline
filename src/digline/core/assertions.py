"""The first round of assertions.

Each one is an immutable dataclass that structurally satisfies the `Assertion`
protocol. None imports a provider, opens a file or touches the network: the only
reachable outside dependency is the `Judge` injected into `LlmRubric`.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, fields, is_dataclass
from typing import Any, ClassVar, Literal, cast, overload

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError

from digline.core.pii import ITALIAN_PII, PiiPattern
from digline.core.protocols import (
    Assertion,
    ClaimJudge,
    Judge,
    JudgeAbstained,
    JudgePriceRaised,
)
from digline.core.ratio import as_count
from digline.core.refused import RefusedError, Written
from digline.core.types import (
    ALL_KINDS,
    OMITTED_WHILE_NONE,
    STORAGE_STEP,
    TEXT_ONLY,
    TEXT_OR_CONVERSATION,
    TEXT_OR_STRUCTURED,
    CheckKind,
    ClaimReply,
    EvaluatorInputs,
    ExpectValue,
    JudgeReply,
    Message,
    Output,
    OutputKind,
    Score,
    Verdict,
    at_precision,
    canonical,
    collapsing,
    declared_floor,
    meets,
    normalize_output,
    omitted_while_none,
    output_kind,
    within,
)

__all__ = [
    "Affix",
    "AssertionBase",
    "ASSERTION_MEMBERS",
    "AssertionShapeError",
    "Before",
    "Contains",
    "CostBudget",
    "Equals",
    "Faithfulness",
    "IsJson",
    "JsonSchema",
    "LatencyBudget",
    "Length",
    "Levenshtein",
    "LlmRubric",
    "MaxSteps",
    "Never",
    "NotContains",
    "OneOf",
    "PiiAbsent",
    "Regex",
    "Subsequence",
    "ToolCalledWith",
    "ToolsCalled",
    "budget_score",
    "EXPECT_DIGEST",
    "budget_score_at_precision",
    "check_shape",
    "error_verdict",
    "expect_digest",
    "expectation_key",
    "levenshtein_distance",
]


class AssertionShapeError(TypeError):
    """Raised when a check is declared in a shape digline cannot use: not a
    dataclass, so it has no identity, or opted into `by_group` without what
    expanding it needs.

    A refusal of the user's suite, with a sentence written for its author. A
    `TypeError` before it was a class of its own, and still one, so a caller
    that catches `TypeError` catches it. As a bare `TypeError` no front end
    recognised it, and it reached a person as a traceback with exit 1, which is
    "worse". (ADR 0041 §4)
    """


#: What digline reads of an assertion before any call is paid for: `name` while
#: the run is prepared, the other three in `config_hash`. `accepts` is left out
#: because only the assertion's own call reads it. A missing one of these exited
#: 70 at first use, digline failing on the user's mistake (#420).
ASSERTION_MEMBERS: tuple[str, ...] = ("name", "identity", "threshold", "tolerance")


def check_shape(obj: object, members: tuple[str, ...], kind: str) -> None:
    """Refuse `obj` unless it has every one of `members` and can be called.

    **Checked when the suite is assembled, and never again.** The protocol is
    duck-typed, so nothing else asks for these members until the first reader
    does: `config_hash`, while the run is prepared, where a missing one was an
    `AttributeError` and exit 70. A check without `__call__` was found later
    still, as an errored verdict on every case, after every call to the target
    had been paid for. Refuse before paying is the rule preflight already keeps.
    (#420, ADR 0041 §4.1 rule 2: the missing sentence is digline's defect)

    `hasattr` evaluates a property, so the `identity` of an `AssertionBase` that
    is not a dataclass raises its own `AssertionShapeError` here too, at
    assembly, rather than in `config_hash`.

    The sentence names where the class is written, from its code objects only:
    the core reads no file.
    """
    missing = [member for member in members if not hasattr(obj, member)]
    if not callable(obj):
        missing.append("__call__")
    if missing:
        them = "them" if len(missing) > 1 else "it"
        base = "RunAssertionBase" if "over" in members else "AssertionBase"
        raise AssertionShapeError(
            f"{_written_at(type(obj))} is declared as {kind} and has no "
            f"{', '.join(f'`{m}`' for m in missing)}: digline reads {them} "
            f"before anything is paid for. Inherit {base} and declare the class "
            f"with @dataclass(frozen=True), or define {them}."
        )


def _written_at(cls: type) -> str:
    """`Name, defined at file:line`, from the first function written in the
    class body. A class with no function of its own is named by its module."""
    for value in vars(cls).values():
        code = getattr(value, "__code__", None)
        if code is not None and not code.co_filename.startswith("<"):
            where = f"{code.co_filename}:{code.co_firstlineno}"
            return f"{cls.__qualname__}, defined at {where}"
    return f"{cls.__qualname__}, in {cls.__module__}"


def dataclass_identity(
    obj: object, excluded: frozenset[str], *, nested: frozenset[str] = frozenset()
) -> str:
    """A stable fingerprint of a dataclass's declared fields, minus `excluded`.

    Shared by `AssertionBase` and `RunAssertionBase`: one derivation means one
    set of rules about what counts as a different check, and no chance of the
    two drifting apart.

    `nested` is left out of every dataclass a field holds, at any depth: what
    `Repeated` needs, because it fingerprints `inner` whole. Empty, the path is
    the one it always was, so no existing identity moves.

    **A field declared omitted while `None` is left out while it is `None`**,
    here and at any depth, as `canonical` leaves it out: so a field added to a
    check with that default moves no identity taken before it existed, and a
    check that sets it is a different check. (ADR 0069 §2, point 5)
    """
    if not is_dataclass(obj):
        raise AssertionShapeError(
            f"{type(obj).__name__} is not a dataclass, so its identity cannot "
            "be derived from its declared fields. Decorate it with "
            "@dataclass(frozen=True), or override `identity` with a stable "
            "fingerprint of what it checks."
        )
    payload = {"__type__": type(obj).__name__}
    for f in fields(cast(Any, obj)):
        if f.name in excluded:
            continue
        value: object = getattr(obj, f.name)
        if value is None and omitted_while_none(f):
            continue
        if nested or (is_dataclass(value) and not isinstance(value, type)):
            # Every dataclass a field holds goes through `_without`, which
            # reaches the bytes `asdict` reached: with no `nested`, the only
            # difference is the tolerance it reads as `0.0` (below).
            value = _without(value, nested)
        payload[f.name] = cast(Any, canonical(value))
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _without(value: object, keys: frozenset[str]) -> object:
    """`value` with `keys` left out of every dataclass in it, as a mapping.

    For a field that holds no dataclass this is `value` itself. For one that
    does, it is the mapping `asdict` would make, so `canonical` reaches the same
    bytes it reached through `asdict` whenever none of `keys` is a field there.
    """
    if is_dataclass(value) and not isinstance(value, type):
        return {
            f.name: _nested_tolerance(f.name, _without(getattr(value, f.name), keys))
            for f in fields(cast(Any, value))
            if f.name not in keys
            and not (omitted_while_none(f) and getattr(value, f.name) is None)
        }
    return value


def _nested_tolerance(name: str, value: object) -> object:
    """A nested check's `tolerance` of `None`, *declared none*, read as the
    `0.0` it was before #1062, so no identity that fingerprints a check whole
    moves with the default. A field that existed before it could be `None` is
    not one omitted while `None`: it was always there. (ADR 0080 §2)"""
    return 0.0 if name == "tolerance" and value is None else value


def _expect_field() -> Any:
    """A `_from` field: the name of a key in the case's `expect`, keyword
    only, `None` by default, and omitted from the identity while `None`.
    (ADR 0069 §2)"""
    return field(default=None, kw_only=True, metadata={OMITTED_WHILE_NONE: True})


def _one_of(cls: str, value: str, key: str, *, both: bool) -> RefusedError:
    """The refusal of a check that declares both `value` and its `_from`
    `key`, or neither: exactly one says what it looks for. (ADR 0069 §2)"""
    return RefusedError(
        f"{cls} declares {'both' if both else 'neither'} {value} and {key}: "
        "exactly one says what it looks for, the text itself or the name of a "
        "key in the case's expect"
    )


#: The key of a verdict's metadata that holds `expect_digest` of the value the
#: check read. `compare()` and `diff()` read it by this name. (ADR 0069 §2)
EXPECT_DIGEST = "expect_digest"

#: The keys of an `EachStep`'s metadata that another module reads by name:
#: the reader of a document written before schema 27 reads a pass with
#: `steps_checked` at 0 as *not applicable*, and the fold of a case's samples
#: must not average a step's index. (ADR 0091 §4, ADR 0092 §9)
STEPS_CHECKED = "steps_checked"
FIRST_FAILED_STEP = "first_failed_step"


def expect_digest(value: ExpectValue) -> str:
    """The digest of the value a check read from a case's `expect`, recorded
    as `expect_digest` in its verdict's metadata.

    A list is digested in a canonical order: its texts sorted, then written as
    compact JSON, so a list written in another order is the same expectation.
    A text digests as it always did, so no recorded digest moves. (ADR 0069
    §2, as amended 2026-12-06)

    **Payload, and a string so that it stays payload**: `travels` lets no
    string cross, so a redacted document and a projection, which is redacted
    first, carry none. A short needle is guessed from its digest by hashing a
    list of words, the reason ADR 0022 §6 gives for a rubric's. Two runs of the
    same case read side by side where both are whole say whether the
    expectation moved. (ADR 0069 §2, point 2)
    """
    text = (
        value
        if isinstance(value, str)
        else json.dumps(sorted(value), ensure_ascii=False, separators=(",", ":"))
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def expectation_key(check: object) -> str | None:
    """The key in a case's `expect` that `check` reads, or `None` for a check
    that reads none. Read off `expect_key`, which the four checks that can read
    one declare and a check of one's own may declare too. (ADR 0069 §2)"""
    key = getattr(check, "expect_key", None)
    return key if isinstance(key, str) else None


def error_verdict(assertion: Assertion, reason: str) -> Verdict:
    """The verdict for an assertion that could not be evaluated at all.

    Public because a driver needs it. When a target raises, every assertion on
    that case has to yield `error`, and the driver cannot get there by handing
    the failure to the assertions: they do not read `EvaluatorInputs.metadata`,
    and teaching them to read it for this would reopen the one channel ADR 0002
    closes — the route by which a mapper could put production data where an
    assertion writes its own.

    Everything an errored verdict contains is already on the `Assertion`
    protocol: name, identity, threshold, tolerance. Nothing has to be invented.
    The floor width rides beside them, read with a default because the protocol
    does not carry it (ADR 0050).
    """
    return Verdict(
        score=Score(name=assertion.name, score=None),
        threshold=assertion.threshold,
        tolerance=assertion.tolerance,
        status="error",
        reason=reason,
        assertion_id=assertion.identity,
        floor_standard_errors=declared_floor(assertion),
    )


class AssertionBase:
    """Shared `Verdict` constructors, and the public extension point: a
    third-party assertion inherits from here and gets the `accepts` check plus
    the four exits (`_error`, `_not_applicable`, `_graded`, `_binary`) for free.

    Deliberately not a dataclass: its annotations stay plain type declarations
    and are not collected as fields by subclasses, which remain free to order
    their own parameters as needed.

    **Contract: a subclass must itself be a dataclass.** `identity` is derived
    from the declared fields, so there is nothing to fingerprint otherwise. A
    subclass that cannot be one must override `identity`.
    """

    __slots__ = ()

    name: str
    threshold: float
    accepts: frozenset[OutputKind]

    # No `tolerance` here, on purpose. A subclass declares its own, and pyright
    # strict would refuse one of two kinds whichever this said: a judge's
    # mandatory `tolerance: float` and a check of the user's own narrow a
    # `float | None`, a builtin's `float | None = None` widens a `float`, and an
    # attribute may do neither, because it can be written. `_tolerance` reads it
    # for the exits below. `None` is *declared none*. (#1062, ADR 0080 §2)

    #: What kind of check this is (see `CheckKind`). Declared without a value
    #: here so that a concrete class must say it: a default would make every
    #: new check `deterministic` by omission. Optional for a check of your own —
    #: nothing that compares or promotes reads it, and the one refusal that does
    #: (a calibration case may only name a `judged` check) refuses a class that
    #: declares nothing rather than guessing. (ADR 0024 §4.2)
    KIND: ClassVar[CheckKind]

    def _tolerance(self) -> float | None:
        """The subclass's declared tolerance. `getattr` because this class does
        not declare the field (see above); the contract that a subclass does is
        the same as for `name` and `threshold`."""
        # `getattr` with a constant name, which B009 would rewrite to the
        # attribute: the attribute is what pyright cannot see on this class.
        return cast("float | None", getattr(self, "tolerance"))  # noqa: B009

    #: Fields deliberately outside `identity`. They describe *how* a result is
    #: judged, not *what* is checked, and they already travel in every `Verdict`.
    #: `floor_standard_errors` is the third: a width moved must pair the two
    #: verdicts, not turn them into a `new` and a `missing`. (ADR 0050)
    #: `at_least` is the fourth, for the same reason: it is how the judgements
    #: of a check are folded into a verdict, so a run before and after it still
    #: pairs, and `config_hash` keeps it. (ADR 0067 §7)
    IDENTITY_EXCLUDED: ClassVar[frozenset[str]] = frozenset(
        {"threshold", "tolerance", "floor_standard_errors", "at_least"}
    )

    #: Whether a sampled verdict keeps what each sample said beside the mean
    #: (`combine_samples`). A check on the steps names the tools in its
    #: reason, and a mean of 0 and 0 says neither which call was missing nor
    #: what was called instead; a judge's reason is long and is the judge's,
    #: so the default keeps the mean alone. (ADR 0018 §1)
    SAYS_EACH_SAMPLE: ClassVar[bool] = False

    @property
    def identity(self) -> str:
        """Fingerprint of *what this assertion checks*: its type and its
        parameters — needle, pattern, schema, rubric, cap, the kind of judge.

        Threshold and tolerance are excluded on purpose. They are how a result
        is judged, not what is checked, and folding them in would make a raised
        threshold produce a `new` plus a `missing` instead of pairing the
        verdicts — which is precisely the comparison worth looking at, since it
        shows the effect of the configuration change. `compare()` reports that
        case as a flip and names the moved threshold in its reason; it can only
        do so if the two verdicts still meet. `config_hash` keeps them, so
        promoting a baseline across a threshold change is still refused.

        Derived generically from the dataclass fields, so a new assertion gets a
        correct identity without writing one. `canonical` is what makes it
        stable across processes: a `frozenset` field would otherwise fingerprint
        differently on every run, and an injected `Judge` — a function object
        whose `repr` carries a memory address — would do the same.

        A `Judge` therefore contributes its type name rather than its value: two
        different judges are indistinguishable here. That is a deliberate limit,
        not an oversight — which judge is wired in is a property of the run
        environment, not of the assertion the suite declares.
        """
        return dataclass_identity(self, self.IDENTITY_EXCLUDED)

    def _error(self, reason: str) -> Verdict:
        # One construction site for errored verdicts, shared with the driver.
        # The cast is safe in practice: `AssertionBase` alone is not callable,
        # but every instance reaching here is a concrete assertion that is.
        return error_verdict(cast(Assertion, self), reason)

    def _not_applicable(
        self, reason: str, metadata: Mapping[str, object] | None = None
    ) -> Verdict:
        """This check does not apply to this case: it read everything it needs
        and found nothing its rule is about. No score, and a mandatory reason.

        Never a way out of an error. A check that could not read what it needs
        returns `_error`: *does not apply* is an answer, and that one has none.
        A run in which every check says this measured nothing, and exits `2`.
        (ADR 0092 §1, §5)
        """
        return Verdict(
            score=Score(name=self.name, score=None, metadata=dict(metadata or {})),
            threshold=self.threshold,
            tolerance=self._tolerance(),
            status="not_applicable",
            reason=reason,
            assertion_id=self.identity,
            floor_standard_errors=declared_floor(self),
        )

    def _unrenderable(self, exc: Exception) -> Verdict:
        """The judging prompt could not be composed out of these inputs.

        A site of its own, beside the judge's and never inside it. Composing
        the prompt reads what a **mapper** handed in — the context, the input,
        the output's shape — so a failure here is the harness's or the case's,
        and the judge has not been called at all.

        Until 0.16.0 this exception was raised inside the `try` that catches
        the judge, and a mapper putting a non-string in `context` was reported
        as *the judge raised TypeError*. That sentence is read by somebody
        deciding whether to re-run or to investigate, and it named the one
        component that was innocent.
        """
        return self._error(
            f"the judging prompt could not be composed from these inputs: "
            f"{type(exc).__name__}: {exc}"
        )

    def _graded(
        self, value: float, reason: str, metadata: Mapping[str, object] | None = None
    ) -> Verdict:
        # The one rule of ADR 0009 §1: compared at storage precision, inclusive.
        # `Verdict` stores at this precision and re-derives the status from what
        # it stored, so a status decided from the unrounded value could disagree
        # with the stored score — and `Verdict.__post_init__` would rightly
        # reject it.
        value = at_precision(value)
        return Verdict(
            score=Score(name=self.name, score=value, metadata=dict(metadata or {})),
            threshold=self.threshold,
            tolerance=self._tolerance(),
            status="pass" if meets(value, self.threshold) else "fail",
            reason=reason,
            assertion_id=self.identity,
            floor_standard_errors=declared_floor(self),
        )

    def _binary(
        self, ok: bool, reason: str, metadata: Mapping[str, object] | None = None
    ) -> Verdict:
        return self._graded(1.0 if ok else 0.0, reason, metadata)

    def _read(
        self, inputs: EvaluatorInputs, value: str | None, key: str | None, at: str
    ) -> tuple[str, dict[str, object]] | Verdict:
        """The text this check looks for: `value` where it was declared, else
        the case's `expect[key]` with its digest for the verdict's metadata.

        A case that declares no such key is not asked this check by the driver
        (`checks_asked`), so meeting one here means the check was called on
        its own or by a mapper that does not carry `expect`: an error, which
        says which, never a pass. (ADR 0069 §2, point 3)
        """
        if key is None:
            assert value is not None
            return value, {}
        found = inputs.expect.get(key)
        if not found:
            return self._error(
                f"the case declares no expect.{key}, which {at} names: the "
                "driver does not ask a case this check without it, so these "
                "inputs did not come from a case that declares it"
            )
        if not isinstance(found, str):
            # Never the list's first text: a check written for one text that
            # passed on a list's first would pass for a reason nobody wrote.
            # (ADR 0069 §2, as amended 2026-12-06)
            return self._error(
                f"the case declares expect.{key} as a list of {len(found)} "
                f"texts, and {at} reads one text: a list is read by one_of"
            )
        return found, {EXPECT_DIGEST: expect_digest(found)}

    def _accept(self, output: Output) -> Verdict | None:
        """`None` if the output can be judged, otherwise the error `Verdict`.

        This is where the "no silent conversions" rule lives: `contains` on a
        `Mapping` must not stringify the dict and search inside it, because the
        result would be true or false for reasons unrelated to what the test
        author meant.
        """
        kind = output_kind(output)
        if kind is None:
            return self._error(
                f"output of type {type(output).__name__} is not a valid Output "
                "(expected str, Mapping or Sequence[Message])"
            )
        if kind not in self.accepts:
            accepted = ", ".join(sorted(self.accepts))
            return self._error(
                f"{self.name} does not accept '{kind}' output (accepts: {accepted})"
            )
        return None


def _as_text(output: Output) -> str:
    """Only callable once `_accept` has admitted the `text` branch."""
    assert isinstance(output, str)
    return output


@dataclass(frozen=True, slots=True)
class Equals(AssertionBase):
    """Exact equality with `inputs.expected`, on the same `Output` branch.

    Comparing different branches (a string against a dict) is a configuration
    mistake rather than a model failure, so it yields `error`.
    """

    name: str = "equals"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        if inputs.expected is None:
            return self._error(
                "expected is missing: equals cannot judge without an expected value"
            )
        if (err := self._accept(inputs.expected)) is not None:
            return err

        got_kind, want_kind = output_kind(inputs.output), output_kind(inputs.expected)
        if got_kind != want_kind:
            return self._error(
                f"output is '{got_kind}' but expected is '{want_kind}': "
                "Output branches are not comparable"
            )

        ok = normalize_output(inputs.output) == normalize_output(inputs.expected)
        return self._binary(
            ok, "identical to expected" if ok else "differs from expected"
        )


@dataclass(frozen=True, slots=True)
class Contains(AssertionBase):
    """A substring present in the textual output.

    The substring is `needle`, the same for every case, or the case's own:
    `needle_from="must"` reads `expect["must"]` of each case, and a case that
    declares no `must` is not asked this check. (ADR 0069 §2)
    """

    needle: str | None = None
    case_sensitive: bool = True
    name: str = "contains"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_ONLY
    needle_from: str | None = _expect_field()

    def __post_init__(self) -> None:
        if (self.needle is None) == (self.needle_from is None):
            raise _one_of(
                "Contains", "needle", "needle_from", both=self.needle_from is not None
            )
        if self.needle_from is not None and not self.needle_from:
            raise RefusedError(
                "Contains.needle_from must not be empty: it names a key in expect"
            )
        if self.needle is not None and not self.needle:
            raise RefusedError(
                "Contains.needle must not be empty: searching for '' always passes"
            )

    @property
    def expect_key(self) -> str | None:
        """The key in a case's `expect` this check reads. (ADR 0069 §2)"""
        return self.needle_from

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        read = self._read(inputs, self.needle, self.needle_from, "Contains.needle_from")
        if isinstance(read, Verdict):
            return read
        wanted, measured = read
        text = _as_text(inputs.output)
        haystack, needle = (
            (text, wanted)
            if self.case_sensitive
            else (text.casefold(), wanted.casefold())
        )
        ok = needle in haystack
        return self._binary(
            ok, f"'{wanted}' {'found' if ok else 'not found'} in the output", measured
        )


def _dig(output: object, path: str) -> tuple[bool, object]:
    """The value at a dotted `path` in a structured output, and whether there
    is one. Dotted, as `HttpTarget`'s `output_path` is, and not a query
    language: a key that holds a dot is not reachable, and says so by not
    being found."""
    found: object = output
    for step in path.split("."):
        if not isinstance(found, Mapping):
            return False, None
        level = cast("Mapping[str, object]", found)
        if step not in level:
            return False, None
        found = level[step]
    return True, found


@dataclass(frozen=True, slots=True)
class OneOf(AssertionBase):
    """The output is exactly one of a list of texts: a classifier's label, a
    route, a yes or a no.

    The list is `choices`, the same for every case, or the case's own:
    `choices_from="labels"` reads `expect["labels"]`, a list or a single text,
    and a case that declares no `labels` is not asked this check. On a
    structured output, `field` is the dotted path of the text to read,
    `"data.label"`, as `HttpTarget`'s `output_path` is; a path the output
    does not hold is an `error`, as `Equals` on two kinds of output is, and
    never a fail. Equality is exact, and with `case_sensitive=False` it is
    exact after folding case. (ADR 0069 §2, as amended 2026-12-06)
    """

    # Declared before `field`, whose name shadows `dataclasses.field` in the
    # rest of the class body. Both are keyword only, so the order of the
    # positional parameters is the one written below.
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    choices_from: str | None = _expect_field()
    choices: Sequence[str] | None = None
    field: str | None = None
    case_sensitive: bool = True
    name: str = "one_of"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    accepts: frozenset[OutputKind] = TEXT_OR_STRUCTURED

    def __post_init__(self) -> None:
        if (self.choices is None) == (self.choices_from is None):
            raise _one_of(
                "OneOf", "choices", "choices_from", both=self.choices_from is not None
            )
        if self.choices_from is not None and not self.choices_from:
            raise RefusedError(
                "OneOf.choices_from must not be empty: it names a key in expect"
            )
        if self.choices is not None:
            # A tuple, so the check stays hashable and its identity is the
            # same whether the list came from Python or from a suite.toml.
            if isinstance(self.choices, str):
                raise RefusedError(
                    "OneOf.choices is a list of texts, not one text: write "
                    "choices=[...]"
                )
            choices = tuple(self.choices)
            _held_choices(choices, self.case_sensitive)
            object.__setattr__(self, "choices", choices)
        if self.field is not None and (not self.field or "" in self.field.split(".")):
            raise RefusedError(
                "OneOf.field is a dotted path of keys, such as 'data.label': "
                "no key in it may be empty"
            )

    @property
    def expect_key(self) -> str | None:
        """The key in a case's `expect` this check reads. (ADR 0069 §2)"""
        return self.choices_from

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        read = self._read_choices(inputs)
        if isinstance(read, Verdict):
            return read
        choices, measured = read
        answer = self._answer(inputs.output)
        if isinstance(answer, Verdict):
            return answer

        def fold(text: str) -> str:
            return text if self.case_sensitive else text.casefold()

        ok = fold(answer) in {fold(choice) for choice in choices}
        counted = f"{len(choices)} choice{'' if len(choices) == 1 else 's'}"
        return self._binary(
            ok,
            f"'{answer}' is {'one' if ok else 'none'} of the {counted}",
            measured,
        )

    def _read_choices(
        self, inputs: EvaluatorInputs
    ) -> tuple[tuple[str, ...], dict[str, object]] | Verdict:
        """The texts to look among: `choices`, or the case's own list, with
        its digest for the verdict's metadata. A single text in `expect` is a
        list of one."""
        if self.choices_from is None:
            assert self.choices is not None
            return tuple(self.choices), {}
        found = inputs.expect.get(self.choices_from)
        if not found:
            return self._error(
                f"the case declares no expect.{self.choices_from}, which "
                "OneOf.choices_from names: the driver does not ask a case this "
                "check without it, so these inputs did not come from a case "
                "that declares it"
            )
        listed = (found,) if isinstance(found, str) else tuple(found)
        return listed, {EXPECT_DIGEST: expect_digest(found)}

    def _answer(self, output: Output) -> str | Verdict:
        """The text the output gives: the whole of a text output, or the value
        at `field` in a structured one. Anything else is an error that says
        which, never a fail: the check could not read what it was asked to."""
        if isinstance(output, str):
            if self.field is not None:
                return self._error(
                    f"OneOf.field names '{self.field}' in a structured output, "
                    "and this output is text"
                )
            return output
        if self.field is None:
            return self._error(
                "the output is structured and OneOf names no field: write "
                "field='data.label' with the path of the text to read"
            )
        present, value = _dig(output, self.field)
        if not present:
            return self._error(f"the output has no '{self.field}'")
        if not isinstance(value, str):
            return self._error(
                f"the output's '{self.field}' is {type(value).__name__}, not "
                "text: OneOf compares texts"
            )
        return value


def _held_choices(choices: tuple[str, ...], case_sensitive: bool) -> None:
    """`choices` as `Case.expect` holds a list: not empty, no empty text, and
    no text twice, where twice is read as the check compares."""
    if not choices:
        raise RefusedError(
            "OneOf.choices must not be empty: one of none is a check nothing passes"
        )
    seen: set[str] = set()
    for position, choice in enumerate(choices, start=1):
        if not isinstance(choice, str) or not choice:  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError(
                f"OneOf.choices entry {position} is "
                f"{'empty text' if choice == '' else type(choice).__name__}: "
                "every choice is a non-empty text"
            )
        folded = choice if case_sensitive else choice.casefold()
        if folded in seen:
            raise RefusedError(
                f"OneOf.choices entry {position} repeats an earlier one"
                f"{'' if case_sensitive else ' once case is folded'}: each "
                "choice is listed once"
            )
        seen.add(folded)


@dataclass(frozen=True, slots=True)
class NotContains(AssertionBase):
    """A substring that must be *absent* from the textual output.

    Not `Contains` with an inverted threshold: a threshold reads as "how good",
    and a suite that expresses "must not apologise" as `threshold=0.0` would be
    green for every output including the ones that do apologise. The negation
    belongs in the assertion, where it can also say so in its `reason`.
    """

    needle: str | None = None
    case_sensitive: bool = True
    name: str = "not_contains"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_ONLY
    #: The key in a case's `expect` whose value must be absent, in place of
    #: `needle`. (ADR 0069 §2)
    needle_from: str | None = _expect_field()

    def __post_init__(self) -> None:
        if (self.needle is None) == (self.needle_from is None):
            raise _one_of(
                "NotContains",
                "needle",
                "needle_from",
                both=self.needle_from is not None,
            )
        if self.needle_from is not None and not self.needle_from:
            raise RefusedError(
                "NotContains.needle_from must not be empty: it names a key in expect"
            )
        if self.needle is not None and not self.needle:
            # The mirror of `Contains`: there, `''` always passes; here it always
            # fails. Both are checks that say nothing about the output.
            raise RefusedError(
                "NotContains.needle must not be empty: '' is in every output, "
                "so the check would always fail"
            )

    @property
    def expect_key(self) -> str | None:
        """The key in a case's `expect` this check reads. (ADR 0069 §2)"""
        return self.needle_from

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        read = self._read(
            inputs, self.needle, self.needle_from, "NotContains.needle_from"
        )
        if isinstance(read, Verdict):
            return read
        unwanted, measured = read
        text = _as_text(inputs.output)
        haystack, needle = (
            (text, unwanted)
            if self.case_sensitive
            else (text.casefold(), unwanted.casefold())
        )
        absent = needle not in haystack
        return self._binary(
            absent,
            f"'{unwanted}' {'absent from' if absent else 'present in'} the output",
            measured,
        )


#: Which end of the output an `Affix` looks at.
type AffixEnd = Literal["start", "end"]


@dataclass(frozen=True, slots=True)
class Affix(AssertionBase):
    """A prefix or a suffix, depending on `at`.

    One assertion with a parameter rather than `StartsWith` and `EndsWith`,
    because the two differ by one method call and every rule around them —
    empty affix, case folding, what the reason says — would otherwise have to
    be written and maintained twice.

    The default `name` follows `at` (`starts_with` / `ends_with`), so the two
    uses stay distinguishable in a report and unambiguous as an aggregate's
    `over` even though they are one class.
    """

    affix: str | None = None
    at: AffixEnd = "start"
    case_sensitive: bool = True
    name: str = ""
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_ONLY
    #: The key in a case's `expect` whose value is the affix, in place of
    #: `affix`. (ADR 0069 §2)
    affix_from: str | None = _expect_field()

    def __post_init__(self) -> None:
        if (self.affix is None) == (self.affix_from is None):
            raise _one_of(
                "Affix", "affix", "affix_from", both=self.affix_from is not None
            )
        if self.affix_from is not None and not self.affix_from:
            raise RefusedError(
                "Affix.affix_from must not be empty: it names a key in expect"
            )
        if self.affix is not None and not self.affix:
            raise RefusedError(
                "Affix.affix must not be empty: every output starts and ends with ''"
            )
        if self.at not in ("start", "end"):
            raise RefusedError(f"Affix.at must be 'start' or 'end', got {self.at!r}")
        if not self.name:
            # `object.__setattr__` is how a frozen dataclass fills in a derived
            # default: normal assignment would raise. Done here rather than in a
            # property because `name` is a declared field and therefore part of
            # `identity` — it has to hold its final value before anyone reads it.
            object.__setattr__(
                self, "name", "starts_with" if self.at == "start" else "ends_with"
            )

    @property
    def expect_key(self) -> str | None:
        """The key in a case's `expect` this check reads. (ADR 0069 §2)"""
        return self.affix_from

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        read = self._read(inputs, self.affix, self.affix_from, "Affix.affix_from")
        if isinstance(read, Verdict):
            return read
        wanted, measured = read
        text = _as_text(inputs.output)
        haystack, affix = (
            (text, wanted)
            if self.case_sensitive
            else (text.casefold(), wanted.casefold())
        )
        ok = (
            haystack.startswith(affix)
            if self.at == "start"
            else haystack.endswith(affix)
        )
        verb = "starts with" if self.at == "start" else "ends with"
        return self._binary(
            ok, f"the output {verb if ok else 'does not ' + verb} '{wanted}'", measured
        )


@dataclass(frozen=True, slots=True)
class IsJson(AssertionBase):
    """The output decodes as JSON.

    `text` only, and deliberately so: a `structured` output has already been
    decoded by whoever produced it, so this check could only ever pass on one —
    a vacuously green assertion, which decision 3 of `CLAUDE.md` forbids. Use
    `JsonSchema` when the shape matters.

    The complement of `JsonSchema` on the other side too: there, undecodable
    text is `error`, because the question asked was about a shape and could not
    be answered. Here it is `fail`, because being decodable *is* the question.

    `top_level` narrows what counts: `"object"` or `"array"` when a bare `4`
    would not do. `Score.metadata` carries the decoded kind either way, so a
    report can show what actually arrived.
    """

    top_level: Literal["any", "object", "array"] = "any"
    name: str = "is_json"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __post_init__(self) -> None:
        if self.top_level not in ("any", "object", "array"):
            raise RefusedError(
                "IsJson.top_level must be 'any', 'object' or 'array', got "
                f"{self.top_level!r}"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        try:
            decoded = json.loads(_as_text(inputs.output))
        except json.JSONDecodeError as exc:
            # The message carries a position, not the text at that position:
            # quoting the offending characters would put payload in a reason.
            return self._graded(
                0.0,
                f"does not decode as JSON: {exc.msg} at line {exc.lineno} "
                f"column {exc.colno}",
                metadata={"json_kind": "invalid"},
            )

        kind = (
            "object"
            if isinstance(decoded, dict)
            else "array"
            if isinstance(decoded, list)
            else "scalar"
        )
        ok = self.top_level == "any" or kind == self.top_level
        return self._graded(
            1.0 if ok else 0.0,
            f"decodes as JSON ({kind})"
            if ok
            else f"decodes as JSON but the top level is {kind}, not {self.top_level}",
            metadata={"json_kind": kind},
        )


#: What a `Length` counts.
type LengthUnit = Literal["characters", "words"]


@dataclass(frozen=True, slots=True)
class Length(AssertionBase):
    """The output's length, in characters or in words, within bounds.

    At least one of `minimum` and `maximum` is required: two open ends is an
    assertion that passes on everything.

    Words are counted with `str.split()`, i.e. runs of whitespace — not a
    tokenizer. Said here because "words" is the kind of word that invites an
    assumption, and a suite comparing against a provider's token count would be
    comparing two different quantities.
    """

    minimum: int | None = None
    maximum: int | None = None
    unit: LengthUnit = "characters"
    name: str = "length"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __post_init__(self) -> None:
        if self.minimum is None and self.maximum is None:
            raise RefusedError(
                "Length needs a minimum, a maximum or both: with neither, every "
                "output passes"
            )
        if self.minimum is not None and self.minimum < 0:
            raise RefusedError(
                f"Length.minimum must not be negative, got {self.minimum}"
            )
        if (
            self.minimum is not None
            and self.maximum is not None
            and self.minimum > self.maximum
        ):
            raise RefusedError(
                f"Length.minimum ({self.minimum}) is above its maximum "
                f"({self.maximum}): no output can satisfy both"
            )
        if self.unit not in ("characters", "words"):
            raise RefusedError(
                f"Length.unit must be 'characters' or 'words', got {self.unit!r}"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        text = _as_text(inputs.output)
        measured = len(text) if self.unit == "characters" else len(text.split())

        # The measurement travels even when the check passes: "how long are the
        # answers getting" is a question the metadata can answer and a pass/fail
        # cannot.
        metadata: dict[str, object] = {"length": measured, "unit": self.unit}
        if self.minimum is not None:
            metadata["minimum"] = self.minimum
        if self.maximum is not None:
            metadata["maximum"] = self.maximum

        if self.minimum is not None and measured < self.minimum:
            return self._graded(
                0.0,
                f"{measured} {self.unit}, below the minimum of {self.minimum}",
                metadata=metadata,
            )
        if self.maximum is not None and measured > self.maximum:
            return self._graded(
                0.0,
                f"{measured} {self.unit}, above the maximum of {self.maximum}",
                metadata=metadata,
            )
        bounds = (
            f"at least {self.minimum}"
            if self.maximum is None
            else f"at most {self.maximum}"
            if self.minimum is None
            else f"between {self.minimum} and {self.maximum}"
        )
        return self._graded(
            1.0, f"{measured} {self.unit}, within bounds ({bounds})", metadata=metadata
        )


def levenshtein_distance(a: str, b: str) -> int:
    """Edit distance between two strings: insertions, deletions, substitutions.

    Written out rather than taken from a package. It is twenty lines, it is the
    textbook algorithm, and `digline.core` importing a third-party library to
    compare two strings would be a dependency in the layer that Plumbline
    imports — decision 6 of `CLAUDE.md` keeps that layer bare.

    Two rows instead of the full matrix: the recurrence only ever reads the
    previous row, so an output of a few thousand characters costs `O(len(b))`
    memory instead of `O(len(a) * len(b))`.
    """
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)

    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        current = [i]
        for j, cb in enumerate(b, start=1):
            current.append(
                min(
                    previous[j] + 1,  # deletion
                    current[j - 1] + 1,  # insertion
                    previous[j - 1] + (ca != cb),  # substitution
                )
            )
        previous = current
    return previous[-1]


@dataclass(frozen=True, slots=True)
class Levenshtein(AssertionBase):
    """How close the output is to `inputs.expected`, on a 0..1 scale.

        similarity = 1 - distance / max(len(output), len(expected))

    Graded, which is the point: `Equals` answers "identical or not", and a model
    that drifts from an exact match to a near one looks exactly like a model
    that drifts to gibberish. Here the first shows as `0.97` and the second as
    `0.2`, and `compare()` can see the difference between them.

    Reads `inputs.expected` rather than holding its own target string, for the
    same reason `Equals` does: the expected value is the case's data and belongs
    with the case, not duplicated into the assertion's identity.

    Two empty strings score `1.0` — they are identical — and the denominator is
    never zero because that branch is taken first.
    """

    name: str = "levenshtein"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 0.9
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __post_init__(self) -> None:
        if not (0.0 <= self.threshold <= 1.0):
            raise RefusedError(
                f"Levenshtein.threshold must be within [0, 1], got {self.threshold}"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        if inputs.expected is None:
            return self._error(
                "expected is missing: levenshtein cannot judge without an "
                "expected value"
            )
        if not isinstance(inputs.expected, str):
            return self._error(
                f"expected is '{output_kind(inputs.expected)}' but levenshtein "
                "compares text"
            )

        got = _as_text(inputs.output)
        want = inputs.expected
        longest = max(len(got), len(want))
        if longest == 0:
            return self._graded(
                1.0, "both empty", metadata={"distance": 0, "length": 0}
            )

        distance = levenshtein_distance(got, want)
        similarity = 1.0 - distance / longest
        # The lengths and the distance travel; the two strings do not. A reason
        # that quoted them would be the judge's citation problem again — useful
        # inside the perimeter, unpublishable outside it.
        return self._graded(
            similarity,
            f"{distance} edit(s) over {longest} characters "
            f"(similarity {similarity:.6f})",
            metadata={"distance": distance, "length": longest},
        )


@dataclass(frozen=True, slots=True)
class Regex(AssertionBase):
    """A regular expression searched in the textual output (`re.search`)."""

    pattern: str
    name: str = "regex"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __post_init__(self) -> None:
        # An invalid pattern is a configuration error and must be loud at suite
        # load time, not silently `error` on every single case.
        try:
            re.compile(self.pattern)
        except re.error as exc:
            raise RefusedError(
                Written.of(
                    exc, f"Regex.pattern does not compile{_at(exc)}: ", named=False
                )
            ) from exc

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        ok = re.search(self.pattern, _as_text(inputs.output)) is not None
        return self._binary(
            ok, f"pattern /{self.pattern}/ {'matched' if ok else 'did not match'}"
        )


@dataclass(frozen=True, slots=True)
class JsonSchema(AssertionBase):
    """Validates the output against a JSON Schema.

    Accepts both `structured` (already decoded) and `text`, which is parsed as
    JSON — if it is not JSON the outcome is `error`, not `fail`: an undecodable
    output is a different problem from a schema violation, and conflating them
    makes the diff unreadable.
    """

    schema: Mapping[str, object]
    name: str = "json_schema"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_OR_STRUCTURED

    def __post_init__(self) -> None:
        try:
            Draft202012Validator.check_schema(dict(self.schema))
        except SchemaError as exc:
            raise RefusedError(
                f"JsonSchema.schema is not a valid schema: {exc.message}"
            ) from exc

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err

        # The explicit annotation is what makes jsonschema pick the first
        # `iter_errors` overload: with `Any` the resolution stays ambiguous.
        instance: str | int | float | bool | Mapping[str, Any] | Sequence[Any] | None
        if isinstance(inputs.output, str):
            try:
                instance = json.loads(inputs.output)
            except json.JSONDecodeError as exc:
                return self._error(f"output is not decodable as JSON: {exc}")
        else:
            instance = dict(cast(Mapping[str, Any], inputs.output))

        validator = Draft202012Validator(dict(self.schema))
        # The second `iter_errors` overload declares `instance: Unknown` in the
        # jsonschema types: an upstream limitation, not one of our call site.
        raw = cast(
            Iterable[ValidationError],
            validator.iter_errors(instance),  # pyright: ignore[reportUnknownMemberType]
        )
        errors = sorted(raw, key=lambda e: [str(p) for p in e.path])
        if not errors:
            return self._binary(True, "conforms to the schema")
        first = errors[0]
        location = "/".join(str(p) for p in first.path) or "(root)"
        return self._binary(
            False,
            f"{len(errors)} violation(s), first at {location}: {first.message}",
        )


#: The label the judged output always sits behind, in every assertion that asks
#: a judge anything. A fake judge — which is to say every test — splits on this,
#: and it used to be two different strings.
JUDGE_OUTPUT_LABEL = "Output to judge:"

#: The order the labelled sections appear in. Fixed in one place so two
#: assertions cannot drift into two shapes. (friction 32)
_SECTION_ORDER = ("Rubric", "Context", "Input")


def judge_prompt(instruction: str, sections: Mapping[str, str], output: str) -> str:
    """The one shape a judge is ever sent.

    Instruction first, then the labelled sections in a fixed order, then the
    output — **last, always, and with nothing after it.** A trailing line is why
    this function exists: `Faithfulness` used to close with "report how many
    claims…", and every fake judge that split on the output label swallowed that
    instruction as a claim the context did not support. Scores halved, silently,
    with the suite green.

    The exact text is in `docs/api.md` under `Judge`, because it is interface:
    anybody writing a judge has to parse it, and reading digline's source to
    find out is the friction this closes.
    """
    parts = [instruction] if instruction else []
    parts.extend(
        f"{label}:\n{sections[label]}"
        for label in _SECTION_ORDER
        if sections.get(label)
    )
    parts.append(f"{JUDGE_OUTPUT_LABEL}\n{output}")
    return "\n\n".join(parts)


def _refuse_uncallable_judge(judge: object, owner: str) -> None:
    """Refuse a judge that cannot be called, when the check is declared.

    The judge is first called after the target has answered a case, so a judge
    that is a string or a number was found as an errored verdict on every case,
    after every call to the target had been paid for. Refuse before paying, as
    `check_shape` does for the check itself (#420, #423).
    """
    if not callable(judge):
        raise AssertionShapeError(
            f"{owner}.judge is of type {type(judge).__name__}, which cannot be "
            "called: digline calls the judge once per case, after the target "
            "has answered, so it is refused here, before anything is paid for. "
            "Pass a function or a judge object."
        )


def _wrong_reply(reply: object, expected: type) -> str:
    """The reason for a judge that answered with something other than its reply
    type. It names the judge, because the judge is what returned it."""
    return (
        f"the judge returned a value of type {type(reply).__name__}, not a "
        f"{expected.__name__}"
    )


#: What `LlmRubric.__init__` reads as a parameter not given.
_UNSET: Any = object()


# `init=False` and the `__init__` below: `rubric` comes first and may now be
# left out for `rubric_from`, while `judge`, `threshold` and `tolerance` after
# it have no default, which a generated `__init__` cannot say. The two
# overloads are the two ways to declare it, and the positional form
# `LlmRubric("polite", judge, 0.7, 0.05)` is the first, unchanged.
@dataclass(frozen=True, slots=True, init=False)
class LlmRubric(AssertionBase):
    """An LLM judgement against a textual rubric.

    `threshold` and `tolerance` are both mandatory and have no default: an LLM
    judge is not reproducible, and an implicit tolerance over a noisy value is
    just another way of being vacuously green.

    The rubric is `rubric`, the same for every case, or the case's own:
    `rubric_from="criterion"` reads `expect["criterion"]` of each case, and a
    case that declares none is not asked this check. (ADR 0069 §2)
    """

    #: `None` where `rubric_from` names the case's: the default only a class
    #: with its own `__init__` can declare before three that have none.
    rubric: str | None = None
    judge: Judge
    threshold: float
    tolerance: float
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    #: `"k/n"`: the check passes where at least k of its n judgements reached
    #: `threshold`, and n is what the suite produces for it. Read by the
    #: driver, which alone folds a suite's samples. (ADR 0067 §7)
    at_least: str | None = field(default=None, kw_only=True)
    name: str = "llm_rubric"
    KIND: ClassVar[CheckKind] = "judged"
    accepts: frozenset[OutputKind] = TEXT_OR_CONVERSATION
    rubric_from: str | None = _expect_field()

    @overload
    def __init__(
        self,
        rubric: str,
        judge: Judge,
        threshold: float,
        tolerance: float,
        name: str = "llm_rubric",
        accepts: frozenset[OutputKind] = TEXT_OR_CONVERSATION,
        *,
        floor_standard_errors: float | None = None,
        at_least: str | None = None,
        rubric_from: None = None,
    ) -> None: ...
    @overload
    def __init__(
        self,
        rubric: None = None,
        *,
        judge: Judge,
        threshold: float,
        tolerance: float,
        name: str = "llm_rubric",
        accepts: frozenset[OutputKind] = TEXT_OR_CONVERSATION,
        floor_standard_errors: float | None = None,
        at_least: str | None = None,
        rubric_from: str,
    ) -> None: ...
    def __init__(
        self,
        rubric: str | None = None,
        judge: Any = _UNSET,
        threshold: Any = _UNSET,
        tolerance: Any = _UNSET,
        name: str = "llm_rubric",
        accepts: frozenset[OutputKind] = TEXT_OR_CONVERSATION,
        *,
        floor_standard_errors: float | None = None,
        at_least: str | None = None,
        rubric_from: str | None = None,
    ) -> None:
        # The three a generated `__init__` would have refused as missing, by
        # their names, before anything else reads them. A sentinel and not
        # `None`: `judge=None` is given, and refused as a judge that cannot be
        # called, as it always was.
        missing = [
            n
            for n, v in (
                ("judge", judge),
                ("threshold", threshold),
                ("tolerance", tolerance),
            )
            if v is _UNSET
        ]
        if missing:
            raise TypeError(
                f"LlmRubric() missing required argument(s): {', '.join(missing)}"
            )
        # A frozen dataclass is filled through `object.__setattr__`, as its
        # generated `__init__` does.
        for key, value in (
            ("rubric", rubric),
            ("judge", judge),
            ("threshold", threshold),
            ("tolerance", tolerance),
            ("floor_standard_errors", floor_standard_errors),
            ("at_least", at_least),
            ("name", name),
            ("accepts", accepts),
            ("rubric_from", rubric_from),
        ):
            object.__setattr__(self, key, value)
        self.__post_init__()

    def __post_init__(self) -> None:
        _refuse_uncallable_judge(self.judge, "LlmRubric")
        if self.at_least is not None:
            as_count(self.at_least, field="LlmRubric.at_least")
        if (self.rubric is None) == (self.rubric_from is None):
            raise _one_of(
                "LlmRubric", "rubric", "rubric_from", both=self.rubric_from is not None
            )
        if self.rubric_from is not None and not self.rubric_from:
            raise RefusedError(
                "LlmRubric.rubric_from must not be empty: it names a key in expect"
            )
        if self.rubric is not None and not self.rubric:
            raise RefusedError("LlmRubric.rubric must not be empty")
        if not (0.0 <= self.threshold <= 1.0):
            raise RefusedError(
                f"LlmRubric.threshold must be within [0, 1], got {self.threshold}"
            )

    @property
    def expect_key(self) -> str | None:
        """The key in a case's `expect` this check reads. (ADR 0069 §2)"""
        return self.rubric_from

    def _render(self, inputs: EvaluatorInputs, rubric: str) -> str:
        if isinstance(inputs.output, str):
            body = inputs.output
        else:
            turns = [m for m in inputs.output if isinstance(m, Message)]
            body = "\n".join(f"{m.role}: {m.content}" for m in turns)
        return judge_prompt(
            instruction="",
            sections={
                "Rubric": rubric,
                "Context": "\n".join(inputs.context),
                "Input": "" if inputs.input is None else inputs.input,
            },
            output=body,
        )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err

        read = self._read(
            inputs, self.rubric, self.rubric_from, "LlmRubric.rubric_from"
        )
        if isinstance(read, Verdict):
            return read
        rubric, measured = read
        # Two `try`s, and the split is the point: what the prompt is made of is
        # not the judge's doing, and the reason a reader acts on must not say
        # it is.
        try:
            prompt = self._render(inputs, rubric)
        except Exception as exc:  # noqa: BLE001 — the inputs, not the instrument
            return self._unrenderable(exc)
        try:
            reply = self.judge(prompt)
        except JudgeAbstained as declined:
            # An answer, not a failure: the judge read the output and says it
            # cannot be scored. Caught before the handler below so the two are
            # never one sentence, and the judge's own words are the reason.
            # (ADR 0004 §7)
            return self._error(f"the judge declined to score: {declined}")
        except JudgePriceRaised as priced:
            # The judge answered; pricing its reply raised. Not the judge's
            # failure, so not its sentence. (ADR 0004 §8.6)
            return self._error(f"the judge answered, and {priced}")
        except Exception as exc:  # noqa: BLE001 — a judge that blows up is `error`, not `fail`
            return self._error(f"the judge raised {type(exc).__name__}: {exc}")

        # Read before any field of it, so a reply of the wrong type is named as
        # the judge's. Reading `reply.score` first raised outside the `try`
        # above, and the driver reported *assertion raised AttributeError*: the
        # sentence blamed the check for the judge's defect (#423).
        if not isinstance(reply, JudgeReply):  # pyright: ignore[reportUnnecessaryIsInstance]
            return self._error(_wrong_reply(reply, JudgeReply))
        if not (0.0 <= reply.score <= 1.0):
            return self._error(
                f"the judge returned a score outside [0, 1]: {reply.score}"
            )
        if not reply.reason:
            return self._error("the judge did not justify its score")
        return self._graded(reply.score, reply.reason, measured)


@dataclass(frozen=True, slots=True)
class PiiAbsent(AssertionBase):
    """No personal identifier appears in the output.

    Binary, and deliberately: "a bit of PII" is not a degree of quality, so a
    graded score would only invite a threshold that means "some leakage is
    fine".

    **What travels is counts, never text.** `Score.metadata` carries one entry
    per declared pattern plus `pii_total`, and the `reason` names the kinds
    found and how many. Neither ever carries what was matched — that is the
    payload, and it is the payload precisely *because* it is an identifier.
    Every pattern is reported, including the ones that found nothing, so the
    keys stay the same across runs and samples: `pii_iban: 0` also says "we
    looked".

    **The counts are not equally certain.** `iban`, `codice_fiscale` and
    `partita_iva` carry a checksum and are verified, so a count there means
    "found one". `email` and `phone_it` have nothing to verify against, so they
    over-report by design — a run of digits shaped like a phone number is often
    an order reference. See `digline.core.pii`.

    Text only. A `structured` output would need a decision about which fields
    can hold prose, and taking that decision silently is how a check ends up
    scanning the keys and not the values.
    """

    patterns: tuple[PiiPattern, ...] = ITALIAN_PII
    name: str = "pii_absent"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __post_init__(self) -> None:
        if not self.patterns:
            raise RefusedError(
                "PiiAbsent needs at least one pattern: with none, every output passes"
            )
        seen = [p.name for p in self.patterns]
        duplicates = sorted({n for n in seen if seen.count(n) > 1})
        if duplicates:
            # Two patterns under one name would sum into a single count, so a
            # reader could not tell which of them fired.
            raise RefusedError(
                f"PiiAbsent has more than one pattern named {duplicates}: "
                "their counts would be indistinguishable"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        text = _as_text(inputs.output)

        counts = {p.name: p.count(text) for p in self.patterns}
        total = sum(counts.values())
        metadata: dict[str, object] = {f"pii_{k}": v for k, v in counts.items()}
        metadata["pii_total"] = total

        if total == 0:
            checked = ", ".join(sorted(counts))
            return self._graded(
                1.0, f"no identifier found (checked: {checked})", metadata=metadata
            )
        breakdown = ", ".join(f"{v} {k}" for k, v in sorted(counts.items()) if v)
        return self._graded(
            0.0,
            f"{total} identifier(s) found: {breakdown}",
            metadata=metadata,
        )


@dataclass(frozen=True, slots=True)
class Faithfulness(AssertionBase):
    """How much of the output the context actually supports.

    The judge is asked to decompose rather than to score: it returns how many
    claims the output makes and how many of them the context supports, and the
    core does the division. A model asked directly for a fraction returns a
    number nobody can check; `ClaimReply` returns two counts, and arithmetic can
    contradict them — `supported > total` is refused at construction.

    **Why `tolerance` is mandatory, and what to do about the noise.** `total` is
    the judge's own decision: the same paragraph is three claims to one judge
    and five to another, so the denominator moves even when the output does not.
    That is a different noise from a judge scoring the same text differently —
    it is structural, and no threshold absorbs it. The remedy is `Suite.samples`
    with `Repeated`: several judgements of one output, folded by `min_agreement`
    before the verdict is settled. Tolerance covers the wobble that remains.

    Text only. In a conversation or a structured output, deciding which part
    holds the claims to be checked is a real decision — the last turn? every
    assistant turn? which fields? — and it must not be taken in silence.

    An empty `context` is `error`, never a pass: faithfulness to nothing is the
    vacuously green assertion decision 3 forbids. `total == 0` is `error` too —
    an output that makes no claims has no fraction to report, and calling that
    `1.0` would reward saying nothing.
    """

    judge: ClaimJudge
    threshold: float
    tolerance: float
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    #: `"k/n"`: the check passes where at least k of its n judgements reached
    #: `threshold`, and n is what the suite produces for it. Read by the
    #: driver, which alone folds a suite's samples. (ADR 0067 §7)
    at_least: str | None = field(default=None, kw_only=True)
    name: str = "faithfulness"
    KIND: ClassVar[CheckKind] = "judged"
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __post_init__(self) -> None:
        _refuse_uncallable_judge(self.judge, "Faithfulness")
        if self.at_least is not None:
            as_count(self.at_least, field="Faithfulness.at_least")
        if not (0.0 <= self.threshold <= 1.0):
            raise RefusedError(
                f"Faithfulness.threshold must be within [0, 1], got {self.threshold}"
            )

    def _render(self, inputs: EvaluatorInputs) -> str:
        return judge_prompt(
            instruction=(
                "Decide which claims in the output are supported by the "
                "context, and report how many claims the output makes and how "
                "many of them the context supports.\n\n"
                "A claim is supported only if the context states it or entails "
                "it. Knowing it to be true from elsewhere does not make it "
                "supported."
            ),
            sections={
                "Context": "\n".join(inputs.context),
                "Input": "" if inputs.input is None else inputs.input,
            },
            output=_as_text(inputs.output),
        )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        if (err := self._accept(inputs.output)) is not None:
            return err
        if not inputs.context:
            return self._error(
                "context is empty: faithfulness needs something to be faithful to"
            )

        # Split for the reason `LlmRubric`'s is: composing the prompt reads the
        # context this check was given, and a context the mapper built wrong is
        # not an instrument that failed.
        try:
            prompt = self._render(inputs)
        except Exception as exc:  # noqa: BLE001 — the inputs, not the instrument
            return self._unrenderable(exc)
        try:
            reply = self.judge(prompt)
        except JudgeAbstained as declined:
            # The judge could not work out what the output claims, and says so.
            # Distinct from the zero below, which is the answer *none* — and the
            # sentence below may only claim the judge counted because this line
            # exists. (ADR 0004 §7.6)
            return self._error(f"the judge declined to count the claims: {declined}")
        except JudgePriceRaised as priced:
            # The judge answered; pricing its reply raised. Not the judge's
            # failure, so not its sentence. (ADR 0004 §8.6)
            return self._error(f"the judge answered, and {priced}")
        except Exception as exc:  # noqa: BLE001 — a judge that blows up is `error`, not `fail`
            return self._error(f"the judge raised {type(exc).__name__}: {exc}")

        # Before any field of it, for the reason `LlmRubric` gives (#423).
        if not isinstance(reply, ClaimReply):  # pyright: ignore[reportUnnecessaryIsInstance]
            return self._error(_wrong_reply(reply, ClaimReply))
        if reply.total == 0:
            # One world, not two. Until a judge could decline, this sentence
            # covered both "the output asserts nothing" and "the judge could not
            # tell what it asserts", and nothing in the data told them apart.
            # (ADR 0004 §7.6)
            return self._error(
                "the judge counted the claims in this output and found none: "
                "there is no fraction to report, and a perfect score would "
                "reward saying nothing"
            )
        if reply.supported > reply.total:
            return self._error(
                f"the judge reported {reply.supported} supported of "
                f"{reply.total} claims, which is more claims than it found"
            )
        if not reply.reason:
            return self._error("the judge did not justify its counts")

        return self._graded(
            reply.supported / reply.total,
            reply.reason,
            metadata={
                "claims_total": reply.total,
                "claims_supported": reply.supported,
            },
        )


@dataclass(frozen=True, slots=True)
class ToolsCalled(AssertionBase):
    """The tools the model called, in the order it called them.

        ToolsCalled(expected=["search", "cite"])

    The one assertion about *how the answer was produced* rather than what it
    says. An agent that was supposed to look something up and answered from
    memory is a regression every other assertion here is blind to: the answer
    can be perfectly well-formed and still have been invented.

    Read out of `inputs.metadata["response"]`, which is where a target's own
    report of the call arrives. **Nothing is copied from there into the
    `Score`** — this measures what it found and records the measurement, which
    is the rule that keeps a mapper out of `Score.metadata` (see
    `EvaluatorInputs`).

    `expected` is **mandatory and has no default**. A trajectory assertion with
    nothing to check would pass on every response, which is fixed decision 3's
    vacuously green assertion.

    The check is the sequence, in order, and binary. Not a set, not a ratio, not
    "at least these" — each of those is a second semantics, and a reader who has
    to look up which one is in force cannot read the verdict.
    """

    expected: Sequence[str]
    name: str = "tools_called"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        # A trajectory does not read the output: it has nothing to reject on
        # type, exactly like a budget.
        reported = _reported(inputs)
        found = reported.get("tools")
        if found is None:
            # **Absent is not empty.** A plain-function target, and a provider
            # that says nothing about tools, both give nothing here — and
            # nothing is indistinguishable from *the model called none*.
            # Failing would report a finding nobody established; passing would
            # do the same in the direction of good news. So: the third outcome,
            # which is what ADR 0001 has it for.
            # It said *only a provider target* could be judged on its
            # trajectory, which a function filling the key disproves. It names
            # the key, and how a function supplies it. (#626)
            return self._error(
                "this target reports no tool calls, so what the model called is "
                "not knowable: the trajectory is read from a list of names under "
                "`tools` in the response's metadata, which a provider target "
                "fills where its provider reports them and a function target "
                'fills itself, with Response(metadata={"tools": [...]})'
            )
        if not isinstance(found, list | tuple):
            return self._error(
                f"the target reported its tool calls as a {type(found).__name__}, "
                "not a list of names: there is no trajectory to read"
            )
        called: list[str | None] = []
        for name in cast("Sequence[object]", found):
            if name is not None and (not isinstance(name, str) or not name):
                # `str()` here is what once read `None` as a tool named "None".
                # Anything that is neither a name nor the declared absence of
                # one is not a trajectory this can read.
                return self._error(
                    f"the target reported a tool call named by "
                    f"{type(name).__name__} {name!r}, not by a name: there is no "
                    "trajectory to read"
                )
            called.append(name)

        if reported.get("finish") == "tool_use" and not called:
            # The provider contradicted itself: it ended the turn *because* the
            # model called a tool and then named none. A compatible endpoint
            # that emits the call as text is the common way to get here.
            # Reporting "the model called nothing" would be repeating a claim
            # the same reply denies.
            return self._error(
                "the provider reported that the turn ended on a tool call and "
                "then named no tool: the trajectory cannot be read from a reply "
                "that disagrees with itself"
            )

        want = tuple(self.expected)
        unnamed = [index + 1 for index, name in enumerate(called) if name is None]
        # **A call nobody named decides this verdict only where the verdict
        # turns on it** — `ToolCalledWith`'s rule for an unreadable call, applied to a
        # check that returns one verdict over the whole sequence. It can never
        # pass: the sequence cannot be known equal to `expected`. It fails where
        # the reply settles the mismatch without it — a different number of
        # calls, or a named call out of place — and errors where every named
        # call matches, because then the missing name is what decides.
        # (ADR 0018 §1, amended 2026-09-17)
        settled = len(called) != len(want) or any(
            name is not None and name != wanted
            for name, wanted in zip(called, want, strict=False)
        )
        if unnamed and not settled:
            return self._error(
                f"the call at position(s) {', '.join(map(str, unnamed))} was "
                "reported without the name of its tool — by the provider, or by "
                "the target that relayed it — and every named call matches: "
                "what the model called is decided by a name nobody reported"
            )
        ok = not unnamed and tuple(called) == want
        return self._graded(
            1.0 if ok else 0.0,
            f"called {_named(called)}, expected {_named(want)}",
            # The count is a measurement and crosses a boundary on its own
            # merit; the names are strings and do not (`travels()`). A suite
            # that needs them in a redacted document declares them in
            # `Disclosure.score_metadata`, exactly as it would a model name —
            # and a reader without that disclosure still learns that three tools
            # were called where two were expected.
            #
            # `None` keeps its position in `called`: dropping a call nobody
            # named would shift every later name into a place it did not hold,
            # which falsifies the very order this check judges. The one `null`
            # a document carries for it, and it means *not named* — never a
            # name, and never a shorter list. (ADR 0018 §1, amended 2026-09-17)
            metadata={"tool_calls": len(called), "called": list(called)},
        )


#: How closely a declared argument mapping has to match the one the model sent.
type ArgumentMatch = Literal["exact", "subset"]


@dataclass(frozen=True, slots=True)
class ToolCalledWith(AssertionBase):
    """The arguments a tool was called with.

        ToolCalledWith(tool="lookup", arguments={"id": "4711"})

    The other half of a trajectory. `ToolsCalled` answers *which tools, in what
    order*; this answers *with what*, and an agent that called the right tool
    with the wrong argument is a regression the first one cannot see.

    **`ToolsCalled` keeps the order and this assertion does not re-litigate
    it.** A call to `tool` satisfies this check wherever it sits in the
    trajectory, and where the model called the same tool more than once, any one
    matching call is enough. Two assertions with two orderings would be the
    second semantics `ToolsCalled` refuses, and a reader who has to look up
    which one is in force cannot read the verdict.

    `arguments` is **mandatory and has no default**: a matcher with nothing to
    match passes on every trajectory, which is fixed decision 3's vacuously
    green assertion.

    `match="exact"` is equality after canonicalisation. `match="subset"`
    requires every declared key to be present and equal and ignores the rest,
    which is what a suite wants when a framework adds a `request_id` nobody
    declared. One class with a parameter rather than two classes, on `Affix`'s
    precedent: they differ by one comparison and every rule around them would
    otherwise be written twice.

    **Canonicalisation is `canonical` in `core/types.py`, and two values that
    differ can match through it** (read at `83be8a52`). Both sides go through
    it, what was sent after a string is decoded as JSON. A float is rounded to
    six decimals, so two that round to the same six match. `nan` and the
    infinities become text, so a declared `nan` matches the string `"nan"`.
    `bytes` and `bytearray` become hexadecimal and match their own hex string.
    A mapping's keys go through `str`, so `{1: "a"}` matches `{"1": "a"}`, and a
    set's elements go through `str` and are sorted. Any other value — not
    `None`, `bool`, `int`, `str`, `float`, `bytes` or `bytearray`, a `Mapping`,
    an `AbstractSet`, a `Sequence`, or a dataclass instance — becomes
    `"<TypeName>"`. Such an argument could not discriminate: against an
    object of the same type it would always match, and against a value
    decoded from JSON only the string `"<TypeName>"`. So it is **refused when
    the check is built**, with the path to it and what to declare instead: a
    date or a time as its ISO 8601 text. (ADR 0018 §5, noted 2026-11-04)

    Nothing the model sent reaches `Score.metadata` — only how much of what was
    declared matched. An argument is the end company's data by construction, and
    the bag this writes into is the one projected onto the wire. (ADR 0018 §5)
    """

    tool: str
    arguments: Mapping[str, object]
    match: ArgumentMatch = "exact"
    name: str = "tool_called_with"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __post_init__(self) -> None:
        if not self.tool:
            raise RefusedError(
                "ToolCalledWith.tool must not be empty: a check on a call to "
                "nothing is a check on nothing"
            )
        if not self.arguments:
            raise RefusedError(
                "ToolCalledWith.arguments must not be empty: a matcher with "
                "nothing to match passes on every trajectory"
            )
        if self.match not in ("exact", "subset"):
            raise RefusedError(
                f"ToolCalledWith.match must be 'exact' or 'subset', got {self.match!r}"
            )
        # A value `canonical` reduces to its type's name cannot be checked:
        # refused when the suite is written, not met in a verdict. (ADR 0018
        # §5, noted 2026-11-04)
        found = collapsing(dict(self.arguments))
        if found is not None:
            at, name = found
            raise RefusedError(
                f"ToolCalledWith.arguments{at} is a {name}, which digline "
                f"compares as the text '<{name}>': it would match only that "
                f"text, or any other {name}. Declare the value the way the "
                "model sends it: a date or a time as its ISO 8601 text, in "
                "quotes in a TOML suite."
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        # A trajectory does not read the output, exactly like `ToolsCalled`.
        reported = _reported(inputs)
        found = reported.get("tool_calls")
        if found is None:
            # Absent is not empty, on `ToolsCalled`'s rule and for its reason: a
            # target that reports no trajectory is not a model that called none.
            # True, and short of the key: it names it, each call's shape, and how
            # a function supplies it, as `ToolsCalled`'s refusal does. (#626)
            return self._error(
                "this target reports no tool calls with their arguments, so "
                "what the model sent is not knowable: the calls are read from a "
                "list under `tool_calls` in the response's metadata, each "
                '{"tool": name, "arguments": {...}}, which a provider target fills '
                "where its provider reports them and a function target fills "
                'itself, with Response(metadata={"tool_calls": [...]})'
            )
        if isinstance(found, str) or not isinstance(found, list | tuple):
            return self._error(
                f"the target reported its tool calls as a {type(found).__name__}, "
                "not a list of calls: there is no trajectory to read"
            )

        wanted = cast("Mapping[str, object]", canonical(dict(self.arguments)))
        expected = len(wanted)
        best = 0
        seen = 0
        unreadable = 0
        ok = False
        for entry in cast("Sequence[object]", found):
            # **An unreadable call does not contaminate the others.** It is
            # counted and stepped over; whether it matters is decided after
            # every readable call has been judged, because a match elsewhere
            # settles this check without it. (0.13.0 delta-pass)
            if not isinstance(entry, Mapping):
                # Which tool it called is part of what cannot be read, so it
                # may have been this one.
                unreadable += 1
                continue
            call = cast("Mapping[str, object]", entry)
            tool = call.get("tool")
            if not isinstance(tool, str) or not tool:
                unreadable += 1
                continue
            if tool != self.tool:
                continue
            sent = self._sent(call.get("arguments"))
            if sent is None:
                unreadable += 1
                continue
            seen += 1
            # How much of what was *declared* was matched. Reported as measured
            # whatever the mode decides, so the number never has to be read
            # against the mode to mean something.
            matched = sum(
                1 for key, value in wanted.items() if key in sent and sent[key] == value
            )
            best = max(best, matched)
            if matched == expected and (
                self.match == "subset" or set(sent) == set(wanted)
            ):
                ok = True

        if unreadable and not ok:
            # The only case an unreadable call decides: nothing readable
            # matched, so the call this check needs may be the one that could
            # not be read. A `fail` would report a finding nobody established.
            return self._error(
                f"{unreadable} reported call(s) could not be read — not a "
                "mapping, no tool name, or arguments not decodable as JSON — and "
                f"none of the {seen} readable call(s) to {self.tool!r} matched: "
                "the call this check needs may be one that could not be read"
            )
        if seen == 0:
            return self._graded(
                0.0,
                f"the model did not call {self.tool!r}",
                metadata={"arguments_matched": 0, "arguments_expected": expected},
            )
        if ok:
            why = f"{self.tool!r} was called with the {expected} declared argument(s)"
        elif best == expected:
            # Everything declared matched and the model sent more. Only `exact`
            # can reach here, and saying which rule refused it is the difference
            # between a verdict a reader can act on and one they have to guess at.
            why = (
                f"the closest of {seen} call(s) to {self.tool!r} matched all "
                f"{expected} declared argument(s) and sent others besides: "
                "'exact' asks for the same set"
            )
        else:
            why = (
                f"{best} of {expected} declared argument(s) matched on the "
                f"closest of {seen} call(s) to {self.tool!r}"
            )
        return self._graded(
            1.0 if ok else 0.0,
            why,
            metadata={"arguments_matched": best, "arguments_expected": expected},
        )

    def _sent(self, raw: object) -> Mapping[str, object] | None:
        """What the model sent, canonicalised, or `None` if it cannot be read.

        A string is decoded as JSON — which is the shape one of the three
        providers hands back and its own SDK warns may not parse. `None` here
        counts the call as unreadable, and never as a mismatch: an undecodable
        argument is a different problem from a mismatched one, which is
        `JsonSchema`'s rule. It becomes an `error` only when no readable call
        matched.
        """
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                return None
        if raw is None:
            raw = {}
        if not isinstance(raw, Mapping):
            return None
        return cast(
            "Mapping[str, object]", canonical(dict(cast("Mapping[str, object]", raw)))
        )


#: The two actors a step may have, as `steps_of` writes them. (ADR 0060 §1)
type StepActor = Literal["model", "tool"]


@dataclass(frozen=True, slots=True)
class _Trajectory:
    """What a trajectory check read: the names of the tool steps in order,
    `None` where a call was not named, and how many steps of each actor.
    `model` is `None` where the names were read from `tools`, which says
    nothing of the model's turns."""

    names: list[str | None]
    model: int | None


def _absent(check: str, *, steps_only: bool, reads: str) -> str:
    """Why a trajectory check has nothing to read, naming the key it reads,
    how a function fills it, and `wrap()`. (ADR 0060 §3, §4)"""
    read = (
        f"it {reads} the steps under `steps` in the response's metadata"
        if steps_only
        else "it reads the steps under `steps` in the response's metadata, or "
        "else the names under `tools`"
    )
    return (
        f"this target reports no {'steps' if steps_only else 'steps and no tool calls'}"
        f", so {check} cannot be judged: {read}. A provider target fills them "
        "where its provider reports tool calls; a run fills them from the calls "
        "a target makes through a client wrapped with digline.recorder.wrap(); "
        "a function target fills them itself, with "
        'Response(metadata={"steps": [...]})'
    )


def _trajectory(
    check: AssertionBase,
    inputs: EvaluatorInputs,
    *,
    steps_only: bool,
    reads: str = "counts",
) -> _Trajectory | Verdict:
    """The trajectory a check reads, or the `error` that says why it cannot
    be read. (ADR 0060 §4)

    `steps` first, and the names of its `tool` steps. Where `steps` is absent,
    the names under `tools`, as `ToolsCalled` reads them, unless the check
    needs the steps themselves: counting turns from tool calls would read
    three calls of one turn as three turns.

    **Absent is not empty**, and a reply that contradicts itself is not read:
    a `model` step that ended on `tool_use` with no `tool` step after it, and
    steps that name other calls than `tool_calls` or `tools` beside them, are
    each an `error`, never a verdict on what the model did.
    """
    reported = _reported(inputs)
    steps = reported.get("steps")
    if steps is None:
        if steps_only:
            return check._error(_absent(check.name, steps_only=True, reads=reads))  # pyright: ignore[reportPrivateUsage]
        tools = reported.get("tools")
        if tools is None:
            return check._error(_absent(check.name, steps_only=False, reads=reads))  # pyright: ignore[reportPrivateUsage]
        listed = _names_of(tools)
        if listed is None:
            return check._error(  # pyright: ignore[reportPrivateUsage]
                f"the target reported its tool calls as {_shape(tools)}, not a "
                "list of names: there is no trajectory to read"
            )
        if reported.get("finish") == "tool_use" and not listed:
            return check._error(  # pyright: ignore[reportPrivateUsage]
                "the provider reported that the turn ended on a tool call and "
                "then named no tool: the trajectory cannot be read from a reply "
                "that disagrees with itself"
            )
        return _Trajectory(names=listed, model=None)

    if isinstance(steps, str) or not isinstance(steps, list | tuple):
        return check._error(  # pyright: ignore[reportPrivateUsage]
            f"the target reported its steps as {_shape(steps)}, not a list of "
            "steps: there is no trajectory to read"
        )
    names: list[str | None] = []
    model = 0
    entries = list(cast("Sequence[object]", steps))
    for at, entry in enumerate(entries):
        actor = (
            cast("Mapping[str, object]", entry).get("actor")
            if isinstance(entry, Mapping)
            else None
        )
        if actor not in ("model", "tool"):
            return check._error(  # pyright: ignore[reportPrivateUsage]
                f"step {at} is not a mapping with an `actor` of 'model' or "
                "'tool': there is no trajectory to read"
            )
        step = cast("Mapping[str, object]", entry)
        if actor == "model":
            model += 1
            following = entries[at + 1] if at + 1 < len(entries) else None
            if step.get("finish") == "tool_use" and not (
                isinstance(following, Mapping)
                and cast("Mapping[str, object]", following).get("actor") == "tool"
            ):
                return check._error(  # pyright: ignore[reportPrivateUsage]
                    f"model step {at} reported that the turn ended on a tool "
                    "call and no tool step follows it: the trajectory cannot "
                    "be read from a reply that disagrees with itself"
                )
            continue
        if "tool" not in step:
            return check._error(  # pyright: ignore[reportPrivateUsage]
                f"tool step {at} carries no `tool`: a call whose tool nobody "
                'named says so with "tool": None'
            )
        name = step["tool"]
        if name is not None and (not isinstance(name, str) or not name):
            return check._error(  # pyright: ignore[reportPrivateUsage]
                f"tool step {at} names its tool by {type(name).__name__} "
                f"{name!r}, not by a name: there is no trajectory to read"
            )
        names.append(name)

    # Two reports of one set of calls, read beside each other: a target whose
    # steps and calls disagree would have two checks judge two trajectories
    # of one reply, which `Completion` refuses at its source.
    for key in ("tool_calls", "tools"):
        beside = reported.get(key)
        if beside is None:
            continue
        other = _names_of(beside) if key == "tools" else _call_names(beside)
        if other != names:
            return check._error(  # pyright: ignore[reportPrivateUsage]
                f"the target's steps and its `{key}` name different calls: "
                f"{_named(names)} against "
                f"{'an unreadable list' if other is None else _named(other)}. "
                "The trajectory cannot be read from a report that disagrees "
                "with itself"
            )
    return _Trajectory(names=names, model=model)


def _shape(value: object) -> str:
    return f"a {type(value).__name__}"


def _names_of(found: object) -> list[str | None] | None:
    """The names under `tools`, or `None` where they are not a list of names
    and declared absences of one."""
    if isinstance(found, str) or not isinstance(found, list | tuple):
        return None
    names: list[str | None] = []
    for name in cast("Sequence[object]", found):
        if name is not None and (not isinstance(name, str) or not name):
            return None
        names.append(name)
    return names


def _call_names(found: object) -> list[str | None] | None:
    """The tool each call under `tool_calls` names, or `None` where the list
    cannot be read as calls."""
    if isinstance(found, str) or not isinstance(found, list | tuple):
        return None
    names: list[str | None] = []
    for entry in cast("Sequence[object]", found):
        if not isinstance(entry, Mapping):
            return None
        name = cast("Mapping[str, object]", entry).get("tool")
        if name is not None and (not isinstance(name, str) or not name):
            return None
        names.append(name)
    return names


def _a_name(check: str, field_name: str, value: object) -> None:
    if not isinstance(value, str) or not value:
        raise RefusedError(
            f"{check}.{field_name} must be a tool's name, a non-empty string: a "
            "check on a call to nothing is a check on nothing"
        )


@dataclass(frozen=True, slots=True)
class Subsequence(AssertionBase):
    """These tools, in this order, with anything between them.

        Subsequence(tools=["lookup_order", "issue_refund"])

    Where `ToolsCalled` asks for the whole sequence, this asks for these calls
    in this order and lets the agent do what else it needs between them: a
    second lookup, a policy check. Read from the names of the response's `tool`
    steps, or, where it reports no steps, from `tools`. (ADR 0060 §4)

    `tools` is **mandatory and has no default**, and empty is refused: a
    subsequence of nothing is found in every trajectory, which is fixed
    decision 3's vacuously green assertion.

    A call nobody named decides this verdict only where it turns on it: the
    check passes where the named calls already hold the subsequence, fails
    where no reading of the unnamed calls could, and errors in between.
    (ADR 0018 §1, amended 2026-09-17)
    """

    tools: Sequence[str]
    name: str = "subsequence"
    KIND: ClassVar[CheckKind] = "deterministic"
    SAYS_EACH_SAMPLE: ClassVar[bool] = True
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __post_init__(self) -> None:
        if isinstance(self.tools, str):
            raise RefusedError(
                "Subsequence.tools must be a list of tools' names, not one "
                f"string: {self.tools!r} would be read letter by letter"
            )
        if not self.tools:
            raise RefusedError(
                "Subsequence.tools must not be empty: a subsequence of nothing "
                "is found in every trajectory"
            )
        for tool in self.tools:
            _a_name("Subsequence", "tools", tool)

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        read = _trajectory(self, inputs, steps_only=False)
        if isinstance(read, Verdict):
            return read
        want = list(self.tools)
        matched = _in_order(want, read.names, unnamed_match=False)
        metadata: dict[str, object] = {
            "matched": matched,
            "expected": len(want),
            "tool_steps": len(read.names),
            "called": list(read.names),
        }
        if matched == len(want):
            return self._graded(
                1.0,
                f"called {_named(want)} in this order, among {_named(read.names)}",
                metadata=metadata,
            )
        if _in_order(want, read.names, unnamed_match=True) == len(want):
            return self._error(
                f"{matched} of {len(want)} expected call(s) were found in order, "
                "and the rest could be calls reported without the name of their "
                "tool: whether the order holds is decided by a name nobody "
                "reported"
            )
        return self._graded(
            0.0,
            f"expected {_named(want)} in this order, saw {_named(read.names)}: "
            f"{matched} of {len(want)} found in order",
            metadata=metadata,
        )


def _in_order(
    want: Sequence[str], called: Sequence[str | None], *, unnamed_match: bool
) -> int:
    """How many of `want` are found in `called` in order, taking each at its
    earliest place, which finds the most. An unnamed call matches anything
    where `unnamed_match`, and nothing otherwise."""
    found = 0
    for name in called:
        if found == len(want):
            break
        if name == want[found] or (name is None and unnamed_match):
            found += 1
    return found


@dataclass(frozen=True, slots=True)
class Before(AssertionBase):
    """No call to `then` without a call to `first` before it.

        Before(first="lookup_order", then="issue_refund")

    The rule an agent keeps when one action must be prepared by another: it
    looks the order up before it refunds it. **It passes where `then` was never
    called**, and that is not vacuous: it fails on a `then` with no `first`
    before it, and its metadata says how many times `then` was called. *Both,
    and in this order* is `Subsequence([first, then])`. (ADR 0060 §4)

    Read from the names of the response's `tool` steps, or, where it reports
    no steps, from `tools`. A call nobody named decides the verdict only where
    it turns on it: read as `first` and as `then`, if the two readings
    disagree, the check errors. (ADR 0018 §1, amended 2026-09-17)
    """

    first: str
    then: str
    name: str = "before"
    KIND: ClassVar[CheckKind] = "deterministic"
    SAYS_EACH_SAMPLE: ClassVar[bool] = True
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __post_init__(self) -> None:
        _a_name("Before", "first", self.first)
        _a_name("Before", "then", self.then)
        if self.first == self.then:
            raise RefusedError(
                f"Before.first and Before.then are both {self.first!r}: a call "
                "cannot come before itself"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        read = _trajectory(self, inputs, steps_only=False)
        if isinstance(read, Verdict):
            return read
        named = self._violations(read.names, unnamed=None)
        metadata: dict[str, object] = {
            "violations": named,
            "first_calls": read.names.count(self.first),
            "then_calls": read.names.count(self.then),
        }
        # An unnamed call read the kindest way, as `first`, and the harshest,
        # as `then`: where the two agree, it did not decide.
        best = self._violations(read.names, unnamed=self.first)
        worst = self._violations(read.names, unnamed=self.then)
        if best > 0:
            return self._graded(
                0.0,
                f"{best} call(s) to {self.then!r} with no call to {self.first!r} "
                f"before it, in {_named(read.names)}",
                metadata=metadata,
            )
        if worst > 0:
            return self._error(
                f"a call reported without the name of its tool could be "
                f"{self.then!r} before any {self.first!r}: whether the order "
                "holds is decided by a name nobody reported"
            )
        return self._graded(
            1.0,
            f"every call to {self.then!r} came after a call to {self.first!r}"
            if metadata["then_calls"]
            else f"{self.then!r} was not called",
            metadata=metadata,
        )

    def _violations(self, called: Sequence[str | None], *, unnamed: str | None) -> int:
        """The calls to `then` with no `first` before them, an unnamed call
        read as `unnamed`."""
        seen = False
        count = 0
        for name in called:
            read = unnamed if name is None else name
            if read == self.first:
                seen = True
            elif read == self.then and not seen:
                count += 1
        return count


@dataclass(frozen=True, slots=True)
class Never(AssertionBase):
    """A tool the model must never call.

        Never(tool="delete_account")

    Fails on the first call to `tool`, and its metadata counts them. Read from
    the names of the response's `tool` steps, or, where it reports no steps,
    from `tools`. A call nobody named errors the check where no named call
    already failed it: it may be the one forbidden. (ADR 0060 §4; ADR 0018 §1,
    amended 2026-09-17)
    """

    tool: str
    name: str = "never"
    KIND: ClassVar[CheckKind] = "deterministic"
    SAYS_EACH_SAMPLE: ClassVar[bool] = True
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __post_init__(self) -> None:
        _a_name("Never", "tool", self.tool)

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        read = _trajectory(self, inputs, steps_only=False)
        if isinstance(read, Verdict):
            return read
        occurrences = read.names.count(self.tool)
        if occurrences:
            return self._graded(
                0.0,
                f"{self.tool!r} was called {occurrences} time(s)",
                metadata={"occurrences": occurrences},
            )
        if None in read.names:
            return self._error(
                f"{read.names.count(None)} call(s) were reported without the "
                f"name of their tool, and any of them could be {self.tool!r}: "
                "whether it was called is decided by a name nobody reported"
            )
        return self._graded(
            1.0, f"{self.tool!r} was not called", metadata={"occurrences": 0}
        )


@dataclass(frozen=True, slots=True)
class MaxSteps(AssertionBase):
    """At most `limit` steps of one actor: the model's turns, or its tool calls.

        MaxSteps(limit=6, count="model")

    The bound on an agent that loops: it answered within six turns. Read from
    the response's `steps` alone, with no fallback on `tools`: counting turns
    from tool calls would read three calls of one turn as three turns. A
    response with no steps errors, and the sentence says how they are filled.
    (ADR 0060 §4)

    `limit` and `count` are **mandatory and have no default**: a limit nobody
    chose is a default that cannot fail, and *steps* without an actor is two
    different counts under one name. A `limit` below 1 is refused.
    """

    limit: int
    count: StepActor
    name: str = "max_steps"
    KIND: ClassVar[CheckKind] = "deterministic"
    SAYS_EACH_SAMPLE: ClassVar[bool] = True
    threshold: float = 1.0
    tolerance: float | None = None
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __post_init__(self) -> None:
        # `bool` is an `int` in Python, and `True` is not a number of steps.
        if type(self.limit) is not int or self.limit < 1:
            raise RefusedError(
                f"MaxSteps.limit must be an integer from 1, got {self.limit!r}: "
                "an agent that may take no step cannot be asked anything"
            )
        if self.count not in ("model", "tool"):
            raise RefusedError(
                f"MaxSteps.count must be 'model' or 'tool', got {self.count!r}: "
                "the model's turns and its tool calls are two different counts"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        read = _trajectory(self, inputs, steps_only=True)
        if isinstance(read, Verdict):
            return read
        steps = len(read.names) if self.count == "tool" else cast(int, read.model)
        return self._graded(
            1.0 if steps <= self.limit else 0.0,
            f"{steps} {self.count} step(s), at most {self.limit} allowed",
            metadata={"steps": steps, "limit": self.limit},
        )


def _reported(inputs: EvaluatorInputs) -> Mapping[str, object]:
    """What the target said about the call, or an empty mapping.

    `metadata["response"]` is where a mapper puts a `Response`'s own metadata,
    and it is `object` until something checks it — a mapper is written by whoever
    holds one. The check is real; the cast is what puts the parameters back, the
    same idiom the core already uses for a `json.loads` result.
    """
    found = inputs.metadata.get("response")
    if not isinstance(found, Mapping):
        return {}
    return cast("Mapping[str, object]", found)


def _named(names: Sequence[str | None]) -> str:
    """`nothing`, or the names in order. Read inside a `reason`, so it reads.

    A call nobody named reads as *an unnamed call* in its place, never as a
    name. (ADR 0018 §1, amended 2026-09-17)
    """
    if not names:
        return "nothing"
    return ", ".join(
        "an unnamed call" if name is None else repr(name) for name in names
    )


def budget_score(measured: float, cap: float) -> float:
    """Map a measured value against a cap onto a score in `(0, 1]`.

        score = cap / (cap + measured)

    Properties that make this the right shape for a budget, in order of why
    each one was needed:

    - **Exactly at cap scores `0.5`**, so a threshold of `0.5` means "within
      budget" and nothing has to be encoded twice.
    - **Strictly decreasing and never saturating.** This is the point. The
      obvious alternative, `1 - measured / (2 * cap)`, has to be clamped at `0`
      to stay a valid `Score`, and past twice the cap the clamp makes every
      overrun look identical: 3x and 10x over budget both score `0.0`, so
      `compare()` could no longer tell a bad regression from a catastrophic
      one. Here `2.5x` scores `0.2857` and `10x` scores `0.0909` — still
      distinct, still ordered.
    - **Intrinsically bounded.** With `cap > 0` and `measured >= 0` the result
      is always in `(0, 1]` by construction, so `Score`'s range invariant holds
      without a clamp. No clamp means no blind spot to document.

    The score is deliberately non-linear: it compresses as the overrun grows.
    That is acceptable because the score exists to make drift *comparable*, not
    to be read as a quantity — the raw `measured`, `cap` and `ratio` always
    travel alongside it in `Score.metadata`.
    """
    return cap / (cap + measured)


def budget_score_at_precision(measured: float, cap: float, threshold: float) -> float:
    """`budget_score` as the document stores it, kept on the side of `threshold`
    that `measured <= cap` puts it on.

    A budget used to answer its own question twice. The word in the reason came
    from `measured <= cap` on the raw values; the status came from the rounded
    score against the threshold. Near the cap those disagree — `budget_score` is
    exactly `0.5` at the cap and rounds to `0.5` for any overrun below about
    2e-6 relative — so a run 0.000002 USD over a 1.000000 USD cap **passed**
    while its own reason said "over budget". Fixed decision 4 says a declared
    ceiling fails the run, and it did not. (ADR 0009 §6)

    The repair is one comparison instead of two, and this is where the two are
    reconciled. The score is a comparability aid: deliberately non-linear, kept
    because `compare()` needs cost drift to be visible, and documented as
    something to read as a trend rather than a quantity. Where a compressed
    proxy cannot express a difference at storage precision, **the proxy yields
    to the fact** — the caller then derives `within`/`over` from this score, so
    the reason and the status are one statement and cannot drift apart again.

    A budget declared with `threshold=0.0` stays vacuously green: the failing
    side has nowhere below zero to go. That is fixed decision 3's problem, not
    this function's, and it is named here so the next reader does not mistake
    the clamp for an oversight.
    """
    score = at_precision(budget_score(measured, cap))
    limit = at_precision(threshold)
    if within(measured, cap):
        return max(score, limit)
    return min(score, max(0.0, limit - STORAGE_STEP))


@dataclass(frozen=True, slots=True)
class CostBudget(AssertionBase):
    """A declared spending cap. Exceeding the budget fails the run.

    Scored by `budget_score(cost_usd, max_usd)`: `0.5` exactly at the cap, above
    it when under budget, below it when over. Graded rather than binary so
    `compare()` sees cost drift — from 0.01 to 0.09 under a 0.10 cap — which a
    threshold alone would never catch.

    `Score.metadata` always carries `cost_usd`, `max_usd` and their `ratio`: the
    score is a comparable quantity, the metadata is the raw truth.

    `tolerance` is mandatory and has no default, for the same reason it is
    mandatory on `LlmRubric`: cost is noisy by nature — token counts vary with
    sampling, retries and provider-side changes — so a tolerance of zero would
    make every single run report a fabricated regression or improvement.
    """

    max_usd: float
    tolerance: float
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    name: str = "cost_budget"
    KIND: ClassVar[CheckKind] = "budget"
    threshold: float = 0.5
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __post_init__(self) -> None:
        if self.max_usd <= 0:
            raise RefusedError(
                f"CostBudget.max_usd must be positive, got {self.max_usd}"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        # A budget does not read the output: it has nothing to reject on type.
        if inputs.cost_usd is None and inputs.unpriced is not None:
            # Not missing: the counts were read and the cost could not be
            # computed. Still an error, because a ceiling nobody can verify is
            # not a ceiling met; the word is the one that is true, and the
            # sentence says what to do. (ADR 0004 §8.7)
            return self._error(
                f"cost_usd is not computable: {inputs.unpriced}. An "
                "unverifiable budget is not a budget met"
            )
        if inputs.cost_usd is None:
            return self._error(
                "cost_usd is missing: an unverifiable budget is not a budget met"
            )
        if inputs.cost_usd < 0:
            return self._error(f"cost_usd is negative: {inputs.cost_usd}")

        score = budget_score_at_precision(inputs.cost_usd, self.max_usd, self.threshold)
        # Derived from the score `_graded` is about to test, so the sentence and
        # the status are the same comparison. (ADR 0009 §6)
        met = meets(score, self.threshold)
        return self._graded(
            score,
            f"{inputs.cost_usd:.6f} USD against a {self.max_usd:.6f} cap "
            f"({'within' if met else 'over'} budget)",
            metadata={
                "cost_usd": inputs.cost_usd,
                "max_usd": self.max_usd,
                "ratio": inputs.cost_usd / self.max_usd,
            },
        )


@dataclass(frozen=True, slots=True)
class LatencyBudget(AssertionBase):
    """A declared latency cap. Same scale as `CostBudget`.

    Scored by `budget_score(latency_ms, max_ms)`, with `Score.metadata` always
    carrying `latency_ms`, `max_ms` and their `ratio`.

    `tolerance` is mandatory for the same reason as on `CostBudget`, and more
    acutely: latency depends on the network and on provider load, so it is the
    noisiest signal in the system.

    `timing` names a timing the target reports under
    `Response.metadata["timings"]`, which the budget then reads instead of the
    sample's latency: the call that decides, inside a sample of many. A sample
    that did not report it errors, by the budget's own rule. The name is not
    written into the verdict's metadata: the check's name and its identity say
    which timing it read, and `latency_ms` there holds what was measured.
    Omitted from the identity while `None`, so no budget declared before it
    existed changes identity. (ADR 0077 §4)
    """

    max_ms: float
    tolerance: float
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    timing: str | None = field(
        default=None, kw_only=True, metadata={OMITTED_WHILE_NONE: True}
    )
    name: str = "latency_budget"
    KIND: ClassVar[CheckKind] = "budget"
    threshold: float = 0.5
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __post_init__(self) -> None:
        if self.max_ms <= 0:
            raise RefusedError(
                f"LatencyBudget.max_ms must be positive, got {self.max_ms}"
            )
        if self.timing is not None and (
            not isinstance(self.timing, str) or not self.timing  # pyright: ignore[reportUnnecessaryIsInstance]
        ):
            raise RefusedError(
                "LatencyBudget.timing names a timing the target reports, and "
                "is a non-empty string or None"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        measured = inputs.latency_ms if self.timing is None else self._timing(inputs)
        if isinstance(measured, Verdict):
            return measured
        if measured is None:
            return self._error(
                "latency_ms is missing: an unverifiable budget is not a budget met"
            )
        if measured < 0:
            return self._error(f"latency_ms is negative: {measured}")

        score = budget_score_at_precision(measured, self.max_ms, self.threshold)
        met = meets(score, self.threshold)
        return self._graded(
            score,
            f"{measured:.3f} ms against a {self.max_ms:.3f} cap "
            f"({'within' if met else 'over'} budget)",
            metadata={
                "latency_ms": measured,
                "max_ms": self.max_ms,
                "ratio": measured / self.max_ms,
            },
        )

    def _timing(self, inputs: EvaluatorInputs) -> float | Verdict:
        """The declared timing this sample reported, or the error that says it
        did not. (ADR 0077 §4)"""
        response = inputs.metadata.get("response")
        timings = (
            cast("Mapping[str, object]", response).get("timings")
            if isinstance(response, Mapping)
            else None
        )
        found = (
            cast("Mapping[str, object]", timings).get(cast(str, self.timing))
            if isinstance(timings, Mapping)
            else None
        )
        if (
            isinstance(found, bool)
            or not isinstance(found, int | float)
            or not math.isfinite(found)
        ):
            return self._error(
                f"the target reported no timing named {self.timing!r}: an "
                "unverifiable budget is not a budget met"
            )
        return float(found)


def _at(exc: re.error) -> str:
    """` at position 3`, read off the exception: `re`'s message is a library's,
    and the position is all digline needs from it (ADR 0043 §4)."""
    return "" if exc.pos is None else f" at position {exc.pos}"
