"""The offline driver: run a declared suite against a target, return a `Run`.

`execute()` returns a `Run` and nothing else. It does not know about the store,
does not read the baseline, does not compare and does not promote. The full
cycle is composition outside the driver — `execute` → `write_run` → `compare` →
`promote_baseline` — and each step stays testable alone. A driver that knew
about the baseline would have two reasons to change.
"""

from __future__ import annotations

import functools
import inspect
import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, fields, is_dataclass, replace
from pathlib import Path
from time import perf_counter
from typing import Any, Protocol, TypeGuard, cast, runtime_checkable

from digline import __version__
from digline.core import (
    JUDGE_PROMPT_DIGESTS,
    MAX_RECORDED_CHARS,
    NAMED_CONFIG_KEYS,
    NO_CALLS,
    OBSERVED_FIELDS,
    Artifact,
    Assertion,
    AssertionShapeError,
    CallTotals,
    CaseOutcome,
    CaseProgress,
    CaseResult,
    Cause,
    ConfigSource,
    ConfigValue,
    EvaluatorInputs,
    HasConfig,
    JudgedUnder,
    Label,
    LearnsConfig,
    Output,
    RecordedResponse,
    Run,
    RunAssertion,
    RunUsage,
    SystemConfig,
    Usage,
    Verdict,
    check_type,
    combine_samples,
    error_verdict,
    fold_judgements,
    identity_of,
    judged,
    misnamed_verdict,
    misnamings,
    origin,
    reconcile,
    record_output,
    record_trajectory,
    trajectory_chars,
    unmarked,
    unreconciled_verdict,
    with_noise_interval,
)
from digline.core.protocols import AroundTarget, DeclaresPrice
from digline.core.refused import RefusedError, Written
from digline.core.reviewed import Reviewed
from digline.core.run import (
    ANSWERS,
    AnswersWord,
    Duration,
    EarlierLegs,
    Partial,
    RecordedStep,
    is_time,
    judge_time,
    record_finish,
    record_steps,
    record_timings,
    record_tools,
    step_calls,
    summarise_timings,
)
from digline.core.sampling import counted, declared_at_least
from digline.run.casedigest import exact_digest, untellable
from digline.run.suite import (
    Calibration,
    Case,
    ReviewedAnswer,
    Suite,
    checks_asked,
)

__all__ = [
    "Billable",
    "CostCeilingReached",
    "HasArtifacts",
    "replays_captured",
    "HasConfig",
    "Mapper",
    "Preflight",
    "Response",
    "Target",
    "TargetShapeError",
    "check_target",
    "default_mapper",
    "execute",
    "judge_config",
    "judge_totals",
    "judges",
    "refuse_cost_ceiling",
    "target_config",
]

#: A failure message is quoted into a `reason`, which is payload and gets
#: redacted at a boundary — but it still lands in a committed run artifact, and
#: an exception carrying a whole response body would drown the file.
MAX_FAILURE_CHARS = 500


@dataclass(frozen=True, slots=True)
class Response:
    """What a target returns: not yet something that can be judged.

    `input` is the rendered prompt. It belongs here and not on the `Case`
    because rendering happens inside the target — the mapper never sees the
    template being filled — and without it `llm_rubric` would judge an answer
    without knowing the question.
    """

    output: Output
    input: str | None = None
    cost_usd: float | None = None
    latency_ms: float | None = None
    #: What the call consumed, where the target knows. `None` is a target that
    #: reports no counts, which is an honest answer and not a zero.
    #:
    #: **Typed, and the only thing the document reads.** `ProviderTarget` also
    #: copies the four counts into `metadata` for assertions that read them
    #: live, and that copy stays — but a recorded fact whose source is a string
    #: key is a fact one typo away from absent, so the run's totals and the
    #: recorded response are built from this field alone. (ADR 0025 §5)
    usage: Usage | None = None
    metadata: Mapping[str, object] = field(default_factory=dict[str, object])
    #: Why `cost_usd` is `None` though `usage` was read, as a sentence for the
    #: person who ran the command: a rate the plugin or the price list does not
    #: have. `None` is the ordinary case. In the process only, like `metadata`:
    #: the run prints it and `CostBudget` quotes it, and no document holds it.
    #: (ADR 0004 §8.3, §8.5)
    unpriced: str | None = None


class TargetShapeError(TypeError):
    """Raised when a target answers, or declares, in a shape digline cannot use.

    A refusal of the user's object, with a sentence written for its author:
    a `preflight` that cannot be called, a `config` that is not a flat mapping
    of scalars, a `price_digest` that `pricing_digest` did not produce. Each was
    found by the first reader, as a bare `TypeError` or `ValueError` and exit
    70, or not found at all. A `TypeError`, so a caller that catches one catches
    this, as with `AssertionShapeError`. (#423, ADR 0041 §4.1 rule 2)
    """


class Target(Protocol):
    """The subject under evaluation: a prompt-and-provider pair, an agent, an
    endpoint.

    Deliberately singular. The `prompt × provider` matrix is a loop over several
    targets *above* `execute()`, never inside it — which is what lets the same
    driver work on a single case, the premise of the reactive side and the
    reason the core never learned what a matrix is.
    """

    def __call__(self, case: Case) -> Response: ...


@runtime_checkable
class Preflight(Protocol):
    """A target that can refuse a suite before the first call.

    Optional, and asked for rather than required: a target is a function, and
    most are. A target that composes a prompt from `case.vars` knows things the
    suite cannot check on its own — which variables the template asks for,
    whether the model has a price — and every one of those is cheaper to
    discover before the run than on case thirty-seven.
    """

    def preflight(self, cases: Sequence[Case]) -> None: ...


class CostCeilingReached(RefusedError):
    """A run stopped by its cost ceiling, between two cases.

    Raised after the case whose calls took the measured spend above
    `max_cost`, once `on_case` has handed that case over, so a journal holds
    every case that was paid for and the run can be resumed. Built like every
    refusal, from its sentence (`stopped` writes it); the facts it says are
    beside it for a front end that adds the command that resumes the run, and
    `None` on one built from a sentence alone. (ADR 0064 §2)
    """

    def __init__(
        self,
        message: str,
        *,
        done: int | None = None,
        declared: int | None = None,
        spent_usd: float | None = None,
        ceiling_usd: float | None = None,
    ) -> None:
        super().__init__(message)
        self.done = done
        self.declared = declared
        self.spent_usd = spent_usd
        self.ceiling_usd = ceiling_usd

    @classmethod
    def stopped(
        cls, *, done: int, declared: int, spent_usd: float, ceiling_usd: float
    ) -> CostCeilingReached:
        """The refusal for a run stopped after `done` of `declared` cases."""
        return cls(
            f"stopped by the cost ceiling of {ceiling_usd:.4f} USD after "
            f"{done} of {declared} cases: {spent_usd:.4f} USD measured so far, "
            "the target's calls and the judges' together; nothing more was "
            "called, and the cases already run are kept for a resume",
            done=done,
            declared=declared,
            spent_usd=spent_usd,
            ceiling_usd=ceiling_usd,
        )


@runtime_checkable
class JudgePreflight(Protocol):
    """A judge that can refuse a run before the first call: `JudgeBase`'s
    `preflight()`, which asks whether the judge's model has a price.

    Not `Preflight`: a judge is not handed the cases. Asked of every judge
    `judges()` finds, wrappers followed through, before the target or any
    judge is called. (ADR 0004 §8.0, as decided 2026-11-12)
    """

    def preflight(self) -> None: ...


@runtime_checkable
class Billable(Protocol):
    """A judge that can say what it has spent since it was built.

    Asked for rather than required, like every other optional thing a target or
    a judge may answer: an assertion's judge is any object with a `config`, and
    a suite may hold one somebody wrote by hand. `JudgeBase` satisfies this;
    one that does not contributes no line, because a bill nobody kept cannot be
    invented from the outside.

    The three are **monotone for the life of the object and never reset**
    (ADR 0004 §3), so a run's share of them is the difference between a reading
    before the first case and one after the last — which is the only shape that
    stays correct when a suite reuses a judge across runs. (ADR 0025 §4)
    """

    calls: int
    spent_usd: float
    tokens: Usage


@runtime_checkable
class HasArtifacts(Protocol):
    """A target that names the files it is made of.

    The prompt is the thing under test (ADR 0003) and a target that builds one
    from a file knows which file. The CLI asks, and merges the answer into what
    the suite declared, so `artifacts=[…]` does not have to repeat a path the
    target already carries.

    **Every path answered is absolute: the path the target read, resolved when
    it read it.** A target has no suite necessarily present, so a relative
    answer has no directory to resolve against, and resolving it anywhere would
    be a second resolution of a file the target already opened. A relative
    answer is refused when the run starts, with a sentence that names the
    target. (ADR 0045 §5)
    """

    def artifacts(self) -> Sequence[Path]: ...


def answers_of(target: object) -> AnswersWord | None:
    """What the target declares of its answers: `captured`, where it reads them
    back instead of asking the system, or `None`. (ADR 0089 §2)

    Asked rather than required, like `config`. Any other value is refused: a
    misspelled declaration ignored would write a run that reads as a
    measurement of the system."""
    declared = cast(object, getattr(target, "answers", _UNDECLARED))
    if declared is _UNDECLARED:
        return None
    if not isinstance(declared, str) or declared not in ANSWERS:
        found = repr(declared) if isinstance(declared, str) else type(declared).__name__
        raise TargetShapeError(
            f"the target's `answers` is {found}"
            ': digline reads it as the declaration `answers = "captured"`, a '
            "target that returns answers captured before the run. Write that, or "
            "give a member of your own another name"
        )
    return cast("AnswersWord", declared)


#: A target with no `answers`, told apart from one that declares `None`.
_UNDECLARED = object()


def replays_captured(target: Callable[[Case], Response]) -> Target:
    """A target function, declared as one that returns answers captured before
    the run: `target = replays_captured(read_back)`. The run then says that it
    asked the system nothing. It changes nothing else. (ADR 0089 §2)

    A function and nothing more: a target that declares a `config` or a
    `preflight` is an object, and its class declares `answers = "captured"`
    beside them, where a wrapper would hide them."""
    given = cast(object, target)
    if not (inspect.isroutine(given) or isinstance(given, functools.partial)):
        raise TargetShapeError(
            f"replays_captured() takes a function, and was given a "
            f'{type(target).__name__}: declare `answers = "captured"` on its '
            "class, beside what else it declares"
        )

    # `wraps` keeps the function's name and module, which a traceback names.
    @functools.wraps(target)
    def replaying(case: Case) -> Response:
        return target(case)

    cast(Any, replaying).answers = "captured"
    return replaying


