"""The upper tail of Student's t, in the standard library alone.

`digline.core` imports nothing from outside the standard library, and
`statistics` has a normal distribution and no t. The rate at which a check
with a declared noise floor is reported worse when nothing changed is one tail
of a t with K−1 degrees of freedom (ADR 0050, decision 1 as corrected
2026-10-21; ADR 0090 §1), and K−1 is always a whole number, so the tail has a
closed finite form: Abramowitz and Stegun, *Handbook of Mathematical
Functions*, section 26.7, formula 3 for odd degrees of freedom and
formula 4 for even ones. No
iteration and no series to cut short, so the only error is floating-point
rounding over at most `df / 2` terms. (ADR 0090 §5)
"""

from __future__ import annotations

import math


def upper_tail(t: float, df: int) -> float:
    """`P(T > t)` for a Student t with `df` degrees of freedom.

    With `theta = atan(t / sqrt(df))`, the probability that `|T| < t` is

    - for odd `df`: `(2/pi) * (theta + sin(theta) * (cos(theta) + (2/3)
      cos^3(theta) + ... + (2*4*...*(df-3)) / (1*3*...*(df-2)) * cos^(df-2)
      (theta)))`, the sum empty at `df == 1`;
    - for even `df`: `sin(theta) * (1 + (1/2) cos^2(theta) + ... + (1*3*...*
      (df-3)) / (2*4*...*(df-2)) * cos^(df-2)(theta))`;

    and the upper tail is half of what is left. Symmetric, so a negative `t`
    gives `1 - upper_tail(-t, df)`.
    """
    if df < 1:
        raise ValueError(f"a t needs at least one degree of freedom, not {df}")
    if math.isnan(t):
        raise ValueError("the tail of a t is not defined at NaN")
    if t < 0:
        return 1.0 - upper_tail(-t, df)
    if math.isinf(t):
        return 0.0
    theta = math.atan(t / math.sqrt(df))
    cos_squared = math.cos(theta) ** 2
    if df % 2 == 1:
        total = 0.0
        if df > 1:
            # The terms of section 26.7's formula 3 after `theta`: each is
            # the one before times `cos^2 * (j - 1) / j`, starting from
            # `cos(theta)`.
            term = math.cos(theta)
            total = term
            for j in range(3, df - 1, 2):
                term *= cos_squared * (j - 1) / j
                total += term
        inside = (2.0 / math.pi) * (theta + math.sin(theta) * total)
    else:
        # The terms of section 26.7's formula 4: each is the one before
        # times `cos^2 * (j - 1) / j`, starting from 1.
        term = 1.0
        total = 1.0
        for j in range(2, df - 1, 2):
            term *= cos_squared * (j - 1) / j
            total += term
        inside = math.sin(theta) * total
    # Never below zero: deep in the tail `1 - inside` can round a hair under it.
    return max(0.0, (1.0 - inside) / 2.0)
