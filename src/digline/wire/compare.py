"""What `compare` says to a program: the headline, and the deltas behind it.

The same object the CLI prints under `--json` and the MCP server returns from
its `compare` tool — one function, so the two cannot disagree. (ADR 0011 §4, §6)
"""

from __future__ import annotations

import dataclasses

from digline.core import (
    AcceptedContradiction,
    AssertionDelta,
    Comparison,
    ConfigDelta,
    ExpectedFalseWorse,
    FalseWorse,
    Run,
    SuiteDelta,
    TimingSummary,
    Verdict,
    case_latency,
    causes_of_one,
    key_of,
)
from digline.report import Headline, Shape, ShapeSide, shape
from digline.wire.contract import OUTPUT_VERSION, exit_code
from digline.wire.promotion import not_passing_json
from digline.wire.text import neutralised


def accepted_json(item: AcceptedContradiction) -> dict[str, object]:
    """One contradiction a person accepted at a promotion, for a program: the
    run document's shape. (ADR 0067 §6)"""
    return {
        "case_id": item.case_id,
        "check": item.check,
        "direction": item.direction,
        "agreement": {"against": item.against, "judgements": item.judgements},
        "by": item.by,
        "at": item.at,
    }


__all__ = [
    "before_interval_json",
    "case_latency_json",
    "duration_json",
    "judge_time_json",
    "compare_json",
    "config_json",
    "delta_json",
    "expected_false_worse_json",
    "expected_json",
    "false_worse_json",
    "rule_json",
]


def before_interval_json(before: Verdict | None) -> dict[str, object] | None:
    """The range the reference's own samples spanned, in the shape `diff`
    writes an interval in, or `null` where the reference holds no samples for
    the check: one sample, or no verdict at all.

    The scale of a movement, and **not** its floor. It rides on a flip too,
    where `noise_*` stays absent because nothing was judged against an
    interval (ADR 0006 §6, amended for #1). Computed here from the reference's
    verdict, so `AssertionDelta` never holds it, no branch of `compare()` reads
    it, and the report, which reads the delta, never prints it.
    """
    if before is None or not before.score.sampled:
        return None
    score = before.score
    return {
        "min": score.sample_min,
        "max": score.sample_max,
        "samples": len(score.samples),
    }


def false_worse_json(reading: FalseWorse | None) -> dict[str, object]:
    """What a check's noise floor says about its own false alarms, flat on a
    comparison's row and on `explain`'s check, like the `noise_*` keys beside
    it. `null` and `false` where nothing is stated; `false_worse_reason` names
    why, where the check was sampled and has no floor. (ADR 0090)

    `noise_false_worse` is the rate at which an unchanged check is reported
    worse past its floor, one tail of a t with `noise_degrees_of_freedom`: an
    upper bound where `noise_false_worse_bound`, and too low where
    `noise_replayed`. `smallest_reported_drop` is what the rule reports, not
    what it detects: a real worsening of about that size is reported about
    half the time. Flips are in none of it.

    `false_worse_reference_sd` and `false_worse_run_sd` are the standard
    deviations of the judged samples on each side. One check's two are too few
    samples to say which is noisier: `run_noise` says it for the run. A row
    about the judge, a reviewed answer or a calibration case, carries no
    reading, so all of it is `null`. (ADR 0090, as noted 2026-12-17)"""
    if reading is None:
        reading = FalseWorse()
    return {
        "noise_false_worse": reading.rate,
        "noise_degrees_of_freedom": reading.degrees_of_freedom,
        "noise_false_worse_bound": reading.bound,
        "noise_replayed": reading.replayed,
        "smallest_reported_drop": reading.smallest_drop,
        "smallest_reported_drop_from": reading.drop_from,
        "smallest_reported_drop_flips_at": reading.flips_at,
        "false_worse_reason": reading.absent,
        "false_worse_reference_sd": reading.reference_sd,
        "false_worse_run_sd": reading.run_sd,
    }