def target_config(target: object) -> SystemConfig:
    """What the target says it was configured to do, or nothing.

    Asked rather than required, like `preflight()` and `artifacts()`: a `Target`
    is any callable and most are plain functions. One that declares nothing
    records nothing, and nothing is not a change (ADR 0005 §6).

    Bound once per run — `execute()` takes one target — so one configuration per
    run, at the same level `Run.artifacts` sits at. The `prompt x provider`
    matrix is a loop *above* the driver, and each cell is its own run with its
    own configuration.

    Asked twice by `execute()`: before the first case, so a malformed one fails
    before the suite is paid for, and after the last, so a target that could
    only learn its configuration by answering still records one (ADR 0005 §8).
    """
    if not isinstance(target, HasConfig):
        return SystemConfig(reported="nothing")
    # Read as `object`: the protocol is a promise, and this is the check.
    declared = cast(object, target.config)
    if not isinstance(declared, Mapping):
        raise TargetShapeError(
            f"the target's `config` is of type {type(declared).__name__}, not "
            "a mapping: digline records it as the run's configuration, one field "
            "per key. Return a dict of scalars, or remove the attribute."
        )
    try:
        values = dict(cast(Mapping[str, ConfigValue], declared))
        reviewed = target.config_reviewed if isinstance(target, LearnsConfig) else None
        return SystemConfig(
            values=values,
            named=_named(values),
            reported="declared" if reviewed is None else "answer",
            # Only beside a configuration: before the first answer, and where
            # none came, there is nothing that was reviewed or was not.
            reviewed=None if reviewed is None or not values else tuple(reviewed),
        )
    except ValueError as exc:
        # `SystemConfig` states what is wrong with the values. Raised bare, a
        # `ValueError` is not a refusal (ADR 0041 §4.2), and this one is the
        # target's declaration, not digline failing.
        raise TargetShapeError(
            Written.of(exc, "the target's `config` is refused: ", named=False)
        ) from exc


def _named(values: Mapping[str, object]) -> frozenset[str]:
    """The keys of `values` that are digline's words, recorded with the
    configuration so a projection can let them cross in clear. Recorded here,
    on the day of the run, and never recomputed from a vocabulary that may
    have changed since. (ADR 0034 §17.1, §17.2)"""
    return frozenset(values) & NAMED_CONFIG_KEYS


def judge_config(suite: Suite) -> SystemConfig:
    """The configuration of the instrument that graded, collected from the
    assertions that hold one.

    A judge is bound *per assertion* — `LlmRubric(judge=...)`,
    `Faithfulness(judge=...)`, either of them inside a `Repeated` — so unlike a
    target it has to be found rather than received. The walk follows a wrapper
    through to what it wraps, which is the one place a judge hides.

    **Which** instruments graded is always recorded, one identity per distinct
    `provider/model`, however many there are. That is the half a suite with two
    judges cannot afford to lose: replacing one of two graders is precisely the
    change ADR 0005 §4 exists to catch, and a record that fell silent as soon as
    a suite grew a second judge would go blind exactly there.

    **How** it was set up is recorded only when there is one of them. Judges
    sharing an identity but disagreeing on a scalar record no value for that
    scalar — a `ScoreJudge` capped at 400 tokens beside a `ClaimCountJudge`
    capped at 800 is two set-ups, and writing one down would be a fact nobody
    established. With two identities there is no single set-up at all, and the
    identity list carries the whole answer.

    **The digest of an instruction is merged over the judges that write it**,
    and no other (ADR 0068 §3). A `ScoreJudge` writes `score_prompt_digest` and
    a `ClaimCountJudge` `claim_prompt_digest`, so a suite holding one of each on
    one model keeps both, where a key merged over every judge would be dropped
    by the judge that never writes it. Two judges of one kind under two
    instructions still drop their key, by the rule above.

    A judge that declares nothing — no `provider`, no `model` — is passed over
    the way a plain-function target is: what names no instrument records none.
    """
    holders = judges(suite.assertions)
    # Which of the three it is where there is nothing to describe. A judge that
    # has a `config` and names no instrument in it declared an empty one.
    source: ConfigSource = (
        "declared"
        if holders
        else "nothing"
        if any(judged(assertion) for assertion in suite.assertions)
        else "no_instrument"
    )
    found = [_judge_values(judge) for judge in holders]
    declared = [c for c in found if c.get("provider") and c.get("model")]
    if not declared:
        return SystemConfig(reported=source)

    identities = tuple(
        sorted({identity_of(str(c["provider"]), str(c["model"])) for c in declared})
    )
    if len(identities) > 1:
        return SystemConfig(identities=identities, named=frozenset(), reported=source)

    first, rest = declared[0], declared[1:]
    agreed: dict[str, ConfigValue] = {
        key: value
        for key, value in first.items()
        if all(other.get(key, _MISSING) == value for other in rest)
    }
    # The two digests are decided again over the judges that write them, which
    # keeps a key the rule above dropped for a judge of the other kind.
    for key in sorted(JUDGE_PROMPT_DIGESTS):
        written = [c[key] for c in declared if key in c]
        if written and all(value == written[0] for value in written):
            agreed[key] = written[0]
    # `provider` and `model` survive the merge by construction: a single
    # identity is what makes them equal across every judge here.
    try:
        return SystemConfig(
            values=agreed,
            identities=identities,
            named=_named(agreed),
            reported=source,
        )
    except ValueError as exc:
        # `SystemConfig` says what is wrong with the values. Bare, a
        # `ValueError` is not a refusal (ADR 0041 §4.2), and this one is the
        # judge's declaration, not digline failing (#423).
        raise AssertionShapeError(
            Written.of(exc, "a judge's `config` is refused: ", named=False)
        ) from exc


def _judge_values(judge: HasConfig) -> dict[str, ConfigValue]:
    """One judge's declared configuration, refused unless it is a mapping.

    `dict("x")` raised a bare `ValueError`, exit 70, before the first case.
    The judge is a field of a check, so its shape is refused the way the check's
    is, with `AssertionShapeError`, exit 64 (#423).
    """
    # Read as `object`: the protocol is a promise, and this is the check.
    declared = cast(object, judge.config)
    if not isinstance(declared, Mapping):
        raise AssertionShapeError(
            f"the judge {type(judge).__name__}'s `config` is of type "
            f"{type(declared).__name__}, not a mapping: digline records it as "
            "the configuration of the instrument that graded, one field per "
            "key. Return a dict of scalars, or remove the attribute."
        )
    return dict(cast(Mapping[str, ConfigValue], declared))


#: Distinct from `None`, which is a value a config may legitimately hold.
_MISSING = object()


def judge_totals(suite: Suite) -> CallTotals:
    """What every judge in the suite has spent **since it was built**.

    A reading, not a run's share: `execute()` takes one before the first case
    and one after the last, and the difference is what the run spent
    (ADR 0025 §4).

    **Deduplicated by object identity.** One judge instance bound to two
    assertions is one instrument and one bill; counting it once per assertion
    would double the judging cost of every suite that shares a judge, which is
    most of them. Two distinct instances configured identically are two objects
    and two bills, and they add — correct, and stated in ADR 0025 §4 because a
    reader meets them as one identity in `judge_config` and a total that looks
    like two.

    A judge that cannot say what it spent is passed over entirely: it raises no
    `calls`, so it never widens the gap between `calls` and `counted` with a
    number nobody measured.

    **But it is not passed over in silence** (#563). A judged check holding a
    judge this sum cannot read leaves both markers *not recorded*: digline
    does not know whether that judge made a call, so neither `True` nor
    `False` is something it established. A judge it can read says whether
    every call was seen by its count of the calls that raised, and one that
    keeps no such count is *not recorded* too. In the sum `False` wins over
    `None`, and `None` over `True`.
    """
    seen: dict[int, Billable] = {}
    for judge in judges(suite.assertions):
        if isinstance(judge, Billable):
            seen.setdefault(id(judge), judge)
    total = NO_CALLS
    for judge in seen.values():
        # Through `CallTotals.__add__` rather than field by field, so a judge
        # that has made no call stays neutral in the fold instead of unreporting
        # the thinking split of the judges beside it (ADR 0026 §3).
        total = total + CallTotals(
            calls=judge.calls,
            counted=judge.calls - (_uncounted(judge) or 0),
            tokens=judge.tokens,
            spent_usd=judge.spent_usd,
            every_call_seen=_saw_every_call(judge),
            # Read off the judge, not assumed. This was `True` on the claim that
            # a call the judge could not price had raised; a call whose usage
            # the plugin could not read answered, and was priced at nothing
            # (#629).
            every_cost_known=_knew_every_cost(judge),
        )
    if _judged_unread(suite.assertions, set(seen)):
        total = total + CallTotals()
    return total


def _saw_every_call(judge: Billable) -> bool | None:
    """Whether none of the judge's calls raised, read off `raised_calls`, which
    `JudgeBase` keeps. Read with a default rather than added to `Billable`, so
    a judge written by hand still satisfies the protocol; one that keeps no
    such count is *not recorded*, since a call of its that raised would be on
    no line and nothing here could know. (#563)"""
    raised = getattr(judge, "raised_calls", None)
    if not isinstance(raised, int) or isinstance(raised, bool):
        return None
    return raised == 0


def _uncounted(judge: Billable) -> int | None:
    """The judge's calls whose usage was not recorded, read off
    `uncounted_calls`, which `JudgeBase` keeps; `None` where a judge keeps no
    such count. Read with a default rather than added to `Billable`, as
    `raised_calls` is. (#629)"""
    found = getattr(judge, "uncounted_calls", None)
    if not isinstance(found, int) or isinstance(found, bool):
        return None
    return found


def _unpriced(judge: Billable) -> int | None:
    """The judge's calls whose counts were read and whose cost could not be
    computed, read off `unpriced_calls`, which `JudgeBase` keeps; `None` where
    a judge keeps no such count. Read with a default, as `uncounted_calls` is.
    (ADR 0004 §8.5)"""
    found = getattr(judge, "unpriced_calls", None)
    if not isinstance(found, int) or isinstance(found, bool):
        return None
    return found


def _unpriced_reasons(suite: Suite) -> dict[str, int]:
    """Why the suite's judges could not price a call, per sentence, with how
    many calls gave it since each judge was built: read off
    `unpriced_reasons`, which `JudgeBase` keeps, with a default, and summed
    over the judges `judge_totals` reads. (ADR 0004 §8.3)"""
    seen: dict[int, object] = {}
    for judge in judges(suite.assertions):
        seen.setdefault(id(judge), judge)
    found: dict[str, int] = {}
    for judge in seen.values():
        reasons = getattr(judge, "unpriced_reasons", None)
        if not isinstance(reasons, Mapping):
            continue
        for sentence, count in cast(Mapping[object, object], reasons).items():
            if isinstance(sentence, str) and isinstance(count, int):
                found[sentence] = found.get(sentence, 0) + count
    return found


def _knew_every_cost(judge: Billable) -> bool | None:
    """Whether the judge priced every call it answered, read off two counts:
    the calls whose usage was not recorded (#629) and the calls whose cost
    could not be computed (ADR 0004 §8.5).

    Each count reads `False` above zero, `True` at zero, and *not recorded*
    where the judge keeps none, and the two are summed as the line sums:
    `False` over `None` over `True`. So a judge that keeps one count and not
    the other is *not recorded* unless the count it keeps is above zero, and
    `True` is reached only by reading two zeros, never by assuming one."""
    readings = [
        None if count is None else count == 0
        for count in (_uncounted(judge), _unpriced(judge))
    ]
    if False in readings:
        return False
    if None in readings:
        return None
    return True


