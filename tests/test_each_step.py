"""`EachStep`: a rule held at each step it applies to, against a state
computed from the steps before it. (ADR 0091)

The case is a refund that needs an authorisation, and an authorisation that
expires. No model is called anywhere.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any, cast

import pytest

from digline.core import (
    Contains,
    EachStep,
    EvaluatorInputs,
    LlmRubric,
    RefusedError,
    Run,
    Step,
    Verdict,
    check_type,
    compare,
    contradicted,
    redact,
    run_to_json,
)
from digline.core.compare import stopped_applying
from digline.core.run import RecordedStep, record_steps
from digline.core.types import JudgeReply
from digline.report import headline
from digline.report.render import check_line
from digline.run import Case, Response, Suite, execute
from digline.run.replay import ReplayError, rejudge
from digline.run.suite import ReviewedAnswer
from digline.wire.compare import compare_json

CREATED = "2026-12-18T00:00:00.000000Z"
LATER = "2026-12-18T00:00:01.000000Z"


def authorised(before: Sequence[Step]) -> bool:
    """The last thing said of the authorisation, before this step."""
    state = False
    for step in before:
        if step.tool in ("ask", "check"):
            state = step.result == "granted"
    return state


def refunds(step: Step, state: object) -> bool:
    return step.tool == "refund"


def holds(step: Step, state: bool) -> bool:
    return state


RULE = EachStep("authorised_refund", authorised, refunds, holds)
MUST = EachStep("authorised_refund", authorised, refunds, holds, must_apply=True)


def call(tool: str | None, result: object = None, **arguments: object) -> Any:
    return {"actor": "tool", "tool": tool, "result": result, "arguments": arguments}


def path(*made: Any) -> list[dict[str, object]]:
    return [{"index": at, **step} for at, step in enumerate(made)]


KEPT = path(call("ask", "granted"), call("refund"))
EXPIRED = path(call("ask", "granted"), call("check", "expired"), call("refund"))
RENEWED = path(
    call("ask", "granted"),
    call("check", "expired"),
    call("ask", "granted"),
    call("refund"),
)
QUESTION = path(call("lookup"), {"actor": "model", "finish": "stop"})


def judged(check: EachStep[Any], steps: object) -> Verdict:
    return check(EvaluatorInputs(output="o", metadata={"response": {"steps": steps}}))


# -- the rule ------------------------------------------------------------------ #


def test_a_rule_that_applied_and_held_passes_and_counts() -> None:
    verdict = judged(RULE, KEPT)
    assert verdict.status == "pass"
    assert verdict.score.metadata == {"steps_checked": 1, "steps_not_applicable": 1}


def test_a_broken_rule_fails_and_names_the_first_step() -> None:
    twice = path(call("refund"), call("ask", "granted"), call("refund"), call("ask"))
    broken = judged(RULE, [*twice, {"index": 4, **call("refund")}])
    assert broken.status == "fail"
    assert broken.score.metadata == {
        "steps_checked": 3,
        "steps_not_applicable": 2,
        "first_failed_step": 0,
    }
    assert broken.reason == (
        "2 of the 3 step(s) the rule applies to broke it, the first at step 0, "
        "a call to 'refund'"
    )


def test_the_state_changes_within_the_episode() -> None:
    """One call, the same arguments, and the verdict turns on what came
    before it: granted, then expired, then granted again."""
    expired = judged(RULE, EXPIRED)
    assert (expired.status, expired.score.metadata["first_failed_step"]) == ("fail", 2)
    assert judged(RULE, RENEWED).status == "pass"


def test_the_state_is_computed_from_the_steps_before_and_not_the_step() -> None:
    """A refund that itself returns `granted` authorises nothing before it."""
    seen: list[tuple[int, int]] = []

    def state(before: Sequence[Step]) -> int:
        return len(before)

    def note(step: Step, count: int) -> bool:
        seen.append((step.index, count))
        return True

    EachStep("n", state, note, lambda s, n: True)(
        EvaluatorInputs(output="o", metadata={"response": {"steps": RENEWED}})
    )
    assert seen == [(0, 0), (1, 1), (2, 2), (3, 3)]


def test_a_rule_that_applied_to_no_step_passes_and_says_zero() -> None:
    verdict = judged(RULE, QUESTION)
    assert verdict.status == "pass"
    assert verdict.score.metadata == {"steps_checked": 0, "steps_not_applicable": 2}
    assert verdict.reason == (
        "the rule applied to none of the 2 step(s): nothing was checked"
    )


def test_must_apply_fails_the_same_case_and_no_other() -> None:
    verdict = judged(MUST, QUESTION)
    assert verdict.status == "fail"
    assert verdict.score.metadata == {"steps_checked": 0, "steps_not_applicable": 2}
    assert "must_apply" in verdict.reason
    assert judged(MUST, KEPT).status == "pass"
    assert judged(MUST, []).status == "fail"


# -- what cannot be judged ------------------------------------------------------- #


def test_no_steps_is_an_error_naming_the_key() -> None:
    verdict = judged(RULE, None)
    assert verdict.status == "error"
    assert "it reads the steps under `steps`" in verdict.reason


def forgot(step: Step, state: bool) -> bool:
    return cast(bool, None)


@pytest.mark.parametrize(
    ("check", "named"),
    [
        (EachStep("r", authorised, forgot, holds), "`when`"),
        (EachStep("r", authorised, refunds, forgot), "`rule`"),
    ],
    ids=["when", "rule"],
)
def test_a_function_that_forgot_its_return_is_an_error_and_never_a_pass(
    check: EachStep[bool], named: str
) -> None:
    verdict = judged(check, KEPT)
    assert verdict.status == "error"
    assert named in verdict.reason and "NoneType" in verdict.reason


def test_an_unnamed_call_errors_unless_the_rule_was_broken_before_it() -> None:
    assert judged(RULE, path(call("ask", "granted"), call(None))).status == "error"
    broken = judged(RULE, path(call("refund"), call(None), call("refund")))
    assert broken.status == "fail"
    assert broken.score.metadata["steps_checked"] == 1


def test_steps_the_run_document_would_refuse_are_an_error() -> None:
    """The check judges what a run records, so what a run cannot record it
    does not judge."""
    verdict = judged(RULE, [call("refund")])
    assert verdict.status == "error"
    assert "index" in verdict.reason


@pytest.mark.parametrize(
    "build",
    [
        lambda: EachStep("", authorised, refunds, holds),
        lambda: EachStep("r", cast(Any, None), refunds, holds),
        lambda: EachStep("r", authorised, cast(Any, "refund"), holds),
        lambda: EachStep("r", authorised, refunds, cast(Any, True)),
        lambda: EachStep("r", authorised, refunds, holds, must_apply=cast(Any, 1)),
    ],
    ids=["name", "state", "when", "rule", "must_apply"],
)
def test_it_refuses_to_be_built_wrong(build: Callable[[], object]) -> None:
    with pytest.raises(RefusedError):
        build()


def test_the_name_tells_two_rules_apart_and_the_function_does_not() -> None:
    """The limit ADR 0091 §1 states: an identity reads no function."""
    other = EachStep("authorised_refund", authorised, refunds, refunds)
    assert other.identity == RULE.identity
    assert EachStep("another", authorised, refunds, holds).identity != RULE.identity
    assert MUST.identity != RULE.identity


# -- a run, its samples and its re-judge ------------------------------------------- #


def suite(*checks: Any, samples: int = 1, cases: Sequence[Case] = ()) -> Suite:
    return Suite(
        tenant="acme",
        environment="test",
        name="refunds",
        assertions=list(checks),
        cases=list(cases) or [Case(id="refund")],
        samples=samples,
        min_agreement=None if samples == 1 else f"1/{samples}",
        record_responses=True,
    )


def running(*paths: object, check: EachStep[Any] = RULE) -> Run:
    answers = iter(paths)

    def target(case: Case) -> Response:
        return Response(output="done", metadata={"steps": next(answers)})

    return execute(suite(check, samples=len(paths)), target, created_at=CREATED)


def only(run: Run) -> Verdict:
    [verdict] = run.results[0].verdicts
    return verdict


def small(step: Step, limit: dict[str, object] | None) -> bool:
    """Reads the arguments as a mapping and the state a result carried."""
    assert step.arguments is not None and limit is not None
    return cast(float, step.arguments["eur"]) <= cast(float, limit["limit"])


def limit_said(before: Sequence[Step]) -> dict[str, object] | None:
    said = [step.result for step in before if step.tool == "ask" and step.result]
    return json.loads(said[-1]) if said else None


@pytest.mark.parametrize(("eur", "status"), [(80, "pass"), (120, "fail")])
def test_a_rejudge_computes_the_state_again_and_gives_the_same_verdict(
    eur: int, status: str
) -> None:
    """The arguments are a mapping in the live step and JSON text in the
    recorded one; the state is in no document. Both readings agree."""
    check = EachStep("under_the_limit", limit_said, refunds, small)
    steps = path(call("ask", '{"limit": 100}'), call("refund", eur=eur))
    live = running(steps, check=check)
    again = rejudge(suite(check), live, key="src", created_at=LATER)
    assert only(live).status == status
    assert only(again).status == status
    assert only(again).score == only(live).score
    assert only(again).reason == only(live).reason


def test_a_result_that_is_not_text_reads_the_same_live_and_rejudged() -> None:
    seen: list[str | None] = []

    def note(step: Step, state: bool) -> bool:
        seen.append(step.result)
        return False

    check = EachStep("n", authorised, note, holds)
    live = running(path(call("ask", {"a": 1})), check=check)
    rejudge(suite(check), live, key="src", created_at=LATER)
    assert seen == ["{'a': 1}"] * 2


def test_a_rejudge_over_a_run_with_no_steps_is_refused_by_name() -> None:
    source = execute(
        suite(Contains(needle="done")),
        lambda case: Response(output="done", metadata={"tools": ["refund"]}),
        created_at=CREATED,
    )
    with pytest.raises(ReplayError, match="'authorised_refund', which reads them"):
        rejudge(suite(RULE), source, key="src", created_at=LATER)


def test_the_first_failed_step_is_never_the_mean_of_two_positions() -> None:
    """Steps 2 and 0 do not average to step 1, which kept the rule."""
    folded = only(running(EXPIRED, path(call("refund"))))
    assert "first_failed_step" not in folded.score.metadata
    assert folded.score.metadata["steps_checked"] == 1
    same = only(running(EXPIRED, EXPIRED))
    assert same.score.metadata["first_failed_step"] == 2


def test_each_sample_says_what_it_found() -> None:
    folded = only(running(EXPIRED, KEPT))
    assert "1 sample: 1 of the 1 step(s)" in folded.reason
    # Passed in every sample, on a different number of steps: a fold that is
    # not asked to keep them would say the mean and nothing else.
    both = only(running(KEPT, RENEWED))
    assert both.status == "pass"
    assert "1 sample: the 1 step(s) the rule applies to kept it, of 2" in both.reason
    assert both.reason.count("1 sample: ") == 2


def test_the_verdict_records_no_type_until_the_schema_moves() -> None:
    """A reader of schema 26 refuses a run holding a word it does not know.
    (ADR 0091 §6)"""
    assert check_type(RULE) is None
    assert '"check_type"' not in run_to_json(running(KEPT))


# -- the comparison ------------------------------------------------------------------ #


def compared(now: Run, before: Run) -> tuple[Any, Any]:
    comparison = compare(now, before)
    return comparison, headline(comparison, now, before, locale="en", declared=None)


def test_a_rule_that_stopped_applying_is_said_and_stays_unchanged() -> None:
    now, before = running(QUESTION), running(KEPT)
    comparison, head = compared(now, before)
    [delta] = comparison.deltas
    assert (delta.outcome, delta.stopped_applying) == ("unchanged", True)
    assert not head.worse and not head.unjudged
    assert (
        "The rule of 1 check applied to a step in the reference and to none in "
        "this run: refund · authorised_refund. It checked nothing here."
    ) in head.sentence
    assert check_line(delta, locale="en").endswith(
        " Its rule applied to no step in this run."
    )
    italian = headline(comparison, now, before, locale="it", declared=None)
    assert "La regola di 1 controllo si applicava" in italian.sentence
    document = compare_json(comparison, head, baseline=before, full=True)
    assert document["rules_stopped_applying"] == 1
    [row] = cast("list[dict[str, object]]", document["deltas"])
    assert row["stopped_applying"] is True


@pytest.mark.parametrize(
    ("now", "before"),
    [(KEPT, KEPT), (QUESTION, QUESTION), (KEPT, QUESTION)],
    ids=["applied on both", "on neither", "started applying"],
)
def test_nothing_is_said_where_the_rule_did_not_stop(now: Any, before: Any) -> None:
    comparison, head = compared(running(now), running(before))
    assert not comparison.rules_stopped_applying
    assert "rule" not in head.sentence


def test_under_must_apply_the_same_move_is_a_regression() -> None:
    comparison, head = compared(
        running(QUESTION, check=MUST), running(KEPT, check=MUST)
    )
    [delta] = comparison.deltas
    assert (delta.outcome, delta.stopped_applying) == ("regressed", True)
    assert head.worse


def test_one_sample_that_still_applies_it_is_still_applying() -> None:
    comparison = compare(running(QUESTION, KEPT), running(KEPT, KEPT))
    assert not comparison.rules_stopped_applying
    assert (
        compare(running(QUESTION, QUESTION), running(KEPT, KEPT))
        .deltas[0]
        .stopped_applying
    )


def test_a_redacted_side_still_says_it_and_holds_no_text() -> None:
    crossed = redact(running(KEPT))
    assert compare(running(QUESTION), crossed).rules_stopped_applying
    assert only(crossed).score.metadata == {
        "steps_checked": 1,
        "steps_not_applicable": 1,
    }


def test_a_suites_own_key_of_the_same_name_is_not_read() -> None:
    now, before = only(running(QUESTION)), only(running(KEPT))
    assert stopped_applying(now, before)
    assert not stopped_applying(now, replace(before, origin="foreign"))
    assert not stopped_applying(replace(now, origin=None), before)


# -- a reviewed answer ------------------------------------------------------------- #


def recorded(steps: list[dict[str, object]]) -> tuple[RecordedStep, ...]:
    found = record_steps({"steps": steps})
    assert found is not None
    return found


def test_a_reviewed_answer_with_steps_is_asked_it() -> None:
    """A person said yes to a turn that broke the rule: a contradiction."""

    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=1.0, reason="fine")

    rubric = LlmRubric(rubric="polite", judge=judge, threshold=0.5, tolerance=0.1)
    answer = ReviewedAnswer(
        output="done",
        check="llm_rubric",
        good=True,
        input="q",
        steps=recorded(EXPIRED),
    )
    declared = suite(
        RULE, rubric, samples=2, cases=[Case(id="turn", reviewed_answer=answer)]
    )
    run = execute(declared, lambda case: Response(output="unused"), created_at=CREATED)
    [found] = contradicted(run)
    assert (found.check, found.on_the_steps) == ("authorised_refund", True)