def expected_false_worse_json(comparison: Comparison) -> dict[str, object]:
    """How many checks with a noise floor a run of an unchanged system is
    expected to report worse: the sum of the stated rates. Not the probability
    that one is, and no bound on it. (ADR 0090, decision d)"""
    return expected_json(comparison.expected_false_worse)


def expected_json(expected: ExpectedFalseWorse) -> dict[str, object]:
    """`ExpectedFalseWorse` on the wire, one shape for `compare` and
    `explain`. `run_noise` is `RunNoise`: where its `state` is `noisier`,
    `count` is too low. (ADR 0090, decision d; §4, as amended 2026-12-17)"""
    return {
        "count": expected.count,
        "of": expected.of,
        "bounded": expected.bounded,
        "replayed": expected.replayed,
        "run_noise": {
            "state": expected.noise.state,
            "reason": expected.noise.reason,
            "cases": expected.noise.cases,
            "varied_only_in_run": expected.noise.only_in_run,
            "varied_only_in_reference": expected.noise.only_in_reference,
            "unequal_samples": expected.noise.unequal_samples,
        },
    }


def delta_json(delta: AssertionDelta) -> dict[str, object]:
    """The structured facts, and deliberately **not** the verdict's `reason`.

    A reason is payload, and stdout of a CI job is a place logs go and stay. A
    pipeline that genuinely needs the judge's words can read the run file, from
    inside the perimeter where it is allowed to.

    `scope` is emitted even though a run-scoped delta always carries
    `case_id == ""`: deriving the kind of a delta from an empty string asks the
    consumer to know a convention instead of reading a field, and an empty
    `case_id` is equally what a malformed one would look like.

    `within_noise` and the interval ride beside the outcome rather than inside
    it, in `--json` for the same reason as in the document: `Outcome` gains no
    sixth member, so a pipeline that already knows the five keeps working, and
    one that wants to tell "nothing moved" from "what moved was noise" reads a
    field. The interval is emitted on a regression too — that is the sentence
    "outside the range of the reference's individual samples" in machine form.
    (ADR 0006 §9)
    """
    before = None if delta.baseline is None else delta.baseline.score.score
    after = None if delta.current is None else delta.current.score.score
    return {
        "case_id": delta.case_id,
        "scope": delta.scope,
        "assertion": delta.assertion,
        "outcome": delta.outcome,
        "before": before,
        "after": after,
        "delta": delta.delta,
        "within_noise": delta.within_noise,
        "noise_min": delta.noise_min,
        "noise_max": delta.noise_max,
        "noise_samples": delta.noise_samples,
        # What a floor from the mean was computed from: the declared width, the
        # judged samples' standard deviation and the samples. `null`, `null`
        # and `[]` on a range and where there is no floor. Added keys, so
        # `output_version` does not move. (ADR 0050, the fourth item)
        "noise_width": delta.noise_width,
        "noise_sd": delta.noise_sd,
        "noise_judged": list(delta.noise_judged),
        # What the floor says about its own false alarms. Added keys, so
        # `output_version` does not move. (ADR 0090, decision e)
        **false_worse_json(delta.false_worse),
        # The range the reference's samples spanned, on every row and a flip's
        # included: the scale of the movement, beside the verdict and never
        # inside it. An added key. (#1; ADR 0006 §6, amended)
        "before_interval": before_interval_json(delta.baseline),
        # Which row produced the exit code, when the headline says a canary
        # moved. A pipeline that reads only the number sees no change in kind;
        # one that wants to point at the check has the field. (ADR 0016 §8)
        "canary": delta.canary,
        # The row that belongs to a calibration case, which `counts` leaves out:
        # a pipeline reading every row can tell why this one is not among them.
        # (ADR 0024 §4.4)
        "calibration": delta.calibration,
        # And the row of a reviewed answer, for the same reason: its gate is
        # the person's verdict, read off the run, never this row. (ADR 0059 §1)
        "reviewed": delta.reviewed,
        # Two aggregates computed over different numbers of cases. It rides
        # beside the outcome for the reason `within_noise` does, and it is the
        # field a pipeline needed most: before it existed this row read
        # `"outcome": "unchanged"` for a gate that had been measured over a
        # smaller suite, which is not a silence a consumer can detect.
        # (ADR 0012 §3, amended 2026-09-18)
        "denominator_moved": delta.denominator_moved,
        # The case's expectation changed since the reference, read from the
        # two digests and never from a value. An added key. (ADR 0069 §2)
        "expectation_changed": delta.expectation_changed,
        # The check was judged in the reference and does not apply in this run:
        # `outcome` reads `unchanged` and nothing was checked. And the inverse,
        # whose `outcome` is `regressed` where it fails here. (ADR 0091 §5,
        # ADR 0092 §7)
        "stopped_applying": delta.stopped_applying,
        "started_applying": delta.started_applying,
        # The aggregate on the cases both runs judged, where its count moved
        # and both documents let it be recounted; `null` everywhere else. Where
        # it is an object, `outcome` was decided on it. (ADR 0078 §4)
        "common": None
        if delta.common is None
        else {
            "cases": delta.common.cases,
            "score_now": delta.common.score_now,
            "score_before": delta.common.score_before,
        },
    }


