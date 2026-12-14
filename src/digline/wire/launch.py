"""Two documents of `digline run --json` that carry no run: the plan of
`run --check`, and a run that stopped before it was written.

Each is a value the front end builds from what it already holds, rendered
here as `promote --check --json` is (ADR 0011 §6). Neither is a run document:
`run --check` writes nothing, and a stopped run was never written. A program
tells the three apart by their keys: a run document has `key`, a plan has
`target_calls`, and a stop has `reason`. (ADR 0087 §4, §5)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from digline.core.run import Partial, partial_to_dict
from digline.wire.contract import OUTPUT_VERSION

__all__ = [
    "STOP_REASONS",
    "RunCheck",
    "RunCheckEstimate",
    "RunStopped",
    "StopReason",
    "run_check_json",
    "run_stopped_json",
]

#: Why a run stopped without being written. A minor may add a word; a reader
#: treats one it does not know as a stop it cannot name. (ADR 0087 §5)
StopReason = Literal["max_cost", "series_ceiling", "interrupted", "refused"]
STOP_REASONS: tuple[StopReason, ...] = (
    "max_cost",
    "series_ceiling",
    "interrupted",
    "refused",
)


@dataclass(frozen=True, slots=True)
class RunCheckEstimate:
    """The estimate `run --check` read, from the suite's newest stored run.

    `every_cost_known` is that run's: `False` where it did not price every
    call, `None` where it did not record whether it did. It says nothing of
    the run about to be made, whose calls nobody has priced yet. (ADR 0064 §1)
    """

    from_run: str
    usd: float
    every_cost_known: bool | None
    same_config: bool


@dataclass(frozen=True, slots=True)
class RunCheck:
    """What `run --check` says before the first call: the perimeter, the
    calls, the ceiling the run would be given, and the estimate or why there
    is none. (#1174; ADR 0087 §4)"""

    tenant: str
    suite: str
    cases: int
    samples: int
    target_calls: int
    reused: int
    calibration_calls: int
    reviewed_calls: int
    #: Whether a judged check calls its judge a number of times digline cannot
    #: know before the run: the two judge figures are then floors. (#565)
    judge_calls_at_least: bool
    sentence: str
    partial: Partial | None
    max_cost: float | None
    estimate: RunCheckEstimate | None
    no_estimate: str | None


@dataclass(frozen=True, slots=True)
class RunStopped:
    """A run that stopped before it was written, and the journal it left.
    (ADR 0087 §5)

    `run` is the key the run would have been written under, and `journal`
    that key where a journal of it is left to resume, `None` where none is.
    `spent_usd` and `ceiling_usd` are a ceiling's figures, `series` the
    series whose remainder it was, and `refusal` the refusal's type: each
    `None` where the reason has none. The refusal's sentence stays on
    standard error, where the person who ran the command reads it: it can
    quote what the suite's own code raised. (ADR 0043)
    """

    tenant: str
    suite: str
    run: str
    reason: StopReason
    journal: str | None
    cases_journalled: int | None
    spent_usd: float | None = None
    ceiling_usd: float | None = None
    series: str | None = None
    refusal: str | None = None


def run_check_json(check: RunCheck) -> dict[str, object]:
    """`run --check --json`: the plan, with nothing called and nothing
    written. A new document of an existing command, as `promote --check
    --json` was, so `OUTPUT_VERSION` does not move. (ADR 0087 §4)"""
    estimate = check.estimate
    return {
        "output_version": OUTPUT_VERSION,
        "tenant": check.tenant,
        "suite": check.suite,
        "cases": check.cases,
        "samples": check.samples,
        "target_calls": check.target_calls,
        "reused": check.reused,
        "calibration_calls": check.calibration_calls,
        "reviewed_calls": check.reviewed_calls,
        "judge_calls_at_least": check.judge_calls_at_least,
        "sentence": check.sentence,
        "partial": None if check.partial is None else partial_to_dict(check.partial),
        "max_cost": check.max_cost,
        "estimate": None
        if estimate is None
        else {
            "from_run": estimate.from_run,
            "usd": estimate.usd,
            "every_cost_known": estimate.every_cost_known,
            "same_config": estimate.same_config,
        },
        "no_estimate": check.no_estimate,
    }


def run_stopped_json(stopped: RunStopped) -> dict[str, object]:
    """`run --json` for a run that stopped before it was written: why, and
    the journal left. The exit code is the one the command already gave.
    (ADR 0087 §5)"""
    return {
        "output_version": OUTPUT_VERSION,
        "tenant": stopped.tenant,
        "suite": stopped.suite,
        "run": stopped.run,
        "reason": stopped.reason,
        "journal": stopped.journal,
        "cases_journalled": stopped.cases_journalled,
        "spent_usd": stopped.spent_usd,
        "ceiling_usd": stopped.ceiling_usd,
        "series": stopped.series,
        "refusal": stopped.refusal,
    }
