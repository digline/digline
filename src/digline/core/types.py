"""Core domain types.

Immutable values, no I/O, no imports from other digline packages. See
`docs/adr/0001-verdict-not-score.md` for why `Verdict` has three states and why
`Output` is a closed union.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import Field, asdict, dataclass, field, fields, is_dataclass
from typing import Any, Literal, cast, get_args

from digline.core.refused import NameRef, Written

__all__ = [
    "ALL_KINDS",
    "CONVERSATION_ONLY",
    "STRUCTURED_ONLY",
    "FLOAT_PRECISION",
    "NOTHING_EXTRA",
    "NO_USAGE",
    "OMITTED_WHILE_NONE",
    "REDACTED",
    "RecordedPass",
    "STORAGE_STEP",
    "Cause",
    "CHECK_TYPES",
    "CheckKind",
    "CheckType",
    "DRIVER_METADATA_KEYS",
    "ErrorKind",
    "ClaimReply",
    "ConfigValue",
    "Disclosure",
    "EvaluatorInputs",
    "ExpectValue",
    "Finish",
    "JudgeReply",
    "Message",
    "Output",
    "Origin",
    "OutputKind",
    "ResultAbsence",
    "Score",
    "Status",
    "TEXT_ONLY",
    "TEXT_OR_CONVERSATION",
    "TEXT_OR_STRUCTURED",
    "ToolStatus",
    "UnidentifiedVerdictError",
    "Usage",
    "Verdict",
    "at_precision",
    "tolerance_or_zero",
    "canonical",
    "declared_fields",
    "omitted_while_none",
    "collapsing",
    "meets",
    "normalize_output",
    "output_kind",
    "travels",
    "within",
]

#: In-memory marker for a payload field that has been removed. On the wire the
#: field is *absent*, not set to this: a redacted document must carry nothing
#: from which the original could be guessed. The marker exists so that a
#: redacted `Verdict` is still a valid one — `reason` stays mandatory.
REDACTED = "<redacted>"


def travels(value: object) -> bool:
    """Whether a metadata value may cross a boundary on its own merit.

    Numbers and booleans may: they are measurements. Strings may not — nothing
    about a string says where it came from, and the conservative reading is the
    only safe one when the text may be a fragment of a customer's data.

    This is the rule for `Score.metadata`, which only assertions write. It is
    deliberately *not* the rule for `Run.metadata` — see `Disclosure`.
    """
    return isinstance(value, bool | int | float)


@dataclass(frozen=True, slots=True)
class Disclosure:
    """Metadata keys a suite declares may cross a boundary beyond the default.

    Declared in code, never read from data: widening what leaves a perimeter has
    to be an edit someone makes and a reviewer sees.

    The two halves follow different rules, and the asymmetry is the point:

    - `score_metadata` — written only by assertions, so measurements already
      travel by `travels()`. This adds *string* keys, e.g. a model name.
    - `run_metadata` — whatever an integration chose to annotate from
      production, so **nothing travels by default, numbers included**. `0.909091`
      written by `CostBudget` is a measurement; `1499.00` copied out of a
      customer's request is their data wearing the same clothes.

    The default is the empty one, so code that redacts without knowing the
    suite's policy discloses *less*, never more.

    `artifact_body` follows that rule rather than making an exception of itself.
    The prompt is the software house's own file, which argues for letting it
    travel — but it is written *for* an end company and is where that company's
    rules end up, so no default can tell the two apart by looking. Opting in is
    one line in the suite, and the suite goes through a review. (ADR 0003)

    **An artifact's body is everything its record holds beyond the path**:
    today the text and the text's digest (`Artifact.text`, `Artifact.sha`).
    The two never cross apart. The digest verifies the text, and prompts live
    in a small, guessable space, so a digest sent alone lets through what
    withholding the text was meant to keep in: hash the candidates, and the
    one that matches is the text. With the flag false, what crosses is the
    path and `withheld`.

    The name is `artifact_body` and not `artifact_text_and_digest` because the
    record may one day hold a third field, and a name that enumerates the
    parts could then be repaired only in a major release. A name for the whole
    covers a part added later, and this paragraph says what the whole is.
    """

    score_metadata: frozenset[str] = frozenset()
    run_metadata: frozenset[str] = frozenset()
    #: Whether the declared artifacts' bodies cross a boundary: what the
    #: docstring above defines as everything their record holds beyond the path.
    #: `Disclosure` is a value and enforces nothing about where a file sits:
    #: the perimeter is checked in `host.artifacts.read_artifacts`, and
    #: `.digline` and `.git` in `core.run.barred_from_crossing`. (ADR 0042)
    artifact_body: bool = False


NOTHING_EXTRA = Disclosure()

# `type` (PEP 695, Python 3.12+) declares a lazy type alias: no `TypeAlias`
# needed, and the right-hand side is not evaluated until something inspects it.
#: `not_applicable` is the fourth word, and an answer: the check read everything
#: it needed and found nothing its rule is about. It has no score and a reason.
#: Only the check says it, never the driver, a judge or an adapter, because only
#: the check has read the answer. A check that could not read what it needs is
#: an `error`, as before. (ADR 0092 §1)
type Status = Literal["pass", "fail", "error", "not_applicable"]
type OutputKind = Literal["text", "structured", "conversation"]

#: Which layer produced a case's error, or `""` for a case that did not error.
#:
#: It exists for the journal and lives nowhere else: the run document has no
#: field for it and gains none (ADR 0017 §10), and the only reader is the
#: announcement before a resumed leg — so that somebody who sees `mapper` three
#: resumes running learns that this failure is not the target's weather. digline
#: never selects on it: what to re-pay for is the user's decision (ADR 0017 §9).
type Cause = Literal["", "target", "mapper", "assertion"]

#: Of what kind a case's error was, beside where (#425). `raised`: the target
#: or the mapper raised. `shape`: the target returned something that is not a
#: `Response`. Unlike `Cause` it is on the run document, as
#: `CaseResult.error_kind`, because a reader who does not receive the reason
#: still needs to know whether to look at an endpoint or at the code.
#:
#: **`shape` is the target's alone, and that is a perimeter, not an
#: accident.** The driver checks the type of what a target returns and nothing
#: else: a mapper's return is not checked, so a mapper errors a case only by
#: raising, and its word is `raised`. A check of the mapper's return added
#: later decides its own word here, rather than borrowing `shape` in silence.
type ErrorKind = Literal["raised", "shape"]

#: Who wrote a verdict's metadata keys: `builtin` where digline's own code did,
#: `foreign` where a suite's or a third party's did. **About who wrote the
#: metadata, not who wrote the class**: `FromAutoevals` is digline's class and
#: `foreign`, because the keys it records are the scorer's. A projection reads
#: it to decide which keys may cross in clear, and on `Verdict.origin` `None`
#: is *not recorded*, which a projection never reads as digline's. (ADR 0034
#: §17.3; #711)
type Origin = Literal["builtin", "foreign"]

#: The type a check was declared with, in the word a `suite.toml` writes it
#: with: digline's own checks, each by the token its table takes, and nothing
#: else. A check whose class is not one of these, a suite's own or a plugin's,
#: or a subclass written in a suite, has no word here, and its verdict records
#: none. `Repeated` is not a type of its own: it is read through to what it
#: wraps, as `judged` and `origin` are. Closed, so a projection crosses it in
#: clear as digline's vocabulary. (ADR 0067 §1 (d), as noted 2026-11-22)
type CheckType = Literal[
    "equals",
    "contains",
    "not_contains",
    "affix",
    "is_json",
    "json_schema",
    "length",
    "levenshtein",
    "one_of",
    "regex",
    "tool_called_with",
    "tools_called",
    "subsequence",
    "before",
    "never",
    "max_steps",
    "each_step",
    "llm_rubric",
    "faithfulness",
    "pii_absent",
    "cost_budget",
    "latency_budget",
    "from_autoevals",
    "precision",
    "recall",
    "accuracy",
    "f1",
    "pass_rate",
]

#: `CheckType`'s words, read off the type so the two cannot drift.
CHECK_TYPES: frozenset[str] = frozenset(get_args(CheckType.__value__))

#: The metadata keys the driver writes on a verdict, whatever its origin: the
#: two markers `unmarked` takes off every verdict an assertion returns, and
#: what `combine_samples` and `fold_judgements` record beside the assertion's
#: own keys. They cross a projection in clear on every verdict, with their
#: values: without them, `misnamed`, `unreconciled` and the samples `compare`
#: reads would go quiet on exactly the foreign verdicts they are about.
#: **Closed in code**, written here by their text so the module stays at the
#: bottom of the core, and held equal to what the two folds write by
#: `tests/test_provenance.py`. (ADR 0034 §17.4)
DRIVER_METADATA_KEYS: frozenset[str] = frozenset(
    {
        # `naming.MISNAMED` and `reconcile.UNRECONCILED`: `DRIVER_MARKERS`.
        "misnamed",
        "unreconciled",
        # `combine_samples`.
        "samples",
        "agreement",
        "spread",
        "errored_samples",
        "scores",
        "total_cost_usd",
        # `sampling.JUDGEMENTS_KEY` and `IN_FAVOUR_KEY`: the single judgements a
        # fold rests on and how many passed, counts summed through each fold.
        "judgements",
        "in_favour",
        # `sampling.APPLIED_KEY` and `NOT_APPLICABLE_KEY`, only where the check
        # did not apply to some sample: how many it applied to, and how many
        # judgements said it does not, summed through each fold. (ADR 0092 §4)
        "applied_samples",
        "not_applicable_judgements",
        # `sampling.counted`, on a check that declares `at_least` (ADR 0067
        # §7): k and n, the mean the count replaced, and each judgement's bar.
        "at_least",
        "at_least_of",
        "mean_score",
        "judgement_threshold",
        # `fold_judgements`.
        "judge_samples",
        "judge_errored",
        "judge_min",
        "judge_max",
        "judge_answer",
    }
)

#: How a model's turn ended, in one vocabulary across every provider.
#:
#: Declared here rather than in `digline.targets` because it is what an
#: assertion is written against, and fixed decision 1 is that there is one
#: assertion engine: a check that had to spell `"stop"` on one provider and
#: `"end_turn"` on another would not be one check. The translation *into* this
#: vocabulary is each plugin's job, since only the plugin knows whose words it
#: is reading (ADR 0004 §6).
#:
#: `other` is where an unrecognised ending goes, and it is deliberately not
#: `stop`: calling a word we do not know "it finished normally" is fixed
#: decision 3's vacuously green assertion arriving through a different door.
#: The provider's own word survives beside it, uninterpreted.
type Finish = Literal["stop", "length", "tool_use", "filtered", "other"]

#: Whether a tool call did what it was asked, in one vocabulary across every
#: agent framework — the same argument `Finish` is declared here for: there is
#: one assertion engine, and a check that had to spell one framework's word on
#: one target and another's elsewhere would not be one check.
#:
#: *The tool was never called* is still the absence of an entry, not a status on
#: one: giving it a word here would invite a trajectory that lists calls that
#: never happened.
#:
#: `not_reported` is the third value, and it is not *unknown*: **the provider
#: never reports a status for a client-side call; the call may have succeeded or
#: failed, and the document does not know.** A provider plugin makes one call,
#: the model asks for a tool, and the reply ends there — the tool runs later, in
#: the application. Recording `success` there would be an absence read as a
#: fact. It is never read as success. (ADR 0018 §1, amended 2026-09-15)
type ToolStatus = Literal["success", "error", "not_reported"]

#: Why a recorded tool call carries no `result`, where the writer knows why —
#: so a reader never has to tell *the tool returned nothing* from *nobody kept
#: it* by looking at a `None`.
#:
#: - `not_reported`: the reply carries no result for this call — a client-side
#:   tool, which runs after the reply.
#: - `not_recorded`: the provider reported a result and digline did not keep
#:   it — a server tool's successful payload. **Bulk is the criterion, not
#:   category**: a success payload is noise and would push the whole entry over
#:   `MAX_RECORDED_CHARS`, dropping the model's own answer with it; an error is
#:   signal, short, and is recorded. (ADR 0018 §1, amended 2026-09-15)
type ResultAbsence = Literal["not_reported", "not_recorded"]

#: What kind of check a class is, declared on the class as `KIND`, so that a
#: list of checks can say which ones need a model and which ones fail the run
#: on a ceiling without anybody keeping that list by hand.
#:
#: - `deterministic`: the same output always gets the same verdict.
#: - `judged`: a model decides, so the verdict is noisy by construction.
#: - `budget`: a declared ceiling on cost or latency (fixed decision 4).
#: - `aggregate`: one verdict about the whole run, from every case's outcome.
#: - `wrapper`: its nature is the thing it wraps — `Repeated` around any check,
#:   `FromAutoevals` around a scorer that may or may not call a model.
#:
#: A property of the class, never of an instance, and outside `identity` and
#: `config_hash`: saying what a check *is* does not change what it checks.
type CheckKind = Literal["deterministic", "judged", "budget", "aggregate", "wrapper"]

#: What a target or a judge may declare about itself. Scalars only, and
#: deliberately: the configuration of the system under test is diffed field by
#: field and rendered as `temperature 0.3 -> 0.7`, and a nested structure has no
#: such sentence. Anything a plugin cannot say in one scalar is outside the
#: contract, and ADR 0005 §1 leaves what is outside the contract out of the
#: record.
type ConfigValue = str | int | float | bool | None

# The baseline is a committed file whose purpose is to be read in a code review.
# A diff that churns on the seventeenth digit of a float gets read by nobody.
FLOAT_PRECISION = 6

#: One unit at storage precision: the smallest step either side of a limit that
#: survives being written to a baseline and read back. Anything smaller is the
#: same number as the limit by the time a comparison sees it.
STORAGE_STEP = 10.0**-FLOAT_PRECISION


def tolerance_or_zero(tolerance: float | None) -> float:
    """A tolerance as every reading but one takes it: `None`, *declared none*,
    is `0`, which is what a `0` written for an undeclared tolerance meant before
    schema 26. `uncertain_cases` alone tells the two apart, and the writer, which
    omits the key. (#1062, ADR 0080 §2)"""
    return 0.0 if tolerance is None else tolerance


def at_precision(value: float) -> float:
    """A number as the document stores it.

    Every limit in digline is compared here first (ADR 0009 §1). The reason is
    the one `Verdict.__post_init__` already rounds for: what a comparison reads
    must be what the baseline stores, or the same two runs answer differently
    depending on whether one of them has been through the disk.
    """
    return round(value, FLOAT_PRECISION)


def meets(value: float, limit: float) -> bool:
    """`value >= limit` at storage precision — a score meeting a threshold.

    Inclusive, and that half of the rule is not a preference: 112 of the 280
    scored verdicts in the committed baselines sit exactly on their threshold.
    A `>=` becoming a `>` reddens two fifths of every example in the repository
    and inverts fixed decision 3 rather than upholding it. (ADR 0009 §1)
    """
    return at_precision(value) >= at_precision(limit)


def within(value: float, limit: float) -> bool:
    """`value <= limit` at storage precision — a delta within a tolerance, a
    measurement within a cap. The same rule as `meets`, the other way round.

    Two named predicates rather than one general comparator, because these read
    as what the call site means. A `compare_at_precision(a, op, b)` would read
    as neither. (ADR 0009 §3)
    """
    return at_precision(value) <= at_precision(limit)


def tolerance_is_blind(threshold: float, tolerance: float) -> bool:
    """Whether `tolerance` holds every score movement `compare()` can measure
    against it, so the check is reported only when its outcome flips.

    `compare()` looks for a flip before it reads the tolerance, so the tolerance
    only ever judges a score that stayed on one side of the threshold. On the
    passing side a score lives in `[threshold, 1]` and moves by at most
    `1 - threshold`. On the failing side it lives in `[0, threshold)`, and the
    strict bound leaves `threshold - STORAGE_STEP` as its widest move, or
    nothing when the threshold is 0. A tolerance at least the wider of the two
    leaves no movement to report: at threshold 0.5 that is a tolerance of 0.5,
    far below the 1.0 a reader would guess. (#386)

    Both sides, never the passing side alone. A tolerance that covers only the
    passing side still reports a failing score that moved, and calling it blind
    would be digline ruling how much movement matters, which is the suite's
    call. `tests/test_blind_tolerance.py` holds this against `compare()` itself,
    so a change to the order of `compare()`'s rules reddens it.

    A True is a fact about the declaration. **A False is not a clean bill**:
    four ways to a blind check pass it, and none can be seen from a threshold
    and a tolerance.

    - **A tolerance wide for how the scores actually move.** 0.9 on a check
      whose scores move by 0.2 is as blind, and only the measurements show it.
    - **Scores on a grid.** This assumes any score in `[0, 1]` can occur. A
      binary check folded over five samples scores 0, 0.2, … 1, and at
      threshold 0.5 a tolerance of 0.4 already holds every move on either side,
      which `examples/classifier` declares on purpose.
    - **The noise floor (ADR 0006).** A second way to `unchanged`, measured
      from the baseline's samples and never declared. A baseline whose samples
      spanned 0 to 1 blinds the check the same way.
    - **A threshold that moved between the baseline and this run.** The sides
      are drawn at one threshold; a baseline measured under another has sides
      of its own, and `compare()` reports that rule change as loosened.
    """
    failing = threshold - STORAGE_STEP if threshold > 0 else 0.0
    return within(max(1.0 - threshold, failing), tolerance)


def canonical(value: object) -> object:
    """Recursively reduce `value` to a JSON-serializable, deterministic form.

    Used both to serialize a baseline and to fingerprint an assertion, so
    determinism is not cosmetic here: a value whose canonical form varies
    between processes would make a committed baseline churn on every run and an
    assertion identity unstable across runs.

    That is why sets are sorted, floats are rounded, and anything unrecognised
    collapses to its **type name** rather than its `repr` — the default `repr`
    of a plain object embeds a memory address, which changes every process.
    """
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, float):
        # NaN and the infinities have no JSON representation and no meaningful
        # rounding; keep them as text so they survive visibly instead of
        # becoming `null`.
        if math.isnan(value) or math.isinf(value):
            return str(value)
        return at_precision(value)
    if isinstance(value, bytes | bytearray):
        return value.hex()
    if isinstance(value, Mapping):
        items = cast(Mapping[object, object], value)
        return {str(k): canonical(items[k]) for k in sorted(items, key=str)}
    if isinstance(value, AbstractSet):
        # Set iteration order is not stable across processes; sorting the
        # rendered elements is what makes a `frozenset` field fingerprintable.
        return sorted(str(canonical(v)) for v in cast(AbstractSet[object], value))
    if isinstance(value, Sequence):
        return [canonical(v) for v in cast(Sequence[object], value)]
    if is_dataclass(value) and not isinstance(value, type):
        return canonical(declared_fields(value))
    return f"<{type(value).__name__}>"


