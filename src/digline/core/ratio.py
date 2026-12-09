"""Quantities that are really "k out of n", and the decimals that misspell them.

Agreement over `n` samples is `k/n` and nothing else. Written as a decimal it
stops being obviously so, and the two mistakes below both happened inside one
hour of writing a real suite:

- `min_agreement=0.67` for "two out of three". `2/3` is `0.666…`, so `0.67` is
  *above* it: every case with two votes out of three errored, silently and for
  the opposite of the intended reason.
- `tolerance=0.4` for "two out of five". This one worked — but only because
  `2/5` happens to be exact in decimal. It was right by luck.

So the fraction may be written as one: `"2/3"` or `Fraction(2, 3)`. And a float
that lands on no reachable `k/n` is refused at construction with the list of the
ones that exist, because a value that cannot be produced by counting is a value
nobody meant.
"""

from __future__ import annotations

from fractions import Fraction

from digline.core.refused import RefusedError
from digline.core.types import at_precision

__all__ = [
    "Ratio",
    "as_agreement",
    "as_count",
    "as_ratio",
    "ratio_as_written",
    "reachable_agreements",
]

#: What a "k out of n" quantity may be written as. A plain float still works;
#: the other two forms exist so the intent survives being read six months later.
type Ratio = float | int | str | Fraction


def as_ratio(value: Ratio, *, field: str) -> float:
    """Parse `"2/3"`, `Fraction(2, 3)` or a float into a float."""
    if isinstance(value, str):
        try:
            return float(Fraction(value))
        except (ValueError, ZeroDivisionError) as exc:
            raise RefusedError(
                f'{field} is {value!r}, which is not a number or a fraction like "2/3"'
            ) from exc
    return float(value)


def ratio_as_written(value: Ratio) -> str:
    """A ratio as a string `as_ratio` reads back to the same float: a string
    as given, a fraction as `"2/3"`, a float as its shortest repr. What a work
    file keeps of a floor somebody typed. (ADR 0076 §4)"""
    if isinstance(value, str):
        return value
    if isinstance(value, Fraction):
        return str(value)
    return repr(float(value))


#: The most digits either number of a count may be written with. (`as_count`)
COUNT_DIGITS = 6


def as_count(value: object, *, field: str) -> tuple[int, int]:
    """`"k/n"` as `(k, n)`: at least k of n judgements. (ADR 0067 §7)

    **Written as a string and nothing else**, because the two numbers are the
    declaration and no other form keeps both: `Fraction(4, 6)` is `2/3`, and a
    float is neither. `n` is checked against what the suite produces, so it
    must survive as written.

    `n` is at least 2, as `Repeated.samples` is: at least k of one judgement
    is the threshold itself. `k` is at least 1, because *at least none* passes
    every answer, the vacuous green of fixed decision 3, and at most `n`.

    **Each number is written with at most `COUNT_DIGITS` (6) digits**, so n
    is at most 999 999 judgements of one answer, far past any suite that can
    be paid for. The limit is there so a longer one is refused like any other
    malformed count: past 4300 digits Python's `int` raises a `ValueError` of
    its own, which reached the person as a traceback instead of a refusal
    (found writing the property in `tests/test_properties.py`, which now
    holds that input as a fixed example; P-1787). A number padded with
    zeros past six digits is refused too; it is written, not read.
    """
    if not isinstance(value, str):
        raise RefusedError(
            f'{field} is {value!r}: write it as a count, "k/n", e.g. "2/3". '
            "A fraction or a decimal loses n, which is checked against the "
            "judgements the suite produces"
        )
    head, slash, tail = (part.strip() for part in value.partition("/"))
    if not (slash and _digits(head) and _digits(tail)):
        raise RefusedError(
            f'{field} is {value!r}, which is not a count like "2/3": at least '
            "k of n judgements, two whole numbers"
        )
    if max(len(head), len(tail)) > COUNT_DIGITS:
        # The length, not the value: a value this long is no message.
        raise RefusedError(
            f"{field} is a count written with {max(len(head), len(tail))} "
            f"digits in one number: at_least counts at most "
            f"{10**COUNT_DIGITS - 1} judgements, {COUNT_DIGITS} digits"
        )
    k, n = int(head), int(tail)
    if n < 2:
        raise RefusedError(
            f"{field} is {value!r}: at least k of {n} judgement(s) is the "
            "threshold itself; at_least counts two judgements or more"
        )
    if not 1 <= k <= n:
        raise RefusedError(
            f"{field} is {value!r}: k is between 1 and {n}. At least none "
            "passes every answer, and more than n passes none"
        )
    return k, n


def _digits(text: str) -> bool:
    # `isdigit` alone accepts superscripts and other scripts' digits, which
    # `int` then refuses or reads otherwise; ASCII is the form a file writes.
    return text.isascii() and text.isdigit()


def reachable_agreements(samples: int) -> list[Fraction]:
    """Every agreement `k/n` that `samples` samples can actually produce."""
    return [Fraction(k, samples) for k in range(1, samples + 1)]


def as_agreement(value: Ratio, *, samples: int, field: str) -> float:
    """Parse, then refuse anything `samples` samples cannot produce.

    The check applies to every form, not only to floats: `"2/4"` is as
    unreachable with three samples as `0.67` is. What is refused is the *value*,
    not the notation.

    A reachable value is accepted whatever it can catch, so here is what each
    one can catch. Only a judged verdict counts toward agreement, and an errored
    sample counts against it (ADR 0006 §12). At five samples:

        3/5  three of the five agree, errored samples counted; binds only when
             errors leave fewer than three agreeing (the floor that protects
             the mean)
        4/5  four of the five agree, errored samples counted; binds on a
             genuine 3-2 split, and wherever errors leave fewer than four
             agreeing
        5/5  unanimity; binds on any split and on any errored sample

    The smallest majority never refuses a fully judged vote, because two sides
    of five always leave one with three. It is still not refused here: its
    binding case is real. Below it, `2/5` or `1/5`, a floor lets a minority of
    judged samples decide once the rest have errored. That is reachable and
    accepted as well, because the value is the declaration. (ADR 0006 §13)
    """
    parsed = as_ratio(value, field=field)
    if not (0.0 < parsed <= 1.0):
        raise RefusedError(
            f"{field} is {parsed}, which is outside (0, 1]: an agreement is a "
            "fraction of the samples"
        )
    reachable = reachable_agreements(samples)
    # Reachability is judged at storage precision, and after ADR 0009 §7 the
    # gate in `combine_samples` judges agreement at the same precision. The two
    # are one comparison now: a value this guard calls reachable is a value that
    # gate can reach.
    rounded = at_precision(parsed)
    if any(at_precision(float(f)) == rounded for f in reachable):
        return parsed

    # Rendered as `k/samples`, not as the normalized fraction: with five samples
    # the reachable top is what a reader would write as "5/5", and printing
    # `Fraction(5, 5)` as "1/1" hides that k runs all the way to n.
    options = ", ".join(
        f"{k}/{samples} = {k / samples:.6f}" for k in range(1, samples + 1)
    )
    raise RefusedError(
        f"{field} is {parsed:.6f}, which {samples} samples cannot produce: "
        f"agreement is a count of samples, so it is one of {options}. "
        'Write the fraction if that is what you mean, e.g. "2/3".'
    )
