"""`not_applicable`, the third outcome, from the verdict to the exit code.
(ADR 0092)

One check here is scripted: it says whatever word the target answered, so each
test states the two runs it needs and nothing else moves. `EachStep`, the
check the outcome was made for, has its own file, and the runs written before
it are in `tests/test_schema_train_27.py`.
"""

from __future__ import annotations

import itertools
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, cast, get_args

import pytest
from tests._helpers import cli

from digline.core import (
    F1,
    TEXT_ONLY,
    Accuracy,
    AssertionBase,
    Declared,
    EvaluatorInputs,
    JudgeReply,
    LlmRubric,
    Outcome,
    OutputKind,
    PassRate,
    Precision,
    Recall,
    Run,
    Score,
    Status,
    Verdict,
    compare,
    contradicted,
    diff,
    nothing_judged,
    redact,
    reviewed_agreement,
    run_from_json,
    run_to_json,
)
from digline.core.sampling import Repeated, combine_samples
from digline.report import Locale, headline, pages
from digline.report import diff as diff_report
from digline.report.explain import explain_text, facts, judge_words
from digline.report.render import (
    check_line,
    render_html,
    render_run_html,
    unfailed_lines,
)
from digline.run import Case, Response, ReviewedAnswer, Suite, execute
from digline.wire import exit_code, run_exit_code
from digline.wire.compare import compare_json
from digline.wire.explain import explain_json

BOTH: tuple[Locale, ...] = ("en", "it")

CREATED = "2026-12-19T00:00:00.000000Z"
LATER = "2026-12-19T00:00:01.000000Z"

WORDS: tuple[Status, ...] = get_args(Status.__value__)


@dataclass(frozen=True, slots=True)
class Scripted(AssertionBase):
    """Says the word it is given: the last one in the text, so a sample's
    answer can carry more than it needs."""

    name: str = "scripted"
    threshold: float = 1.0
    tolerance: float | None = None
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        word = inputs.output
        if word == "error":
            return self._error("asked to err")
        if word == "not_applicable":
            return self._not_applicable("nothing here for this rule")
        return self._binary(word == "pass", f"asked to {word}")


def suite(
    cases: Sequence[Case],
    *,
    samples: int = 1,
    aggregates: Sequence[Any] = (),
    checks: Sequence[Any] = (),
) -> Suite:
    return Suite(
        tenant="acme",
        environment="test",
        name="words",
        assertions=[Scripted(), *checks],
        run_assertions=list(aggregates),
        cases=list(cases),
        samples=samples,
        min_agreement=None if samples == 1 else f"1/{samples}",
    )


def running(
    said: Mapping[str, str | Sequence[str]],
    *,
    aggregates: Sequence[Any] = (),
    labels: Mapping[str, Any] | None = None,
    created_at: str = CREATED,
) -> Run:
    """A run whose case `id` answered `said[id]`, one word per sample."""
    words = {k: [v] if isinstance(v, str) else list(v) for k, v in said.items()}
    [samples] = {len(v) for v in words.values()}
    left = {k: iter(v) for k, v in words.items()}
    cases = [Case(id=k, label=(labels or {}).get(k)) for k in said]
    return execute(
        suite(cases, samples=samples, aggregates=aggregates),
        lambda case: Response(output=next(left[case.id])),
        created_at=created_at,
    )


def only(run: Run, case_id: str = "c") -> Verdict:
    [found] = [case for case in run.results if case.case_id == case_id]
    return found.verdicts[0]


def coded(now: Run, before: Run) -> tuple[Any, Any, int]:
    comparison = compare(now, before)
    head = headline(comparison, now, before, locale="en", declared=None)
    return comparison, head, exit_code(head)


# -- the word


@pytest.mark.parametrize("score", [0.0, 1.0])
def test_the_word_with_a_score_is_refused(score: float) -> None:
    with pytest.raises(ValueError, match="must not carry a score"):
        Verdict(
            score=Score(name="x", score=score),
            threshold=0.5,
            status="not_applicable",
            reason="r",
            assertion_id="i",
        )


def test_the_word_with_samples_is_refused() -> None:
    """They are scores: an interval over a rule nobody reached."""
    with pytest.raises(ValueError, match="must not carry a score"):
        Verdict(
            score=Score(
                name="x",
                score=None,
                samples=(1.0, 1.0),
                sample_min=1.0,
                sample_max=1.0,
            ),
            threshold=0.5,
            status="not_applicable",
            reason="r",
            assertion_id="i",
        )


