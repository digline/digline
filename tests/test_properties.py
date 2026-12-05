"""Four properties held for every input Hypothesis draws, and the targets `fuzz/`
drives under Atheris.

Each one is a property the rest of the project leans on and that no example
test can cover, because what matters is that it holds for *every* input:

- **What a check is, against how it is judged.** `identity` stays the same
  under threshold, tolerance and floor width, which is what lets `compare()`
  pair two runs across a moved bar. `config_hash` moves with threshold and
  tolerance at storage precision, which is what keeps a reference from being
  promoted across one. (ADR 0001, ADR 0050, ADR 0024 §6.4)
- **The projection of a check's name is a bijection onto its tokens.** Under
  `--names project`, a name read back through the table the tokens came from
  is the name that was projected, whatever text it holds, so two names never
  read as one and a token never reads as two names. (ADR 0054 §7)
- **A count `"k/n"` is read or refused, and nothing else.** Every well-formed
  count comes back as `(k, n)`. Every other text raises `RefusedError`, the
  refusal a person reads, and no other exception. (ADR 0067 §7)
- **`neutralised()` is idempotent, and leaves nothing it escapes.** The
  property its docstring rests on: it is applied at more than one level, so a
  second pass must change nothing. (`digline.wire.text`)

**No `pytest` here.** `fuzz/` imports this module in an environment with
digline, Hypothesis and Atheris and nothing else, and drives each property
through `test.hypothesis.fuzz_one_input`. So a refusal is caught with `try`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from itertools import count
from random import Random
from types import SimpleNamespace
from typing import cast

from hypothesis import example, given, settings
from hypothesis import strategies as st

from digline.core import (
    Contains,
    FromAutoevals,
    RefusedError,
    config_hash,
    grouped_name,
    project_check_name,
    split_grouped_name,
)
from digline.core.ratio import COUNT_DIGITS, as_count
from digline.core.tokens import TokenKind
from digline.wire.text import neutralised

#: CI runs the suite on four workers, and a deadline measures the machine.
QUIET = settings(deadline=None)

# --------------------------------------------------------------------------- #
# What a check is, against how it is judged
# --------------------------------------------------------------------------- #

#: A limit on the grid the document stores, so two drawn values that differ
#: are two different numbers once stored (`FLOAT_PRECISION` is 6).
LIMITS = st.integers(0, 10**6).map(lambda i: i / 10**6)
NEEDLES = st.text(min_size=1)


@QUIET
@given(NEEDLES, st.booleans(), LIMITS, LIMITS, LIMITS, LIMITS)
def test_identity_ignores_how_a_check_is_judged_and_the_hash_does_not(
    needle: str,
    case_sensitive: bool,
    threshold: float,
    other_threshold: float,
    tolerance: float,
    other_tolerance: float,
) -> None:
    check = Contains(
        needle=needle,
        case_sensitive=case_sensitive,
        threshold=threshold,
        tolerance=tolerance,
    )
    moved = replace(check, threshold=other_threshold, tolerance=other_tolerance)
    assert check.identity == moved.identity
    same_bar = (threshold, tolerance) == (other_threshold, other_tolerance)
    assert (config_hash([check]) == config_hash([moved])) == same_bar


@QUIET
@given(NEEDLES, st.integers(1, 10**4).map(lambda i: i / 100))
def test_a_floor_width_moves_no_identity(needle: str, width: float) -> None:
    check = Contains(needle=needle)
    assert replace(check, floor_standard_errors=width).identity == check.identity


@QUIET
@given(st.lists(NEEDLES, min_size=1, max_size=5, unique=True), st.randoms())
def test_the_hash_is_one_value_for_one_suite_in_any_order(
    needles: list[str], random: Random
) -> None:
    checks = [Contains(needle=needle) for needle in needles]
    shuffled = list(checks)
    random.shuffle(shuffled)
    rebuilt = [Contains(needle=needle) for needle in needles]
    assert config_hash(checks) == config_hash(shuffled) == config_hash(rebuilt)


def _scorer(output: str, expected: str | None = None, **kwargs: object) -> object:
    return SimpleNamespace(name="local", score=1.0, metadata={})


@QUIET
@given(st.sampled_from([None, True, False]), LIMITS)
def test_declaring_how_an_adapter_is_judged_moves_neither(
    judged: bool | None, threshold: float
) -> None:
    bare = FromAutoevals(name="a", scorer=_scorer, threshold=threshold, tolerance=0.1)
    declared = replace(bare, judged=judged)
    assert declared.identity == bare.identity
    assert config_hash([declared]) == config_hash([bare])


# --------------------------------------------------------------------------- #
# The projection of a check's name
# --------------------------------------------------------------------------- #


class Table:
    """A name table: one token per (kind, text), never two texts per token,
    and read back by token. Tokens have the form a projection requires."""

    def __init__(self) -> None:
        self._next = count(1)
        self._tokens: dict[tuple[TokenKind, str], str] = {}
        self._texts: dict[str, str] = {}

    def mint(self, kind: TokenKind, text: str) -> str:
        if (kind, text) not in self._tokens:
            token = f"{next(self._next):0>22}"
            self._tokens[kind, text] = token
            self._texts[token] = text
        return self._tokens[kind, text]

    def read(self, projected: str) -> str:
        """A projected check name, read back through this table."""
        family, group = split_grouped_name(projected)
        if group is None:
            return self._texts[family]
        return grouped_name(self._texts[family], self._texts[group])


#: A family as a suite may declare one: `Suite` refuses a name that forges the
#: marker.
FAMILIES = st.text().filter(lambda t: "[group=" not in t)

#: Check names in both shapes. Grouped ones are built, because arbitrary text
#: almost never spells `family[group=…]` and the grouped half of the
#: projection would go untested: a mutation that dropped the group passed
#: against `st.text()` alone (P-1787). Arbitrary text stays, for every name
#: that only looks grouped.
NAMES = st.one_of(st.text(), st.builds(grouped_name, FAMILIES, st.text()))


@QUIET
@given(st.lists(NAMES, min_size=1, max_size=8, unique=True))
def test_a_projected_name_reads_back_as_the_name(names: list[str]) -> None:
    table = Table()
    projected = [project_check_name(name, table.mint) for name in names]
    assert [table.read(token) for token in projected] == names
    # Read back exactly, so distinct names were never given one projection.
    assert len(set(projected)) == len(names)


@QUIET
@given(FAMILIES, st.text())
def test_a_grouped_name_splits_back_into_its_two_parts(family: str, group: str) -> None:
    assert split_grouped_name(grouped_name(family, group)) == (family, group)


# --------------------------------------------------------------------------- #
# A count "k/n"
# --------------------------------------------------------------------------- #


@st.composite
def counts(draw: st.DrawFn) -> tuple[str, int, int]:
    # Up to `COUNT_DIGITS` digits, the most a count may be written with.
    n = draw(st.integers(2, 10**COUNT_DIGITS - 1))
    k = draw(st.integers(1, n))
    pad = st.sampled_from(["", " ", "  ", "\t"])
    return f"{draw(pad)}{k}{draw(pad)}/{draw(pad)}{n}{draw(pad)}", k, n


@QUIET
@given(counts())
def test_a_well_formed_count_is_read_as_written(drawn: tuple[str, int, int]) -> None:
    text, k, n = drawn
    assert as_count(text, field="at_least") == (k, n)


#: Past 4300 digits Python's `int` raises a `ValueError` of its own, which
#: `as_count` let through until it refused a count longer than `COUNT_DIGITS`.
#: Found writing this property (P-1787), and no draw reaches it, so it is held
#: here as written, in `n` and in `k`.
TOO_LONG = ("1/" + "9" * 4301, "9" * 4301 + "/2", "1/" + "9" * (COUNT_DIGITS + 1))


@QUIET
@given(st.one_of(st.text(), st.from_regex(r"\A-?[0-9]{0,8}/-?[0-9]{0,8}\Z")))
@example(TOO_LONG[0])
@example(TOO_LONG[1])
@example(TOO_LONG[2])
def test_any_other_text_is_read_or_refused_and_nothing_else(text: str) -> None:
    try:
        k, n = as_count(text, field="at_least")
    except RefusedError:
        return
    assert n >= 2 and 1 <= k <= n


# --------------------------------------------------------------------------- #
# neutralised()
# --------------------------------------------------------------------------- #

#: Every code point, surrogates included, which the default alphabet leaves
#: out: `neutralised` leaves them as they are, and idempotence must hold there
#: too.
EVERY_CHARACTER = st.characters(codec=None, exclude_categories=())
TEXT = st.text(EVERY_CHARACTER)

#: The shapes a rendered document is made of.
DOCUMENTS = st.recursive(
    st.one_of(
        TEXT, st.integers(), st.floats(allow_nan=False), st.booleans(), st.none()
    ),
    lambda inner: st.one_of(
        st.lists(inner, max_size=4),
        st.lists(inner, max_size=4).map(tuple),
        st.dictionaries(TEXT, inner, max_size=4),
    ),
    max_leaves=20,
)

#: What `neutralised` escapes (`json_visible`): DEL and C1, the bidi
#: overrides, the interlinear annotations and the tag block.
ESCAPED = frozenset(
    [
        *range(0x7F, 0xA0),
        *range(0x202A, 0x202F),
        *range(0xFFF9, 0xFFFC),
        *range(0xE0000, 0xE0080),
    ]
)


def _strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Mapping):
        items = cast("Mapping[object, object]", value)
        return [
            s for key, item in items.items() for s in _strings(key) + _strings(item)
        ]
    if isinstance(value, list | tuple):
        members = cast("Sequence[object]", value)
        return [s for item in members for s in _strings(item)]
    return []


@QUIET
@given(DOCUMENTS)
def test_neutralising_twice_is_neutralising_once(document: object) -> None:
    once = neutralised(document)
    assert neutralised(once) == once
    assert not any(ord(c) in ESCAPED for s in _strings(once) for c in s)