def _judged_unread(assertions: Sequence[object], read: set[int]) -> bool:
    """Whether a judged check holds a judge `judge_totals` did not read.

    A judge is whatever a judged check holds that can be called: `LlmRubric`
    and `Faithfulness` hold one field of that kind and nothing else callable,
    and the field's name is not fixed, which is `judges()`'s reason for walking
    fields. A judge written as a function has no `config`, so `judges()` never
    lists it, and that is the case this exists for. Wrappers are followed the
    way `judges()` follows them. (#563)
    """
    stack = list(assertions)
    visited: set[int] = set()
    while stack:
        current = stack.pop()
        if (
            id(current) in visited
            or not is_dataclass(current)
            or isinstance(current, type)
        ):
            continue
        visited.add(id(current))
        judged = getattr(type(current), "KIND", None) == "judged"
        for declared in fields(current):
            value = getattr(current, declared.name, None)
            if is_dataclass(value) and not isinstance(value, type):
                stack.append(value)
            if (
                judged
                and callable(value)
                and not isinstance(value, type)
                and id(value) not in read
            ):
                return True
    return False


def _judge_share(before: CallTotals, after: CallTotals) -> CallTotals:
    """This run's share of what the judges have spent.

    Subtraction, not the later reading: a judge object reused across two runs
    would otherwise report the first run's calls on the second's document. The
    counts cannot go backwards — every field is monotone — so a negative here
    would mean a judge that reset itself, and `CallTotals` refuses it at
    construction rather than recording a negative bill.

    The markers are not subtracted, because they are not counts. A reading
    that already said a call was missed cannot tell this run's misses from an
    earlier run's on the same judge, so the share is *not recorded* there;
    otherwise it is what the later reading says. (#563)
    """
    return CallTotals(
        calls=after.calls - before.calls,
        counted=after.counted - before.counted,
        tokens=Usage(
            input_tokens=after.tokens.input_tokens - before.tokens.input_tokens,
            output_tokens=after.tokens.output_tokens - before.tokens.output_tokens,
            cache_read_tokens=(
                after.tokens.cache_read_tokens - before.tokens.cache_read_tokens
            ),
            cache_write_tokens=(
                after.tokens.cache_write_tokens - before.tokens.cache_write_tokens
            ),
            # **An unreported total stays unreported through a subtraction**:
            # if any call in this run reported no split, `after` is already
            # `None` and the difference is unknown, not zero. A `before` that
            # reported nothing subtracts nothing — it is a judge that had made
            # no counted call, and `None` there is an absence rather than a
            # number to take away. (ADR 0026 §3)
            thinking_tokens=(
                None
                if after.tokens.thinking_tokens is None
                else after.tokens.thinking_tokens - (before.tokens.thinking_tokens or 0)
            ),
        ),
        spent_usd=after.spent_usd - before.spent_usd,
        every_call_seen=(
            None if before.every_call_seen is False else after.every_call_seen
        ),
        every_cost_known=(
            None if before.every_cost_known is False else after.every_cost_known
        ),
    )


def _takes_no_cases(judge: object) -> TypeGuard[JudgePreflight]:
    """Whether `judge` has a `preflight()` callable with nothing: a judge's,
    not a target's `preflight(cases)`. A judge that is also a target, or one
    whose `preflight` asks for something, is not guessed at."""
    if not isinstance(judge, JudgePreflight) or not callable(judge.preflight):
        return False
    try:
        inspect.signature(judge.preflight).bind()
    except (TypeError, ValueError):
        return False
    return True


def _clocks(suite: Suite) -> dict[int, object]:
    """The suite's judges that bill, once each, as `judge_totals` reads them."""
    return {
        id(judge): judge
        for judge in judges(suite.assertions)
        if isinstance(judge, Billable)
    }


def _call_times(judge: object) -> Sequence[Any] | None:
    """The times a judge kept of its calls, `JudgeBase.call_ms`, or `None` where
    it keeps none. Read with a default, as `raised_calls` is. (ADR 0088 §2)"""
    found = getattr(judge, "call_ms", None)
    return cast("list[Any]", found) if isinstance(found, list) else None


def _times_so_far(suite: Suite) -> dict[int, int]:
    """How many calls each judge has timed, before a case."""
    return {key: len(_call_times(judge) or ()) for key, judge in _clocks(suite).items()}


def _judges_took(
    suite: Suite, before: Mapping[int, int], result: CaseResult, bill: CallTotals
) -> tuple[float | None, ...] | None:
    """The times of the judge calls one case made, `()` where it made none, and
    `None` where a call was made and nobody timed it: a judge written as a
    function, one that keeps no times, or a call that raised and no other.
    (ADR 0088 §2, §3)"""
    times: list[float | None] = []
    for key, judge in _clocks(suite).items():
        kept = _call_times(judge)
        if kept is None:
            continue
        for ms in kept[before.get(key, 0) :]:
            number = isinstance(ms, int | float) and not isinstance(ms, bool)
            times.append(float(ms) if number and is_time(float(ms)) else None)
    if times:
        # A judge that bills and keeps no times would leave this short of the
        # calls the case made, and a short list is not a record of them.
        return tuple(times) if len(times) == bill.calls else None
    asked = any(verdict.judged for verdict in result.verdicts)
    if bill.calls or (asked and result.error_kind is None):
        return None
    return ()


def _took(
    earlier: EarlierLegs | None,
    resumed: bool,
    results: Sequence[CaseResult],
    target_ms: Mapping[str, tuple[float | None, ...]],
    judge_ms: Mapping[str, tuple[float | None, ...] | None],
    wall_ms: float,
) -> Duration | None:
    """How long the run took, or `None` where it was resumed and nobody handed
    down what its earlier legs recorded: the last leg's time is not the run's.
    Each phase is summed over the record kept of each case. (ADR 0088 §5)"""
    if resumed and earlier is None:
        return None
    walls = (*(() if earlier is None else earlier.walls), wall_ms)
    timed = [ms for ms in walls if ms is not None]
    targets = [ms for case in results for ms in target_ms.get(case.case_id, ())]
    per_case = [judge_ms.get(case.case_id, ()) for case in results]
    judged_ms = [ms for calls in per_case for ms in calls or ()]
    return Duration(
        wall_ms=math.fsum(timed),
        target_ms=math.fsum(ms for ms in targets if ms is not None),
        judges_ms=(
            None
            if any(calls is None for calls in per_case)
            else math.fsum(ms for ms in judged_ms if ms is not None)
        ),
        legs_timed=len(timed),
        left_out=targets.count(None) + judged_ms.count(None),
    )


def _earlier_legs_unseen(
    line: CallTotals,
    suite: Suite,
    reuse: Mapping[str, CaseResult],
    spent: CallTotals | None,
) -> CallTotals:
    """The judges' line of a resumed run whose caller handed down no bill of the
    earlier legs' judges, which then holds this leg's calls only.

    digline's own front ends hand it down, from the journal (#1208); this is a
    library caller that kept `done` and `spent` and no more. A line that said every
    call was seen would claim what nobody counted. Where a case reused from an
    earlier leg holds a judged verdict that is not `error`, a judge answered
    there, so calls were made and missed: `every_call_seen` is `False`. Where
    no reused case shows one, a retried case may still have asked a judge
    before it errored, and nobody recorded whether: `None`. A run that is not
    resumed, a resume whose journal held no case, and a suite with no judged
    check keep the line as read. The counts are this leg's either way.
    """
    if spent is None or not (reuse or spent != NO_CALLS):
        return line
    if not any(judged(assertion) for assertion in suite.assertions):
        return line
    answered = any(
        verdict.judged and verdict.status != "error"
        for result in reuse.values()
        for verdict in result.verdicts
    )
    marker = False if answered or line.every_call_seen is False else None
    return replace(line, every_call_seen=marker)


def judges(assertions: Sequence[object]) -> list[HasConfig]:
    """Every configured judge an assertion holds, wrappers followed through.

    Public because the host seeds each one's observed identity when a run is
    resumed (ADR 0017 §7): the judge that graded the first leg has to meet the
    second leg's first reply, or an alias that rolled between them would be
    averaged away instead of raising.

    Read off the dataclass fields rather than from a fixed attribute name:
    `LlmRubric` calls it `judge` today and the next assertion that asks a model
    something may not, and a collector that knew one name would silently record
    nothing for the others — the failure that looks like a passing test.
    """
    found: list[HasConfig] = []
    seen: set[int] = set()
    stack = list(assertions)
    while stack:
        current = stack.pop()
        if (
            id(current) in seen
            or not is_dataclass(current)
            or isinstance(current, type)
        ):
            continue
        seen.add(id(current))
        for declared in fields(current):
            value = getattr(current, declared.name, None)
            if isinstance(value, HasConfig):
                found.append(value)
            elif is_dataclass(value) and not isinstance(value, type):
                stack.append(value)
    return found


class Mapper(Protocol):
    """The boundary. Everything entering the core enters as `EvaluatorInputs`.

    The online driver will replace only what comes before this: a stream of
    production traces instead of a called target, with mapper and core
    unchanged. If a driver ever needs to reach `EvaluatorInputs` other than
    through a mapper, the boundary has broken.
    """

    def __call__(self, response: Response, case: Case) -> EvaluatorInputs: ...


def live_step(step: RecordedStep) -> dict[str, object]:
    """A recorded step in the live form `steps_as_reported` writes, which is
    what a trajectory check reads under `metadata["response"]["steps"]`: a
    replay hands recorded steps back in it, and a reviewed answer its own.
    (ADR 0060 §5)"""
    entry: dict[str, object] = {"index": step.index, "actor": step.actor}
    if step.finish is not None:
        entry["finish"] = step.finish
    if step.call is not None:
        entry.update(
            {
                "tool": step.call.tool,
                "arguments": step.call.arguments,
                "result": step.call.result,
                "status": step.call.status,
                "result_absence": step.call.result_absence,
            }
        )
    return entry


def partial_mark(suite: Suite, *, pricing: str) -> Partial | None:
    """The `partial` a run of `suite` carries, or `None` for a run of a suite
    as declared: the cases and the samples chosen, the suite's own count, and
    its `config_hash` as declared, under the price `pricing`. (ADR 0076 §2)"""
    if suite.partial_of is None:
        return None
    whole = suite.partial_of.whole
    return Partial(
        cases=tuple(case.id for case in suite.cases),
        samples=suite.samples,
        suite_samples=whole.samples,
        suite_config_hash=whole.config_hash(pricing=pricing),
        proposal=suite.partial_of.proposal,
    )


def default_mapper(response: Response, case: Case) -> EvaluatorInputs:
    """The obvious mapping, for a target that returns what it was asked.

    Case and response metadata are kept under separate keys rather than merged:
    a merge would let one silently overwrite the other, and neither of them
    reaches a `Score` anyway.
    """
    return EvaluatorInputs(
        output=response.output,
        input=response.input,
        expected=case.expected,
        context=case.context,
        cost_usd=response.cost_usd,
        latency_ms=response.latency_ms,
        metadata={"case": dict(case.metadata), "response": dict(response.metadata)},
        unpriced=response.unpriced,
        # The case's expectations, for the checks that read one by name, and
        # for nothing else. (ADR 0069 §2)
        expect=dict(case.expect or {}),
    )