#: The key, in a dataclass field's `metadata`, that marks the field
#: **omitted while `None`**: left out of `canonical` and of every identity
#: while it holds `None`, so a field added to a class with that default
#: moves no fingerprint taken before it existed. (ADR 0069 §2, point 5)
OMITTED_WHILE_NONE = "digline.omitted_while_none"


def omitted_while_none(f: Field[object]) -> bool:
    """Whether `f` is declared omitted while `None`."""
    return bool(f.metadata.get(OMITTED_WHILE_NONE, False))


def declared_fields(value: object) -> dict[str, object]:
    """A dataclass instance's fields by name, one level deep, without those
    omitted while `None` that hold `None`.

    What `canonical` reduces a dataclass to. It reached the same bytes through
    `asdict` until a field could be omitted: `canonical` recurses into what
    this returns exactly as it recursed into what `asdict` made, so a class
    with no such field digests as it always did. (ADR 0069 §2, point 5)
    """
    return {
        f.name: getattr(value, f.name)
        for f in fields(cast(Any, value))
        if not (omitted_while_none(f) and getattr(value, f.name) is None)
    }


def collapsing(value: object, at: str = "") -> tuple[str, str] | None:
    """Where `canonical` would reduce a value to `"<TypeName>"`, and the type's
    name; `None` where nothing in it collapses.

    The branches are `canonical`'s, in its order, so the two cannot come to
    disagree on what collapses: a value this lets through is one `canonical`
    keeps distinct from another of its type. `at` is the path to the value,
    as `["key"]` and `[0]` steps, for a sentence that says where.

    What collapses cannot be told apart: a `date` declared is the text
    `"<date>"`, which matches that text alone among what a model sends as
    JSON, and every other `date` among what a function sends as objects. A
    check declared with one is unsatisfiable or vacuous, and refusing it is
    what lets a declaration say what it checks. (ADR 0018 §5, noted
    2026-11-04)
    """
    if value is None or isinstance(value, bool | int | str):
        return None
    if isinstance(value, float):
        return None
    if isinstance(value, bytes | bytearray):
        return None
    if isinstance(value, Mapping):
        items = cast(Mapping[object, object], value)
        for key in sorted(items, key=str):
            found = collapsing(items[key], f"{at}[{json.dumps(str(key))}]")
            if found is not None:
                return found
        return None
    if isinstance(value, AbstractSet):
        for element in sorted(cast(AbstractSet[object], value), key=str):
            # An element has no place to name, and its `repr` may carry an
            # address: the set is named, and what in it collapses.
            found = collapsing(element, f"{at}, an element of a set,")
            if found is not None:
                return found
        return None
    if isinstance(value, Sequence):
        for index, element in enumerate(cast(Sequence[object], value)):
            found = collapsing(element, f"{at}[{index}]")
            if found is not None:
                return found
        return None
    if is_dataclass(value) and not isinstance(value, type):
        return collapsing(asdict(value), at)
    return at, type(value).__name__