def _side_json(side: ShapeSide) -> dict[str, int]:
    return {
        "extremes": side.extremes,
        "scores": side.scores,
        "single_claim": side.single_claim,
        "claims_unrecorded": side.claims_unrecorded,
        "sample_means": side.sample_means,
    }


def shape_json(item: Shape) -> dict[str, object]:
    """One judged check's shape: counts only, so a consumer computes any share
    it wants and nothing rounded here is taken for a measurement. `reference`
    is `null` where the reference records no judged verdict for the check."""
    return {
        # `check` until `OUTPUT_VERSION = 4`. (#678)
        "assertion": item.check,
        "assertion_id": item.assertion_id,
        "run": _side_json(item.run),
        "reference": None if item.reference is None else _side_json(item.reference),
    }


def config_json(delta: ConfigDelta) -> dict[str, object]:
    """A configuration delta as a pipeline reads it.

    The values travel, unlike a verdict's `reason`: a model id and a temperature
    are measurements of the system, and a withheld field carries no value to
    print in the first place — redaction removed it before this was built
    (ADR 0005 §2).
    """
    return {
        "field": delta.field,
        "outcome": delta.outcome,
        "before": delta.before,
        "after": delta.after,
        "withheld": delta.withheld,
    }


def rule_json(delta: SuiteDelta) -> dict[str, object]:
    """A rule delta as a pipeline reads it.

    Everything here travels and none of it is ever withheld: a threshold, a
    tolerance and a sample count are the bars a suite declared, not anything the
    system said, and `redact()` keeps all three. There is no `withheld` key for
    that reason — `config_json` has one because a configuration can carry a
    perimeter value, and a rule cannot. (ADR 0028 §1)

    `direction` is `""` where the movement has no direction, which is the
    `samples` row of a run-level aggregate. A consumer that reads it as a verb
    must read the empty string as *no verb* rather than as *unchanged*.
    """
    return {
        # `rule` until `OUTPUT_VERSION = 4`. (#678)
        "assertion": delta.rule,
        "assertion_id": delta.assertion_id,
        "scope": delta.scope,
        "outcome": delta.outcome,
        "direction": delta.direction,
        "field": delta.field,
        "before": delta.before,
        "after": delta.after,
        "expansion": delta.expansion,
    }


def case_latency_json(run: Run) -> list[dict[str, object]]:
    """Each case's target time, in the run's order: the median and the worst
    of its recorded answers' `latency_ms`, or `null` where it recorded none,
    which is *not recorded* and never a time of zero. A reference and a
    redacted document carry no answers, so every case of theirs reads `null`.
    The judges' time is beside it, under `judge_time`."""
    return [
        {"case_id": case.case_id, "target": timing_json(case_latency(case))}
        for case in run.results
    ]