def recorded(response: Response) -> RecordedResponse:
    """One answer as the document will hold it, or the reason it does not.

    Whole or nothing, and the ceiling applies to `output`, `input` and the
    trajectory together: they are what a re-judge needs *as a set*, so keeping
    one of them would store a question with no answer, an answer with no
    question, or an answer whose calls the document does not admit it dropped.
    Over the ceiling the entry records the measurements and says `oversize`,
    which is a different absence from redaction's and is written as one.
    (ADR 0015 §3, ADR 0018 §1)
    """
    text, kind = record_output(response.output)
    calls = record_trajectory(response.metadata)
    # Read beside the calls, because `ToolsCalled` reads them beside the calls,
    # and kept or dropped with them as one trajectory. (ADR 0057)
    finish = record_finish(response.metadata)
    tools = record_tools(response.metadata)
    # And the steps, strict as the calls are. Where both are reported, the tool
    # steps name the same calls in the same order, or the target contradicted
    # itself and the answer is refused rather than recorded with one of the
    # two: the checks would judge one trajectory and the document hold another.
    # (ADR 0060 §2, §5)
    steps = record_steps(response.metadata)
    if steps is not None and calls is not None and step_calls(steps) != calls:
        raise RefusedError(
            "the target reported steps whose tool calls are not its "
            "`tool_calls`, in the same order: the trajectory cannot be recorded "
            "from a report that disagrees with itself"
        )
    # The trajectory counts once against the ceiling, on its steps where there
    # are steps: their calls are the calls. (ADR 0060 §5)
    trajectory = step_calls(steps) if steps is not None else calls or ()
    if (
        len(text) > MAX_RECORDED_CHARS
        or (response.input is not None and len(response.input) > MAX_RECORDED_CHARS)
        or trajectory_chars(trajectory) + sum(len(name or "") for name in tools or ())
        > MAX_RECORDED_CHARS
    ):
        return RecordedResponse(
            oversize=True,
            cost_usd=response.cost_usd,
            latency_ms=response.latency_ms,
            # Kept with the other measurements: `oversize` is a refusal to store
            # *text*, and four integers are not text.
            usage=response.usage,
        )
    return RecordedResponse(
        output=text,
        kind=kind,
        input=response.input,
        cost_usd=response.cost_usd,
        latency_ms=response.latency_ms,
        tool_calls=calls,
        usage=response.usage,
        finish=finish,
        tools=tools,
        steps=steps,
        # Every name the target reported, declared or not: the answer is
        # payload, and so is a name chosen at run time. Dropped with the text
        # over the ceiling, above. (ADR 0077 §3)
        timings=record_timings(response.metadata),
    )


def _clip(text: str) -> str:
    return text if len(text) <= MAX_FAILURE_CHARS else text[:MAX_FAILURE_CHARS] + "…"


def _stamped(assertion: Assertion, verdict: Verdict) -> Verdict:
    """The verdict, marked when a model placed it on a scale, and with who
    wrote its metadata.

    Stamped here, where the assertion and its verdict are both in hand, and not
    by the assertion: `KIND` is a declaration about a class, and the one place
    that reads it for the document is the one place every verdict passes.
    (ADR 0024 §6.4) `origin` is read here for the same reason, and an
    assertion cannot claim it: whatever it put on its verdict is replaced.
    (ADR 0034 §17.3)
    """
    return replace(
        verdict,
        judged=True if judged(assertion) else verdict.judged,
        origin=origin(assertion),
        # Its type, in the word a `suite.toml` writes it with, which an
        # assertion cannot claim either. (ADR 0067 §1 (d), as noted 2026-11-22)
        check_type=check_type(assertion),
    )


def _failed(suite: Suite, case: Case, reason: str) -> tuple[Verdict, ...]:
    """Every assertion asked of this case errors, because none of them could
    run. Those it is not asked are not errored either: it was never going to
    ask them. (ADR 0069 §2, point 3)"""
    asked = _asked(suite, case)
    return tuple(
        _stamped(a, error_verdict(a, _clip(reason)))
        for a in suite.assertions
        if a.identity in asked
    )


def _judge(assertion: Assertion, inputs: EvaluatorInputs) -> Verdict:
    """Run one assertion, containing its failure to itself.

    An assertion is supposed to return an errored verdict rather than raise, but
    a third-party one may raise anyway. Catching it here means one broken custom
    assertion errors on its own line instead of killing the whole run.

    **The driver's own markers are removed from what comes back**, here and not
    later, so every path a verdict takes from an assertion passes through it
    before the driver builds its own. `misnamed` and `unreconciled` each state
    something only the driver knows; an assertion that wrote one would have the
    reading blame a misnaming or a gap that never happened. (Delta-pass over
    0.22.0, D-1)
    """
    try:
        return unmarked(assertion(inputs))
    except Exception as exc:  # noqa: BLE001 — a broken assertion is `error`, not `fail`
        return error_verdict(
            assertion, _clip(f"assertion raised {type(exc).__name__}: {exc}")
        )


#: The name each assertion declared, captured before the first case, keyed by
#: `id()` — the object's own identity for as long as it lives, and the suite
#: holds its assertions for the whole run. Not keyed by `assertion.identity`:
#: that is derived from the fields, the name among them, so an assertion that
#: renamed itself would move its own key. (ADR 0027 §6, amended 2026-09-28)
type Declared = Mapping[int, str]


def _declared(suite: Suite) -> Declared:
    return {id(assertion): assertion.name for assertion in suite.assertions}


def _graded(
    suite: Suite,
    assertion: Assertion,
    samples: Sequence[EvaluatorInputs],
    judge_samples: int,
    declared: Declared,
) -> Verdict:
    """One check over a case's samples, folded.

    With `judge_samples` below 2, or on a check nothing judges, each sample is
    judged once — byte for byte what the driver always did. Otherwise a judged
    check is asked `judge_samples` times per sample, **serially, in call
    order**, and `fold_judgements` records what a single judgement would have
    recorded and puts the judge's own range in metadata. (ADR 0024 §5)

    **Every raw verdict is checked for its name before any fold.** The folds
    take the first verdict's name and drop the others', and `fold_judgements`
    counts an errored judgement without escalating it, so a refusal made per
    sample would be out-voted and a misnamed second sample never seen. One
    misnamed verdict among them refuses the check on this case, and only that
    check. (ADR 0027 §6, amended 2026-09-28)
    """
    floor = 1.0 if suite.min_agreement is None else float(suite.min_agreement)
    name = declared[id(assertion)]
    if judge_samples < 2 or not judged(assertion):
        raw = [_judge(assertion, inputs) for inputs in samples]
        if wrong := misnamings(name, raw):
            return _stamped(assertion, misnamed_verdict(assertion, name, wrong))
        return _stamped(
            assertion,
            _counted(
                assertion,
                combine_samples(
                    raw,
                    min_agreement=floor,
                    # A check of the user's own declares nothing, and keeps the
                    # mean alone, as before. (ADR 0018 §1)
                    each=getattr(assertion, "SAYS_EACH_SAMPLE", False) is True,
                ),
            ),
        )
    rows = [
        [_judge(assertion, inputs) for _ in range(judge_samples)] for inputs in samples
    ]
    if wrong := misnamings(name, (verdict for row in rows for verdict in row)):
        return _stamped(assertion, misnamed_verdict(assertion, name, wrong))
    return _stamped(
        assertion, _counted(assertion, fold_judgements(rows, min_agreement=floor))
    )


def _counted(assertion: Assertion, verdict: Verdict) -> Verdict:
    """The fold, as a count where the check declares `at_least`, after the
    driver's own fold: only here is every judgement of a sampled suite in one
    verdict. `fold_judgements` records one judgement per answer, so a
    `--judge-samples` replay counts what a plain replay counts. (ADR 0067 §7)"""
    at_least = declared_at_least(assertion)
    return verdict if at_least is None else counted(verdict, at_least)


def _replaying(target: Target) -> bool:
    """Whether this run is judging stored answers rather than calling anything.

    The import is local because `digline.run.replay` imports this module — the
    same reason `execute()` imports `Replay` inside its own body for
    `judge_samples`.
    """
    from digline.run.replay import Replay

    return isinstance(target, Replay)


def _called(
    target: Target, case: Case, around_target: AroundTarget[Response] | None
) -> Response:
    """One call of the target, inside `around_target` where there is one, and
    settled by it. What is not a `Response` is not settled: the shape check
    after the call says what it is."""
    if around_target is None:
        return target(case)
    with around_target() as settle:
        answered = target(case)
        if not isinstance(answered, Response):  # pyright: ignore[reportUnnecessaryIsInstance]
            return answered
        return settle(answered)


