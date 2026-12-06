"""A check the comparison could not pair is a cause of exit 2. (#642)

`compare()` pairs a verdict with its reference on the assertion's identity, and
a `Repeated` check's identity holds its `inner`'s threshold and tolerance. So a
moved bar inside a `Repeated` turns one check into a `new` and a `missing`, and
neither is counted. Measured before this existed: the reference 0.75 passing,
the run 0.65 passing under a bar lowered from 0.7 to 0.6, and `compare` said
*Nothing got worse* and exited `0`. The same edit on a check outside a
`Repeated` pairs, reports the fall and exits `1`.

The identity is not changed to fix it: the project has declined that move three
times, for the reason `4fa33335` wrote down — every stored baseline holding the
check would stop pairing and need re-promoting. What is added is what two
documents can say without a suite: a `new` and a `missing` on the same case, in
the same scope and under the same name, were not compared. That is a cause of
`2`, and the headline says which checks, what each side scored and passed, and
whether the bar moved between them.

Every run here is measured by the driver, so every `assertion_id` is the one the
assertion computes rather than one written by hand: the defect lives in that
computation, and a test that wrote the ids would test nothing.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from digline.core import (
    Assertion,
    FromAutoevals,
    JudgeReply,
    LlmRubric,
    Repeated,
    Run,
    ToolCalledWith,
    causes_of_two,
    compare,
    key_of,
)
from digline.core.assertions import AssertionBase
from digline.core.run import run_from_dict
from digline.core.types import OMITTED_WHILE_NONE, canonical, declared_fields
from digline.host import entry_for, promote_priced
from digline.report import Headline, headline
from digline.report.text import LOCALES, Locale, phrase
from digline.run import Case, Response, Suite, execute
from digline.store import FileResultStore
from digline.store.migrate import upgrade_document
from digline.wire import EXIT_OK, EXIT_UNJUDGED, compare_json, exit_code

REFERENCE_AT = "2026-10-26T10:00:00+00:00"
RUN_AT = "2026-10-26T11:00:00+00:00"
PROMOTED_AT = "2026-10-26T10:30:00+00:00"
RECORDED_AT = "2026-10-26T12:00:00+00:00"

#: `exit_code`'s `1`. `digline.wire` names `0` and `2`; this one is spelled out
#: where it is read.
WORSE = 1


def target(case: Case) -> Response:
    return Response(output="Rome")


def rubric(
    threshold: float,
    score: float,
    *,
    tolerance: float = 0.05,
    name: str = "llm_rubric",
    text: str = "Is it right?",
) -> LlmRubric:
    """A rubric whose judge always answers `score`: the behaviour, held still
    or moved by the test."""

    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=score, reason="judged")

    return LlmRubric(
        rubric=text, judge=judge, threshold=threshold, tolerance=tolerance, name=name
    )


def wrapped(threshold: float, score: float, **kwargs: object) -> Repeated:
    return Repeated(
        inner=rubric(threshold, score, **kwargs),  # type: ignore[arg-type]
        samples=3,
        min_agreement="2/3",
    )


def suite(assertion: Assertion) -> Suite:
    return Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[assertion],
        cases=[Case(id="one")],
    )


def measured(assertion: Assertion, created_at: str) -> Run:
    return execute(suite(assertion), target, created_at=created_at)


def compared(
    before: Assertion, after: Assertion, *, locale: Locale = "en"
) -> tuple[Run, Run, Headline]:
    reference = measured(before, REFERENCE_AT)
    run = measured(after, RUN_AT)
    head = headline(
        compare(run, reference),
        run,
        reference,
        locale=locale,
        declared=suite(after).declared(),
    )
    return reference, run, head


# --------------------------------------------------------------------------- #
# The exit code
# --------------------------------------------------------------------------- #


def test_a_bar_lowered_inside_repeated_over_a_fall_exits_2() -> None:
    """c2, the case that made this: the bar went from 0.7 to 0.6 while the
    judge fell from 0.75 to 0.65. Both sides pass, nothing was compared, and
    until now the exit was `0`."""
    _reference, _run, head = compared(wrapped(0.7, 0.75), wrapped(0.6, 0.65))

    assert head.counts["regressed"] == 0
    assert head.unjudged_causes == ("unpaired",)
    assert head.unpaired == 1
    assert exit_code(head) == EXIT_UNJUDGED


def test_a_bar_raised_inside_repeated_over_a_fall_exits_2() -> None:
    """c1: the bar went from 0.7 to 0.8 and the judge from 0.75 to 0.5, a pass
    turned into a fail that nothing counted."""
    _reference, _run, head = compared(wrapped(0.7, 0.75), wrapped(0.8, 0.5))

    assert head.unjudged_causes == ("unpaired",)
    assert exit_code(head) == EXIT_UNJUDGED


def test_a_real_regression_inside_repeated_still_exits_1() -> None:
    """c0: the bar held, the judge fell. The check pairs, the fall is a
    regression, and the new cause must not take its place."""
    _reference, _run, head = compared(wrapped(0.7, 0.75), wrapped(0.7, 0.5))

    assert head.counts["regressed"] == 1
    assert "unpaired" not in head.unjudged_causes
    assert head.unpaired == 0
    assert exit_code(head) == WORSE


def test_a_bar_moved_outside_repeated_pairs_and_exits_1() -> None:
    """The control: a check outside a `Repeated` keeps its identity when its bar
    moves, so the fall is compared and reported."""
    _reference, _run, head = compared(rubric(0.7, 0.75), rubric(0.6, 0.65))

    assert head.counts["regressed"] == 1
    assert "unpaired" not in head.unjudged_causes
    assert exit_code(head) == WORSE


def test_a_new_and_a_missing_under_different_names_are_not_the_cause() -> None:
    """A check removed and another added under its own name is what `new` and
    `missing` have always said, and it stays that: no pair to name."""
    _reference, _run, head = compared(
        rubric(0.7, 0.75, name="tone"), rubric(0.7, 0.75, name="accuracy")
    )

    assert head.counts["new"] == 1
    assert head.counts["missing"] == 1
    assert head.unjudged_causes == ()
    assert exit_code(head) == EXIT_OK


def test_a_regression_beside_the_cause_still_exits_1() -> None:
    """The precedence `exit_code` has always had: a check that got worse
    outranks every cause of `2`, and the cause is still listed."""
    reference = execute(
        Suite(
            tenant="acme",
            environment="dev",
            name="qa",
            assertions=[wrapped(0.7, 0.75, name="wrapped"), rubric(0.7, 0.75)],
            cases=[Case(id="one")],
        ),
        target,
        created_at=REFERENCE_AT,
    )
    now = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[wrapped(0.6, 0.65, name="wrapped"), rubric(0.7, 0.5)],
        cases=[Case(id="one")],
    )
    run = execute(now, target, created_at=RUN_AT)
    head = headline(
        compare(run, reference), run, reference, locale="en", declared=now.declared()
    )

    assert head.unjudged_causes == ("unpaired",)
    assert exit_code(head) == WORSE


def test_the_cause_needs_a_reference() -> None:
    """A first round has nothing to pair against, so the cause cannot hold."""
    run = measured(wrapped(0.7, 0.75), RUN_AT)

    assert "unpaired" not in causes_of_two(run, None, declared=None)


# --------------------------------------------------------------------------- #
# The clause
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_says_each_pair_was_not_compared(locale: Locale) -> None:
    """The sentence keeps *Nothing got worse* and qualifies it straight after,
    as `fact.denominator_moved` does: the count was not taken over every check.
    """
    _reference, _run, head = compared(
        wrapped(0.7, 0.75), wrapped(0.6, 0.65), locale=locale
    )
    worse = phrase(locale, "fact.worse.none")
    opening = phrase(locale, "fact.unpaired.one", pairs="{pairs}").split("{pairs}")[0]

    assert opening.strip()
    assert worse in head.sentence
    assert opening in head.sentence
    # Straight after: nothing between the count and what qualifies it.
    assert head.sentence.index(worse) + len(worse) + 1 == head.sentence.index(opening)
    assert "one · llm_rubric" in head.sentence


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_shows_each_side_with_its_score_and_its_outcome(
    locale: Locale,
) -> None:
    """The only place the fall is visible: 0.75 passing in the reference, 0.65
    passing here. Without these numbers the clause says that something was not
    compared and hides what it was."""
    _reference, _run, head = compared(
        wrapped(0.7, 0.75), wrapped(0.6, 0.65), locale=locale
    )

    before = phrase(locale, "fact.unpaired.state.pass", score="0.750000")
    after = phrase(locale, "fact.unpaired.state.pass", score="0.650000")
    assert before in head.sentence
    assert after in head.sentence
    assert head.sentence.index(before) < head.sentence.index(after)


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_shows_a_failure_as_a_failure(locale: Locale) -> None:
    _reference, _run, head = compared(
        wrapped(0.7, 0.75), wrapped(0.8, 0.5), locale=locale
    )

    assert phrase(locale, "fact.unpaired.state.pass", score="0.750000") in head.sentence
    assert phrase(locale, "fact.unpaired.state.fail", score="0.500000") in head.sentence


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_names_a_moved_threshold(locale: Locale) -> None:
    _reference, _run, head = compared(
        wrapped(0.7, 0.75), wrapped(0.6, 0.65), locale=locale
    )

    assert (
        phrase(
            locale,
            "fact.unpaired.moved",
            field=phrase(locale, "fact.unpaired.field.threshold"),
            before="0.700000",
            after="0.600000",
        )
        in head.sentence
    )
    assert phrase(locale, "fact.unpaired.field.tolerance") not in head.sentence


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_names_a_moved_tolerance(locale: Locale) -> None:
    _reference, _run, head = compared(
        wrapped(0.7, 0.75, tolerance=0.05),
        wrapped(0.7, 0.75, tolerance=0.1),
        locale=locale,
    )

    assert head.unpaired == 1
    assert (
        phrase(
            locale,
            "fact.unpaired.moved",
            field=phrase(locale, "fact.unpaired.field.tolerance"),
            before="0.050000",
            after="0.100000",
        )
        in head.sentence
    )
    assert phrase(locale, "fact.unpaired.field.threshold") not in head.sentence


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_names_no_bar_where_none_moved(locale: Locale) -> None:
    """The rubric's text changed and the bar did not: the two verdicts carry
    the same threshold and tolerance, and the clause says nothing of either."""
    _reference, _run, head = compared(
        wrapped(0.7, 0.75), wrapped(0.7, 0.75, text="Is it kind?"), locale=locale
    )

    assert head.unpaired == 1
    assert phrase(locale, "fact.unpaired.field.threshold") not in head.sentence
    assert phrase(locale, "fact.unpaired.field.tolerance") not in head.sentence


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_says_what_the_documents_cannot(locale: Locale) -> None:
    """A rubric whose text was edited and a rubric removed beside another added
    under the same default name leave the same two documents. The clause says
    that it cannot tell them apart, rather than guessing which."""
    _reference, _run, head = compared(
        wrapped(0.7, 0.75), wrapped(0.6, 0.65), locale=locale
    )
    tail = phrase(locale, "fact.unpaired.one", pairs="{pairs}").split("{pairs}")[1]

    assert tail.strip(". ")
    assert tail in head.sentence


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_ends_on_the_step_back_in_line(locale: Locale) -> None:
    """After what the two documents cannot say, the way to compare again: this
    run made the reference, with the command and both keys, the run's and the
    reference's it replaces. The command is one the store takes, which
    `test_the_rebaseline_after_a_moved_bar_is_not_refused` holds."""
    reference, run, head = compared(
        wrapped(0.7, 0.75), wrapped(0.6, 0.65), locale=locale
    )
    tail = phrase(locale, "fact.unpaired.one", pairs="{pairs}").split("{pairs}")[1]
    step = phrase(
        locale,
        "fact.unpaired.step",
        run=key_of(run.created_at, run.config_hash),
        reference=key_of(reference.created_at, reference.config_hash),
    )

    assert "digline promote --suite <suite> --run " in step
    assert f"{tail} {step}" in head.sentence


@pytest.mark.parametrize("locale", LOCALES)
def test_the_clause_counts_several_pairs(locale: Locale) -> None:
    reference = execute(
        Suite(
            tenant="acme",
            environment="dev",
            name="qa",
            assertions=[wrapped(0.7, 0.75)],
            cases=[Case(id="one"), Case(id="two")],
        ),
        target,
        created_at=REFERENCE_AT,
    )
    now = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[wrapped(0.6, 0.65)],
        cases=[Case(id="one"), Case(id="two")],
    )
    run = execute(now, target, created_at=RUN_AT)
    head = headline(
        compare(run, reference), run, reference, locale=locale, declared=now.declared()
    )

    assert head.unpaired == 2
    assert "one · llm_rubric" in head.sentence
    assert "two · llm_rubric" in head.sentence
    opening = phrase(locale, "fact.unpaired.many", count=2, pairs="{pairs}")
    assert opening.split("{pairs}")[0] in head.sentence
    # One pair to a line, each after a dash, and the sentence goes on below
    # them: three pairs in a row were a paragraph nobody could scan (P-1704).
    lines = head.sentence.splitlines()
    pairs = [line for line in lines if line.startswith("- ")]
    assert [line.split(" · ")[0] for line in pairs] == ["- one", "- two"]
    closing = opening.split("{pairs}")[1].lstrip("\n")
    assert lines[lines.index(pairs[-1]) + 1].startswith(closing.split(".")[0])


def test_a_break_inside_a_case_id_is_not_a_line_of_the_list() -> None:
    """The list's breaks are digline's. A case id that carries one would
    otherwise print a line that reads as a pair, or as anything at all, and
    `compare` prints the sentence a line at a time."""
    cases = [Case(id="one"), Case(id="two\n- forged · llm_rubric")]
    reference = execute(
        Suite(
            tenant="acme",
            environment="dev",
            name="qa",
            assertions=[wrapped(0.7, 0.75)],
            cases=cases,
        ),
        target,
        created_at=REFERENCE_AT,
    )
    now = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[wrapped(0.6, 0.65)],
        cases=cases,
    )
    run = execute(now, target, created_at=RUN_AT)
    head = headline(
        compare(run, reference), run, reference, locale="en", declared=now.declared()
    )

    pairs = [line for line in head.sentence.splitlines() if line.startswith("- ")]
    assert len(pairs) == 2
    assert "two\\x0a- forged" in head.sentence


def test_one_pair_stays_inside_its_sentence() -> None:
    """A list of one is not a list: the single pair keeps its line."""
    _reference, _run, head = compared(wrapped(0.7, 0.75), wrapped(0.6, 0.65))

    assert "\n" not in head.sentence


def test_the_clause_is_silent_where_nothing_is_unpaired() -> None:
    _reference, _run, head = compared(wrapped(0.7, 0.75), wrapped(0.7, 0.5))

    assert "fact.unpaired" not in head.sentence
    assert phrase("en", "fact.unpaired.field.threshold") not in head.sentence


# --------------------------------------------------------------------------- #
# The wire and the register
# --------------------------------------------------------------------------- #


def test_the_wire_carries_the_count_and_the_cause() -> None:
    reference, run, head = compared(wrapped(0.7, 0.75), wrapped(0.6, 0.65))

    for full in (False, True):
        payload = compare_json(
            compare(run, reference), head, baseline=reference, full=full, run=run
        )
        assert payload["unpaired"] == 1
        assert payload["unjudged_causes"] == ["unpaired"]
        assert payload["exit_code"] == EXIT_UNJUDGED


def test_the_register_records_the_count(tmp_path: Path) -> None:
    reference, run, _head = compared(wrapped(0.7, 0.75), wrapped(0.6, 0.65))
    entry = entry_for(
        run,
        key_of(run.created_at, run.config_hash),
        reference,
        key_of(reference.created_at, reference.config_hash),
        disposition="accepted",
        recorded_at=RECORDED_AT,
        digline_version="0.0.0",
        declared=suite(wrapped(0.6, 0.65)).declared(),
    )

    assert entry.outcome.unpaired == 1
    assert entry.exit_code == EXIT_UNJUDGED


# --------------------------------------------------------------------------- #
# Promotion
# --------------------------------------------------------------------------- #


def test_the_rebaseline_after_a_moved_bar_is_not_refused(tmp_path: Path) -> None:
    """**Promotion does not refuse on this cause, and this is the test that
    holds it.** The comparison a promotion reads is the run it promotes against
    the reference it replaces, and after a bar moved inside a `Repeated` that
    is exactly the pair that carries the cause: the re-baseline a person makes
    on purpose. Refusing it would refuse the one way out of the state the cause
    reports."""
    store = FileResultStore(tmp_path)
    before = suite(wrapped(0.7, 0.75))
    reference = execute(before, target, created_at=REFERENCE_AT)
    store.write_run(reference)
    reference_key = key_of(reference.created_at, reference.config_hash)
    promote_priced(
        store,
        before,
        "",
        reference_key,
        replacing="none",
        promoted_at=PROMOTED_AT,
    )

    after = suite(wrapped(0.6, 0.65))
    run = execute(after, target, created_at=RUN_AT)
    store.write_run(run)
    run_key = key_of(run.created_at, run.config_hash)
    current = store.read_baseline("acme", "qa")
    assert current is not None
    assert "unpaired" in causes_of_two(run, compare(run, current), declared=None)

    promoted = promote_priced(
        store,
        after,
        "",
        run_key,
        replacing=reference_key,
        promoted_at=RECORDED_AT,
    )

    assert key_of(promoted.created_at, promoted.config_hash) == run_key


# ADR 0024 §6.4. The saved runs and the identity literals come from 38a3e42,
# before a wrapper learned to keep the inner adapter's declaration out.
ADAPTER_REFERENCES = Path(__file__).parent / "fixtures" / "nested_adapter"


def saved_adapter_reference(name: str) -> Run:
    raw = json.loads((ADAPTER_REFERENCES / f"{name}.json").read_text(encoding="utf-8"))
    return run_from_dict(upgrade_document(raw))


def local_score(
    output: object, expected: object = None, **kwargs: object
) -> SimpleNamespace:
    return SimpleNamespace(name="local", score=1.0, metadata={})


def adapter(judged: bool | None) -> FromAutoevals:
    return FromAutoevals(
        name="a", scorer=local_score, threshold=0.5, tolerance=0.1, judged=judged
    )


def repeat(inner: Assertion) -> Repeated:
    return Repeated(inner=inner, samples=2, min_agreement="2/2", name="r")


@dataclass(frozen=True)
class HoldsAdapter(AssertionBase):
    inner: FromAutoevals


@pytest.mark.parametrize("judged", [None, True, False])
def test_nested_adapter_keeps_the_prechange_unset_identity(judged: bool | None) -> None:
    inner = adapter(judged)
    assert inner.identity == "4482e7b4c8fee4ca"
    assert repeat(inner).identity == "c479d0194bc1619c"
    assert HoldsAdapter(inner).identity == "8e0769098cf9aa6e"
    assert repeat(repeat(inner)).identity == "c4eda19bc7eee513"
    assert declared_fields(inner)["judged"] is judged
    wire = canonical(inner)
    assert isinstance(wire, dict) and wire["judged"] is judged


@pytest.mark.parametrize("judged", [None, True, False])
@pytest.mark.parametrize("saved", ["unset", "true", "false"])
def test_compare_with_prechange_adapter_reference(
    saved: str, judged: bool | None
) -> None:
    reference = saved_adapter_reference(saved)
    check = repeat(adapter(judged))
    run = measured(check, RUN_AT)
    result = headline(
        compare(run, reference),
        run,
        reference,
        locale="en",
        declared=suite(check).declared(),
    )
    paired = saved == "unset"
    assert (reference.config_hash == run.config_hash) is paired
    assert result.counts["unchanged"] == (1 if paired else 0)
    assert result.unpaired == (0 if paired else 1)
    assert exit_code(result) == (EXIT_OK if paired else EXIT_UNJUDGED)


@pytest.mark.parametrize("threshold,tolerance", [(0.7, 0.1), (0.5, 0.2)])
def test_prechange_adapter_reference_detects_changed_bar(
    threshold: float, tolerance: float
) -> None:
    reference = saved_adapter_reference("unset")
    check = repeat(replace(adapter(None), threshold=threshold, tolerance=tolerance))
    run = measured(check, RUN_AT)
    result = headline(
        compare(run, reference),
        run,
        reference,
        locale="en",
        declared=suite(check).declared(),
    )
    assert run.config_hash != reference.config_hash
    assert result.unpaired == 1
    assert exit_code(result) == EXIT_UNJUDGED


def test_only_adapter_declarations_are_neutral_inside_containers() -> None:
    @dataclass(frozen=True)
    class Group(AssertionBase):
        checks: dict[str, tuple[FromAutoevals, ...]]
        judged: bool

    group = Group({"checks": (adapter(None),)}, judged=False)
    assert (
        group.identity == replace(group, checks={"checks": (adapter(True),)}).identity
    )
    assert group.identity != replace(group, judged=True).identity


@pytest.mark.parametrize("omit_unset", [False, True])
def test_an_adapter_can_redeclare_judged_and_inherit_its_identity_rule(
    omit_unset: bool,
) -> None:
    @dataclass(frozen=True)
    class JudgedByDefault(FromAutoevals):
        judged: bool | None = field(
            default=True, metadata={OMITTED_WHILE_NONE: omit_unset}
        )

    inner = JudgedByDefault(scorer=local_score, threshold=0.5, tolerance=0.1)
    for value in (None, False, True):
        other = replace(inner, judged=value)
        assert other.identity == inner.identity
        assert repeat(other).identity == repeat(inner).identity
        assert HoldsAdapter(other).identity == HoldsAdapter(inner).identity
        wire = declared_fields(other)
        if omit_unset and value is None:
            assert "judged" not in wire
        else:
            assert wire["judged"] is value


def test_a_nested_adapter_can_explicitly_keep_judged_in_its_identity() -> None:
    class DistinctAdapter(FromAutoevals):
        IDENTITY_EXCLUDED = FromAutoevals.IDENTITY_EXCLUDED - {"judged"}

    inner = DistinctAdapter(name="a", scorer=local_score, threshold=0.5, tolerance=0.1)
    assert (
        len({repeat(replace(inner, judged=v)).identity for v in (None, False, True)})
        == 3
    )
    assert repeat(adapter(True)).identity == repeat(adapter(False)).identity


def test_adapter_mapping_keys_keep_their_string_encoding() -> None:
    @dataclass(frozen=True)
    class Weighted(AssertionBase):
        weights: dict[FromAutoevals | str, int]

    unset, declared = adapter(None), adapter(True)
    weights = Weighted({unset: 1, declared: 2})
    assert weights.identity == Weighted({str(unset): 1, str(declared): 2}).identity
    assert weights.identity != Weighted({unset: 2, declared: 1}).identity


def test_a_mapping_adapter_supplies_its_own_fingerprint() -> None:
    class MappingAdapter(FromAutoevals, Mapping[str, object]):
        def __iter__(self) -> Iterator[str]:
            return iter(("grade_source",))

        def __len__(self) -> int:
            return 1

        def __getitem__(self, key: str) -> object:
            if key != "grade_source":
                raise KeyError(key)
            return self.judged

    class ConstantView(MappingAdapter):
        def __getitem__(self, key: str) -> object:
            return "declared elsewhere"

    for cls, pairs in ((MappingAdapter, False), (ConstantView, True)):
        first = cls(scorer=local_score, threshold=0.5, tolerance=0.1, judged=False)
        second = replace(first, judged=True)
        assert (HoldsAdapter(first).identity == HoldsAdapter(second).identity) is pairs
        before, after = repeat(first), repeat(second)
        for _ in range(2):
            ref, run, result = compared(before, after)
            assert (ref.config_hash == run.config_hash) is pairs
            assert result.unpaired == (0 if pairs else 1)
            before, after = repeat(before), repeat(after)


@pytest.mark.parametrize("redeclare_arguments", [False, True])
def test_tool_argument_literals_keep_the_value_the_verdict_matches(
    tmp_path: Path,
    redeclare_arguments: bool,
) -> None:
    from tests.test_journal import Counting, a_suite, killed, launch

    from digline.store import JournalRefusedError

    @dataclass(frozen=True)
    class LocalScorer:
        __call__ = staticmethod(local_score)

    @dataclass(frozen=True)
    class CustomMatcher(ToolCalledWith):
        arguments: Mapping[str, object]

    inner = replace(adapter(False), scorer=LocalScorer())
    cls = CustomMatcher if redeclare_arguments else ToolCalledWith
    original = cls(tool="register", arguments={"check": inner})
    changed = replace(original, arguments={"check": replace(inner, judged=True)})
    literal = {"check": canonical(inner)}
    equivalent = replace(original, arguments=literal)

    def report(case: Case) -> Response:
        return Response(
            output="ok",
            metadata={
                "tool_calls": [{"tool": "register", "arguments": json.dumps(literal)}]
            },
        )

    for before, after, same in (
        (original, changed, equivalent),
        (repeat(original), repeat(changed), repeat(equivalent)),
    ):
        assert before.identity == same.identity
        reference = execute(suite(before), report, created_at=REFERENCE_AT)
        run = execute(suite(after), report, created_at=RUN_AT)
        assert reference.results[0].verdicts[0].status == "pass"
        assert run.results[0].verdicts[0].status == "fail"
        result = headline(
            compare(run, reference),
            run,
            reference,
            locale="en",
            declared=suite(after).declared(),
        )
        assert result.unpaired == 1
        assert exit_code(result) == EXIT_UNJUDGED

    first = replace(a_suite(cases=2), assertions=[original])
    key = killed(tmp_path, first, Counting(die_at=2))
    with pytest.raises(JournalRefusedError, match="config_hash"):
        launch(
            tmp_path, replace(first, assertions=[changed]), Counting(), resume_key=key
        )


@pytest.mark.parametrize("wrapped", [False, True])
def test_resume_keeps_the_declaration_on_each_verdict(
    tmp_path: Path, wrapped: bool
) -> None:
    from tests.test_journal import LATER, Counting, a_suite, killed, launch

    from digline.host import measure

    def with_declaration(judged: bool | None) -> Suite:
        inner = adapter(judged)
        return replace(
            a_suite(cases=2), assertions=[repeat(inner) if wrapped else inner]
        )

    key = killed(tmp_path, with_declaration(None), Counting(die_at=2))
    after = with_declaration(True)
    second = Counting()
    store, prepared = launch(tmp_path, after, second, now=LATER, resume_key=key)
    resumed = measure(after, second, store=store, prepared=prepared, marker_root=None)
    assert second.calls == ["c2"]
    assert [(r.case_id, r.verdicts[0].judged) for r in resumed.run.results] == [
        ("c1", False),
        ("c2", True),
    ]
