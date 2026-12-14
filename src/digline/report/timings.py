"""The lines a reading prints about named timings. (ADR 0077 §5)

Pure functions over a run, a comparison or a difference, in every locale:
`compare`, `diff`, `report` and `explain` say them from one place, so the
sentence cannot drift between the four. A timing is read, never judged: no
line here moves an outcome or an exit code.
"""

from __future__ import annotations

from digline.core.compare import Comparison, TimingLine
from digline.core.diff import Difference
from digline.core.run import Run, TimingSummary, case_latency
from digline.report.text import Locale, phrase

__all__ = [
    "case_time_heading",
    "case_time_lines",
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
    """Each case's target time, from its recorded answers, then the line on
    the judge's. A line per case where any case recorded one, a case with none
    saying *not recorded* by name; one line saying how to record it where no
    case did. Never a zero and never an empty cell for a time nobody measured.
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
    lines.append(phrase(locale, "case_time.judge"))
    return tuple(lines)