def test_the_word_without_a_reason_is_refused() -> None:
    with pytest.raises(ValueError, match="reason"):
        Verdict(
            score=Score(name="x", score=None),
            threshold=0.5,
            status="not_applicable",
            reason="",
            assertion_id="i",
        )


@pytest.mark.parametrize("status", ["pass", "fail"])
def test_a_missing_score_is_still_no_pass_and_no_fail(status: Status) -> None:
    with pytest.raises(ValueError, match="never 'pass' or 'fail'"):
        Verdict(
            score=Score(name="x", score=None),
            threshold=0.5,
            status=status,
            reason="r",
            assertion_id="i",
        )


def test_a_check_of_a_suites_own_says_it_and_the_document_keeps_it() -> None:
    run = running({"c": "not_applicable", "other": "pass"})
    verdict = only(run)
    assert (verdict.status, verdict.score.score) == ("not_applicable", None)
    assert verdict.reason == "nothing here for this rule"
    assert not verdict.passed
    again = run_from_json(run_to_json(run))
    assert again == run
    # A redacted run keeps the word, which is digline's, and not the reason.
    crossed = only(redact(run))
    assert crossed.status == "not_applicable"
    assert "nothing here" not in run_to_json(redact(run))


# -- the aggregates

SIX = {
    "a": "pass",
    "b": "pass",
    "c": "fail",
    "d": "pass",
    "e": "not_applicable",
    "f": "not_applicable",
}
LABELS = {
    "a": "positive",
    "b": "negative",
    "c": "positive",
    "d": "positive",
    "e": "positive",
    "f": "negative",
}


def every() -> list[Any]:
    return [
        cls(over="scripted", threshold=0.1, tolerance=0.0)
        for cls in (Precision, Recall, Accuracy, F1, PassRate)
    ]


def test_each_aggregate_equals_the_one_over_a_suite_without_those_cases() -> None:
    whole = running(SIX, aggregates=every(), labels=LABELS)
    without = running(
        {k: v for k, v in SIX.items() if v != "not_applicable"},
        aggregates=every(),
        labels=LABELS,
    )
    for one, other in zip(whole.aggregate, without.aggregate, strict=True):
        assert one.score.score == other.score.score, one.score.name
        assert one.score.metadata.get("not_applicable_excluded") == 2
        assert "2 not applicable" in one.reason
        assert "not_applicable_excluded" not in other.score.metadata


def test_an_aggregate_over_none_is_not_applicable_and_moves_no_code() -> None:
    run = execute(
        suite(
            [Case(id="a", label="positive")],
            aggregates=every(),
            checks=[Scripted(name="beside")],
        ),
        lambda case: Response(output="not_applicable"),
        created_at=CREATED,
    )
    for verdict in run.aggregate:
        assert verdict.status == "not_applicable", verdict
        assert "applied to no case" in verdict.reason
    # Beside a check that judged something, the run exits 0.
    judged = running(
        {"a": "not_applicable"}, aggregates=every(), labels={"a": "positive"}
    )
    [case] = judged.results
    beside = replace(only(running({"c": "pass"})), assertion_id="beside")
    with_one = replace(
        judged, results=[replace(case, verdicts=(*case.verdicts, beside))]
    )
    assert run_exit_code(with_one, declared=None) == 0


@pytest.mark.parametrize("aggregate", every(), ids=lambda a: a.name)
def test_all_but_one_that_errored_is_the_error_it_always_was(aggregate: Any) -> None:
    run = running(
        {"a": "not_applicable", "b": "error"}, aggregates=[aggregate], labels=LABELS
    )
    [verdict] = run.aggregate
    if isinstance(aggregate, PassRate):
        # It counts the errored one, as not passed: there is a case to count.
        assert (verdict.status, verdict.score.score) == ("fail", 0.0)
    else:
        assert verdict.status == "error"
        assert "nothing to measure" in verdict.reason


# -- the samples of one case


