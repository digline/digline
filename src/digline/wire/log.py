"""What `digline log` says to a program: the identity reading, and no prose.

The other rendering of `digline.report.log`'s reading, as `explain_json` is of
the fact list. It adds nothing and filters nothing, and it does not have to:
the fold already reduced every configuration with `SystemConfig.redacted()`
before a span existed, so a perimeter field never reaches a shape here to be
left out of (ADR 0020 §6).

**No score crosses here, because none exists.** The types have no field a
measurement could occupy (ADR 0020 §4), and no case id either — the reading is
about the system, and has no reason to name a case.
"""

from __future__ import annotations

from digline.core import RegisterEntry, causes_of_one
from digline.report.log import (
    AggregateSpread,
    IdentityLog,
    IdentitySpan,
    Roll,
    Sighting,
)
from digline.wire.contract import OUTPUT_VERSION
from digline.wire.text import neutralised

__all__ = [
    "log_json",
    "register_entry_json",
    "roll_json",
    "sighting_json",
    "span_json",
    "spread_json",
]


def sighting_json(found: Sighting) -> dict[str, object]:
    """One side of one run. `reported` is null exactly when `absence` names why.

    **The key is `reported`, as the rendered prose says, since `OUTPUT_VERSION =
    4`.** It was `answered`, a name older than the distinction. What it holds is
    `resolved_model`: an id the provider *reported*, which is why it sits in
    `OBSERVED_FIELDS`, and which nothing attests. The sentences were amended to
    say `reported as` because one field was getting two verbs in two
    renderings; the key waited, because renaming it is an `OUTPUT_VERSION` bump
    for a word, and it took the bump that renamed a verdict's check (#678).
    The dataclass field followed at `OUTPUT_VERSION = 5`: it is `reported`
    too, so the field and the key carry one verb.

    A differing id is still more than an echo — no passthrough returns a string
    nobody sent — so ADR 0020 §3's doctrine stands. The verb moved, not the
    reading. (ADR 0020, amended)
    """
    return {
        "provider": found.provider,
        "sent": list(found.sent),
        "reported": found.reported,
        "absence": found.absence,
        "reviewed": _reviewed(found.reviewed),
    }


def _reviewed(keys: tuple[str, ...] | None) -> list[str] | None:
    """Empty is *unreviewed* and null is *nothing to say*, so never one for the
    other. (ADR 0084 §4)"""
    return None if keys is None else list(keys)


def span_json(span: IdentitySpan) -> dict[str, object]:
    return {
        "side": span.side,
        "provider": span.provider,
        "sent": list(span.sent),
        "reported": span.reported,
        "absence": span.absence,
        "reviewed": _reviewed(span.reviewed),
        "first_seen": span.first_seen,
        "last_seen": span.last_seen,
        "runs": span.runs,
        "environments": list(span.environments),
        # Added key: runs the baseline or the register name, strictly inside
        # the span, that were not read. `runs` and both dates are of the runs
        # read. (#287)
        "unread_on_record": span.unread_on_record,
    }


def roll_json(roll: Roll) -> dict[str, object]:
    """A roll carries a window and never a moment: `last_before` and
    `first_after` bound it, and `silent_between` says how many runs **read**
    inside it recorded no answering model. A missing run is not counted there,
    so `0` does not mean the window held no run. `unread_on_record` counts the
    ones the baseline or the register name, and those are the only missing runs
    the reading can see. (#287)"""
    return {
        "side": roll.side,
        "provider": roll.provider,
        "asked": roll.sent,
        "before": roll.before,
        "after": roll.after,
        "last_before": roll.last_before,
        "first_after": roll.first_after,
        "silent_between": roll.silent_between,
        "unread_on_record": roll.unread_on_record,
    }


def spread_json(item: AggregateSpread) -> dict[str, object]:
    """One aggregate's run-to-run range, for a program.

    Every number the sentence uses, and the exclusions by name rather than as a
    total: a consumer that had to sum them could not say *why* a run was left
    out, which is the one thing the count exists to answer.

    **No inside/outside field**, for the reason the sentence withholds the
    clause: a min-max range is monotone in N, so it cannot converge and
    describes rather than gates, and a boolean here would be read as the verdict
    the text refuses to give. (ADR 0024 §7.4, amended 2026-09-22)
    """
    return {
        # `name` until `OUTPUT_VERSION = 4`. (#678)
        "assertion": item.name,
        "latest": item.latest,
        "reference": item.reference,
        "low": item.low,
        "high": item.high,
        "runs": item.runs,
        "excluded": dict(item.excluded),
        "unidentified": item.unidentified,
        "commits": item.commits,
        "versions": list(item.versions),
        # The other interval, named so it cannot be mistaken for the range
        # above: this one is inside the latest run, per sample index.
        "within_run_low": item.within_low,
        "within_run_high": item.within_high,
    }


