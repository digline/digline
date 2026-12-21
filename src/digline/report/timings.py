"""The lines a reading prints about named timings. (ADR 0077 §5)

Pure functions over a run, a comparison or a difference, in every locale:
`compare`, `diff`, `report` and `explain` say them from one place, so the
sentence cannot drift between the four. A timing is read, never judged: no
line here moves an outcome or an exit code.
"""

from __future__ import annotations

from statistics import median

from digline.core.compare import Comparison, TimingLine
from digline.core.diff import Difference
from digline.core.run import Duration, Run, TimingSummary, case_latency
from digline.report.text import Locale, phrase

__all__ = [
    "case_time_heading",
    "case_time_lines",
    "compare_duration_lines",
    "duration_lines",
    "judge_time_lines",
    "compare_timing_lines",
    "diff_timing_lines",
    "run_timing_lines",
    "timing_heading",
]


def _ms(value: float) -> str:
    """One decimal, with the decimal point in every locale: two readings of
    one run stay comparable line by line."""
    return f"{value:.1f}"


def _one(name: str, summary: TimingSummary, locale: Locale) -> str:
    return phrase(
        locale,
        "timing.one",
        name=name,
        median=_ms(summary.median_ms),
        max=_ms(summary.max_ms),
        samples=summary.samples,
    )


def _line(line: TimingLine, sides: tuple[str, str], locale: Locale) -> str:
    """Both sides where both hold the name; otherwise the side that does,
    named. `sides` is (the side of `now`, the side of `before`)."""
    if line.now is not None and line.before is not None:
        return phrase(
            locale,
            "timing.both",
            name=line.name,
            before_median=_ms(line.before.median_ms),
            now_median=_ms(line.now.median_ms),
            before_max=_ms(line.before.max_ms),
            now_max=_ms(line.now.max_ms),
            before_samples=line.before.samples,
            now_samples=line.now.samples,
        )
    held, side = (
        (line.now, sides[0]) if line.now is not None else (line.before, sides[1])
    )
    assert held is not None  # a line exists only for a name one side holds
    return phrase(
        locale,
        "timing.alone",
        name=line.name,
        median=_ms(held.median_ms),
        max=_ms(held.max_ms),
        samples=held.samples,
        side=side,
    )


def compare_timing_lines(comparison: Comparison, *, locale: Locale) -> tuple[str, ...]:
    """`compare`'s lines: one per name, both sides, and the sentence for a
    reference that records none. Nothing where the run records no timings."""
    if not comparison.timings_recorded:
        return ()
    sides = (
        phrase(locale, "per_sample.this_run"),
        phrase(locale, "timing.reference"),
    )
    lines = [_line(line, sides, locale) for line in comparison.timings]
    if not comparison.reference_timings_recorded:
        lines.append(phrase(locale, "timing.no_reference"))
    return tuple(lines)


def diff_timing_lines(
    difference: Difference, *, labels: tuple[str, str], locale: Locale
) -> tuple[str, ...]:
    """`diff`'s lines, from both runs' summaries, `labels` in argument order."""
    return tuple(
        _line(line, (labels[1], labels[0]), locale) for line in difference.timings
    )


def run_timing_lines(run: Run, *, locale: Locale) -> tuple[str, ...]:
    """One run's summary, a line per name, for `report` and `explain`."""
    return tuple(
        _one(name, summary, locale)
        for name, summary in sorted((run.timings or {}).items())
    )


def timing_heading(run: Run, *, locale: Locale) -> str:
    """The section's title, which says a re-judge's timings are the ones the
    run it replayed recorded. (ADR 0077 §6)"""
    return phrase(
        locale,
        "timing.heading.replayed" if run.rejudged_from else "timing.heading",
    )


def case_time_heading(run: Run, *, locale: Locale) -> str:
    """The title of the section on each case's time, which says a re-judge's
    times are the ones the run it replayed recorded, as `timing_heading` does."""
    return phrase(
        locale,
        "case_time.heading.replayed" if run.rejudged_from else "case_time.heading",
    )


def case_time_lines(run: Run, *, locale: Locale) -> tuple[str, ...]:
    """Each case's target time, from its recorded answers. A line per case
    where any case recorded one, a case with none saying *not recorded* by
    name; one line saying how to record it where no case did. Never a zero and
    never an empty cell for a time nobody measured.
    Read, never judged: no line here moves an outcome or an exit code."""
    found = [(case.case_id, case_latency(case)) for case in run.results]
    if all(summary is None for _, summary in found):
        lines = [phrase(locale, "case_time.none")]
    else:
        lines = [
            phrase(locale, "case_time.unrecorded", case=case_id)
            if summary is None
            else phrase(
                locale,
                "case_time.one",
                case=case_id,
                median=_ms(summary.median_ms),
                max=_ms(summary.max_ms),
                samples=summary.samples,
            )
            for case_id, summary in found
        ]
    return tuple(lines)


