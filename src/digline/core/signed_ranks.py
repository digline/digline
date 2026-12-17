"""Whether a list of numbers leans above zero: the one-sided signed-rank test,
in the standard library alone.

One number per case, positive where the run varied more than the reference. If
the two sides are equally noisy, swapping them changes nothing, so each number
is as likely to carry either sign whatever the noise looks like. The test reads
only that: the signs, weighted by the ranks of the sizes observed. Its
reference distribution is counted over every way of giving those same ranks a
sign, so ties need no correction and the level holds at any number of cases.
(ADR 0090 §4, as amended 2026-12-17)
"""

from __future__ import annotations

import math
from collections.abc import Sequence

__all__ = ["EXACT_CASES", "FEWEST_CASES", "leans_above"]

#: The fewest numbers that can say anything at 5%: five numbers all above zero
#: happen by chance 1 time in 32, and four 1 time in 16.
FEWEST_CASES = 5

#: Up to this many numbers the distribution is counted, never approximated: the
#: cost grows with their cube, and is about a hundredth of a second here. Past
#: it the normal approximation is used, whose level at 101 numbers was measured
#: at 5.0%, and at 5.5% where every size is the same. (ADR 0090 §4)
EXACT_CASES = 100

#: The 95th percentile of the standard normal.
_Z = 1.6448536269514722


def _doubled_ranks(sizes: Sequence[float]) -> list[int]:
    """Twice each size's rank, equal sizes sharing the mean of their ranks:
    doubled, so a shared rank is a whole number too."""
    order = sorted(range(len(sizes)), key=lambda i: sizes[i])
    ranks = [0] * len(sizes)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and sizes[order[end + 1]] == sizes[order[start]]:
            end += 1
        for place in range(start, end + 1):
            ranks[order[place]] = start + end + 2
        start = end + 1
    return ranks


def leans_above(values: Sequence[float]) -> bool | None:
    """Whether `values` lean above zero, at 5% one-sided. A value of exactly
    zero leans nowhere and leaves the test; `None` where fewer than
    `FEWEST_CASES` are left, which cannot say anything."""
    signed = [value for value in values if value != 0]
    if len(signed) < FEWEST_CASES:
        return None
    ranks = _doubled_ranks([abs(value) for value in signed])
    above = sum(rank for rank, value in zip(ranks, signed, strict=True) if value > 0)
    if len(signed) > EXACT_CASES:
        spread = math.sqrt(sum(rank * rank for rank in ranks)) / 2
        # Less one, half the step between two sums of doubled ranks.
        return above - 1 - sum(ranks) / 2 >= _Z * spread
    # ways[s]: how many of the 2^n ways of signing the ranks add up to s.
    ways = [1]
    for rank in ranks:
        ways = [
            (ways[s] if s < len(ways) else 0) + (ways[s - rank] if s >= rank else 0)
            for s in range(len(ways) + rank)
        ]
    # In whole numbers, so a level of exactly 5% is not a rounding's to decide.
    return 20 * sum(ways[above:]) <= 2 ** len(signed)