def judge_time_json(run: Run) -> list[dict[str, object]]:
    """Each case's judge calls, in the run's order: how many, the median and the
    worst. `null` for a case whose time was not recorded, and `samples` `0` with
    the two others `null` for one that called no judge. (ADR 0088 §7)"""
    return [
        {
            "case_id": case.case_id,
            "judges": None
            if (time := case.judge_time) is None
            else {
                "samples": time.samples,
                "median_ms": time.median_ms,
                "max_ms": time.max_ms,
            },
        }
        for case in run.results
    ]


def duration_json(run: Run) -> dict[str, object] | None:
    """How long the run took, by phase, or `null` where it was not recorded.
    `legs` is how many there were: above `legs_timed`, `wall_ms` is *at least*.
    (ADR 0088 §5, §7)"""
    took = run.duration
    if took is None:
        return None
    return {
        "wall_ms": took.wall_ms,
        "target_ms": took.target_ms,
        "judges_ms": took.judges_ms,
        "legs": len(run.resumed_at) + 1,
        "legs_timed": took.legs_timed,
        "left_out": took.left_out,
    }


def timing_json(summary: TimingSummary | None) -> dict[str, object] | None:
    """One timing's summary, or `null` on a side that holds none of that
    name. (ADR 0077 §5)"""
    if summary is None:
        return None
    return {
        "samples": summary.samples,
        "median_ms": summary.median_ms,
        "max_ms": summary.max_ms,
    }


def timings_json(comparison: Comparison) -> dict[str, object] | None:
    """The timing lines `compare` prints, as data: `null` where the run
    records no timings. (ADR 0077 §5)"""
    if not comparison.timings_recorded:
        return None
    return {
        "reference_recorded": comparison.reference_timings_recorded,
        "lines": [
            {
                "name": line.name,
                "now": timing_json(line.now),
                "before": timing_json(line.before),
            }
            for line in comparison.timings
        ],
    }


