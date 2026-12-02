"""An expectation per case: `Case.expect`, and the checks that read it by name.

A suite of hand-written cases expects something different of each: this
answer must contain one phrase, that one must not contain another. A check
holds for every case it is asked, so the value comes from the case, by the
name of a key the check declares, and a case that declares no value for it is
not asked it (ADR 0069 §2). Found on a hand-written multi-turn agent in
Python with a suite of its own.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import replace
from typing import cast

import pytest

from digline.core import (
    Affix,
    AssertionDelta,
    CheckDifference,
    Contains,
    Disclosure,
    EvaluatorInputs,
    JudgeReply,
    LlmRubric,
    NotContains,
    PassRate,
    Precision,
    Repeated,
    Run,
    Verdict,
    compare,
    diff,
    project,
    redact,
    run_to_json,
)
from digline.core.refused import RefusedError
from digline.report import headline
from digline.report.diff import detail, sentence
from digline.report.render import check_line
from digline.run import Case, Response, Suite, execute
from digline.run.suite import (
    Calibration,
    ReviewedAnswer,
    checks_asked,
    idle_checks,
    planned_calls,
)
from digline.wire import compare_json, diff_json, run_document
from test_projection import Table

CREATED = "2026-01-01T00:00:00+00:00"

#: A value nothing else in a run says, so finding it anywhere is the value
#: crossing.
SECRET = "Zanzibar-7731"


def judge(prompt: str) -> JudgeReply:
    """A stand-in judge: passes where the rubric section names the output."""
    return JudgeReply(score=1.0 if "Rubric:\npolite" in prompt else 0.0, reason="ok")


def echo(case: Case) -> Response:
    return Response(output=str(case.vars["say"]))


def suite(cases: list[Case], **kwargs: object) -> Suite:
    return Suite(
        tenant="acme",
        environment="test",
        name="agent",
        assertions=kwargs.pop("assertions", [Contains(needle_from="must")]),  # type: ignore[arg-type]
        cases=cases,
        **kwargs,  # type: ignore[arg-type]
    )


def verdicts(run: Run, case_id: str) -> dict[str, Verdict]:
    [result] = [r for r in run.results if r.case_id == case_id]
    return {v.score.name: v for v in result.verdicts}


# --- each case its own expectation -------------------------------------------


def test_two_cases_are_held_to_two_different_needles() -> None:
    """The same check, two cases, two needles: each passes on its own and
    would fail on the other's."""
    run = execute(
        suite(
            [
                Case(id="a", vars={"say": "an apple"}, expect={"must": "apple"}),
                Case(id="b", vars={"say": "an apple"}, expect={"must": "pear"}),
            ]
        ),
        echo,
        created_at=CREATED,
    )
    assert verdicts(run, "a")["contains"].status == "pass"
    assert verdicts(run, "b")["contains"].status == "fail"
    assert verdicts(run, "b")["contains"].reason == "'pear' not found in the output"


def test_not_contains_affix_and_rubric_read_the_case_too() -> None:
    expect = {"forbidden": "sorry", "opening": "Dear", "criterion": "polite"}
    inputs = EvaluatorInputs(output="Dear customer, sorry", expect=expect)
    assert NotContains(needle_from="forbidden")(inputs).status == "fail"
    assert Affix(affix_from="opening")(inputs).status == "pass"
    rubric = LlmRubric(
        rubric_from="criterion", judge=judge, threshold=0.5, tolerance=0.0
    )
    assert rubric(inputs).status == "pass"


def test_the_positional_rubric_is_unchanged() -> None:
    """`LlmRubric` has its own `__init__` so that `rubric` may be left out;
    the positional form written before it still builds the same check."""
    positional = LlmRubric("polite", judge, 0.7, 0.05)
    named = LlmRubric(rubric="polite", judge=judge, threshold=0.7, tolerance=0.05)
    assert positional.identity == named.identity
    assert positional.threshold == 0.7
    with pytest.raises(TypeError, match="judge"):
        LlmRubric(rubric="polite", threshold=0.7, tolerance=0.05)  # type: ignore[call-overload]


