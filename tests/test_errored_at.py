"""Which samples errored, on the folded verdict: `Score.errored_at`. (ADR 0080
§3)

The indices, in sample order, of the samples that could not be judged. Written
only where one did, by `combine_samples` and nothing else; `explain` reads it
to name the sample that disagreed, where before 26 it could only say that
which one is not recorded.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, cast

import pytest
from tests.test_judge_answer import answering, judging, lines_of, suite

from digline.core import Score, Verdict, combine_samples, redact
from digline.core.run import run_from_dict, run_to_dict, run_to_json
from digline.report import judge_words
from digline.run import execute
from digline.store.migrate import upgrade_document

CREATED = "2026-12-09T00:00:00+00:00"


def sample(score: float | None) -> Verdict:
    return Verdict(
        score=Score(name="judge", score=score),
        threshold=0.5,
        status="error" if score is None else "pass" if score >= 0.5 else "fail",
        reason="judged" if score is not None else "the judge raised",
        assertion_id="a1",
    )


def test_the_fold_records_which_samples_errored_in_sample_order() -> None:
    folded = combine_samples(
        [sample(1.0), sample(None), sample(0.0), sample(None)], min_agreement=0.25
    )
    assert folded.score.errored_at == (1, 3)
    assert folded.score.samples == (1.0, 0.0)


def test_the_fold_records_them_where_the_samples_did_not_agree_too() -> None:
    """The verdict that refuses is the one a reader most needs explained."""
    folded = combine_samples(
        [sample(1.0), sample(None), sample(0.0)], min_agreement=1.0
    )
    assert folded.status == "error"
    assert folded.score.errored_at == (1,)


def test_nothing_is_recorded_where_no_sample_errored_or_none_was_judged() -> None:
    """Absent where none errored, so a run with no error writes what it wrote
    at 25; and absent where every one did, which has nothing to align."""
    assert (
        combine_samples([sample(1.0), sample(0.0)], min_agreement=0.5).score.errored_at
        == ()
    )
    assert (
        combine_samples(
            [sample(None), sample(None)], min_agreement=0.5
        ).score.errored_at
        == ()
    )


@pytest.mark.parametrize(
    "errored_at", [(1, 1), (2, 1), (-1,)], ids=["repeated", "unordered", "negative"]
)
def test_a_score_refuses_indices_that_are_not_ascending_and_distinct(
    errored_at: tuple[int, ...],
) -> None:
    with pytest.raises(ValueError, match="errored_at"):
        Score(
            name="judge",
            score=0.5,
            samples=(0.5,),
            sample_min=0.5,
            sample_max=0.5,
            errored_at=errored_at,
        )


def test_the_document_writes_it_only_where_a_sample_errored_and_reads_it_back() -> None:
    errored = execute(
        suite(judging([1.0, "MARK-boom", 0.0]), samples=3, min_agreement="1/3"),
        answering("A1", "A2", "A3"),
        created_at=CREATED,
    )
    clean = execute(
        suite(judging([1.0, 0.0, 1.0]), samples=3, min_agreement="1/3"),
        answering("A1", "A2", "A3"),
        created_at=CREATED,
    )
    verdict = cast(list[dict[str, Any]], run_to_dict(errored)["results"])[0][
        "verdicts"
    ][0]
    assert verdict["errored_at"] == [1]
    assert "errored_at" not in run_to_json(clean)
    read = run_from_dict(json.loads(run_to_json(errored)))
    assert read.results[0].verdicts[0].score.errored_at == (1,)


def test_explain_names_the_sample_that_disagreed_where_one_errored() -> None:
    """Sample 2 errored; of the two judged, 1 and 3 are even, so both are
    shown, and the one that errored is not."""
    lines = lines_of(
        suite(judging([1.0, "MARK-boom", 0.0]), samples=3, min_agreement="1/3"),
        answering("ANSWER-1", "ANSWER-2", "ANSWER-3"),
    )
    assert lines[3:] == (
        "  the answer in sample 1:",
        "    ANSWER-1",
        "  the answer in sample 3:",
        "    ANSWER-3",
    )


def test_explain_names_the_minority_among_the_judged() -> None:
    lines = lines_of(
        suite(judging([1.0, "MARK-boom", 0.0, 1.0]), samples=4, min_agreement="1/4"),
        answering("ANSWER-1", "ANSWER-2", "ANSWER-3", "ANSWER-4"),
    )
    assert lines[3:] == ("  the answer in sample 3:", "    ANSWER-3")


def test_a_run_written_before_26_says_which_sample_is_not_recorded() -> None:
    """Migrated from 25, where nothing recorded it: the step writes nothing for
    it, and the reading says so rather than guess."""
    run = execute(
        suite(judging([1.0, "MARK-boom", 0.0]), samples=3, min_agreement="1/3"),
        answering("ANSWER-1", "ANSWER-2", "ANSWER-3"),
        created_at=CREATED,
    )
    older = run_to_dict(run)
    for case in cast(list[dict[str, Any]], older["results"]):
        for verdict in case["verdicts"]:
            verdict.pop("errored_at", None)
            verdict.setdefault("tolerance", 0)
    migrated = run_from_dict(upgrade_document({**older, "schema_version": 25}))
    lines = judge_words(migrated, locale="en", answer_chars=600)
    assert lines[3] == "  which sample disagreed is not recorded"
    assert len([line for line in lines if "the answer in sample" in line]) == 3


def test_a_rebuilt_verdict_keeps_it() -> None:
    """The rebuilds that carry `samples` carry this beside them: rounding."""
    folded = combine_samples(
        [sample(0.7), sample(None), sample(0.7)], min_agreement=0.5
    )
    rebuilt = replace(folded, score=replace(folded.score, score=0.6999999999999998))
    assert Verdict(
        score=rebuilt.score,
        threshold=rebuilt.threshold,
        status="pass",
        reason=rebuilt.reason,
        assertion_id=rebuilt.assertion_id,
    ).score.errored_at == (1,)


def test_redaction_keeps_it() -> None:
    """Indices are a fact about the fold, never about the case: they cross
    where the samples do, and the rebuild that drops the reason keeps them."""
    run = execute(
        suite(judging([1.0, "MARK-boom", 0.0]), samples=3, min_agreement="1/3"),
        answering("A1", "A2", "A3"),
        created_at=CREATED,
    )
    assert redact(run).results[0].verdicts[0].score.errored_at == (1,)