def register_entry_json(entry: RegisterEntry) -> dict[str, object]:
    """One recorded disposition, in the register's own shape without its format
    number.

    **The one named exception to "the wire never learns its name"** (ADR 0021
    §8): the register enters the wire here, and only here, while the decision
    journal and `.pending/` stay unknown to it. What crosses is what the value
    can hold — counts and keys, by type — so there is nothing to leave out.
    """
    outcome = entry.outcome
    causes = causes_of_one(outcome)
    return {
        "recorded_at": entry.recorded_at,
        "digline_version": entry.digline_version,
        "disposition": entry.disposition,
        "run": {
            "key": entry.run_key,
            "created_at": entry.run_created_at,
            "config_hash": entry.run_config_hash,
            "environment": entry.run_environment,
            "digline_version": entry.run_digline_version,
            "rejudged": entry.run_rejudged,
        },
        "baseline": {
            "key": entry.baseline_key,
            "config_hash": entry.baseline_config_hash,
            "promoted_at": entry.baseline_promoted_at or None,
        },
        "outcome": {
            "regressed": outcome.regressed,
            "improved": outcome.improved,
            "unchanged": outcome.unchanged,
            "new": outcome.new,
            "missing": outcome.missing,
            "errored": outcome.errored,
            "unjudged": outcome.unjudged,
            "suspended": outcome.suspended,
            "within_noise": outcome.within_noise,
            "on_the_line": outcome.on_the_line,
            "worse": outcome.worse,
            "canary_moved": outcome.canary_moved,
            "config_changed": outcome.config_changed,
            "artifacts_changed": outcome.artifacts_changed,
            "target_config_changed": outcome.target_config_changed,
            "judge_config_changed": outcome.judge_config_changed,
            "rejudged": outcome.rejudged,
        },
        "exit_code": entry.exit_code,
        # Why it is 1, read from what the line recorded; `null` where the
        # line exits 1 and recorded no cause, which a digline from before the
        # two counts of a contradiction did. (ADR 0012 §2, as amended
        # 2026-12-17)
        "exit_one_causes": (
            None if not causes and entry.exit_code == 1 else list(causes)
        ),
    }


def log_json(log: IdentityLog) -> dict[str, object]:
    """The whole reading, for a program.

    `runs` is the count **read in this store**, and a `0` is stated rather than
    folded into an empty list of rolls: a runner with no history and a history
    with no roll are different facts, and a consumer must not have to deduce
    which one it is holding.

    There is no `exit_code`. `log` is not a gate — a roll is a fact about the
    system, and the verdict about a suite belongs to `compare` (ADR 0020 §5).
    """
    reference = log.reference
    return neutralised(
        {
            "output_version": OUTPUT_VERSION,
            "tenant": log.tenant,
            "suite": log.suite,
            "window": {"since": log.since or None, "until": log.until or None},
            "runs": log.runs,
            "first": log.first or None,
            "last": log.last or None,
            "spans": [span_json(span) for span in log.spans],
            "rolls": [roll_json(roll) for roll in log.rolls],
            # Added key, beside `spans` and `rolls`, under the same
            # `OUTPUT_VERSION`: a consumer that ignores it parses what it
            # parsed before. (ADR 0024 §7.5)
            "spread": [spread_json(item) for item in log.spread],
            # Why the list above is empty, counted by cause. A consumer reading
            # `[]` could not tell a store with no runs from a suite with no
            # run-level check from a run whose every aggregate flipped, and the
            # seven absences of ADR 0020 §3 cross for exactly that reason.
            # Added key, `OUTPUT_VERSION` 1. (ADR 0024 §7.5)
            "spread_absence": dict(log.spread_absence),
            "replays": [
                {
                    "key": r.key,
                    "created_at": r.created_at,
                    "source": r.source,
                    # Null where the source is a run of this suite. Without it
                    # `source` is looked for in the wrong one. (ADR 0083 §5)
                    "source_suite": r.source_suite,
                }
                for r in log.replays
            ],
            "skipped": {str(version): n for version, n in sorted(log.skipped.items())},
            "unreadable": log.unreadable,
            # Added key: the runs the scan found and the store refused to read,
            # counted beside `unreadable` rather than inside it. (#314)
            "refused": log.refused,
            # Added key: the `created_at` of every run the baseline or the
            # register name that was not read here, inside the window. Empty
            # does not mean nothing is missing: a run neither names leaves no
            # trace. (#287)
            "on_record_not_read": list(log.on_record_not_read),
            "reference": (
                None
                if reference is None
                else {
                    "key": reference.key,
                    "created_at": reference.created_at,
                    # Empty where the reference was promoted before the field
                    # existed: *not recorded*, and never filled in from git.
                    "promoted_at": reference.promoted_at or None,
                    "target": sighting_json(reference.target),
                    "judge": sighting_json(reference.judge),
                }
            ),
            "register": [register_entry_json(entry) for entry in log.register],
            "register_torn": log.register_torn,
            "register_unreadable": log.register_unreadable,
        }
    )