@pytest.mark.parametrize(
    "build",
    [
        lambda: Contains(),
        lambda: Contains(needle="a", needle_from="must"),
        lambda: NotContains(),
        lambda: Affix(affix="a", affix_from="opening"),
        lambda: LlmRubric(judge=judge, threshold=0.5, tolerance=0.0),  # type: ignore[call-overload]
    ],
)
def test_exactly_one_of_the_text_and_the_key(build: object) -> None:
    with pytest.raises(RefusedError, match="exactly one"):
        build()  # type: ignore[operator]


def test_called_on_its_own_without_the_value_is_an_error_never_a_pass() -> None:
    verdict = Contains(needle_from="must")(EvaluatorInputs(output="anything"))
    assert verdict.status == "error"
    assert "expect.must" in verdict.reason


# --- a case with no value is not asked ----------------------------------------


def _mixed() -> Suite:
    return suite(
        [
            Case(id="a", vars={"say": "an apple"}, expect={"must": "apple"}),
            Case(id="b", vars={"say": "a pear"}),
            Case(id="c", vars={"say": "a plum"}),
        ],
        assertions=[Contains(needle_from="must"), Contains(needle="a", name="any")],
    )


def test_a_case_with_no_value_is_not_asked_the_check() -> None:
    declared = _mixed()
    contains = declared.assertions[0].identity
    assert contains in checks_asked(declared, declared.cases[0])
    assert contains not in checks_asked(declared, declared.cases[1])
    run = execute(declared, echo, created_at=CREATED)
    assert set(verdicts(run, "b")) == {"any"}
    assert set(verdicts(run, "a")) == {"contains", "any"}
    assert idle_checks(declared) == ()


def test_a_target_that_raises_errors_only_what_the_case_is_asked() -> None:
    def raises(case: Case) -> Response:
        raise TimeoutError("no answer")

    run = execute(_mixed(), raises, created_at=CREATED)
    assert set(verdicts(run, "b")) == {"any"}
    assert run.results[1].verdicts[0].status == "error"


def test_the_plan_says_how_many_cases_are_not_asked() -> None:
    plan = planned_calls(_mixed())
    assert plan.unasked == (("contains", "must", 2),)
    assert plan.sentence().endswith(
        "; contains is not asked of 2 cases, which declare no expect.must"
    )


def test_a_check_no_case_declares_a_value_for_is_idle() -> None:
    declared = suite([Case(id="b", vars={"say": "a pear"})])
    assert idle_checks(declared) == ("contains",)


def _counted(run_assertion: object, *, labelled: bool) -> Verdict:
    label = {"label": "positive"} if labelled else {}
    run = execute(
        suite(
            [
                Case(
                    id="a",
                    vars={"say": "an apple"},
                    expect={"must": "apple"},
                    **label,  # type: ignore[arg-type]
                ),
                Case(id="b", vars={"say": "a pear"}, **label),  # type: ignore[arg-type]
                Case(id="c", vars={"say": "a plum"}, **label),  # type: ignore[arg-type]
                Case(id="s", vars={"say": "x"}, suspended="t-1", **label),  # type: ignore[arg-type]
            ],
            run_assertions=[run_assertion],
        ),
        echo,
        created_at=CREATED,
    )
    [verdict] = run.aggregate
    return verdict


def test_a_pass_rate_counts_them_as_not_asked_never_as_suspended() -> None:
    verdict = _counted(
        PassRate(over="contains", threshold=0.5, tolerance=0.0), labelled=False
    )
    assert verdict.score.metadata["not_asked_excluded"] == 2
    assert verdict.score.metadata["suspended_excluded"] == 1
    assert verdict.reason == (
        "pass_rate 1.000000 = 1/1 (1 counted, 1 suspended, 2 not asked)"
    )