@dataclass(frozen=True, slots=True)
class Message:
    """One conversation turn. `content` is text: structured tool calls belong in
    the `Mapping` branch of `Output`, not flattened into a string."""

    role: str
    content: str


# Closed union. Changing it later means rewriting every assertion, so it is
# settled now even though the first assertions mostly use the `str` branch.
type Output = str | Mapping[str, object] | Sequence[Message]


def output_kind(output: object) -> OutputKind | None:
    """The union branch `output` belongs to, or `None` if it is not a valid
    `Output`. Check order matters: `str` is itself a `Sequence`, so it has to be
    caught first.

    **An empty sequence is a `conversation`**, deliberately and not by accident
    of `all()` returning `True` on an empty iterable. A model that produced no
    turns is a real outcome worth judging — an agent that gave up, a filter that
    stripped everything — and calling it "not a valid Output" would report a
    configuration error where there was a behavioural one. Assertions that
    receive it judge an empty conversation on its merits.
    """
    if isinstance(output, str):
        return "text"
    if isinstance(output, Mapping):
        return "structured"
    if isinstance(output, Sequence):
        items = cast(Sequence[object], output)
        if all(isinstance(m, Message) for m in items):
            return "conversation"  # including the empty sequence, see above
    return None


def normalize_output(output: Output) -> object:
    """Canonical form for equality comparison, applied **recursively**.

    Needed because a conversation may arrive as a `list` or a `tuple`, and
    `["a"] == ("a",)` is `False` in Python: without normalization `equals` would
    fail because of the container type rather than the content.

    Recursion is what makes it correct at depth. A shallow `dict(output)` leaves
    `{"a": ["x"]}` and `{"a": ("x",)}` unequal — the same defect, one level
    down, where it is harder to notice. Structured agent output nests, so this
    is the common case rather than an edge one.
    """
    return _normalize(output)