def test_the_samples_it_applied_to_are_the_ones_judged() -> None:
    verdict = only(running({"c": ["not_applicable", "pass", "fail", "pass"]}))
    assert verdict.score.score == pytest.approx(2 / 3, abs=1e-6)  # pyright: ignore[reportUnknownMemberType]
    assert verdict.score.samples == (1.0, 0.0, 1.0)
    assert verdict.score.not_applicable_at == (0,)
    assert verdict.score.metadata["samples"] == 4
    assert verdict.score.metadata["applied_samples"] == 3
    assert "the check applied to 3 of 4 samples" in verdict.reason


def test_a_sample_it_does_not_apply_to_is_no_vote() -> None:
    """Two that passed agree in full, whatever the third did not answer; one
    that errored among them still counts against. (ADR 0006 §12)"""
    agreed = only(running({"c": ["pass", "not_applicable", "pass"]}))
    assert (agreed.status, agreed.score.metadata["agreement"]) == ("pass", 1.0)
    errored = only(running({"c": ["pass", "not_applicable", "error"]}))
    assert errored.score.metadata["agreement"] == 0.5
    assert errored.score.errored_at == (2,)
    assert errored.score.not_applicable_at == (1,)


def test_samples_it_applied_to_in_none_are_not_applicable() -> None:
    verdict = only(running({"c": ["not_applicable"] * 3, "other": ["pass"] * 3}))
    assert (verdict.status, verdict.score.score) == ("not_applicable", None)
    assert verdict.score.metadata["samples"] == 3


def test_in_none_and_one_that_errored_is_an_error() -> None:
    """The one that errored might have been the one the rule was about."""
    verdict = only(running({"c": ["not_applicable", "error", "not_applicable"]}))
    assert verdict.status == "error"


def test_the_document_keeps_which_samples_the_scores_leave_out() -> None:
    run = running({"c": ["not_applicable", "pass", "error", "pass"]})
    [case] = json.loads(run_to_json(run))["results"]
    [written] = case["verdicts"]
    assert (written["not_applicable_at"], written["errored_at"]) == ([0], [2])
    again = only(run_from_json(run_to_json(run))).score
    assert (again.not_applicable_at, again.errored_at) == ((0,), (2,))


def test_repeated_judges_the_judgements_that_apply() -> None:
    folded = Repeated(Scripted(), samples=3, min_agreement="1/3")(
        EvaluatorInputs(output="not_applicable")
    )
    assert folded.status == "not_applicable"


# -- a run in which nothing applied


@pytest.mark.parametrize("canary", [False, True])
def test_a_run_in_which_nothing_applied_judged_nothing(canary: bool) -> None:
    cases = [Case(id="c")] + ([Case(id="watch", canary=True)] if canary else [])
    # A canary is read at two samples at least.
    declared = suite(cases, samples=2)
    run = execute(
        declared,
        lambda case: Response(
            output="pass" if case.id == "watch" else "not_applicable"
        ),
        created_at=CREATED,
    )
    kinds = Declared(
        subject=frozenset({"c"}), watching=frozenset({"watch"} if canary else set())
    )
    assert nothing_judged(run, kinds)
    assert run_exit_code(run, declared=kinds) == 2
    comparison = compare(run, run)
    for locale, sentence in zip(
        BOTH,
        (
            "No check applied to any of the cases this suite measures",
            "Nessun controllo si applica ai casi che questa suite misura",
        ),
        strict=True,
    ):
        head = headline(comparison, run, run, locale=locale, declared=kinds)
        assert sentence in head.sentence
        assert exit_code(head) == 2


def test_passing_in_every_sample_is_not_said_of_what_passed_nothing() -> None:
    assert unfailed_lines(running({"c": "pass"}), "en")
    assert not unfailed_lines(running({"c": "not_applicable"}), "en")
    both = unfailed_lines(running({"c": "not_applicable", "other": "pass"}), "en")
    assert both and "c" not in both[0].split()


# -- the comparison: every pair of outcomes