def test_precision_counts_them_as_not_asked_never_as_suspended() -> None:
    verdict = _counted(
        Precision(over="contains", threshold=0.5, tolerance=0.0), labelled=True
    )
    assert verdict.score.metadata["not_asked_excluded"] == 2
    assert verdict.score.metadata["suspended_excluded"] == 1
    assert "1 suspended" in verdict.reason
    assert verdict.reason.endswith(", 2 not asked)")


def test_not_asked_is_silent_at_zero() -> None:
    run = execute(
        suite(
            [Case(id="a", vars={"say": "an apple"}, expect={"must": "apple"})],
            run_assertions=[PassRate(over="contains", threshold=0.5, tolerance=0.0)],
        ),
        echo,
        created_at=CREATED,
    )
    [verdict] = run.aggregate
    assert "not_asked_excluded" not in verdict.score.metadata
    assert "not asked" not in verdict.reason


def test_the_report_names_them_in_both_locales() -> None:
    from digline.core import denominator
    from digline.report.render import denominator_sentence

    verdict = _counted(
        PassRate(over="contains", threshold=0.5, tolerance=0.0), labelled=False
    )
    counted = denominator(verdict)
    assert counted is not None
    assert "2 cases not asked this check" in denominator_sentence(
        counted, locale="en", whole=False
    )
    assert "2 casi a cui il controllo non è posto" in denominator_sentence(
        counted, locale="it", whole=False
    )


# --- calibration and reviewed answers without the key are refused ------------


def _rubric() -> LlmRubric:
    return LlmRubric(rubric_from="criterion", judge=judge, threshold=0.5, tolerance=0.0)


def test_a_calibration_case_without_the_key_is_refused_by_name() -> None:
    with pytest.raises(RefusedError, match="cal-1.*expect.criterion"):
        suite(
            [
                Case(
                    id="cal-1",
                    calibration=Calibration(
                        output="hello",
                        check="llm_rubric",
                        low=0.2,
                        high=0.8,
                        input="hi",
                    ),
                )
            ],
            assertions=[_rubric()],
            samples=2,
            min_agreement="2/2",
        )


def test_a_reviewed_answer_without_the_key_is_refused_by_name() -> None:
    with pytest.raises(RefusedError, match="rev-1.*expect.criterion"):
        suite(
            [
                Case(
                    id="rev-1",
                    reviewed_answer=ReviewedAnswer(
                        output="hello", good=True, check="llm_rubric", input="hi"
                    ),
                )
            ],
            assertions=[_rubric()],
            samples=2,
            min_agreement="2/2",
        )


def test_with_the_key_both_are_accepted() -> None:
    declared = suite(
        [
            Case(
                id="cal-1",
                expect={"criterion": "polite"},
                calibration=Calibration(
                    output="hello", check="llm_rubric", low=0.2, high=0.8, input="hi"
                ),
            )
        ],
        assertions=[_rubric()],
        samples=2,
        min_agreement="2/2",
    )
    assert checks_asked(declared, declared.cases[0])


# --- the identity: unmoved without the key, moved with it ---------------------


def test_without_the_key_no_identity_moves() -> None:
    """Pinned in `test_check_kind.py` before the field existed, and repeated
    here beside the rule that keeps them: `needle_from` left at `None` is not
    in the identity, at the top or inside `Repeated`."""
    plain = Contains(needle="Northwind")
    assert plain.identity == "88a931f8f1842070"
    assert Repeated(inner=plain, samples=3, min_agreement="2/3").identity == (
        "cabbf7b8bcbc2d95"
    )


def test_the_key_moves_the_identity_and_the_config_hash() -> None:
    must = Contains(needle_from="must")
    other = Contains(needle_from="should")
    assert len({must.identity, other.identity, Contains(needle="must").identity}) == 3
    cases = [Case(id="a", vars={"say": "x"}, expect={"must": "x", "should": "x"})]
    assert (
        suite(cases, assertions=[must]).config_hash()
        != suite(cases, assertions=[other]).config_hash()
    )