def _normalize(value: object) -> object:
    if isinstance(value, str | bytes | bytearray):
        return value
    if isinstance(value, Mapping):
        items = cast(Mapping[object, object], value)
        # Dicts already compare by content regardless of insertion order, so the
        # keys are left alone; only the values need normalizing.
        return {k: _normalize(items[k]) for k in items}
    if isinstance(value, Sequence):
        return tuple(_normalize(v) for v in cast(Sequence[object], value))
    return value


@dataclass(frozen=True, slots=True)
class Score:
    """A raw score. Deliberately the same shape as `autoevals.Score` — an
    interoperability commitment rather than imitation: it makes the two-way
    adapter a handful of lines (see `digline.core.adapters`).

    `score is None` means "no score". It does not mean "passed": that case
    translates to a `Verdict` with `status="error"`, or `"not_applicable"` where
    the check itself says so, and never to a pass.

    `samples`, `sample_min` and `sample_max` say how far the score moves. They
    are **absent when there is one sample** — an unsampled check records
    nothing, so a run file from a suite left at `samples=1` is byte for byte the
    file it produced before ADR 0006 existed.

    Fields on the value rather than three more keys in `metadata`, because
    `compare()` reads them to decide an outcome, and a rule that reads a
    stringly-keyed bag is a rule one typo disables silently. `agreement`,
    `spread` and `errored_samples` stay in `metadata`, where they are reported
    and not acted on. (ADR 0006 §4)

    The interval is stored rather than recomputed on demand, because it is what
    a document carries and what a reader checks; `__post_init__` verifies it
    against `samples`, so the two cannot drift apart.
    """

    name: str
    score: float | None = None
    metadata: Mapping[str, object] = field(default_factory=dict[str, object])
    #: The raw per-sample scores, in the order they were produced. A sample that
    #: could not be judged contributes nothing — the count of those is
    #: `metadata["errored_samples"]` — so this is the same list the fold averaged.
    samples: tuple[float, ...] = ()
    sample_min: float | None = None
    sample_max: float | None = None
    #: Each of `samples` is itself a **mean of judgements**, not a judgement: the
    #: fold that produced this score folded verdicts that were already folds —
    #: `Repeated` in a sampled suite, a nested `Repeated`, a `--judge-samples`
    #: replay of a `Repeated` check. Stamped by `combine_samples`, never
    #: declared, and written to the document only when true. A reading of
    #: per-judgement scores leaves such a verdict out and counts it. (ADR 0024
    #: §6.5)
    sample_means: bool = False
    #: The indices, in sample order, of the samples that could not be judged:
    #: the ones `samples` and `metadata["scores"]` leave out. Written by
    #: `combine_samples` alone, and only where at least one sample errored and
    #: one was judged; empty everywhere else, and absent from the document. A
    #: field and not a key of `metadata`, which is the assertion's namespace:
    #: `explain` decides from it which recorded answer it shows. Empty on a
    #: run written before schema 26, where nothing recorded it. (ADR 0080 §3)
    errored_at: tuple[int, ...] = ()
    #: The indices of the samples the check did not apply to, beside
    #: `errored_at` and for its reason: they are the other way a sample is left
    #: out of `samples`, and a score is put against its sample by knowing both.
    #: Written by `combine_samples` alone, where the rule applied in some
    #: sample and not in another. (ADR 0092 §4)
    not_applicable_at: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("Score.name must not be empty")
        for where in ("errored_at", "not_applicable_at"):
            at: tuple[int, ...] = getattr(self, where)
            if any(i < 0 for i in at) or any(
                a >= b for a, b in zip(at, at[1:], strict=False)
            ):
                raise ValueError(
                    f"Score.{where} must be sample indices, ascending and distinct, "
                    f"got {list(at)}"
                )
        if set(self.errored_at) & set(self.not_applicable_at):
            raise ValueError(
                "Score names one sample in errored_at and in not_applicable_at: "
                "a sample that could not be judged did not answer that the "
                "check does not apply"
            )
        if self.sample_means and not self.samples:
            raise ValueError(
                "Score says its samples are means and carries no samples: the "
                "stamp qualifies samples, and there are none to qualify"
            )
        self._check_interval()
        if self.score is None:
            return
        # Checked explicitly rather than relying on `0.0 <= nan <= 1.0` being
        # False: that comparison rejects NaN by accident, with a message that
        # sends the reader looking for a range problem.
        if math.isnan(self.score):
            raise ValueError("Score.score must not be NaN")
        if not (0.0 <= self.score <= 1.0):
            raise ValueError(f"Score.score must be within [0, 1], got {self.score}")

    def _check_interval(self) -> None:
        """Round the samples and the interval, then verify one against the other.

        Rounded here for the reason `Verdict` rounds its score: these values are
        written to a committed baseline at `FLOAT_PRECISION` and read back, so a
        value that has been through the disk and one that has not must not
        compare unequal — otherwise the noise floor of ADR 0006 §5 would judge a
        current score against an interval that shifted by 1e-17 on the way in.

        The interval is refused unless it is the one the samples span. It is
        recorded rather than derived because a document carries it and a reader
        checks it, and a recorded value that nothing verifies is a value that
        drifts.
        """
        rounded = tuple(at_precision(float(s)) for s in self.samples)
        if rounded != self.samples:
            object.__setattr__(self, "samples", rounded)
        for value in rounded:
            if math.isnan(value) or not (0.0 <= value <= 1.0):
                raise ValueError(
                    f"Score.samples must all be within [0, 1], got {value}"
                )
        if not rounded:
            if self.sample_min is not None or self.sample_max is not None:
                raise ValueError(
                    "Score declares an interval without the samples it spans: "
                    "the interval is a summary, and a summary of nothing "
                    "states a fact nobody measured"
                )
            return
        if self.sample_min is None or self.sample_max is None:
            raise ValueError(
                "Score carries samples without sample_min and sample_max: "
                "the interval is what compare() reads, so a half-recorded one "
                "is a noise floor that silently is not there"
            )
        low = at_precision(self.sample_min)
        high = at_precision(self.sample_max)
        if (low, high) != (min(rounded), max(rounded)):
            raise ValueError(
                f"Score records the interval [{low}, {high}], which is not the "
                f"one its samples span ([{min(rounded)}, {max(rounded)}])"
            )
        object.__setattr__(self, "sample_min", low)
        object.__setattr__(self, "sample_max", high)

    @property
    def sampled(self) -> bool:
        """Whether this score was measured more than once, and so carries an
        interval. Derived, so nothing can claim one it does not have."""
        return bool(self.samples)


