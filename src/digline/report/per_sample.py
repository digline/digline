"""What one sample of the target cost and took, for `compare` and `diff`.

A sample is one call to the target. Where a run recorded its answers
(`record_responses`), each answer carries the cost and the time of the call
that gave it, and a side says their mean and their median. Where it did not,
the run's bill is all there is: what the target's calls cost, over how many
there were, which is a mean and nothing else. **A reference is read as the
second kind, whatever it carries**: promotion writes it without its answers
(ADR 0015 §5), so `compare` says the reference's mean from its bill and says
that it has no median and no time, rather than leaving a reader to wonder. A
reference file that does carry answers, which digline does not write and a
store of one's own may, is read from its bill all the same, and one whose
bill is not whole is not said at all, as one without answers is not. Reading the run
it was promoted from would answer one way on a laptop and another in CI,
where `runs/` is not kept, and CI is where `compare` counts (P-1794).

Terminal text only: no `--json` key carries any of it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import fmean, median

from digline.core import Run
from digline.report.text import Locale, phrase

__all__ = ["PerSample", "compare_per_sample", "diff_per_sample", "per_sample"]


@dataclass(frozen=True, slots=True)
class PerSample:
    """One run's figures per sample. `recorded` is how many answers they are
    read from; `0` where they are read from the bill, which has a mean cost
    and nothing else, over `calls`. `billed_usd` is the bill's mean wherever
    the bill knows every call's cost, recorded answers or not: it is the one
    figure a reference has, so it is the one `compare` sets against it.

    `timed` is how many of the `recorded` answers the time is read from, and
    `times_left_out` how many carried a time that is not one, negative or not
    finite: the line says the time over `timed` wherever it is fewer than
    `recorded`, so the time and its count say the same. (P-1915)"""

    mean_usd: float | None
    median_usd: float | None = None
    mean_ms: float | None = None
    median_ms: float | None = None
    recorded: int = 0
    calls: int = 0
    billed_usd: float | None = None
    timed: int = 0
    times_left_out: int = 0


def per_sample(run: Run) -> PerSample | None:
    """The figures of `run`, from its recorded answers where it has any that
    carry a cost or a time, else from its bill; `None` where neither says
    anything: no bill, a bill of no call to the target, as a replay's, or a
    bill that does not know every call's cost."""
    answers = [answer for case in run.results for answer in case.responses]
    costs = [a.cost_usd for a in answers if a.cost_usd is not None]
    # A time that is not a finite, non-negative number is not recorded, as
    # `case_latency` reads it: a target's clock can step back, and a run an
    # older release wrote can hold a negative time, which a mean would take in.
    times = [
        a.latency_ms
        for a in answers
        if a.latency_ms is not None
        and math.isfinite(a.latency_ms)
        and a.latency_ms >= 0
    ]
    billed = _billed(run)
    if costs or times:
        return PerSample(
            mean_usd=fmean(costs) if costs else None,
            median_usd=median(costs) if costs else None,
            mean_ms=fmean(times) if times else None,
            median_ms=median(times) if times else None,
            recorded=len(answers),
            billed_usd=None if billed is None else billed[0],
            timed=len(times),
            times_left_out=sum(1 for a in answers if a.latency_ms is not None)
            - len(times),
        )
    return _from_bill(billed)


def _from_bill(billed: tuple[float, int] | None) -> PerSample | None:
    """The figures a bill alone gives: its mean, over its calls."""
    if billed is None:
        return None
    return PerSample(mean_usd=billed[0], calls=billed[1], billed_usd=billed[0])


def _billed(run: Run) -> tuple[float, int] | None:
    """The bill's mean cost of a call to the target, and over how many calls;
    `None` where there is no bill, no call, or a bill that is not whole. A
    mean of a bill that is not the whole bill is the undercount that reads as
    good news: a call whose cost was not known adds nothing to `spent_usd`,
    and one that raised is not on the line. (ADR 0025 §3)"""
    if run.usage is None:
        return None
    target = run.usage.target
    if target.calls == 0 or target.every_cost_known is not True:
        return None
    if target.every_call_seen is False:
        return None
    return target.spent_usd / target.calls, target.calls


def _usd(value: float) -> str:
    return f"{value:.6f} USD"


def _ms(value: float) -> str:
    return f"{value:.1f} ms"


def _count(n: int) -> str:
    return "one" if n == 1 else "many"