def test_the_values_enter_neither() -> None:
    """The value is the case's data: changing it moves no identity and no
    `config_hash`, as no case does (ADR 0065 §2)."""
    one = suite([Case(id="a", vars={"say": "x"}, expect={"must": "x"})])
    two = suite([Case(id="a", vars={"say": "x"}, expect={"must": "y"})])
    assert one.config_hash() == two.config_hash()
    assert one.cases_digest() != two.cases_digest()


def test_a_case_without_expect_digests_as_before() -> None:
    """`cases_digest` is a journal field, and a case that declares no `expect`
    keeps the digest it had before the field existed: computed at `2128a31d`,
    the parent of this change."""
    assert suite([Case(id="a", vars={"say": "x"})]).cases_digest() == (
        "246b22f66512efcf"
    )


# --- the digest ----------------------------------------------------------------


def _digest(value: str) -> object:
    verdict = Contains(needle_from="must")(
        EvaluatorInputs(output="whatever", expect={"must": value})
    )
    return verdict.score.metadata["expect_digest"]


def test_the_digest_moves_with_the_value_and_only_with_it() -> None:
    assert _digest("apple") == _digest("apple")
    assert _digest("apple") != _digest("pear")
    # A check that reads no key records none.
    assert (
        "expect_digest"
        not in Contains(needle="a")(EvaluatorInputs(output="a")).score.metadata
    )


# --- the value does not cross ----------------------------------------------------


def _secret_run() -> Run:
    return execute(
        suite([Case(id="a", vars={"say": f"x {SECRET}"}, expect={"must": SECRET})]),
        echo,
        created_at=CREATED,
    )


def test_neither_the_value_nor_its_digest_crosses_a_redaction_or_a_projection() -> None:
    run = _secret_run()
    full = verdicts(run, "a")["contains"]
    digest = full.score.metadata["expect_digest"]
    assert isinstance(digest, str)
    for crossing in (
        run_to_json(redact(run), redacted=True),
        run_to_json(project(replace(run, promoted_at=CREATED), Table())),
        json.dumps(run_document(run, Disclosure())),
    ):
        assert SECRET not in crossing
        assert digest not in crossing
        assert "expect_digest" not in crossing


# --- what a case may declare -----------------------------------------------------


@pytest.mark.parametrize(
    ("expect", "said"),
    [
        ({}, "empty expect"),
        ({"must": ""}, "expect.must as empty text"),
        ({"": "x"}, "the key ''"),
    ],
)
def test_an_empty_expect_is_refused(expect: dict[str, str], said: str) -> None:
    with pytest.raises(RefusedError, match=said):
        Case(id="a", expect=expect)


def test_expect_reaches_the_checks_and_not_the_target() -> None:
    """Outside `vars`: a target that renders or sends `vars` never sees it."""
    seen: list[object] = []

    def target(case: Case) -> Response:
        seen.append(dict(case.vars))
        return Response(output="an apple")

    execute(
        suite([Case(id="a", vars={"say": "q"}, expect={"must": "apple"})]),
        target,
        created_at=CREATED,
    )
    assert seen == [{"say": "q"}]


# --- the case's expectation changed: compare and diff ---------------------------


def _expecting(must_a: str) -> Run:
    """One suite, three cases: `a`'s needle is the argument, `b`'s stays, and
    `c` declares none. Each passes on both sides, so nothing else moves."""
    return execute(
        suite(
            [
                Case(id="a", vars={"say": "apple pear"}, expect={"must": must_a}),
                Case(id="b", vars={"say": "apple pear"}, expect={"must": "apple"}),
                Case(id="c", vars={"say": "apple pear"}),
            ]
        ),
        echo,
        created_at=CREATED,
    )


def _rows(rows: Sequence[AssertionDelta] | Sequence[CheckDifference]) -> set[str]:
    return {r.case_id for r in rows if r.expectation_changed}