#: The table of ADR 0092 §7, and what was true before it of the three other
#: words: the outcome and the exit code of a pair, `(reference, run)`.
TABLE: dict[tuple[Status, Status], tuple[Outcome, int]] = {
    ("pass", "pass"): ("unchanged", 0),
    ("pass", "fail"): ("regressed", 1),
    ("fail", "pass"): ("improved", 0),
    ("fail", "fail"): ("unchanged", 0),
    ("pass", "not_applicable"): ("unchanged", 0),
    ("fail", "not_applicable"): ("unchanged", 0),
    ("not_applicable", "pass"): ("unchanged", 0),
    ("not_applicable", "fail"): ("regressed", 1),
    ("not_applicable", "not_applicable"): ("unchanged", 0),
    # An error on either side. In the run it exits 2; in the reference alone
    # the run was judged, and the comparison is what could not be made.
    ("error", "error"): ("errored", 2),
    ("error", "pass"): ("errored", 0),
    ("error", "fail"): ("errored", 0),
    ("error", "not_applicable"): ("errored", 0),
    ("pass", "error"): ("errored", 2),
    ("fail", "error"): ("errored", 2),
    ("not_applicable", "error"): ("errored", 2),
}


def test_the_table_holds_every_pair() -> None:
    assert set(TABLE) == set(itertools.product(WORDS, WORDS))


@pytest.mark.parametrize("samples", [1, 3])
@pytest.mark.parametrize(("before", "now"), sorted(TABLE))
def test_every_pair_reads_as_the_table_says(
    before: Status, now: Status, samples: int
) -> None:
    """Beside a case that passes on both sides, so the run judged something
    and the code is the pair's. And every surface can say it."""
    reference = running({"anchor": ["pass"] * samples, "c": [before] * samples})
    run = running(
        {"anchor": ["pass"] * samples, "c": [now] * samples}, created_at=LATER
    )
    comparison, head, code = coded(run, reference)
    [delta] = [d for d in comparison.deltas if d.case_id == "c"]
    assert (delta.outcome, code) == TABLE[before, now]
    judged = {"pass", "fail"}
    assert delta.stopped_applying is (before in judged and now == "not_applicable")
    assert delta.started_applying is (before == "not_applicable" and now in judged)
    assert ("stopped applying" in head.sentence) is delta.stopped_applying
    assert ("started applying" in head.sentence) is delta.started_applying
    # Never good news: a failure that is gone was not mended. (§7)
    if "not_applicable" in (before, now):
        assert delta.outcome != "improved"
        assert delta.delta is None
    document = compare_json(comparison, head, baseline=reference, full=True)
    assert document["rules_stopped_applying"] == int(delta.stopped_applying)
    assert document["rules_started_applying"] == int(delta.started_applying)
    [row] = [d for d in cast("Any", document["deltas"]) if d["case_id"] == "c"]
    assert row["stopped_applying"] is delta.stopped_applying
    assert row["started_applying"] is delta.started_applying
    for locale in BOTH:
        assert check_line(delta, locale=locale)
        assert render_html(comparison, run, reference, locale=locale, declared=None)
        assert explain_text(facts(run, comparison), locale=locale)
        assert pages.diff_page(
            reference, run, locale=locale, suite="words", keys=("k1", "k2")
        )
    explain_json(facts(run, comparison), reading="comparison", exit_code=code)


@pytest.mark.parametrize(("before", "now"), sorted(TABLE))
def test_a_canary_is_said_for_every_pair(before: Status, now: Status) -> None:
    """No pair leaves a surface unable to speak: a canary that started applying
    and failed has moved, and from no number."""

    def made(word: str, at: str) -> Run:
        run = running({"anchor": "pass", "c": word}, created_at=at)
        results = [replace(x, canary=x.case_id == "c") for x in run.results]
        return replace(run, results=results)

    reference, run = made(before, CREATED), made(now, LATER)
    comparison, _, _ = coded(run, reference)
    for locale in BOTH:
        head = headline(comparison, run, reference, locale=locale, declared=None)
        assert head.sentence
        assert render_html(comparison, run, reference, locale=locale, declared=None)
    if (before, now) == ("not_applicable", "fail"):
        english = headline(comparison, run, reference, locale="en", declared=None)
        assert "moved from not applicable to 0.000000" in english.sentence


# -- the comparison: an aggregate


def rate() -> list[Any]:
    return [PassRate(over="scripted", threshold=0.1, tolerance=0.0)]