def _run_case(
    suite: Suite,
    target: Target,
    mapper: Mapper,
    case: Case,
    judge_samples: int,
    declared: Declared,
    unpriced: dict[str, None],
    around_target: AroundTarget[Response] | None = None,
    timed: list[dict[str, float]] | None = None,
    undeclared: dict[str, None] | None = None,
    took: list[float | None] | None = None,
) -> tuple[CaseResult, Cause, CallTotals]:
    """The case, which layer errored it, and what its calls consumed.

    `timed` collects, per answer, the timings the suite declares, and
    `undeclared` the names the target reported beyond them, in the order first
    met: both as `unpriced` collects, so an answer that arrived before a later
    call of the case raised is still counted. (ADR 0077 §2, §3) `took` collects
    how long each target call took, one that raised included. (ADR 0088 §2)

    The cause rather than the result alone because the journal records it and
    the run document has no field for it (ADR 0017 §3). It is read once, by the
    announcement before a resumed leg, and never acted on automatically.

    The third element is this case's share of the target line. **A call that
    raised is not on it** — neither its money nor a `calls` of its own — on the
    rule `JudgeBase._ask` already follows for the judge: its cost is unknown,
    and counting it at zero would be the undercount that reads as good news.
    A call that returned and whose *mapping* then failed is on it, because the
    target answered and was paid. (ADR 0025 §3) The line does say a call is
    missing: `every_call_seen` is false on it (#563).

    The case carries what kind of error it was, `error_kind`, beside the cause
    this returns: `raised` where the target or the mapper raised, `shape` where
    the target returned something that is not a `Response`. (#425)
    """
    if case.suspended is not None:
        # The skip belongs to the driver, not to the core: an assertion is never
        # asked a question it then has to decline (ADR 0001). The run still
        # records the case, so the suspension is visible downstream.
        return (
            CaseResult(
                case_id=case.id,
                verdicts=(),
                suspended=case.suspended,
                canary=case.canary,
            ),
            "",
            # A case nobody called consumed nothing, and that is a measurement
            # rather than an absence: the zero is right here, and so is the
            # completeness of a line that missed no call.
            NO_CALLS,
        )
    if case.calibration is not None:
        return _calibrate(
            suite, mapper, case, case.calibration, judge_samples, declared
        )
    if case.reviewed_answer is not None:
        return _review(
            suite, mapper, case, case.reviewed_answer, judge_samples, declared
        )

    line = NO_CALLS
    samples: list[EvaluatorInputs] = []
    # Collected beside the mapped inputs rather than derived from them: what a
    # re-judge replays is what the *target* answered, and `EvaluatorInputs` is
    # already one mapper's reading of it. (ADR 0015 §1)
    answers: list[RecordedResponse] = []
    for _ in range(suite.samples):
        asked_at = perf_counter()
        try:
            try:
                response = _called(target, case, around_target)
            finally:
                if took is not None:
                    elapsed = (perf_counter() - asked_at) * 1000.0
                    took.append(elapsed if is_time(elapsed) else None)
        except Exception as exc:  # noqa: BLE001 — a target that raises errors the case
            # The failure cannot be handed to the assertions. What they may read
            # of `EvaluatorInputs.metadata` is what a *response* reported —
            # `ToolsCalled` reads the trajectory out of it — and there is no
            # response here; inventing one to carry a driver's diagnosis would
            # reopen the channel ADR 0002 closes. The driver builds the verdicts
            # itself.
            #
            # One failed call errors the whole case, sampled or not: a target
            # that cannot answer has not answered, and a partly-sampled case
            # would be a weaker measurement claiming to be the declared one.
            return (
                CaseResult(
                    case_id=case.id,
                    verdicts=_failed(
                        suite, case, f"target raised {type(exc).__name__}: {exc}"
                    ),
                    canary=case.canary,
                    error_kind="raised",
                ),
                "target",
                # The call was made and is not on the line, and the line says
                # so: a bill that is silent about a missed call reads as whole.
                # (#563)
                replace(line, every_call_seen=False),
            )

        if not isinstance(response, Response):  # pyright: ignore[reportUnnecessaryIsInstance]
            # Seen only once it is called, so an errored case, as a target that
            # raises is, never a refusal: a target may return `None` on one
            # path and a `Response` on every other. Read before `usage`, which
            # raised outside the `try` above and exited 70, after the call had
            # been paid for. The sentence says it is the target's code, not the
            # endpoint, for the developer who reads it. (#423; for a reader who
            # does not receive the reason, #425.)
            return (
                CaseResult(
                    case_id=case.id,
                    verdicts=_failed(
                        suite,
                        case,
                        f"the target returned a value of type "
                        f"{type(response).__name__}, not a Response: that is "
                        "the target's code, not the endpoint. "
                        "Wrap what it answers in Response(output=...)",
                    ),
                    canary=case.canary,
                    error_kind="shape",
                ),
                "target",
                # The call was made, and reported no counts and no cost: it is
                # on the line, and its cost is not known. (#563)
                line.plus(tokens=None, spent_usd=None),
            )
        line = line.plus(tokens=response.usage, spent_usd=response.cost_usd)
        # Read for every answer, whatever the suite records: the summary is
        # over every answer the target gave, and a malformed value is refused
        # here as a trajectory that contradicts itself is. (ADR 0077 §1, §3)
        reported = record_timings(response.metadata)
        if reported:
            kept = {k: v for k, v in reported.items() if k in suite.timings}
            if kept and timed is not None:
                timed.append(kept)
            if undeclared is not None:
                for name in reported:
                    if name not in suite.timings:
                        undeclared.setdefault(name, None)
        if response.unpriced is not None:
            # Kept for the person who ran the command, once per sentence, in
            # the order first met; never on the document. (ADR 0004 §8.3)
            unpriced[response.unpriced] = None
        if suite.record_responses:
            answers.append(recorded(response))

        try:
            samples.append(mapper(response, case))
        except Exception as exc:  # noqa: BLE001 — same treatment, different diagnosis
            return (
                CaseResult(
                    case_id=case.id,
                    verdicts=_failed(
                        suite, case, f"mapper raised {type(exc).__name__}: {exc}"
                    ),
                    canary=case.canary,
                    # Never `shape`: nothing checks what a mapper returns, so
                    # raising is the one way it errors a case (`ErrorKind`).
                    error_kind="raised",
                ),
                "mapper",
                line,
            )

    # With one sample `combine_samples` is the identity function, so this is
    # byte for byte what the driver produced before sampling existed.
    # The checks this case is asked, in the suite's order: every one, except
    # one that reads a key of `expect` this case declares none of. (ADR 0069
    # §2, point 3)
    asked = _asked(suite, case)
    verdicts = tuple(
        _graded(suite, assertion, samples, judge_samples, declared)
        for assertion in suite.assertions
        if assertion.identity in asked
    )
    return (
        CaseResult(
            case_id=case.id,
            verdicts=verdicts,
            responses=tuple(answers),
            canary=case.canary,
        ),
        # An assertion that errored here answered about an answer that arrived:
        # the target was paid and the judging is what failed, which is a
        # different bill from the one above and a different thing to tell a
        # reader about before retrying it.
        "assertion" if any(v.status == "error" for v in verdicts) else "",
        line,
    )


def _calibrate(
    suite: Suite,
    mapper: Mapper,
    case: Case,
    calibration: Calibration,
    judge_samples: int,
    declared: Declared,
) -> tuple[CaseResult, Cause, CallTotals]:
    """A calibration case: the author's answer, graded by one check.

    **The target is not called.** The answer is known to be partially correct
    only because the author wrote it, so the driver builds the `Response` from
    the declaration — no cost, no latency, no trajectory, because no call was
    made — and hands it to the mapper like any other. That the mapper is on the
    path is the point: it is where the context a judge reads is built. (ADR 0024
    §4.1)

    **Only the named check runs**, and the skip belongs here for the reason a
    suspension's does: an assertion is never asked a question it then has to
    decline. `CostBudget` and `LatencyBudget` read figures a call nobody made
    does not have, and `ToolsCalled` a trajectory nobody produced; run on this
    case each would error, and every suite with a budget and a calibration case
    would exit 2 on every run for nothing. The skip is recorded rather than
    hidden: the run carries the band, whose `assertion_id` is the one verdict
    the case holds. (ADR 0024 §4.3)

    `suite.samples` repeats the judge alone here. Nothing is recorded into
    `responses`, whatever the suite asked for: the answer is already in the
    committed cases file. (ADR 0024 §4.7)
    """
    band = suite.band(calibration)
    check = suite.calibrated(calibration)
    response = Response(output=calibration.output, input=calibration.input)
    samples: list[EvaluatorInputs] = []
    for _ in range(suite.samples):
        try:
            samples.append(mapper(response, case))
        except Exception as exc:  # noqa: BLE001 — the ordinary case's treatment
            return (
                CaseResult(
                    case_id=case.id,
                    verdicts=(
                        _stamped(
                            check,
                            error_verdict(
                                check,
                                _clip(f"mapper raised {type(exc).__name__}: {exc}"),
                            ),
                        ),
                    ),
                    calibration=band,
                    error_kind="raised",
                ),
                "mapper",
                NO_CALLS,
            )
    verdict = _graded(suite, check, samples, judge_samples, declared)
    return (
        CaseResult(case_id=case.id, verdicts=(verdict,), calibration=band),
        "assertion" if verdict.status == "error" else "",
        # The target is not called here, so the target line gets a zero. What
        # the *judge* spent grading this case is on the judge line, where it
        # belongs: a calibration case is paid for, just not by the target.
        NO_CALLS,
    )


def _review(
    suite: Suite,
    mapper: Mapper,
    case: Case,
    answer: ReviewedAnswer,
    judge_samples: int,
    declared: Declared,
) -> tuple[CaseResult, Cause, CallTotals]:
    """A reviewed answer: an answer the application gave, graded by the one
    check a person said yes or no about. (ADR 0059 §1)

    `_calibrate`'s mechanics, beside it. **The target is not called**: the
    answer is the recorded one the person read, and the driver builds the
    `Response` from the declaration and hands it to the mapper, which is where
    the context a judge reads is built. **Only the named check runs**, for the
    reason `_calibrate` gives. Nothing is recorded into `responses`: the answer
    is in the cases file already.

    **The verdict is the judge's, as it scored**, and what the person said is
    written beside it, `reviewed`, bound to it by identity. Whether the two
    agree is read off the run by `contradicted`, as a lost band is read by
    `scale_lost`, so a stored run and a re-judged one say the same thing, and
    a contradiction is exit `1` from the run alone.

    **An episode's answer brings its steps** (ADR 0059 §1, amended
    2026-11-05): they reach the checks as a target's would, under
    `metadata["response"]`, with the calls and the names read off them, and
    the suite's trajectory checks run beside `check`. On a yes, a red one is
    a contradiction too.
    """
    asked = suite.reviewed(answer)
    checks = (*asked, *suite.on_the_steps(answer))
    # What the person said, as the gate holds it: the revision where there is
    # one, else the blind verdict, or nothing yet (ADR 0067 §1 (a), §2). The
    # whole answer's checks are bound by identity, and the names it expects to
    # fail are read as identities here, where the suite is. (ADR 0067 §4)
    good, failing = answer.held
    whole = answer.check is None
    reviewed = Reviewed(
        check=answer.check,
        assertion_id=None if whole else asked[0].identity,
        good=good,
        revised=answer.revised is not None,
        held_out=answer.held_out,
        judged=tuple(a.identity for a in asked) if whole else (),
        failing=tuple(a.identity for a in asked if a.name in failing),
        # The blind verdict beside a revision of the whole answer, so the
        # agreement before review is read from the run. (ADR 0067 §2)
        blind_failing=tuple(
            a.identity for a in asked if a.name in (answer.failing or ())
        )
        if whole and answer.revised is not None
        else (),
    )
    reported: dict[str, object] = {}
    if answer.steps is not None:
        calls = step_calls(answer.steps)
        reported = {
            "steps": [live_step(step) for step in answer.steps],
            "tool_calls": [
                {
                    "tool": call.tool,
                    "arguments": call.arguments,
                    "result": call.result,
                    "status": call.status,
                    "result_absence": call.result_absence,
                }
                for call in calls
            ],
            "tools": [call.tool for call in calls],
        }
    response = Response(output=answer.output, input=answer.input, metadata=reported)
    samples: list[EvaluatorInputs] = []
    for _ in range(suite.samples):
        try:
            samples.append(mapper(response, case))
        except Exception as exc:  # noqa: BLE001 — the ordinary case's treatment
            return (
                CaseResult(
                    case_id=case.id,
                    verdicts=tuple(
                        _stamped(
                            asked,
                            error_verdict(
                                asked,
                                _clip(f"mapper raised {type(exc).__name__}: {exc}"),
                            ),
                        )
                        for asked in checks
                    ),
                    reviewed=reviewed,
                    error_kind="raised",
                ),
                "mapper",
                NO_CALLS,
            )
    verdicts = tuple(
        _graded(suite, asked, samples, judge_samples, declared) for asked in checks
    )
    return (
        CaseResult(case_id=case.id, verdicts=verdicts, reviewed=reviewed),
        "assertion" if any(v.status == "error" for v in verdicts) else "",
        # The judge's spend is on the judge line, as a calibration case's is.
        NO_CALLS,
    )


def _asked(suite: Suite, case: Case) -> frozenset[str]:
    """The identities `_run_case` puts to `case`: `checks_asked`, which reads
    them off the same conditions that choose its branch, beside the suite so
    that `idle_checks` reads the same dispatch. (ADR 0027 §1)"""
    return checks_asked(suite, case)


def _reconciled(suite: Suite, results: Sequence[CaseResult]) -> list[CaseResult]:
    """`results`, with every gap between them and what was asked recorded as a
    named errored verdict — or `results` itself, untouched, when there is none.

    The run is kept rather than refused: its calls are paid for, and a resume
    would meet the same gap. Each gap becomes an errored verdict carrying the
    `unreconciled` marker, so the run exits 2 and cannot be promoted by the
    paths that already exist, and every reader names it. (ADR 0027 §3)
    """
    questions = {case.id: _asked(suite, case) for case in suite.cases}
    gaps = reconcile(questions, results)
    if not gaps:
        return list(results)

    # The three shapes nothing can repair without inventing something. The loop
    # in `execute` makes each of them unreachable, so meeting one is a defect
    # in this module, and it says so rather than recording a guess.
    by_id = {a.identity: a for a in suite.assertions}
    for gap in gaps:
        if gap.assertion_id:
            continue
        if gap.kind == "unasked":
            raise RuntimeError(
                f"the driver holds a result for case {gap.case_id!r} it should "
                "not: either the suite does not declare it or it was run twice"
            )
        if not questions[gap.case_id]:
            raise RuntimeError(
                f"the driver lost the result of suspended case {gap.case_id!r}"
            )

    first: dict[str, CaseResult] = {}
    for result in results:
        first.setdefault(result.case_id, result)
    repaired: list[CaseResult] = []
    for case in suite.cases:
        repaired.append(_repair(case, first.get(case.id), questions[case.id], by_id))
    return repaired