def test_compare_says_which_case_s_expectation_changed() -> None:
    """`a` was held to `apple` and is held to `pear`: the same check, both
    green, and the comparison says the expectation moved, on the row and in
    the sentence. `b` did not move and `c` was asked nothing. (ADR 0069 §2)"""
    before, after = _expecting("apple"), _expecting("pear")
    comparison = compare(after, before)
    assert _rows(comparison.deltas) == {"a"}
    assert {d.outcome for d in comparison.deltas} == {"unchanged"}
    head = headline(comparison, after, before, locale="en", declared=None)
    assert head.expectations_changed == 1
    assert (
        "The case's expectation changed since the reference for 1 check: "
        "a · contains." in head.sentence
    )
    [moved] = comparison.expectations_changed
    assert check_line(moved, locale="en").endswith(" The case's expectation changed.")
    assert check_line(moved, locale="it").endswith(" L'attesa del caso è cambiata.")
    italian = headline(comparison, after, before, locale="it", declared=None)
    assert "L'attesa del caso è cambiata rispetto al riferimento" in italian.sentence


def test_compare_is_silent_where_no_expectation_moved() -> None:
    run = _expecting("apple")
    comparison = compare(run, _expecting("apple"))
    assert not comparison.expectations_changed
    head = headline(comparison, run, run, locale="en", declared=None)
    assert "expectation" not in head.sentence


def test_compare_json_carries_the_fact_and_never_the_value() -> None:
    before = execute(
        suite([Case(id="a", vars={"say": f"x {SECRET}"}, expect={"must": "x"})]),
        echo,
        created_at=CREATED,
    )
    after = _secret_run()
    comparison = compare(after, before)
    head = headline(comparison, after, before, locale="en", declared=None)
    document = compare_json(comparison, head, baseline=before, full=True)
    assert document["expectations_changed"] == 1
    assert document["expectations_unread"] is False
    [row] = cast("list[dict[str, object]]", document["deltas"])
    assert row["expectation_changed"] is True
    text = json.dumps(document)
    assert SECRET not in text
    assert "expect_digest" not in text


def test_a_redacted_reference_says_it_cannot_tell() -> None:
    """A projected or redacted reference carries no digest, so the comparison
    cannot say whether an expectation moved, and says that, rather than read
    as *nothing moved*. (ADR 0069 §2, point 2)"""
    before, after = redact(_expecting("apple")), _expecting("pear")
    comparison = compare(after, before)
    assert not comparison.expectations_changed
    assert comparison.expectations_unread
    head = headline(comparison, after, before, locale="en", declared=None)
    assert head.expectations_unread
    assert (
        "Whether a case's expectation changed since the reference cannot be read"
        in head.sentence
    )


def test_a_redacted_side_that_read_nothing_says_nothing() -> None:
    plain = execute(
        suite([Case(id="a", vars={"say": "apple"})], assertions=[Contains("apple")]),
        echo,
        created_at=CREATED,
    )
    assert not compare(plain, redact(plain)).expectations_unread


def test_diff_says_it_too_and_symmetrically() -> None:
    left, right = _expecting("apple"), _expecting("pear")
    difference = diff(left, right)
    assert _rows(difference.checks) == {"a"}
    assert _rows(diff(right, left).checks) == {"a"}
    labels = ("left", "right")
    said = sentence(difference, locale="en", labels=labels)
    assert (
        "The case's expectation changed between the two runs for 1 check: "
        "a · contains." in said
    )
    [moved] = difference.expectations_changed
    assert detail(moved, locale="en", labels=labels).endswith(
        " The case's expectation changed between the two runs."
    )
    document = diff_json(
        difference,
        left,
        right,
        keys=("l", "r"),
        labels=labels,
        sentence=said,
        full=True,
    )
    assert document["expectations_changed"] == 1
    rows = cast("list[dict[str, object]]", document["checks"])
    assert {r["case_id"] for r in rows if r["expectation_changed"]} == {"a"}
    assert diff(left, redact(right)).expectations_unread