@pytest.mark.parametrize(
    ("before", "now", "said"),
    [
        ("pass", "not_applicable", "applied to no case in this run"),
        ("not_applicable", "pass", "applied to no case in the reference"),
    ],
)
def test_an_aggregate_with_a_figure_on_one_side_is_not_compared(
    before: str, now: str, said: str
) -> None:
    reference = running({"c": before}, aggregates=rate())
    run = running({"c": now}, aggregates=rate(), created_at=LATER)
    comparison, _, _ = coded(run, reference)
    [row] = [d for d in comparison.deltas if d.scope == "run"]
    assert (row.outcome, row.delta, row.incomparable) == ("not_compared", None, True)
    line = check_line(row, locale="en")
    assert said in line and "1.000000" in line
    assert "Non confrontato" in check_line(row, locale="it")
    assert said in "\n".join(explain_text(facts(run, comparison), locale="en"))
    assert said in render_html(comparison, run, reference, locale="en", declared=None)


def test_a_count_that_moved_names_the_cases_it_does_not_apply_to() -> None:
    reference = running({"a": "pass", "b": "fail", "c": "pass"}, aggregates=rate())
    run = running(
        {"a": "pass", "b": "fail", "c": "not_applicable"},
        aggregates=rate(),
        created_at=LATER,
    )
    comparison, _, _ = coded(run, reference)
    [row] = [d for d in comparison.deltas if d.scope == "run"]
    assert row.common is not None and row.common.cases == 2
    assert (row.outcome, row.causes.not_applicable_now) == ("unchanged", 1)
    assert "Not applicable: 1 in this run, 0 in the reference." in check_line(
        row, locale="en"
    )
    assert "Non applicabili: 1 in questa esecuzione" in check_line(row, locale="it")


# -- a reviewed answer


@pytest.mark.parametrize("good", [True, False])
def test_a_reviewed_answer_it_does_not_apply_to_is_no_answer_to_the_person(
    good: bool,
) -> None:
    class Shy(LlmRubric):
        """A judged check that does not apply to the answer it is given."""

        def __call__(self, inputs: EvaluatorInputs) -> Verdict:
            return self._not_applicable("not about this")

    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=1.0, reason="fine")

    def rubric(cls: type[LlmRubric]) -> LlmRubric:
        return cls(
            rubric="polite", judge=judge, threshold=0.5, tolerance=0.1, name="polite"
        )

    answers = [
        Case(
            id=f"turn-{i}",
            reviewed_answer=ReviewedAnswer(
                output=f"answer {i}", check="polite", good=good, input="q"
            ),
        )
        for i in range(2)
    ]
    declared = Suite(
        tenant="acme",
        environment="test",
        name="reviewed",
        assertions=[rubric(Shy)],
        cases=answers,
        samples=2,
        min_agreement="1/2",
    )
    run = execute(declared, lambda case: Response(output="-"), created_at=CREATED)
    assert {v.status for c in run.results for v in c.verdicts} == {"not_applicable"}
    assert contradicted(run) == ()
    reading = reviewed_agreement(run)
    assert reading is not None
    [row] = reading.rows
    assert (row.not_applicable, row.unjudged) == (2, 0)
    assert (row.after.agree, row.after.passed_no, row.after.failed_yes) == (0, 0, 0)
    page = render_run_html(run, locale="en")
    assert "Not applicable." in page
    assert "contradicts the person" not in page
    # Every sample said the same, so no judge is quoted as having wavered.
    assert judge_words(run, locale="en") == ()


def test_a_diff_says_neither_applied_as_unchanged_and_counts_one_side() -> None:
    left = running({"a": "pass", "b": "not_applicable", "c": "not_applicable"})
    right = running({"a": "fail", "b": "not_applicable", "c": "pass"}, created_at=LATER)
    found = diff(left, right)
    assert found.not_applicable == 1
    said = diff_report.sentence(found, locale="en", labels=("L", "R"))
    assert "1 did not apply in one run" in said and "1 unchanged" in said
    assert "within tolerance" not in said
    [row] = [check for check in found.checks if check.case_id == "c"]
    line = diff_report.detail(row, locale="en", labels=("L", "R"))
    assert line == "Does not apply in L; R passes it at 1.000000."


# -- from the command line

SUITE = """\
import json, pathlib
from dataclasses import dataclass

from digline.core import TEXT_ONLY, AssertionBase, OutputKind
from digline.run import Case, Response, Suite


@dataclass(frozen=True, slots=True)
class Scripted(AssertionBase):
    name: str = "scripted"
    threshold: float = 1.0
    tolerance: float | None = None
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __call__(self, inputs):
        if inputs.output == "not_applicable":
            return self._not_applicable("nothing here for this rule")
        return self._binary(inputs.output == "pass", "asked to " + inputs.output)


SAID = json.loads((pathlib.Path(__file__).parent / "said.json").read_text())
suite = Suite(
    tenant="acme",
    environment="test",
    name="words",
    assertions=[Scripted()],
    cases=[Case(id=key) for key in SAID],
)


def target(case):
    return Response(output=SAID[case.id])
"""


