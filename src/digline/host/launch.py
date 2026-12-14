"""A run, launched: what `digline run` does between loading the suite and
printing the key, as one composition every front end calls.

`digline run` used to compose it inline, and the MCP server composed it again.
A page that launches a run is a third front end, and ADR 0061 §2 asks that
the line under its button be the command that does the same, which holds only
while the two call the same code. So the composition is here, in the layer
that reads the files a suite declares, and the front ends keep what is theirs:
the words they print and the exit codes they return. (ADR 0081 §4, §6)

Two steps, because a launch is announced before it is paid for:

- `plan_run` reads the declared files, decides what the run will be and what
  it is likely to cost, and calls nothing. A refused resume is refused here,
  before a journal is opened (ADR 0017 §11).
- `run_planned` makes the calls and stores the run, under the ceiling given,
  which stops it between two cases (ADR 0064 §2).

And the count a caller types back before a run that spends money,
`count_refusal`, which the MCP server asks of its `run` tool and the page asks
of its form: one function, so the two cannot disagree on the number
(ADR 0011 §2, ADR 0081 §4).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from digline.core import Artifact
from digline.core.run import key_of
from digline.host.artifacts import read_artifacts, read_pinned
from digline.host.estimate import Estimate, estimate
from digline.host.measure import (
    JournallingStore,
    Measured,
    Prepared,
    measure,
    prepare,
)
from digline.host.unfinished import unfinished_runs
from digline.run import CallPlan, Suite, Target
from digline.store import Pending
from digline.wire.launch import RunCheck, RunCheckEstimate, RunStopped, StopReason

__all__ = [
    "Planned",
    "count_refusal",
    "plan_run",
    "run_check_of",
    "run_planned",
    "stopped_of",
]


@dataclass(frozen=True, slots=True)
class Planned:
    """A run decided and not yet made: the suite it measures, the target it
    calls, the files it read and what it was announced as costing."""

    suite: Suite
    target: Target
    artifacts: Mapping[str, Artifact]
    pinned: tuple[str, ...]
    prepared: Prepared
    estimate: Estimate

    @property
    def plan(self) -> CallPlan:
        return self.prepared.plan


def plan_run(
    suite: Suite,
    target: Target,
    store: JournallingStore,
    *,
    base: Path,
    root: Path,
    now: str,
    commit: str | None,
    resume: Pending | None = None,
    retry_errors: bool = True,
    series: str | None = None,
) -> Planned:
    """What a run of `suite` through `target` will be, decided before any call.

    `base` is the suite file's directory, which its declared files resolve
    against; `root` the perimeter they are keyed against. `now` and `commit`
    are read by the caller, once: the clock and git are read where the launch
    begins, and `digline run` reads git before the suite is imported, because
    the import writes `__pycache__` (ADR 0017).

    Raises `JournalRefusedError` for a resume that would not be one, and
    whatever `read_artifacts` and `read_pinned` refuse, before anything is
    called.
    """
    artifacts = read_artifacts(suite, target, base, root=root)
    # The paths that must not drift, as the keys the run files them under, and
    # refused here if one names nothing recorded. Read beside the artifacts and
    # passed down with them: `execute` refuses a suite that pins while being
    # handed no pin set, so this call cannot be quietly dropped again — which is
    # how 0.19.0 came to build the whole feature and never connect it.
    # (ADR 0029 §4)
    pinned = read_pinned(suite, base, root=root, artifacts=artifacts)
    prepared = prepare(
        suite,
        target,
        now=now,
        git_commit=commit,
        artifacts=artifacts,
        pinned=pinned,
        resume=resume,
        retry_errors=retry_errors,
    )
    # An estimate, never a bound, read from the suite's newest stored run of
    # the series asked, and never compared with a ceiling. (ADR 0064 §1,
    # ADR 0073)
    guessed = estimate(
        store, suite, prepared.plan, prepared.header.config_hash, series=series
    )
    return Planned(
        suite=suite,
        target=target,
        artifacts=artifacts,
        pinned=pinned,
        prepared=prepared,
        estimate=guessed,
    )


def run_planned(
    planned: Planned,
    *,
    store: JournallingStore,
    marker_root: Path,
    metadata: Mapping[str, object] | None = None,
    modules_unchecked: Sequence[str] | None = None,
    accepting_baseline_schema: int | None = None,
    max_cost: float | None = None,
) -> Measured:
    """Make the run `planned` decided, and store it.

    Raises `CostCeilingReached` where `max_cost` stops it between two cases,
    with the journal holding what was paid for: the caller says where it
    stopped and the command that finishes it (ADR 0064 §2).
    """
    return measure(
        planned.suite,
        planned.target,
        store=store,
        prepared=planned.prepared,
        run_metadata=metadata,
        artifacts=planned.artifacts,
        pinned=planned.pinned,
        modules_unchecked=modules_unchecked,
        accepting_baseline_schema=accepting_baseline_schema,
        marker_root=marker_root,
        max_cost=max_cost,
    )


def count_refusal(
    plan: CallPlan,
    given: int | None,
    said: Sequence[str] = (),
    *,
    field: str = "acknowledge_calls",
) -> str | None:
    """Why a run may not start on the count `given`, or `None` when it may.

    **The count is `plan.target_calls` and nothing else.** `CallPlan` does not
    fold judge repeats into one multiplier, because nothing in the core
    claims to know which assertions call a model, so the scope is stated
    rather than guessed, and `sentence()` carries the repeats a caller has to
    include when reporting the spend. (ADR 0011 §2)

    **No count is the probe.** The only way to learn the number is to be
    refused for not knowing it, and the only way to proceed is to type it
    back. `said` is what else the run is announced with, a series' ceiling,
    put after the plan so the number is typed back knowing it (ADR 0073 §3).
    `field` is the name the caller types the count into: the MCP tool's
    parameter, or the page's form field.

    Moved here from the MCP server, whose `run` tool asks it, so that the page
    that launches a run asks the same function and not a copy of it
    (ADR 0081 §4).
    """
    expected = plan.target_calls
    if given == expected:
        return None
    if given is None:
        return (
            f"this suite plans {expected} calls to the target. {plan.sentence()}. "
            + "".join(f"{sentence[0].upper()}{sentence[1:]}. " for sentence in said)
            + f"Call again with {field}={expected} to run it. The count "
            "is calls to the target; where an assertion judges each answer "
            "several times the sentence above names the multiplier, and that is "
            "the figure to report."
        )
    return (
        f"{field}={given} does not match this suite, which "
        f"plans {expected} calls to the target. {plan.sentence()}. A suspended "
        "case is not counted, because it is never called."
    )


def run_check_of(planned: Planned, *, max_cost: float | None) -> RunCheck:
    """What `run --check` says of `planned`, as a value `run_check_json`
    renders: the calls the plan counts, the ceiling the run would be given,
    and the estimate read or why there is none. Asks nothing that `run
    --check` does not already ask. (ADR 0087 §4)"""
    plan = planned.plan
    found = planned.estimate
    return RunCheck(
        tenant=planned.suite.tenant,
        suite=planned.suite.name,
        cases=plan.cases,
        samples=plan.samples,
        target_calls=plan.target_calls,
        reused=plan.reused,
        calibration_calls=plan.calibration_calls,
        reviewed_calls=plan.reviewed_calls,
        judge_calls_at_least=plan.calibration_minimum or plan.reviewed_minimum,
        sentence=plan.sentence(),
        partial=planned.prepared.header.partial,
        max_cost=max_cost,
        estimate=None
        if found.key is None
        else RunCheckEstimate(
            from_run=found.key,
            usd=found.usd,
            every_cost_known=found.every_cost_known,
            same_config=found.same_config,
        ),
        no_estimate=found.why if found.key is None else None,
    )


def stopped_of(
    store: JournallingStore,
    planned: Planned,
    *,
    reason: StopReason,
    spent_usd: float | None = None,
    ceiling_usd: float | None = None,
    series: str | None = None,
    refusal: str | None = None,
) -> RunStopped:
    """`planned`, stopped before it was written, with the journal it left:
    the row `unfinished_runs` has under the run's key, or none. Read after
    the stop, so a journal the stop left is found and one it never opened is
    not. (ADR 0087 §5)"""
    suite = planned.suite
    key = key_of(planned.prepared.created_at, planned.prepared.header.config_hash)
    row = next(
        (r for r in unfinished_runs(store, suite.tenant, suite.name) if r.key == key),
        None,
    )
    return RunStopped(
        tenant=suite.tenant,
        suite=suite.name,
        run=key,
        reason=reason,
        journal=None if row is None else row.key,
        cases_journalled=None if row is None else row.cases_journalled,
        spent_usd=spent_usd,
        ceiling_usd=ceiling_usd,
        series=series,
        refusal=refusal,
    )