class UnidentifiedVerdictError(ValueError):
    """A verdict was built without the `assertion_id` `compare()` pairs it on.

    Raised by `Verdict` itself, so every route meets it: an assertion that
    returned one (the driver records it as that assertion's error) and a
    document that carries `""` (the reader refuses it by this name). A
    `ValueError`, like the other refusals a document can meet on the way in.
    """


def floor_width_refusal(value: object) -> str | None:
    """Why `value` is not a floor width, or `None` when it is one, or absent.

    A width is a positive, finite number of standard errors (ADR 0050, the
    second of *Five things this carries*). `None` is *not declared*. Zero is
    refused rather than read as *no floor*: that would be a second way to say
    `None`, and an interval of zero width is not a floor (ADR 0006 §6). A
    boolean is refused before the number test because `True` is an `int`, and
    would otherwise declare one standard error in silence.
    """
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        return f"floor_standard_errors must be a number, got {value!r}"
    if not math.isfinite(value) or value <= 0:
        return (
            f"floor_standard_errors must be a positive finite number of standard "
            f"errors, got {value!r}"
        )
    return None


def declared_floor(check: object) -> float | None:
    """The floor width `check` declares, or `None` where it declares none.

    Read with a default rather than through the `Assertion` protocol: the
    protocol gains no member, so a check of somebody else's written before the
    field existed still satisfies it and declares nothing (ADR 0005 §6's rule).

    Refused here, as a `ValueError`, rather than converted: `float(True)` is
    `1.0`, so a reader that converted first could no longer tell a boolean from
    a width.
    """
    value: object = getattr(check, "floor_standard_errors", None)
    if (refusal := floor_width_refusal(value)) is not None:
        raise ValueError(refusal)
    return None if value is None else float(cast(float, value))


@dataclass(frozen=True, slots=True)
class RecordedPass:
    """What a pass read as `not_applicable` held beside its status, and the
    verdict does not: the samples its score of 1 was the mean of. Two facts are
    enough to write it back, because such a pass scored 1 in every sample.
    (ADR 0092 §9)"""

    #: How many samples the `Score` carried, 0 where the check was not sampled.
    samples: int = 0
    sample_means: bool = False


