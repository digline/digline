"""Two checks of this example's own, each a digline check asked of some cases.

digline asks **every check of every case** (ADR 0069's context says so, and
why). Most of this suite's rules hold for every refund request, so they are
digline's checks as they ship. Two do not:

- *no refund while the approval is pending* holds only where an approval came
  back pending. `WhilePending` asks `Never` there, and is the check that says
  so everywhere else;
- *exactly this path* is a different path for each kind of request.
  `DeclaredPath` asks `ToolsCalled` for the sequence the case declares in
  `cases.json`, under `metadata.path`.

Each is a pure function of `EvaluatorInputs`, callable on its own, like every
check (fixed decision 1). Each passes the verdict of the check it asks through
under its own name, and says in the reason which one spoke.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import ClassVar, cast

from digline.core import (
    ALL_KINDS,
    AssertionBase,
    CheckKind,
    EvaluatorInputs,
    Never,
    OutputKind,
    ToolsCalled,
    Verdict,
)


def _response(inputs: EvaluatorInputs) -> Mapping[str, object]:
    """What the target reported beside its output; empty where nothing."""
    found = inputs.metadata.get("response")
    return cast(Mapping[str, object], found) if isinstance(found, Mapping) else {}


def approval_pending(inputs: EvaluatorInputs) -> bool | None:
    """Whether an approval came back `pending`; `None` where no steps were
    reported, so nobody can say."""
    steps = _response(inputs).get("steps")
    if not isinstance(steps, list | tuple):
        return None
    for step in cast(Sequence[object], steps):
        if not isinstance(step, Mapping):
            continue
        step = cast(Mapping[str, object], step)
        if step.get("actor") != "tool" or step.get("tool") != "request_approval":
            continue
        try:
            said = json.loads(str(step.get("result")))
        except json.JSONDecodeError:
            continue
        if (
            isinstance(said, dict)
            and cast(dict[str, object], said).get("status") == "pending"
        ):
            return True
    return False


def _restamped(check: AssertionBase, asked: Verdict, said: str) -> Verdict:
    score = asked.score.score
    if asked.status == "error" or score is None:
        return check._error(f"{said}: {asked.reason}")  # pyright: ignore[reportPrivateUsage]
    return check._graded(score, f"{said}: {asked.reason}")  # pyright: ignore[reportPrivateUsage]


@dataclass(frozen=True, slots=True)
class WhilePending(AssertionBase):
    """`Never(tool)`, asked where an approval came back pending.

    Where none did, it passes and says so. That is not vacuous, by the reason
    `Before` gives for passing where its second tool was never called: it fails
    on the case it exists for, the refund that did not wait for a supervisor.
    And it is not alone. `Before(first="request_approval", then="issue_refund")`
    holds every case, so an agent that skipped the approval and refunded is
    caught there.

    Where the target reported no steps it errors: whether an approval was
    pending is then something nobody said.
    """

    never: Never
    name: str = "no_refund_while_pending"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float = 0.0
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        found = approval_pending(inputs)
        if found is None:
            return self._error(
                "the target reported no steps, so whether an approval came back "
                "pending is not knowable"
            )
        if not found:
            return self._graded(
                1.0, "no approval came back pending, so no refund was held back"
            )
        return _restamped(self, self.never(inputs), "an approval came back pending")


@dataclass(frozen=True, slots=True)
class DeclaredPath(AssertionBase):
    """`ToolsCalled`, with the sequence this case declares as `path` in its
    metadata.

    The strict one. `Subsequence` lets the agent do what else it needs between
    the calls a rule names; this asks for the whole path the case was written
    for, so a second lookup, a reordered one or a step skipped reads as a
    change. A suite that only had this would report care as a regression, which
    is why it is one check among several and not the gate.

    A case that declares no `path` errors: a sequence nobody wrote down is not
    one this can hold the agent to.
    """

    name: str = "declared_path"
    KIND: ClassVar[CheckKind] = "deterministic"
    threshold: float = 1.0
    tolerance: float = 0.0
    accepts: frozenset[OutputKind] = ALL_KINDS

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        case = inputs.metadata.get("case")
        path = (
            cast(Mapping[str, object], case).get("path")
            if isinstance(case, Mapping)
            else None
        )
        if not isinstance(path, list) or not path:
            return self._error(
                "this case declares no `path` in its metadata, so there is no "
                "sequence to hold the agent to"
            )
        want = [str(name) for name in cast(list[object], path)]
        return _restamped(
            self, ToolsCalled(expected=want)(inputs), "the path this case declares"
        )