def told(root: Path, **said: str) -> str:
    """Write what the target answers, run the suite and return the run's key."""
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    (root / "said.json").write_text(json.dumps(said), encoding="utf-8")
    done = cli(root, "run", "--suite", "suite.py")
    key = done.stdout.strip()
    assert key, done.stderr
    return key


ROWS = [
    (
        ("pass", "not_applicable"),
        "1 check stopped applying: c · scripted.",
        "1 controllo ha smesso di applicarsi: c · scripted.",
    ),
    (
        ("fail", "not_applicable"),
        "1 check stopped applying: c · scripted (failed in the reference).",
        "1 controllo ha smesso di applicarsi: c · scripted (fallito nel riferimento).",
    ),
    (
        ("not_applicable", "pass"),
        "1 check started applying: c · scripted.",
        "1 controllo ha cominciato ad applicarsi: c · scripted.",
    ),
    (
        ("not_applicable", "fail"),
        "Started applying: it did not apply in the reference, and fails here",
        "Ha cominciato ad applicarsi: nel riferimento non si applicava, e qui fallisce",
    ),
    (("not_applicable", "not_applicable"), None, None),
]


@pytest.mark.parametrize(
    ("pair", "english", "italian"), ROWS, ids=["-".join(r[0]) for r in ROWS]
)
def test_each_row_of_the_table_from_the_command_line(
    pair: tuple[Status, Status],
    english: str | None,
    italian: str | None,
    tmp_path: Path,
) -> None:
    before, now = pair
    first = told(tmp_path, anchor="pass", c=before)
    promoted = cli(
        tmp_path,
        *("promote", "--suite", "suite.py", "--run", first, "--replacing", "none"),
    )
    assert promoted.returncode == 0, promoted.stderr
    told(tmp_path, anchor="pass", c=now)
    for locale, sentence in (("en", english), ("it", italian)):
        read = cli(
            tmp_path,
            *("compare", "--suite", "suite.py", "--run", "latest"),
            *("--locale", locale),
        )
        assert read.returncode == TABLE[pair][1], read.stdout + read.stderr
        if sentence is None:
            assert "appl" not in read.stdout, read.stdout
        else:
            assert sentence in read.stdout, read.stdout


def test_a_run_where_nothing_applied_from_the_command_line(tmp_path: Path) -> None:
    first = told(tmp_path, c="pass")
    cli(
        tmp_path,
        *("promote", "--suite", "suite.py", "--run", first, "--replacing", "none"),
    )
    key = told(tmp_path, c="not_applicable")
    at = ("--suite", "suite.py", "--run", key)
    page = str(tmp_path / "page.html")
    for command in (
        ("run", "--suite", "suite.py"),
        ("compare", *at),
        ("report", *at, "--locale", "en", "--out", page),
        ("explain", *at),
    ):
        read = cli(tmp_path, *command)
        assert read.returncode == 2, (command, read.stdout, read.stderr)
    refused = cli(tmp_path, "promote", *at, "--replacing", first)
    assert refused.returncode != 0
    baseline = json.loads(
        (tmp_path / ".digline/acme/baselines/words.json").read_text(encoding="utf-8")
    )
    [case] = baseline["results"]
    assert case["verdicts"][0]["status"] == "pass"


def test_explain_read_alone_names_it(tmp_path: Path) -> None:
    told(tmp_path, anchor="pass", c="not_applicable")
    read = cli(tmp_path, "explain", "--suite", "suite.py", "--run", "latest")
    assert read.returncode == 0, read.stderr
    assert "c · scripted does not apply, so it checked nothing there." in read.stdout
    assert "1 check did not apply to its case." in read.stdout


def test_the_fold_of_one_sample_is_the_sample() -> None:
    """A control on the helper above: the words reach the fold as they are."""
    verdicts = [
        only(running({"c": word, "other": "pass"}))
        for word in ("not_applicable", "pass")
    ]
    folded = combine_samples(verdicts, min_agreement=0.5)
    assert cast(float, folded.score.score) == 1.0