@dataclass(frozen=True, slots=True)
class Verdict:
    """What an assertion produces and what a driver consumes. Never a bare
    `Score`: a number without a threshold is not an outcome.

    `threshold` does not accept `None`. With no "unset" state to represent, a
    default that always passes cannot exist (fixed decision 3).

    `tolerance` is recorded here and not only on the assertion, so `compare()`
    is self-sufficient with two arguments and a baseline file carries everything
    needed to interpret it.

    `assertion_id` is the identity `compare()` pairs on — see
    `AssertionBase.identity`. Keyword-only and with no default, and an empty
    one is refused with `UnidentifiedVerdictError`. It used to default to the
    score name, which read a document carrying `""` by deriving an identity
    ADR 0001 says must be refused, and on a projected document copied a
    verdict name's token into a field that crosses in clear. (ADR 0001 §2,
    amended 2026-09-30; #263)
    """

    score: Score
    threshold: float
    status: Status
    reason: str
    #: `None` is *declared none*: the check declared no tolerance, and the
    #: document omits the key. Every reading takes it as `0` through
    #: `tolerance_or_zero`, but `uncertain_cases`, which gives an undeclared
    #: tolerance a margin of its own and a declared `0` none. (#1062, ADR 0080
    #: §2)
    tolerance: float | None = None
    # `kw_only` so the field can have no default while sitting after two that
    # do: a positional field without a default may not follow one with.
    #
    # **It catches most omissions, not all.** pyright reports a call that
    # leaves it out, but not one under a `type: ignore`, nor one that passes it
    # through a default of its own (`assertion_id: str = ""` in a helper). Two
    # of the tests this change touched were of those kinds, and only running
    # them found them. That is why the refusal in `__post_init__` is needed,
    # and is not a second belt: it is the only check that sees every route.
    assertion_id: str = field(kw_only=True)
    #: A model placed this value on a scale: the assertion that produced it is
    #: `judged()`, its class's `KIND` read through `Repeated`. Stamped by the
    #: driver, never by an assertion, and written to the document only when
    #: true — the one fact the shape reading needs and cannot look up, because
    #: `compare()` reads documents without the suite. A copy of a declaration,
    #: not a measurement: it is outside `identity` and `config_hash`, and no
    #: comparison, gate or exit code reads it. (ADR 0024 §6.1, §6.4)
    judged: bool = False
    #: How wide, in standard errors of the mean, the floor its check declares.
    #: `None` is *declared none*. Recorded here for `tolerance`'s reason, so a
    #: document carries what reading it needs. Copied off the assertion, like
    #: the tolerance, and outside `identity`; inside `config_hash` only where it
    #: is declared. **`compare()` decides on it**: `_floor` reads it as the
    #: width of the floor a sampled check's movement is held against, and the
    #: rules row names it where it moved between the two runs. (ADR 0050)
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    #: Who wrote the metadata keys: `builtin`, `foreign`, or `None` for *not
    #: recorded*, a verdict written before schema 22 or built by hand. Stamped
    #: by the driver beside `judged`, and like it outside `identity` and
    #: `config_hash`: a projection reads it, and nothing compares on it. (ADR
    #: 0034 §17.3)
    origin: Origin | None = field(default=None, kw_only=True)
    #: The type its check was declared with, `CheckType`'s word, or `None`:
    #: *not recorded*, a verdict written before schema 25, built by hand, or
    #: from a check digline has no word for. Stamped by the driver beside
    #: `judged`, and like it outside `identity` and `config_hash`. The
    #: comparison of a re-judge with the run it was made from reads it, and
    #: never pairs two verdicts of one name whose types differ or are not
    #: recorded. (ADR 0067 §1 (d), as noted 2026-11-22)
    check_type: CheckType | None = field(default=None, kw_only=True)
    #: On an aggregate's verdict, the `assertion_id` of the per-case check it
    #: counted, which its `over` names; `None` on a per-case verdict and where
    #: not recorded, every aggregate written before schema 26. Stamped by the
    #: driver beside `check_type`, outside `identity` and `config_hash`: it is
    #: what lets `compare()` recount the aggregate over the cases both runs
    #: judged, and a digest, so a projection crosses it in clear. (ADR 0078 §1)
    over: str | None = field(default=None, kw_only=True)
    #: Set where the document holds a pass and this is read as another word:
    #: before schema 27 an `EachStep` whose rule applied to no step recorded a
    #: pass with `steps_checked: 0`, and that is read as `not_applicable`. Kept
    #: so that writing the run again writes what was recorded, because
    #: `migrate` and `promote` rewrite no verdict. `None` everywhere else, and
    #: never set by an assertion. (ADR 0092 §9)
    recorded_pass: RecordedPass | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        if not self.assertion_id:
            raise UnidentifiedVerdictError(
                Written.said(
                    "the verdict ",
                    NameRef("verdict_name", self.score.name),
                    " carries no assertion_id: "
                    "compare() pairs on it, and one derived from the name would "
                    "pair verdicts that were never the same check (ADR 0001 §2)",
                )
            )
        if (refusal := floor_width_refusal(self.floor_standard_errors)) is not None:
            raise ValueError(refusal)
        # Read as `object`: a document is written by whoever holds it, and the
        # annotation is a promise this checks. A third word would be a
        # provenance nothing classifies, and a projection reads this to decide
        # what crosses.
        if cast(object, self.origin) not in (None, "builtin", "foreign"):
            raise ValueError(
                "a verdict's origin is builtin or foreign, or not recorded: "
                "anything else is a provenance nothing classifies"
            )
        # The same, for the same reason: a projection crosses the word in clear,
        # so a word outside the vocabulary would be a string nothing classifies.
        if self.check_type is not None and cast(object, self.check_type) not in (
            CHECK_TYPES
        ):
            raise ValueError(
                "a verdict's check_type is one of digline's words for a check's "
                "type, or not recorded"
            )
        if self.floor_standard_errors is not None:
            object.__setattr__(
                self, "floor_standard_errors", float(self.floor_standard_errors)
            )

        # Standard frozen-dataclass idiom: `__post_init__` is the one place
        # allowed to write a field, and it must go through `object`.

        # A Verdict carries exactly what gets persisted, at storage precision.
        #
        # Without this, a score of 0.9090909090909092 is written to the baseline
        # as 0.909091 and read back as 0.909091, while the next run holds the
        # unrounded value — so `compare()` sees a delta of -9e-8 and, with the
        # default tolerance of 0, reports a *phantom regression on every run*.
        # In-memory tests never catch it because both sides are unrounded; it
        # only appears against a baseline that has been through the disk.
        #
        # Rounding here rather than in `compare()` makes it an invariant of the
        # value instead of a courtesy of one caller: a Verdict and its
        # round-tripped copy are indistinguishable.
        object.__setattr__(self, "threshold", at_precision(self.threshold))
        if self.tolerance is not None:
            object.__setattr__(self, "tolerance", at_precision(self.tolerance))
        if self.score.score is not None:
            rounded = at_precision(self.score.score)
            if rounded != self.score.score:
                object.__setattr__(
                    self,
                    "score",
                    Score(
                        name=self.score.name,
                        score=rounded,
                        metadata=self.score.metadata,
                        # Carried through explicitly. A rebuild that dropped
                        # them would delete the noise floor of a check whose
                        # mean happened to need rounding — which is most of
                        # them — and the loss would be silent.
                        samples=self.score.samples,
                        sample_min=self.score.sample_min,
                        sample_max=self.score.sample_max,
                        sample_means=self.score.sample_means,
                        errored_at=self.score.errored_at,
                        not_applicable_at=self.score.not_applicable_at,
                    ),
                )

        if not self.reason:
            raise ValueError(
                "Verdict.reason is mandatory: an outcome without a stated "
                "reason cannot be reviewed"
            )
        if not (0.0 <= self.threshold <= 1.0):
            raise ValueError(
                f"Verdict.threshold must be within [0, 1], got {self.threshold}"
            )
        if self.tolerance is not None and self.tolerance < 0.0:
            raise ValueError(
                f"Verdict.tolerance must not be negative, got {self.tolerance}"
            )
        # `nan < 0.0` is false and so is `inf < 0.0`, so the test above let
        # both through. An infinite tolerance holds every movement within it:
        # a drop from 0.95 to 0.6 compared as *unchanged*, and `compare` stayed
        # green — a vacuous green, which decision 3 forbids. (#379)
        if self.tolerance is not None and not math.isfinite(self.tolerance):
            raise ValueError(
                f"Verdict.tolerance must be a finite number, got {self.tolerance}"
            )
        if self.recorded_pass is not None and self.status != "not_applicable":
            raise ValueError(
                "Verdict.recorded_pass is the pass a document holds where it is "
                "read as not_applicable, and nothing else"
            )
        if self.status == "error":
            if self.score.score is not None:
                raise ValueError("a Verdict in error must not carry a score")
            return
        if self.status == "not_applicable":
            # Samples too: they are scores, and an interval over them would be
            # a measurement of a rule that was not reached. (ADR 0092 §1)
            if self.score.score is not None or self.score.samples:
                raise ValueError("a Verdict not applicable must not carry a score")
            return
        if self.score.score is None:
            raise ValueError(
                "a missing score must produce status='error', or "
                "'not_applicable' where the check says so, never 'pass' or 'fail'"
            )
        # One fact, one source. `status` and `score >= threshold` are the same
        # statement, so a Verdict that disagrees with itself must not exist:
        # otherwise the run table and the pass/fail gate could tell a reviewer
        # two different stories about the same result.
        expected: Status = "pass" if meets(self.score.score, self.threshold) else "fail"
        if self.status != expected:
            raise ValueError(
                f"status={self.status!r} contradicts score {self.score.score} "
                f"against threshold {self.threshold} (implies {expected!r})"
            )

    @property
    def passed(self) -> bool:
        """Derived, not stored: two sources of truth for one fact always drift
        apart eventually. False for a check that did not apply: it did not
        pass, and it did not fail either, so `not passed` is no failure."""
        return self.status == "pass"

    @property
    def name(self) -> str:
        return self.score.name