def compare_json(
    comparison: Comparison,
    head: Headline,
    *,
    baseline: Run,
    full: bool,
    note: str = "",
    run: Run | None = None,
) -> dict[str, object]:
    """The headline, not the document: a pipeline wants the facts, and the
    sentence it carries is the same one a customer will read.

    Assembled here rather than inside a command because there are two callers.
    While there was one, building it inline was fine; the moment a second
    surface returns the same object, a shape assembled in a command body is a
    shape that drifts the first time somebody edits the command. (ADR 0011 §6)
    """
    payload: dict[str, object] = {"output_version": OUTPUT_VERSION}
    payload.update(dataclasses.asdict(head))
    # A list on the wire, as every other array here: `asdict` leaves the
    # headline's tuple a tuple, and a document is JSON's shapes. (ADR 0053)
    payload["unjudged_causes"] = list(head.unjudged_causes)
    # The same, for the declared cases the run does not carry. (P-1915)
    payload["absent_cases"] = list(head.absent_cases)
    # The number `AGENTS.md` §6 calls the contract, computed by the one function
    # that knows the precedence — a regression outranks an unjudged case. A
    # caller left to derive it from `worse` and `unjudged` has to know that
    # rule, and `exit_code()` exists so that nobody has to. Over MCP there is no
    # process to exit, which is why it has to be a field there; it is a field
    # here too so the two surfaces cannot answer differently. (ADR 0011 §4)
    payload["exit_code"] = exit_code(head)
    # And why, where it is 1: the causes the number was read from. An added
    # key under 8. (ADR 0012 §2, as amended 2026-12-17)
    payload["exit_one_causes"] = list(causes_of_one(head))
    # The reference this comparison was made against, by the key a promotion
    # has to name to replace it — in every shape, not only `full`, because the
    # one thing a caller does next with a comparison it accepts is promote.
    # Derived here from the document rather than handed in, so no caller can
    # pass the key of a different reference. An added key under
    # `OUTPUT_VERSION = 2`'s rule. (ADR 0031 §2)
    payload["baseline_key"] = key_of(baseline.created_at, baseline.config_hash)
    # And the run held against it, by the same derivation and for the same
    # reason: from the document that was read, so the key confirms which run
    # was compared rather than echoing what the caller typed — `latest` is a
    # word, and a key typed by hand is only checked by a store that chooses to.
    # Absent only for a caller written before it, which passes no `run`; every
    # front end in this repository passes one. An added key. (#448)
    if run is not None:
        payload["run_key"] = key_of(run.created_at, run.config_hash)
        # Whose answers they are, where `rejudged` is true and they are another
        # suite's. (ADR 0083 §9)
        # That the target declared its answers captured, on the two runs: they
        # are of one kind, or they were not compared. (ADR 0089 §3, §4)
        if run.answers is not None:
            payload["answers"] = run.answers
        if run.rejudged_from_suite is not None:
            payload["rejudged_from_suite"] = run.rejudged_from_suite.suite
    # What resolving the run stepped over: `Resolved.note`, empty for a key
    # typed by hand. Its sharpest case is a baseline promoted from a run newer
    # than the one `latest` picked, where a `worse` is the past held against
    # the reference and not a regression. In every shape, for `baseline_key`'s
    # reason. The default keeps a caller written before it working, and
    # empty never meant *nothing is missing*. An added key. (#433)
    payload["note"] = note
    # The declared timings, both sides, in every shape: read, never an exit
    # code. An added key under 8. (ADR 0077 §5)
    payload["timings"] = timings_json(comparison)
    # And how long each side's judges and the run itself took, read the same
    # way. Absent for a caller that passes no `run`. (ADR 0088 §7)
    if run is not None:
        payload["duration"] = {
            "now": duration_json(run),
            "before": duration_json(baseline),
        }
        payload["judge_time"] = {
            "now": judge_time_json(run),
            "before": judge_time_json(baseline),
        }
    # How many checks with a noise floor a clean run is expected to report
    # worse, in every shape: a reading, never an exit code. An added key under
    # 8. (ADR 0090, decision d)
    payload["expected_false_worse"] = expected_false_worse_json(comparison)
    if full:
        payload["deltas"] = [delta_json(d) for d in comparison.deltas]
        # The shape reading's numbers, beside the deltas they are read from. An
        # added key, and a list with no verdict in it: nothing here says *more*.
        # (ADR 0024 §6.3)
        payload["shape"] = [shape_json(item) for item in shape(comparison)]
        payload["target_config_deltas"] = [
            config_json(d) for d in comparison.target_config_deltas
        ]
        payload["judge_config_deltas"] = [
            config_json(d) for d in comparison.judge_config_deltas
        ]
        # Beside the two configuration lists, because it answers the same
        # question about the other half of the comparison: those name the system
        # that answered, this names the rules it was held to. Under `full` for
        # their reason, and an added key under `OUTPUT_VERSION = 2`'s rule
        # rather than a bump. (ADR 0028 §8)
        payload["suite_deltas"] = [rule_json(d) for d in comparison.suite_deltas]
        # The cases on one side only, by name, and the cases a person left out
        # of the reference at its promotion, with who and when: the names
        # behind the headline's three counts. Under `full`, with the other
        # lists. Added keys. (ADR 0065)
        payload["cases_changed"] = {
            "added": list(comparison.cases.added),
            "removed": list(comparison.cases.removed),
        }
        payload["excluded_at_promotion"] = [
            {"case_id": item.case_id, "by": item.by, "at": item.at}
            for item in comparison.excluded_at_promotion
        ]
        # The excluded cases this run carries, which the suite still declares:
        # named here and left out of `cases_changed.added`. An added key.
        # (ADR 0072 §3)
        payload["excluded_measured"] = list(comparison.excluded_measured)
        # What the reference itself does not pass, the run-level checks named
        # here and only counted in the sentence; and the cases added since it
        # that this run fails. Added keys. (ADR 0072 §6)
        payload["reference_failing"] = not_passing_json(comparison.reference_failing)
        payload["added_failing_cases"] = list(comparison.added_failing)
        payload["accepted_contradictions"] = [
            accepted_json(item) for item in comparison.accepted_contradictions
        ]
    return neutralised(payload)