def _repair(
    case: Case,
    result: CaseResult | None,
    identities: frozenset[str],
    by_id: Mapping[str, Assertion],
) -> CaseResult:
    kept: list[Verdict] = []
    seen: set[str] = set()
    for verdict in () if result is None else result.verdicts:
        if verdict.assertion_id in identities and verdict.assertion_id not in seen:
            seen.add(verdict.assertion_id)
            kept.append(verdict)
            continue
        kept.append(
            unreconciled_verdict(
                verdict,
                f"a verdict for {verdict.score.name} was recorded on case "
                f"{case.id} beside the one it was asked, or where it was asked "
                "nothing: this is a gap in the record, not a judgement of the case",
            )
        )
    for identity in sorted(identities - seen):
        assertion = by_id[identity]
        kept.append(
            _stamped(
                assertion,
                unreconciled_verdict(
                    error_verdict(assertion, "unreconciled"),
                    f"{assertion.name} was asked of case {case.id} and no verdict "
                    "came back: this is a gap in the record, not a judgement of "
                    "the case",
                ),
            )
        )
    if result is not None and tuple(kept) == tuple(result.verdicts):
        return result
    return CaseResult(
        case_id=case.id,
        verdicts=tuple(kept),
        # Kept only while the result still says nothing: a suspension that now
        # has verdicts beside it was a result the suite did not ask to suspend.
        suspended=None if kept or result is None else result.suspended,
        responses=() if result is None else result.responses,
        canary=case.canary,
        calibration=None if result is None else result.calibration,
        reviewed=None if result is None else result.reviewed,
        judge_time=None if result is None else result.judge_time,
    )


def _over_id(suite: Suite, run_assertion: RunAssertion) -> str:
    """The identity of the check an aggregate's `over` names, which `Suite`
    has already resolved to exactly one declared assertion by its declared
    name. Recorded on the aggregate's verdict as `over`. (ADR 0027 §6, ADR
    0078 §1)"""
    return next(a.identity for a in suite.assertions if a.name == run_assertion.over)


def _marked(case: Case, result: CaseResult) -> CaseResult:
    """`result` with the case's mark and group, as the suite declares them,
    so the run records what an aggregate counted by and `compare()` can
    recount it without the suite. Before the journal has the case, which
    writes them too. (ADR 0078 §1)"""
    if result.label == case.label and result.group == case.group:
        return result
    return replace(result, label=case.label, group=case.group)


def _outcomes(
    suite: Suite, results: Sequence[CaseResult], run_assertion: RunAssertion
) -> tuple[CaseOutcome, ...]:
    """Every case the aggregate counts: its mark, and the verdict of the one
    check named by `over`.

    `Suite` has already refused an `over` that is absent or ambiguous, so a case
    that ran has exactly one verdict under that name — including a case whose
    target raised, where the driver built an errored verdict for every declared
    assertion. A suspended case has none, and is excluded rather than guessed at.

    **A scoped aggregate is filtered here**, and that is the whole of "the same
    machinery on a subset": `with_noise_interval` is handed a shorter list and
    needs no branch, so the per-sample re-evaluation of ADR 0006 §7 is
    restricted to the group because what it re-evaluates already is.

    Filtering here rather than inside the aggregate is deliberate.
    `per_sample_outcomes` gives up unless every judged case in the list carries
    the same number of samples; over the group, that condition is about the
    group, and one odd case elsewhere in the run cannot silence its interval.
    (ADR 0010 §7)
    """
    # Annotated: inferring the dict would widen the Literal to `str`.
    labels: dict[str, Label | None] = {c.id: c.label for c in suite.cases}
    # By identity, not by `score.name`: `Suite` resolved `over` to exactly one
    # declared assertion by its *declared* name, and a third-party assertion
    # may name its `Score` otherwise — which counted its cases as set aside
    # when nobody had set them aside. (ADR 0027 §6)
    over_id = _over_id(suite, run_assertion)
    # `getattr` rather than an attribute, for the reason `expand_by_group` reads
    # the flag that way: `RunAssertion` is a structural Protocol and a custom
    # aggregate that never heard of groups must go on satisfying it.
    group: str | None = getattr(run_assertion, "group", None)
    # Which cases were asked the check, read off the dispatch: one that reads a
    # key of `expect` a case declares none of was never asked of it, and its
    # absent verdict is not a suspension. (ADR 0069 §5)
    asked = {c.id: _asked(suite, c) for c in suite.cases}
    if group is None:
        counted = results
    else:
        groups = {c.id: c.group for c in suite.cases}
        counted = [r for r in results if groups.get(r.case_id) == group]
    return tuple(
        CaseOutcome(
            case_id=result.case_id,
            label=labels.get(result.case_id),
            verdict=next(
                (v for v in result.verdicts if v.assertion_id == over_id), None
            ),
            # Read off the *result* rather than the suite, because that is where
            # every other reader of this fact will find it — a stored run has no
            # suite beside it. (ADR 0016 §1)
            canary=result.canary,
            calibration=result.calibration is not None,
            reviewed=result.reviewed is not None,
            not_asked=result.suspended is None
            and over_id not in asked.get(result.case_id, frozenset({over_id})),
        )
        for result in counted
    )


def evidence(
    *,
    tenant: str,
    environment: str,
    suite: str,
    config_hash: str,
    cases_digest: str,
    artifacts: Mapping[str, str],
    pinned: Sequence[str],
    target: SystemConfig,
    judge: SystemConfig,
    record_responses: bool,
    git_commit: str | None,
    digline_version: str,
) -> JudgedUnder:
    """The value `execute()` hands out and asks back, from the facts it holds.

    `artifacts` is each path with its digest, as a journal's header keeps them.

    One function for its two callers, `execute()`, which reads them off the
    suite and the target, and `digline.host.measure`, which reads them off the
    header of the leg the results come from. (ADR 0017 §4.1)
    """
    return JudgedUnder(
        tenant=tenant,
        environment=environment,
        suite=suite,
        config_hash=config_hash,
        cases_digest=cases_digest,
        artifacts=exact_digest(dict(artifacts)),
        pinned=exact_digest(list(pinned)),
        target_config=_declared_digest(target),
        judge_config=_declared_digest(judge),
        record_responses=record_responses,
        git_commit=git_commit,
        digline_version=digline_version,
    )


def _declared_digest(config: SystemConfig) -> str:
    """What was declared, without what was learned by answering.

    A target and a judge say more after a run than before it, and nothing
    moved: `OBSERVED_FIELDS` are the provider's words, and a configuration
    `reported` by the answer is the application's. Compared whole, one object
    used twice would refuse its own results.
    """
    learned = config.reported == "answer"
    declared = {
        key: value
        for key, value in config.values.items()
        if not learned and key not in OBSERVED_FIELDS
    }
    return exact_digest([config.reported, declared, config.identities])


def _refuse_unread_files(
    suite: Suite, target: object, held: int, artifacts: Mapping[str, Artifact] | None
) -> None:
    """Refuse results kept beside files this launch was not handed.

    The suite, or its target, says a prompt is under test, and nothing here says
    what it holds now: with none handed in the original run either, the evidence
    of the two would agree and prove nothing. The rule `pinned` has for every
    run, asked here of a reuse alone. (ADR 0017 §4.1)
    """
    if artifacts:
        return
    whose = "the suite" if suite.artifacts else "the target"
    if suite.artifacts or (isinstance(target, HasArtifacts) and target.artifacts()):
        raise ValueError(
            f"done names {held} case(s) already run, {whose} declares files under "
            "test, and this launch passed no `artifacts`: whether one of them "
            "changed since cannot be known. Read them with "
            "`digline.host.read_artifacts` and pass `artifacts=`, in the run that "
            "is kept and in this one"
        )


def _refuse_without_evidence(
    suite: Suite, held: int, given: JudgedUnder | None, now: JudgedUnder
) -> None:
    """Refuse results nothing says were judged under this suite.

    For every case, not only for one whose answer is fixed: a result is paired
    by the case's id and the check's identity, and neither moves with a case's
    `vars`, a threshold or a model. (ADR 0017 §4.1, #1281)
    """
    if given is None:
        raise ValueError(
            f"done names {held} case(s) already run and no `judged_under` beside "
            "them: nothing says which cases and which rules they were judged "
            "under, and a result kept across a change of either is a verdict "
            "nobody measured. Pass the `judged_under` that digline handed to "
            "`on_case` in the run they come from, or leave `done` out and judge "
            "them again"
        )
    moved = given.differences(now)
    if moved:
        raise ValueError(
            f"done names {held} case(s) judged under other conditions: "
            f"{', '.join(moved)} changed since then. Judge them again, or put "
            "back what moved"
        )
    lost = untellable(suite.cases)
    if lost is not None:
        # The digests agree and prove nothing. (ADR 0017 §6.1)
        raise ValueError(
            f"done names {held} case(s) already run, and {lost.sentence()}. Leave "
            "`done` out and judge them again"
        )


def price_digest_of(target: object) -> str:
    """The declared-price digest a target contributes to `config_hash`, or `""`.

    One function for every call site that computes the hash — `execute`, the
    journal header, `promote`, `view`, `rejudge` — so none of them can come to
    read a target's price differently. (ADR 0022 §4)

    **And the one place its shape is checked.** The digest enters `config_hash`
    as it is, so `3`, `"3"` and `"anything"` were three run keys, moved for a
    reason no reader could see, and a baseline promoted under one matched
    nothing else. A falsy value that is not `""` vanished from the hash without
    a word. Only `ProviderTarget` produces a digest, from a price the suite
    declared, so one of any other shape is a price declaration that went round
    ADR 0022, and it is refused (#423).
    """
    if not isinstance(target, DeclaresPrice):
        return ""
    digest = cast(object, target.price_digest)
    if digest == "":
        return ""
    if not isinstance(digest, str):
        raise TargetShapeError(
            f"the target's `price_digest` is of type {type(digest).__name__}: it "
            "enters config_hash, the run's identity, as it is, so a value "
            "`pricing_digest` did not produce moves the run's key for a reason "
            "nobody reading the run can see. Declare the price through "
            "ProviderTarget's pricing (ADR 0022), or remove the attribute."
        )
    if not _PRICING_DIGEST.fullmatch(digest):
        shown = digest if len(digest) <= 40 else digest[:40] + "..."
        raise TargetShapeError(
            f"the target's `price_digest` is {shown!r}, which is not the "
            f"shape `pricing_digest` produces ({_PRICING_DIGEST_SHAPE}): a "
            "digest written by hand is a price declaration that goes round "
            "ADR 0022, and it would move the run's key for a reason nobody "
            "reading the run can see. Declare the price through "
            "ProviderTarget's pricing, or remove the attribute."
        )
    return digest