@dataclass(frozen=True, slots=True)
class Usage:
    """What one call consumed. Counts, never money: the arithmetic is elsewhere.

    It lives in the core because the **document** holds it (ADR 0025 §1), and a
    document field's type may not live above `core` in the dependency chain.
    `digline.targets.pricing` re-exports this very class, so every plugin's
    `from digline.targets.pricing import Usage` keeps importing the same object
    — the move costs no plugin a release (ADR 0025 §5).
    """

    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    #: Tokens written *into* a cache. A separate count because it is billed at
    #: a separate rate and because — measured against the real API on
    #: 2026-08-27 — a provider does **not** include them in `input_tokens`:
    #: a cached call reported `input_tokens=10` beside `cache_write=9202`.
    #: Folding them in would have reported that call as a thousandth of its
    #: cost, in the direction of good news. (friction 25)
    cache_write_tokens: int = 0
    #: Output tokens the model spent thinking before it answered, where the
    #: provider reports the split.
    #:
    #: **`None` is *not reported* and is never guessed as `0`.** Three states,
    #: three different facts: `None` is a provider — or an SDK too old to carry
    #: the field — that said nothing; `0` is a provider that reported a split
    #: and a reply that did no thinking; `n` is the count. Writing `0` for the
    #: first would report the absence of a field as the absence of thinking.
    #:
    #: **A breakdown, not a new billable quantity — the inverse of
    #: `cache_write_tokens`.** Those are reported *outside* `input_tokens` and
    #: must be added or the call is priced at a fraction of its cost (friction
    #: 25). These are reported *inside* the output count by both providers, so
    #: the money is already counted and adding them would bill every reasoning
    #: call twice. `Pricing.cost` does not read this field. (ADR 0026 §2)
    #:
    #: **Re-tokenised, and therefore approximate**: it is derived after the
    #: fact rather than counted as the model emitted, so it may not reconcile
    #: to the digit with any other count. Nothing here derives anything from
    #: it. (ADR 0026 §4)
    thinking_tokens: int | None = None

    def __post_init__(self) -> None:
        for name in (
            "input_tokens",
            "output_tokens",
            "cache_read_tokens",
            "cache_write_tokens",
            "thinking_tokens",
        ):
            value = getattr(self, name)
            # **The guard below was written for the wrong half of the problem**,
            # and `CallTotals.spent_usd` learned that one release earlier: `NaN`
            # is not negative, and every ordering comparison against it is
            # false, so it passed both checks here and `thinking > output` too.
            # `inf` was refused only by accident, for being more thinking than
            # output — the right answer for the wrong reason, and no answer at
            # all in `input_tokens`.
            #
            # A count that is not a number writes a document with a bare `NaN`
            # in it, which CPython's `json` accepts as an extension and **no
            # strict parser does** — and this one is worse than the bill was:
            # `usage_from_dict` reads it back through `int()`, so the run file
            # is written and then refused by *its own reader*. Written, listed,
            # and unreadable for good. Refused where the number is made, which
            # is the same place and the same reason. (F-3, the second 0.17.0
            # delta-pass)
            #
            # Only a non-finite `float` is named here. A `bool` or a whole
            # `float` still passes, as it did before: that is F-1, and it is a
            # question about what a third-party target may hand us rather than
            # a value that is not a number.
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError(
                    f"Usage.{name} is {value}, which is not a finite number: a "
                    "count that is not a number is not a count, and it writes a "
                    "document no strict JSON reader will parse and this reader "
                    "will refuse"
                )
        for name in (
            "input_tokens",
            "output_tokens",
            "cache_read_tokens",
            "cache_write_tokens",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"Usage.{name} must not be negative")
        if self.thinking_tokens is None:
            return
        if self.thinking_tokens < 0:
            raise ValueError("Usage.thinking_tokens must not be negative")
        if self.thinking_tokens > self.output_tokens:
            # Refused by name, never clamped. A clamp hides two things somebody
            # has to be told: a provider whose accounting has drifted, and a
            # plugin reading the wrong field into the right one. It is
            # `ClaimReply`'s rule for `supported > total`, one layer down — two
            # counts can be contradicted by arithmetic, so the arithmetic is
            # done. (ADR 0026 §3)
            raise ValueError(
                f"Usage says {self.thinking_tokens} of {self.output_tokens} "
                "output tokens were thinking, which is more thinking than "
                "output: the provider reports the split inside the output "
                "count, so a larger one is a malformed reply"
            )

    def __add__(self, other: Usage) -> Usage:
        """Two calls' counts, summed field by field.

        Addition on a frozen value returns a new one; nothing accumulates in
        place. It exists because a run total is a fold over calls (ADR 0025 §3),
        and a fold written by hand at three call sites is a fold that drifts.
        """
        # **`None` propagates.** Two reported sides add; any unreported side
        # makes the total unreported. Folding an unreported split into a
        # reported one would report a number *smaller than the truth*, in the
        # good-news direction — the direction friction 25 and B-1 were both
        # about. A call that reported no split did not think less; it thought
        # an unknown amount, and the honest total of a known number and an
        # unknown one is unknown. (ADR 0026 §3)
        thinking = (
            None
            if self.thinking_tokens is None or other.thinking_tokens is None
            else self.thinking_tokens + other.thinking_tokens
        )
        output = self.output_tokens + other.output_tokens
        # **A raise, and it used to be an assert.** Both sides are bounded by
        # their own output, so the sums are bounded too: there is no honest way
        # for this to fire, and an internal invariant is what it says it is.
        #
        # It was an `assert` on the argument that a folded total exceeding its
        # own output could only be this fold's arithmetic — our fault, not a
        # reply's — and that a named refusal would dress our own bug as a
        # hostile input. Both halves were wrong in the same way. `NaN` reached
        # here through `__post_init__`, so the one value that *did* fire it was
        # a hostile reply, and the message told the user their fold was wrong;
        # and `-O` strips an assert, so the release that could least afford it
        # had no check at all — the `NaN` total went through in silence. The
        # message names the fold without blaming either side. (F-3, the second
        # 0.17.0 delta-pass)
        #
        # `ValueError`, like every other refusal on this type: a caller already
        # guarding usage arithmetic keeps catching it, where a `RuntimeError`
        # would turn a handled error into a crashed run.
        if thinking is not None and thinking > output:
            raise ValueError(
                f"folding {self.thinking_tokens} and {other.thinking_tokens} "
                f"thinking tokens gave {thinking} of {output} output tokens, "
                "which is more thinking than output: two counts each bounded by "
                "their own output cannot sum past theirs, so this total is not "
                "a measurement of anything"
            )
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=output,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
            thinking_tokens=thinking,
        )