def judge_time_lines(run: Run, *, locale: Locale) -> tuple[str, ...]:
    """Each case's judge calls: how many, the median and the worst. A case that
    called no judge says so, and one whose time was not recorded says that: they
    are two facts. One line where every case says the same. (ADR 0088 §7)"""
    times = [(case.case_id, case.judge_time) for case in run.results]
    if all(time is None for _, time in times):
        return (phrase(locale, "judge_time.none"),)
    if all(time is not None and time.samples == 0 for _, time in times):
        return (phrase(locale, "judge_time.no_call.any"),)
    lines: list[str] = []
    for case_id, time in times:
        if time is None:
            lines.append(phrase(locale, "judge_time.unrecorded", case=case_id))
        elif time.median_ms is None or time.max_ms is None:
            lines.append(phrase(locale, "judge_time.no_call", case=case_id))
        else:
            lines.append(
                phrase(
                    locale,
                    f"judge_time.one.{_count(time.samples)}",
                    case=case_id,
                    median=_ms(time.median_ms),
                    max=_ms(time.max_ms),
                    samples=time.samples,
                )
            )
    return tuple(lines)


def _count(n: int) -> str:
    return "one" if n == 1 else "many"


def _wall(run: Run, duration: Duration, locale: Locale) -> str:
    """The run's wall time, and *at least* where a leg recorded none: never a
    total read as whole. (ADR 0088 §5)"""
    legs = len(run.resumed_at) + 1
    missing = legs - duration.legs_timed
    if missing <= 0:
        return phrase(locale, "duration.ms", ms=_ms(duration.wall_ms))
    return phrase(
        locale,
        f"duration.at_least.{_count(missing)}",
        ms=_ms(duration.wall_ms),
        missing=missing,
        legs=legs,
    )


def duration_lines(run: Run, *, locale: Locale) -> tuple[str, ...]:
    """How long the run took, by phase, then its legs where it was resumed, each
    with the time of day it began. (ADR 0088 §7)"""
    took = run.duration
    if took is None:
        lines = [phrase(locale, "duration.none")]
    else:
        lines = [
            phrase(locale, "duration.run", wall=_wall(run, took, locale)),
            # No call made, as a re-judge's: a zero here would read as a fast one.
            phrase(locale, "duration.target.none")
            if _target_not_called(run)
            else phrase(locale, "duration.target", ms=_ms(took.target_ms)),
            phrase(locale, "duration.judges.unrecorded")
            if took.judges_ms is None
            else phrase(locale, "duration.judges", ms=_ms(took.judges_ms)),
        ]
        if took.left_out:
            lines.append(
                phrase(
                    locale,
                    f"duration.left_out.{_count(took.left_out)}",
                    count=took.left_out,
                )
            )
    if run.resumed_at:
        began = (run.created_at, *run.resumed_at)
        lines += [
            phrase(locale, "duration.leg", leg=n, legs=len(began), at=at)
            for n, at in enumerate(began, 1)
        ]
    return tuple(lines)


def _target_not_called(run: Run) -> bool:
    if run.usage is None:
        return run.rejudged_from is not None
    return run.usage.target.calls == 0 and run.usage.target.every_call_seen is True


def _judges(run: Run) -> tuple[float, float, int] | None:
    """One side's judges: the median of its cases' medians, the worst call and
    how many calls. A document holds no call of its own, so the median over the
    calls cannot be read from it, and the line says which median it is."""
    timed = [
        (time.median_ms, time.max_ms, time.samples)
        for case in run.results
        if (time := case.judge_time) is not None
        and time.median_ms is not None
        and time.max_ms is not None
    ]
    if not timed:
        return None
    return (
        median(one[0] for one in timed),
        max(one[1] for one in timed),
        sum(one[2] for one in timed),
    )


def compare_duration_lines(
    run: Run, reference: Run, *, locale: Locale
) -> tuple[str, ...]:
    """`compare`'s two lines: the judges' time and the run's, both sides. Read,
    never an exit code. Nothing of a run that records neither. (ADR 0088 §7)"""
    lines: list[str] = []
    now, before = _judges(run), _judges(reference)
    if now is not None and before is not None:
        lines.append(
            phrase(
                locale,
                "compare.judges",
                before_median=_ms(before[0]),
                now_median=_ms(now[0]),
                before_max=_ms(before[1]),
                now_max=_ms(now[1]),
                before_calls=before[2],
                now_calls=now[2],
            )
        )
    elif now is not None:
        # A reference that called no judge recorded that, which is not the same
        # as one that recorded nothing.
        unrecorded = all(case.judge_time is None for case in reference.results)
        lines.append(
            phrase(
                locale,
                "compare.judges.alone",
                median=_ms(now[0]),
                max=_ms(now[1]),
                calls=now[2],
                why=phrase(
                    locale,
                    "compare.judges.unrecorded"
                    if unrecorded
                    else "compare.judges.no_call",
                ),
            )
        )
    if run.duration is not None:
        lines.append(
            phrase(
                locale,
                "compare.duration.unrecorded",
                now=_wall(run, run.duration, locale),
            )
            if reference.duration is None
            else phrase(
                locale,
                "compare.duration",
                before=_wall(reference, reference.duration, locale),
                now=_wall(run, run.duration, locale),
            )
        )
    return tuple(lines)