#: What `pricing_digest` returns: the first 16 hex characters of a SHA-256.
#: `tests/test_target_shape.py` holds the two together.
_PRICING_DIGEST = re.compile(r"[0-9a-f]{16}")
_PRICING_DIGEST_SHAPE = "16 lowercase hexadecimal characters"


def refuse_cost_ceiling(max_cost: float | None) -> None:
    """Refuse a ceiling nothing can stay under, or that a NaN would never
    trip, rather than read it as no ceiling. (ADR 0064 §2)

    `execute()` asks it before the first call, and so does `digline run
    --check`, which stops there: one function, so the refusal the check says
    is the one the run would give.
    """
    if max_cost is not None and not (math.isfinite(max_cost) and max_cost > 0):
        raise RefusedError(
            f"max_cost is {max_cost!r}: a cost ceiling is a positive number of USD"
        )


def check_target(target: object) -> None:
    """Refuse a target whose declared members digline cannot use.

    Everything a target declares beside being callable is asked for rather
    than required, and was read only by its first reader: a `preflight` that is
    not callable raised `TypeError` where it was called, a `config` of the
    wrong shape a bare `ValueError`, both exit 70. A `price_digest` of the wrong
    shape was taken into the run's identity. Each now raises
    `TargetShapeError`, exit 64. (#423)

    **Called from two places.** `execute()` calls it first, because a library
    caller hands it a target nobody loaded. `load_target` calls it as the
    target is picked, so a command that loads a target and never runs it,
    `promote --target` among them, refuses the same shapes. The digest needs
    neither: `price_digest_of` refuses it wherever it is read, and every
    command reads it there. What this cannot see is what a target returns, or a
    configuration it learns only by answering: those exist only once it is
    called.
    """
    if isinstance(target, Preflight) and not callable(target.preflight):
        raise TargetShapeError(
            f"the target's `preflight` is of type "
            f"{type(cast(object, target.preflight)).__name__}, which cannot be "
            "called: digline calls it with the suite's cases before the first "
            "call to the target. Define it as a method, or remove it."
        )
    price_digest_of(target)
    target_config(target)
    answers_of(target)