#: The zero of `Usage`, and the identity of `+`. Named because *nothing was
#: counted* is written at several call sites, and `Usage(0, 0)` at each of them
#: reads like a measurement rather than the absence of one.
NO_USAGE = Usage(input_tokens=0, output_tokens=0)


#: What a case's `expect` holds under one name: the text a check looks for or
#: judges against, or a list of texts of which the output must be one.
#: (ADR 0069 §2, as amended 2026-12-06)
type ExpectValue = str | list[str]


@dataclass(frozen=True, slots=True)
class EvaluatorInputs:
    """The only input an assertion receives, built by a mapper.

    The core does not know what a trace, a matrix or a stream is: it receives
    *one* response. The matrix is an iteration the offline driver performs; this
    type has no notion of it (fixed decision 7).

    `input` is the name the surrounding ecosystem uses for this field, and
    `digline.core.adapters` is cheap only while the names line up. It shadows
    the builtin only inside the dataclass, where the builtin is not needed.

    `metadata` is what a mapper carries in from the outside, and **nothing in
    the core copies it into a `Score`**. That is structural, not a convention:
    an assertion writes its own `Score.metadata` from what it measured, and a
    mapper has no route into it. Whatever an integration wants to annotate from
    production belongs in `Run.metadata`, where the strict half of `Disclosure`
    applies.
    """

    output: Output
    input: str | None = None
    expected: Output | None = None
    context: Sequence[str] = ()
    cost_usd: float | None = None
    latency_ms: float | None = None
    metadata: Mapping[str, object] = field(default_factory=dict[str, object])
    #: Why `cost_usd` is `None` though the call's counts were read: the
    #: plugin's or the price list's sentence. `None` where nobody said, which
    #: is also every cost that is simply missing. `CostBudget` reads it, to say
    #: *not computable* where it would say *missing*. (ADR 0004 §8.7)
    unpriced: str | None = None
    #: What the case declares a check expects of it, by name: the case's
    #: `expect`, which reaches the checks and nothing else. A check declared
    #: with `needle_from="must"` reads `expect["must"]`. Empty where the case
    #: declares none, and on a response that has no case. A value is a text,
    #: or a list of texts for a check that looks for one of them, `OneOf`.
    #: (ADR 0069 §2, as amended 2026-12-06)
    expect: Mapping[str, ExpectValue] = field(default_factory=dict[str, ExpectValue])


@dataclass(frozen=True, slots=True)
class JudgeReply:
    """A judge's reply. `score` within [0, 1], `reason` mandatory.

    Validated at construction rather than trusted, because this is the boundary
    where an LLM enters the core: it is the least reliable input in the system,
    and the docstring promising a range is worth nothing if nothing enforces it.
    """

    score: float
    reason: str

    def __post_init__(self) -> None:
        if math.isnan(self.score):
            raise ValueError("JudgeReply.score must not be NaN")
        if not (0.0 <= self.score <= 1.0):
            raise ValueError(
                f"JudgeReply.score must be within [0, 1], got {self.score}"
            )
        if not self.reason:
            raise ValueError(
                "JudgeReply.reason is mandatory: an unexplained judgement "
                "cannot be reviewed"
            )


@dataclass(frozen=True, slots=True)
class ClaimReply:
    """A judge's reply when the question is "how much of this is supported".

    Two counts rather than a ratio, and the division is done by the core. A
    model asked for `supported / total` returns a number nobody can check; asked
    for the two counts it returns something arithmetic can contradict — which is
    what `__post_init__` does below.

    Same boundary role as `JudgeReply`: this is where an LLM enters the core,
    so it is validated rather than trusted.
    """

    supported: int
    total: int
    reason: str

    def __post_init__(self) -> None:
        if self.total < 0 or self.supported < 0:
            raise ValueError(
                "ClaimReply counts must not be negative, got "
                f"supported={self.supported}, total={self.total}"
            )
        if self.supported > self.total:
            raise ValueError(
                f"ClaimReply says {self.supported} of {self.total} claims are "
                "supported, which is more claims than it found"
            )
        if not self.reason:
            raise ValueError(
                "ClaimReply.reason is mandatory: an unexplained judgement "
                "cannot be reviewed"
            )


TEXT_ONLY: frozenset[OutputKind] = frozenset({"text"})
TEXT_OR_STRUCTURED: frozenset[OutputKind] = frozenset({"text", "structured"})
TEXT_OR_CONVERSATION: frozenset[OutputKind] = frozenset({"text", "conversation"})
CONVERSATION_ONLY: frozenset[OutputKind] = frozenset({"conversation"})
STRUCTURED_ONLY: frozenset[OutputKind] = frozenset({"structured"})
ALL_KINDS: frozenset[OutputKind] = frozenset({"text", "structured", "conversation"})
