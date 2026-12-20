"""`EachStep`: one rule, held at each step it applies to, against a state.

In a module of its own, beside `assertions`, because it reads the steps through
`record_steps`, the run document's own reader, and `run` imports `assertions`.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import ClassVar, cast

from digline.core.assertions import (
    FIRST_FAILED_STEP,
    STEPS_CHECKED,
    AssertionBase,
    StepActor,
    _reported,  # pyright: ignore[reportPrivateUsage]
    _trajectory,  # pyright: ignore[reportPrivateUsage]
)
from digline.core.refused import RefusedError
from digline.core.run import RecordedStep, ToolStatus, record_steps
from digline.core.types import (
    ALL_KINDS,
    CheckKind,
    EvaluatorInputs,
    OutputKind,
    Verdict,
)

__all__ = ["EachStep", "Step"]


@dataclass(frozen=True, slots=True)
class Step:
    """One step, as `EachStep` hands it to the suite's functions.

    The same whether the steps come from a target or from a recorded run, so a
    re-judge computes the state the live run computed: `arguments` is the
    decoded mapping and `result` is text, where a target may report either in
    another shape and a run records both as text. A key a target adds to a step
    and a run does not record is not here, for the same reason. (ADR 0091 §2)
    """

    index: int
    actor: StepActor
    #: The tool a `tool` step called; `None` on a `model` step.
    tool: str | None = None
    #: The call's arguments. `None` where none were reported, or where what was
    #: reported is not a JSON object.
    arguments: Mapping[str, object] | None = None
    #: What the tool returned, as text. `None` where nobody reported it.
    result: str | None = None
    #: How the call ended: `success`, `error` or `not_reported`.
    status: ToolStatus | None = None
    #: Why a `model` step's turn ended, where it was reported.
    finish: str | None = None


def _step(recorded: RecordedStep) -> Step:
    call = recorded.call
    if call is None:
        return Step(index=recorded.index, actor=recorded.actor, finish=recorded.finish)
    return Step(
        index=recorded.index,
        actor=recorded.actor,
        tool=call.tool,
        arguments=_arguments(call.arguments),
        result=call.result,
        status=call.status,
    )


def _arguments(text: str | None) -> Mapping[str, object] | None:
    if text is None:
        return None
    try:
        found: object = json.loads(text)
    except json.JSONDecodeError:
        return None
    return cast("Mapping[str, object]", found) if isinstance(found, dict) else None


@dataclass(frozen=True, slots=True)
class EachStep[S](AssertionBase):
    """A rule held at every step it applies to, against a state computed from
    the steps before it.

        EachStep(
            name="refund_while_authorised",
            state=authorised,
            when=lambda step, state: step.tool == "issue_refund",
            rule=lambda step, state: state,
        )

    Where `Before` asks whether a call came earlier, this asks whether what an
    earlier call established still holds: an authorisation granted and since
    expired is a `Before` that passes and a rule that is broken. (ADR 0091)

    - `state` is given the steps before the one in hand, in order, and returns
      whatever the rule needs. Computed here from the steps, and never by the
      target, so a re-judge computes it again.
    - `when` is given a step and that state, and says whether the rule applies.
    - `rule` is given the same two, at each step it applies to, and says
      whether the step keeps it.

    One verdict for the case: it fails where one step broke the rule. Its
    metadata counts `steps_checked` and `steps_not_applicable`, and a failure
    names `first_failed_step`, the index of the first step that broke it.

    **A rule that applied to no step is `not_applicable`**: it was neither kept
    nor broken, so the case is in no count of what passed, and `steps_checked`
    is 0. With `must_apply=True` the same case is a failure, for a suite whose
    every case has to reach the step the rule is about. (ADR 0092)

    `name` is **mandatory and has no default**, unlike the other checks on the
    steps. A function has no content an identity can read, so two rules under
    one name would be one check: the name is what tells them apart, and
    changing it is how a suite says the rule is another one.

    `when` and `rule` return a `bool` and nothing else. A function that forgot
    its `return` gives `None`, and read as false it would be a rule that never
    applies, which no reader would question: it is an `error` instead.

    Read from the response's `steps` alone, as `MaxSteps` is. A call reported
    without its tool's name stops the reading there: a violation before it
    stands, and otherwise the check errors, because nobody can say what `when`
    and `state` would have made of it.
    """

    name: str
    state: Callable[[Sequence[Step]], S]
    when: Callable[[Step, S], bool]
    rule: Callable[[Step, S], bool]
    must_apply: bool = field(default=False, kw_only=True)
    KIND: ClassVar[CheckKind] = "deterministic"
    SAYS_EACH_SAMPLE: ClassVar[bool] = True
    threshold: float = field(default=1.0, kw_only=True)
    tolerance: float | None = field(default=None, kw_only=True)
    floor_standard_errors: float | None = field(default=None, kw_only=True)
    accepts: frozenset[OutputKind] = field(default=ALL_KINDS, kw_only=True)

    def __post_init__(self) -> None:
        if not isinstance(cast(object, self.name), str) or not self.name:
            raise RefusedError(
                "EachStep.name must be a non-empty string: the name is what "
                "tells one rule from another"
            )
        for asked in ("state", "when", "rule"):
            if not callable(getattr(self, asked)):
                raise RefusedError(f"EachStep.{asked} must be a function")
        if type(self.must_apply) is not bool:
            raise RefusedError(
                f"EachStep.must_apply must be True or False, got {self.must_apply!r}"
            )

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        read = _trajectory(self, inputs, steps_only=True, reads="reads")
        if isinstance(read, Verdict):
            return read
        try:
            # What the run document would hold, and so what a replay hands back.
            recorded = record_steps(_reported(inputs)) or ()
        except ValueError as exc:
            return self._error(f"the steps could not be read: {exc}")
        steps = tuple(_step(step) for step in recorded)

        checked = 0
        broken: list[Step] = []
        unnamed: int | None = None
        for at, step in enumerate(steps):
            if step.actor == "tool" and step.tool is None:
                unnamed = at
                break
            state = self.state(steps[:at])
            applies = cast(object, self.when(step, state))
            if not isinstance(applies, bool):
                return self._not_a_bool("when", at, applies)
            if not applies:
                continue
            checked += 1
            kept = cast(object, self.rule(step, state))
            if not isinstance(kept, bool):
                return self._not_a_bool("rule", at, kept)
            if not kept:
                broken.append(step)

        metadata: dict[str, object] = {
            STEPS_CHECKED: checked,
            "steps_not_applicable": (len(steps) if unnamed is None else unnamed)
            - checked,
        }
        if broken:
            first = broken[0]
            metadata[FIRST_FAILED_STEP] = first.index
            return self._graded(
                0.0,
                f"{len(broken)} of the {checked} step(s) the rule applies to broke "
                f"it, the first at step {first.index}, {_named_step(first)}",
                metadata=metadata,
            )
        if unnamed is not None:
            return self._error(
                f"step {unnamed} is a call reported without the name of its "
                "tool: whether the rule applies there, and the state after it, "
                "is decided by a name nobody reported"
            )
        if not checked:
            none = f"the rule applied to none of the {len(steps)} step(s)"
            if self.must_apply:
                return self._graded(
                    0.0,
                    f"{none}, and must_apply asks that it apply: nothing was checked",
                    metadata=metadata,
                )
            return self._not_applicable(
                f"{none}: nothing was checked", metadata=metadata
            )
        return self._graded(
            1.0,
            f"the {checked} step(s) the rule applies to kept it, of {len(steps)}",
            metadata=metadata,
        )

    def _not_a_bool(self, asked: str, at: int, value: object) -> Verdict:
        return self._error(
            f"`{asked}` returned a {type(value).__name__} at step {at}, and not "
            "True or False: nothing says what that means for the rule"
        )


def _named_step(step: Step) -> str:
    return f"a call to {step.tool!r}" if step.actor == "tool" else "a model step"