def execute(
    suite: Suite,
    target: Target,
    *,
    created_at: str,
    mapper: Mapper = default_mapper,
    git_commit: str | None = None,
    run_metadata: Mapping[str, object] | None = None,
    artifacts: Mapping[str, Artifact] | None = None,
    pinned: Sequence[str] | None = None,
    modules_unchecked: Sequence[str] | None = None,
    done: Mapping[str, CaseResult] | None = None,
    on_case: Callable[[CaseProgress], None] | None = None,
    on_unpriced: Callable[[str], None] | None = None,
    pricing: str | None = None,
    judge_samples: int = 0,
    spent: CallTotals | None = None,
    around_target: AroundTarget[Response] | None = None,
    max_cost: float | None = None,
    timed: Mapping[str, Sequence[Mapping[str, float]]] | None = None,
    earlier: EarlierLegs | None = None,
    on_undeclared_timing: Callable[[str], None] | None = None,
    judged_under: JudgedUnder | None = None,
) -> Run:
    """Run `suite` against `target` and return the resulting `Run`.

    `timed` maps a case in `done` to the declared timings its answers
    reported, as the journal wrote them, so a resumed run summarises every
    leg and not only this one. `on_undeclared_timing` is called after the last
    case, once per name the target reported and the suite does not declare,
    in the order first met: the sentence is for the person who ran the
    command, and the name never reaches the summary. (ADR 0077 §2, §3)

    Serial on purpose in this first round: concurrency against real providers
    needs rate-limit keys, adaptive backoff and a single layer owning retries,
    which is an ADR of its own rather than a flag added here.

    `run_metadata` describes *this launch* — which model, which prompt version —
    rather than the declared suite, which is why it is an argument here and not
    a field on `Suite`. It lands in `Run.metadata`, where nothing travels across
    a boundary unless `suite.disclosure` names it.

    `created_at` is passed in rather than read from the clock, so a run stays
    reproducible and the driver's tests stay deterministic;
    `digline.host.utc_now_iso()` is the clock for callers who want now. It keeps
    microseconds, and it has to: a run's key is built from `created_at`, so two
    runs of one suite stamped in the same second would share a key, and the
    second would silently replace the first. (#285)

    `done` maps `case_id` to a result somebody already holds — a journal, after
    a killed run (ADR 0017 §4). Those cases are **not called**, and their
    results are placed where the *suite* puts them rather than where the journal
    does, so a resumed run's `results` are in the same order as an uninterrupted
    one's. The driver still knows nothing about the store: what it receives is a
    mapping of values.

    `judged_under` is the evidence of the run those results were judged in, and
    a non-empty `done` is refused without it, or where it does not match this
    suite, this target and these judges: a result is paired by the case's id
    and the check's identity, and neither moves with a case's `vars`, a
    threshold or a model. **It comes from the original run**, on every
    `CaseProgress` handed to `on_case`; one built from the suite as it is now
    always matches, and proves nothing. It compares what a journal compares.
    Two of those facts are the caller's to hand over, in both runs: `artifacts`,
    asked for wherever the suite or the target declares files, and
    `git_commit`, which nothing here can miss: with none handed over, a change
    of the code around the suite is not seen. (ADR 0017 §4.1)

    `on_case` is called once per finished case, before the next one starts. It
    is deliberately **not** wrapped: everything else here is contained — a
    target that raises errors its case, a broken assertion errors its own line —
    and the failure this one would hide is a recorder that stopped recording
    while the run went on for another six hundred calls, which is the loss the
    journal exists to end.

    `on_unpriced` is called after the last case, once per distinct sentence
    saying why a call this run made could not be priced: the target's in the
    order first met, then the judges'. The sentences never reach the `Run`:
    they are for the person who ran the command, who used to read them as
    the reason of an errored check. (ADR 0004 §8.3)

    `spent` is what the **earlier legs of this same run** consumed, read off
    the journal and carried in so the finished document states the whole run's
    bill rather than the last leg's (ADR 0025 §11). It is mandatory whenever
    `done` is non-empty and refused otherwise: a resumed run whose earlier legs
    had no bill beside them would under-bill in silence, and a caller that
    genuinely kept no figures says so explicitly with `CallTotals(calls=n)`.
    Nothing is derived from `done` itself — a number reconstructed by arithmetic
    is one that eventually disagrees with the calls that were made.

    `earlier` is what those legs spent on the judges and how long they took, as
    the journal recorded it. Without it the judges' line of a resumed run holds
    this leg's calls only and says so, and the run records no `duration`: a last
    leg's time is not the run's. (ADR 0085 §3, ADR 0088 §5)

    `max_cost` is a ceiling on what the run **has measured** it spent, in USD:
    after each case, once `on_case` has it, the target's calls and the judges'
    are added up, with the earlier legs of a resumed run, and above the
    ceiling the run stops with `CostCeilingReached` before the next case. A
    call whose cost is not known adds nothing it does not know, so the
    ceiling reads at least what was spent, never more. It is not compared with
    any estimate before the run: nothing before the first call can say what a
    run will cost at most. (ADR 0064)

    `judge_samples` asks each judged check that many times per answer. It is a
    measurement of the judge on answers that do not move, so it is refused on
    any target but a `Replay`, before the first call: on a live target the
    answers move too, and the range would be the target's and the judge's
    together under the judge's name. The run returned carries no marker of it;
    `rejudge` stamps `Run.judge_samples` beside `rejudged_from`. (ADR 0024 §5.2)

    `around_target` is entered around **each call of the target**, and only
    that call, and its `settle` is applied to what the target returned before
    the mapper and the assertions read it. `None`, the default, is no hook: the
    response is the target's. `digline.host` passes
    `digline.recorder.collecting`, so a run reads the calls a target makes
    through wrapped clients; a library caller passes it the same way, and
    without it a target's response is what it reports. (ADR 0060 §3)
    """
    # **The invariant that catches a disconnected caller**, and it is here rather
    # than in a test because a test cannot be forgotten into existence. A suite
    # that declares `pinned` and a launch that hands down no pin set is a wiring
    # mistake, not a run: it would record `Run.pinned = ()`, compare green
    # forever, and the author would believe a control was watching their tool
    # definitions. 0.19.0 shipped that way through every unit test and was caught
    # by a delta-pass instead, which is why the check is written where the
    # mistake is made rather than where it shows. (ADR 0029 §4)
    if suite.pinned and not pinned:
        raise ValueError(
            f"suite {suite.name!r} pins "
            f"{', '.join(str(path) for path in suite.pinned)}, and this launch "
            "passed no resolved pin set to `execute`. The run would record no "
            "pin and compare green whatever the file did — declaring a control "
            "that cannot fire is worse than declaring none. The caller reads "
            "them with `digline.host.read_pinned` and passes `pinned=`"
        )
    if judge_samples:
        # Imported here: `replay` imports this module.
        from digline.run.replay import Replay

        if judge_samples < 2:
            raise RefusedError(
                f"judge_samples is {judge_samples}: asking the judge once is an "
                "ordinary judgement, and a range needs at least two"
            )
        if not isinstance(target, Replay):
            raise ValueError(
                "judge_samples measures the judge on answers that do not move, so "
                "it runs only on a replay: on a live target the range would mix "
                "the target's variance into the judge's. Use `rejudge`"
            )
    # Asked before anything is called. A target that can check itself against
    # the suite says so by having the method; the ones that cannot are plain
    # functions and are left alone.
    # Its shape first, so a `preflight` that cannot be called, or a declared
    # configuration or price of the wrong shape, is refused before the suite is
    # paid for, not after. The configuration's answer is discarded: it is asked
    # for again below.
    started = perf_counter()
    check_target(target)
    if isinstance(target, Preflight):
        target.preflight(suite.cases)
    # And the judge's, for the same reason and discarded the same way: a judge
    # that names no price or no instrument should say so before the suite is
    # paid for. The answer recorded is the one taken after the last case.
    judge_config(suite)
    # And each judge's own preflight, wherever it sits — inside `Repeated` or
    # any other wrapper — before the first call to the target or a judge: a
    # judge whose model has no price refuses the run here, and no call is
    # made. Until this, a plugin's tests called it and the driver did not, so
    # an unpriced judge answered, its price raised in `_ask`, and every case
    # was paid for and errored. (ADR 0004 §8.0, as decided 2026-11-12)
    for judge in judges(suite.assertions):
        if _takes_no_cases(judge):
            judge.preflight()
    # A ceiling nothing can stay under, or that a NaN would never trip, is
    # refused here rather than read as no ceiling. (ADR 0064 §2)
    refuse_cost_ceiling(max_cost)

    # Read before the first case, because a judge's counters are monotone for
    # the life of the object: what this run spent is the difference between
    # this reading and the one after the last case. A suite that builds its
    # judge fresh starts at zero and the subtraction is a no-op; one that
    # reuses it across runs is the case this exists for. (ADR 0025 §4)
    judging_before = judge_totals(suite)
    # The same reading, of why the judges could not price a call: this run's
    # sentences are the ones whose count rose. (ADR 0004 §8.3)
    reasons_before = _unpriced_reasons(suite)
    unpriced: dict[str, None] = {}
    # Before the first case, like the reading above: the name a verdict is held
    # to is the one the assertion declared, not one it may have taken since.
    # (ADR 0027 §6, amended 2026-09-28)
    declared = _declared(suite)

    reuse = dict(done or {})
    unknown = sorted(set(reuse) - {case.id for case in suite.cases})
    if unknown:
        # Refused here rather than in the caller, because it is an invariant of
        # this function: a run assembled out of two suites would be a document
        # naming one configuration over cases from another. A journal is
        # refused earlier and by a wider rule (ADR 0017 §6); this catches the
        # library caller who builds `done` by hand.
        raise ValueError(
            f"done names {len(unknown)} case(s) the suite does not declare "
            f"({', '.join(unknown)}): a run may not be assembled out of two "
            "case sets"
        )
    if reuse and spent is None:
        # Checked after the wider invariant above, which is about whether these
        # cases belong to this run at all — a question that comes before what
        # they cost.
        raise ValueError(
            f"done names {len(reuse)} case(s) already run and no `spent` beside "
            "them: their calls were paid for, and a run that cannot add them up "
            "would report a bill missing a whole leg. Pass the journal's "
            "`Pending.spent`, or `CallTotals(calls=…)` if you kept no figures"
        )
    # Taken once, before the first case, so every case carries what this run is
    # judged under. The price as the run will state it. (ADR 0017 §4.1)
    under = evidence(
        tenant=suite.tenant,
        environment=suite.environment,
        suite=suite.name,
        config_hash=suite.config_hash(
            pricing=price_digest_of(target) if pricing is None else pricing
        ),
        cases_digest=suite.cases_digest(),
        artifacts={path: item.sha for path, item in (artifacts or {}).items()},
        pinned=tuple(pinned or ()),
        target=target_config(target),
        judge=judge_config(suite),
        record_responses=suite.record_responses,
        git_commit=git_commit,
        digline_version=__version__,
    )
    if reuse:
        _refuse_unread_files(suite, target, len(reuse), artifacts)
        _refuse_without_evidence(suite, len(reuse), judged_under, under)
    # `spent` with an empty `done` is **not** refused: a resume where every
    # journalled case is being retried reuses nothing and still owes the earlier
    # legs' money. What was already paid does not depend on what will be called.

    results: list[CaseResult] = []
    # Starts from what the earlier legs paid, so the total is the run's and not
    # this leg's. A case reused from `done` adds nothing of its own here: its
    # calls are already inside `spent`, and counting them again out of its
    # recorded answers would bill them twice. (ADR 0025 §11)
    billed = spent or NO_CALLS
    # Per case, the declared timings each answer reported: the earlier legs'
    # from the journal, this leg's as they arrive. (ADR 0077 §3)
    timings: dict[str, tuple[Mapping[str, float], ...]] = {}
    undeclared: dict[str, None] = {}
    # How long each call took, per case: the earlier legs' from the journal, this
    # leg's as they are made. A replay calls no target, so it has no target time.
    # (ADR 0088 §2)
    target_ms = {} if earlier is None else dict(earlier.target_ms)
    judge_ms = {} if earlier is None else dict(earlier.judge_ms)
    # And what the earlier legs' judges were paid. (ADR 0085 §3)
    judged_before = NO_CALLS if earlier is None else earlier.judge
    for case in suite.cases:
        if case.id in reuse:
            results.append(_marked(case, reuse[case.id]))
            timings[case.id] = tuple((timed or {}).get(case.id, ()))
            continue
        collected: list[dict[str, float]] = []
        took: list[float | None] = []
        judged_so_far, clocks = judge_totals(suite), _times_so_far(suite)
        result, cause, line = _run_case(
            suite,
            target,
            mapper,
            case,
            judge_samples,
            declared,
            unpriced,
            around_target,
            collected,
            undeclared,
            took,
        )
        timings[case.id] = tuple(collected)
        judging = _judge_share(judged_so_far, judge_totals(suite))
        target_ms[case.id] = () if _replaying(target) else tuple(took)
        judge_ms[case.id] = _judges_took(suite, clocks, result, judging)
        result = replace(
            _marked(case, result), judge_time=judge_time(judge_ms[case.id])
        )
        results.append(result)
        billed = billed + line
        if on_case is not None:
            # Asked per case rather than once at the end, because a recorder
            # that kept only the verdicts would resume into the averaging ADR
            # 0005 §8 refuses: the identity the provider reported has to be on
            # disk before the crash. Both are property reads on objects this
            # function already holds. (ADR 0017 §7)
            on_case(
                CaseProgress(
                    result=result,
                    observed_target=target_config(target),
                    observed_judge=judge_config(suite),
                    cause=cause,
                    # Written to the journal whatever the suite records: the
                    # money is spent either way, and a leg that did not say so
                    # is a leg the resumed document cannot bill. (ADR 0025 §11)
                    usage=line,
                    # And the timings, for the same reason. (ADR 0077 §3)
                    timings=timings[case.id],
                    # The judges' bill and every call's time, whatever the suite
                    # records: a resumed run restates both whole. (ADR 0085 §3,
                    # ADR 0088 §2)
                    judge_usage=judging,
                    target_ms=target_ms[case.id],
                    judge_ms=judge_ms[case.id],
                    judged_under=under,
                )
            )
        if max_cost is not None:
            # After the journal has the case, so a stop keeps what was paid
            # for. The judges' share is read as the document's will be. (ADR
            # 0064 §2)
            measured = (
                billed.spent_usd
                + judged_before.spent_usd
                + _judge_share(judging_before, judge_totals(suite)).spent_usd
            )
            if measured > max_cost:
                raise CostCeilingReached.stopped(
                    done=len(results),
                    declared=len(suite.cases),
                    spent_usd=measured,
                    ceiling_usd=max_cost,
                )
    # And asked again, because a target may only be able to *learn* its
    # configuration by answering: the model call an `HttpTarget` evaluates
    # happens on the other side of HTTP, so the application reports it in the
    # response and there is nothing to read until a case has run (ADR 0005 §8).
    # A target that declares statically gives the same answer both times.
    declared = target_config(target)
    # Before the aggregates, so a gap is counted in them as what it is — a
    # check that could not be judged — and never as a case set aside.
    results = _reconciled(suite, results)
    marks = {c.id: c for c in suite.cases}
    results = [
        _marked(marks[r.case_id], r) if r.case_id in marks else r for r in results
    ]
    # The judge is asked again too. Its observed identity — which instrument
    # *actually* graded, as the provider reported it — does not exist until it
    # has been asked something, and a judge whose alias rolled is ADR 0005 §4's
    # reduced comparability with nobody to notice it. A judge that declares
    # statically gives the same answer both times. (ADR 0005 §9)
    grading = judge_config(suite)
    # Aggregates are computed here because they are *recorded data*: they belong
    # in the run, so they are born where the verdicts are. The core stays pure
    # and `compare()` and the report only read them.
    #
    # `with_noise_interval` evaluates each one once more per sample index, so an
    # aggregate — which has no samples of its own — still records how far it
    # moves. It costs no call to anything: the per-case samples already exist
    # and a `RunAssertion` is a pure function. (ADR 0006 §7)
    aggregate = tuple(
        replace(
            with_noise_interval(
                run_assertion, _outcomes(suite, results, run_assertion)
            ),
            # Who wrote the aggregate's metadata: a run-level check digline
            # wrote, or one the suite did. (ADR 0034 §17.3)
            origin=origin(run_assertion),
            check_type=check_type(run_assertion),
            # Which check it counted, so `compare()` can recount it over the
            # cases both runs judged. (ADR 0078 §1)
            over=_over_id(suite, run_assertion),
        )
        for run_assertion in suite.run_assertions
    )
    if on_unpriced is not None:
        reasons_after = _unpriced_reasons(suite)
        for sentence, count in reasons_after.items():
            if count > reasons_before.get(sentence, 0):
                unpriced.setdefault(sentence, None)
        for sentence in unpriced:
            on_unpriced(sentence)
    if on_undeclared_timing is not None:
        for name in undeclared:
            on_undeclared_timing(name)
    price = price_digest_of(target) if pricing is None else pricing
    return Run(
        tenant=suite.tenant,
        environment=suite.environment,
        suite=suite.name,
        # The declared price is read off the target, unless the caller already
        # knows it: a replay's target is a wrapper around stored answers and
        # declares nothing, so `rejudge` passes the real target's digest.
        # (ADR 0022 §4)
        config_hash=suite.config_hash(pricing=price),
        # A partial measurement says so, with the suite it was taken from,
        # hashed under the same price. (ADR 0076 §2)
        partial=partial_mark(suite, pricing=price),
        created_at=created_at,
        git_commit=git_commit,
        results=tuple(results),
        aggregate=aggregate,
        metadata=dict(run_metadata or {}),
        # Asked of the target and of the judges, not passed in: unlike an
        # artifact this needs no filesystem, so the driver can ask directly and
        # a library caller gets it without going through the CLI. (ADR 0005 §6)
        target_config=declared,
        answers=answers_of(target),
        judge_config=grading,
        # Resolved by the host, like the artifacts themselves: matching a declared
        # path to the key a run files it under needs the filesystem, and this
        # layer opens no files. The invariant at the top of this function is what
        # makes handing them down unforgettable. (ADR 0029 §3)
        pinned=tuple(pinned or ()),
        # What the loader found, handed down like the pins. `None` from a caller
        # that loaded nothing through digline is *not recorded*, and is written
        # so rather than as an empty list. (ADR 0052, decision 2)
        modules_unchecked=(
            None if modules_unchecked is None else tuple(modules_unchecked)
        ),
        # Already read, like `created_at` and `git_commit`: the driver produces
        # a `Run` and opens no files. What the suite *declares* is a list of
        # paths; turning those into bytes is the CLI's job. (ADR 0003)
        artifacts=dict(artifacts or {}),
        # Stamped here and not in the core, which reads no process-global state.
        # The driver is what produces a document, so the document's claim about
        # its own provenance has one author — beside `created_at` and
        # `git_commit`, which arrive for the same reason. (ADR 0014 §3)
        digline_version=__version__,
        # The bill, as two lines. Always recorded — even all zeros — because a
        # run that was executed knows what it consumed, and `None` is reserved
        # for a document nobody recorded one on. (ADR 0025 §1)
        usage=RunUsage(
            # A replay calls no target, so its target line is a zero and not a
            # partial: the recorded `cost_usd` it replays was spent by the run
            # that measured, and restating it here would bill this run for
            # another's calls. The per-case figure still feeds `CostBudget`,
            # which is what made it ride the record. (ADR 0025 §3)
            target=NO_CALLS if _replaying(target) else billed,
            judge=(
                _earlier_legs_unseen(
                    _judge_share(judging_before, judge_totals(suite)),
                    suite,
                    reuse,
                    spent,
                )
                if earlier is None
                else earlier.judge + _judge_share(judging_before, judge_totals(suite))
            ),
        ),
        # Up to here: what writes the document is not in it. (ADR 0088 §2)
        duration=_took(
            earlier,
            bool(reuse) or (spent is not None and spent != NO_CALLS),
            results,
            target_ms,
            judge_ms,
            (perf_counter() - started) * 1000.0,
        ),
        # The declared names, over every answer that reported them; absent
        # where the suite declares none. A replay's are the recorded ones,
        # handed back by the replay, never new. (ADR 0077 §3, §6)
        timings=(
            summarise_timings(
                (t for case in timings.values() for t in case), suite.timings
            )
            if suite.timings
            else None
        ),
    )