def _side(figures: PerSample, label: str, *, locale: Locale) -> str:
    """One run in a sentence: what it was read from, and what it lacks."""
    if not figures.recorded:
        assert figures.mean_usd is not None
        return phrase(
            locale,
            f"per_sample.billed.{_count(figures.calls)}",
            label=label,
            mean=_usd(figures.mean_usd),
            calls=figures.calls,
        )
    parts: list[str] = []
    if figures.mean_usd is not None and figures.median_usd is not None:
        parts.append(
            phrase(
                locale,
                "per_sample.cost",
                mean=_usd(figures.mean_usd),
                median=_usd(figures.median_usd),
            )
        )
    if figures.mean_ms is not None and figures.median_ms is not None:
        # Over how many the time is read, where it is fewer than the answers
        # the line counts: an answer with no time, or one left out. (P-1915)
        parts.append(
            phrase(
                locale,
                "per_sample.time"
                if figures.timed == figures.recorded
                else f"per_sample.time.of.{_count(figures.timed)}",
                mean=_ms(figures.mean_ms),
                median=_ms(figures.median_ms),
                timed=figures.timed,
            )
        )
    elif figures.times_left_out:
        parts.append(
            phrase(
                locale,
                f"per_sample.time.left_out.{_count(figures.times_left_out)}",
                count=figures.times_left_out,
            )
        )
    return phrase(
        locale,
        f"per_sample.recorded.{_count(figures.recorded)}",
        label=label,
        figures=", ".join(parts),
        count=figures.recorded,
    )


def _reference(mean: float, calls: int, *, locale: Locale) -> str:
    """The reference in a sentence: its bill's mean, and that it has nothing
    else. Said in clear wherever the reference is on the line. (P-1794)"""
    return phrase(
        locale,
        f"per_sample.reference.{_count(calls)}",
        mean=_usd(mean),
        calls=calls,
    )


def _moved(
    before: PerSample, now: PerSample, locale: Locale, *, billed: bool = False
) -> str:
    """What moved, from the first side to the second, for each figure both
    sides have: a mean is set against a mean, never against a median.
    `billed` says the means are the two bills'."""
    moved: list[str] = []
    mean_key = "per_sample.moved.billed_usd" if billed else "per_sample.moved.mean_usd"
    pairs = (
        (mean_key, before.mean_usd, now.mean_usd, True),
        ("per_sample.moved.median_usd", before.median_usd, now.median_usd, True),
        ("per_sample.moved.mean_ms", before.mean_ms, now.mean_ms, False),
        ("per_sample.moved.median_ms", before.median_ms, now.median_ms, False),
    )
    for key, then, after, money in pairs:
        if then is None or after is None:
            continue
        delta = after - then
        by = f"{delta:+.6f} USD" if money else f"{delta:+.1f} ms"
        moved.append(phrase(locale, key, by=by))
    if not moved:
        return ""
    return phrase(locale, "per_sample.moved", what="; ".join(moved))


def compare_per_sample(run: Run, baseline: Run, *, locale: Locale) -> str | None:
    """`compare`'s line: this run per sample, the reference's mean from its
    bill and that it has nothing else, and what moved, bill against bill.
    `None` where neither side says anything."""
    # The reference from its bill alone, even where its file carries answers:
    # the bill is what promotion keeps, and the one figure set against it.
    billed = _billed(baseline)
    now = per_sample(run)
    if now is None and billed is None:
        return None
    said: list[str] = []
    if now is not None:
        said.append(_side(now, phrase(locale, "per_sample.this_run"), locale=locale))
    if billed is not None:
        said.append(_reference(billed[0], billed[1], locale=locale))
    # The bill's mean on both sides, never this run's recorded mean against
    # the reference's bill: the two are read from different things, and a
    # retried call is on the bill and not among the answers. (P-1794)
    if now is not None and billed is not None:
        said.append(
            _moved(
                PerSample(mean_usd=billed[0]),
                PerSample(mean_usd=now.billed_usd),
                locale,
                billed=True,
            )
        )
    return " ".join(part for part in said if part)


def diff_per_sample(
    left: Run, right: Run, *, labels: tuple[str, str], locale: Locale
) -> str | None:
    """`diff`'s line: each run per sample, in argument order, and what moved
    from the first to the second. `None` where neither says anything."""
    first, second = per_sample(left), per_sample(right)
    if first is None and second is None:
        return None
    said = [
        _side(figures, label, locale=locale)
        for figures, label in ((first, labels[0]), (second, labels[1]))
        if figures is not None
    ]
    if first is not None and second is not None:
        said.append(_moved(first, second, locale))
    return " ".join(part for part in said if part)
