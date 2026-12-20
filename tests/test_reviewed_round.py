"""A round of `rejudge --reviewed`, and how each reading takes it.

It holds its source's reviewed answers and nothing else, so it measures the
judge against a person and not the suite. Until schema 27 `compare` gave a
verdict on one and `explain` exited 2 on it even where the judge agreed, because
the suite's subject cases were not in it. Now the run says what it is, `compare`
refuses it, and `explain` reads it on the cases it holds. (ADR 0067 §1 (d), as
amended 2026-12-18)

The rounds are real: `run`, `promote`, `rejudge --reviewed`, as a person types
them.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from tests._helpers import cli

from digline.cli import EXIT_OK, EXIT_UNJUDGED, EXIT_USAGE, EXIT_WORSE
from digline.core import (
    CaseResult,
    Declared,
    Disclosure,
    Reviewed,
    Run,
    Score,
    UnpairableRunError,
    Verdict,
    compare,
    redact,
    run_from_json,
    run_to_json,
)
from digline.wire import run_exit_code

#: The judge reads `JUDGE`: it agrees with the person on both answers, passes the
#: one the person refused, breaks on the one the person accepted, or both.
SUITE = """\
import os
from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, ReviewedAnswer, Suite


def judge(prompt):
    mode = os.environ.get("JUDGE", "agrees")
    right = "judged right" in prompt
    if right and mode in ("breaks", "both"):
        raise RuntimeError("no answer")
    if not right and mode in ("contradicts", "both"):
        return JudgeReply(score=1.0, reason="r")
    return JudgeReply(score=1.0 if right else 0.0, reason="r")


def answer(case_id, output, good):
    return Case(
        id=case_id,
        reviewed_answer=ReviewedAnswer(
            output=output, check="llm_rubric", good=good, input="How long?"
        ),
    )


suite = Suite(
    tenant="acme",
    environment="dev",
    name="support",
    assertions=[LlmRubric(rubric="r", judge=judge, threshold=0.7, tolerance=0.05)],
    cases=[
        Case(id="by-hand"),
        answer("yes-good", "Fourteen days. (judged right)", True),
        answer("no-bad", "A year.", False),
    ],
    samples=2,
    min_agreement="2/2",
    record_responses=True,
)


def target(case):
    return Response(output="(judged right)", input="How long?")
"""

SUITE_AT = ("--suite", "suite.py")


def source(root: Path) -> str:
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    done = cli(root, "run", *SUITE_AT)
    assert done.returncode == EXIT_OK, done.stderr
    return done.stdout.strip()


def a_round(root: Path, key: str) -> str:
    done = cli(root, "rejudge", *SUITE_AT, "--run", key, "--reviewed")
    assert done.returncode == EXIT_OK, done.stderr
    return done.stdout.strip()


def promote(root: Path, key: str) -> None:
    done = cli(root, "promote", *SUITE_AT, "--run", key, "--replacing", "none")
    assert done.returncode == EXIT_OK, done.stderr


def stored(root: Path, key: str) -> dict[str, Any]:
    path = root / ".digline" / "acme" / "runs" / "support" / f"{key}.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("referenced", [False, True])
@pytest.mark.parametrize(
    ("judge", "code"),
    [
        ("agrees", EXIT_OK),
        ("contradicts", EXIT_WORSE),
        ("breaks", EXIT_UNJUDGED),
        # A contradiction outranks an answer that could not be judged.
        ("both", EXIT_WORSE),
    ],
)
def test_explain_exits_on_the_reviewed_answers_the_round_holds(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    judge: str,
    code: int,
    referenced: bool,
) -> None:
    """0 where the judge agrees, which was 2; and the same whether or not a
    reference stands, because the round is read alone."""
    key = source(tmp_path)
    if referenced:
        promote(tmp_path, key)
    monkeypatch.setenv("JUDGE", judge)
    held = a_round(tmp_path, key)
    read = cli(tmp_path, "explain", *SUITE_AT, "--run", held)
    assert read.returncode == code, read.stdout + read.stderr
    assert "round on the reviewed answers alone" in read.stdout
    # The subject case is not the round's, and nothing is said of it.
    assert "by-hand" not in read.stdout
    # Why there is no comparison, only where there was something to compare.
    assert ("so it is read alone" in read.stdout) is referenced
    # What the round says of the rubric it was made under stays.
    as_json = cli(tmp_path, "explain", *SUITE_AT, "--run", held, "--json")
    document = json.loads(as_json.stdout)
    assert (document["exit_code"], document["reading"]) == (code, "run")
    assert [f for f in document["facts"] if f.get("kind") == "rubrics"]


@pytest.mark.parametrize("referenced", [False, True])
def test_compare_refuses_the_round_and_sends_to_explain(
    tmp_path: Path, referenced: bool
) -> None:
    key = source(tmp_path)
    if referenced:
        promote(tmp_path, key)
    held = a_round(tmp_path, key)
    refused = cli(tmp_path, "compare", *SUITE_AT, "--run", held)
    assert refused.returncode == EXIT_USAGE, refused.stdout + refused.stderr
    assert refused.stdout == ""
    assert "is a round of `digline rejudge --reviewed`" in refused.stderr
    assert f"digline explain --run {held}" in refused.stderr
    # Never the other refusal's way out: a reference would change nothing.
    assert "promote" not in refused.stderr


def test_the_report_reads_the_round_alone_in_both_languages(tmp_path: Path) -> None:
    key = source(tmp_path)
    promote(tmp_path, key)
    held = a_round(tmp_path, key)
    for locale, said in (
        ("en", "This is a round on the reviewed answers"),
        ("it", "Questo è un giro sulle risposte riviste"),
    ):
        out = tmp_path / f"{locale}.html"
        done = cli(
            *(tmp_path, "report", *SUITE_AT, "--run", held, "--locale", locale),
            *("--out", str(out)),
        )
        assert done.returncode == EXIT_OK, done.stderr
        assert said in out.read_text(encoding="utf-8")


def test_the_round_alone_writes_the_field(tmp_path: Path) -> None:
    """And a plain re-judge does not, which is what tells the two apart."""
    key = source(tmp_path)
    held = stored(tmp_path, a_round(tmp_path, key))
    assert (held["rejudged_only"], held["rejudged_from"]) == ("reviewed", key)
    again = cli(tmp_path, "rejudge", *SUITE_AT, "--run", key)
    assert again.returncode == EXIT_OK, again.stderr
    whole = stored(tmp_path, again.stdout.strip())
    assert whole["rejudged_from"] == key
    assert "rejudged_only" not in whole
    # And it is compared, as it was.
    promote(tmp_path, key)
    assert cli(
        tmp_path, "compare", *SUITE_AT, "--run", again.stdout.strip()
    ).returncode == (EXIT_OK)


def test_where_reads_a_suite_whose_newest_run_is_a_round(tmp_path: Path) -> None:
    key = source(tmp_path)
    promote(tmp_path, key)
    held = a_round(tmp_path, key)
    at = ("--tenant", "acme", "--json")
    done = cli(tmp_path, "where", *SUITE_AT, *at)
    assert done.returncode == EXIT_OK, done.stderr
    found = json.loads(done.stdout)
    assert (found["run_key"], found["run_exit_code"]) == (held, EXIT_OK)
    # The subject case is not missing from it, and no code is given for a
    # comparison that is not made.
    assert found["state"] != "cases_changed"
    assert "compared_exit_code" not in found
    # The tenant's own page compares no round with the reference.
    assert cli(tmp_path, "where", *at).returncode == EXIT_OK


# -- the document ------------------------------------------------------------ #


def verdict(*, passed: bool = True) -> Verdict:
    return Verdict(
        score=Score(name="llm_rubric", score=1.0 if passed else 0.0),
        assertion_id="id",
        status="pass" if passed else "fail",
        threshold=0.7,
        tolerance=0.0,
        reason="r",
        judged=True,
    )


def round_of(*results: CaseResult) -> Run:
    return Run(
        tenant="acme",
        environment="dev",
        suite="support",
        config_hash="c",
        created_at="2026-12-20T10:00:00+00:00",
        results=results,
        rejudged_from="2026-12-19T10-00-00-00-00-c",
        rejudged_only="reviewed",
    )


REVIEWED = CaseResult(
    "said",
    (verdict(),),
    reviewed=Reviewed(check="llm_rubric", assertion_id="id", good=True),
)


def test_the_field_is_refused_without_the_key_it_narrows() -> None:
    held = round_of(REVIEWED)
    assert run_from_json(run_to_json(held)) == held
    assert redact(held, Disclosure()).rejudged_only == "reviewed"
    with pytest.raises(ValueError, match="declares no rejudged_from"):
        replace(held, rejudged_from=None)
    document = json.loads(run_to_json(held))
    del document["rejudged_from"]
    with pytest.raises(ValueError, match="declares no rejudged_from"):
        run_from_json(json.dumps(document))


@pytest.mark.parametrize("word", ["all", None, 1, ["reviewed"]])
def test_any_other_word_is_refused(word: object) -> None:
    document = json.loads(run_to_json(round_of(REVIEWED)))
    document["rejudged_only"] = word
    with pytest.raises(ValueError, match="rejudged_only"):
        run_from_json(json.dumps(document))
    with pytest.raises(ValueError, match="rejudged_only"):
        replace(round_of(REVIEWED), rejudged_only="all")  # type: ignore[arg-type]


def test_a_host_that_hands_in_the_whole_declaration_reads_the_round_alike() -> None:
    """Every caller of the gate, not only the command: the suite's declaration
    names a subject case the round cannot hold."""
    declared = Declared(subject=frozenset({"by-hand"}), watching=frozenset({"said"}))
    held = round_of(REVIEWED)
    assert run_exit_code(held, declared=declared) == EXIT_OK
    assert run_exit_code(held, declared=declared.of(held)) == EXIT_OK
    # The control: a run that is not a round judged nothing of the suite.
    plain = replace(held, rejudged_only=None)
    assert run_exit_code(plain, declared=declared) == EXIT_UNJUDGED


def test_the_core_refuses_the_round_on_either_side() -> None:
    """What the MCP server and the pytest plugin call is `compare()`."""
    held = round_of(REVIEWED)
    plain = replace(held, rejudged_only=None, created_at="2026-12-21T10:00:00+00:00")
    for run, reference in ((held, plain), (plain, held)):
        # The round's key on either side, and never the other document's.
        with pytest.raises(UnpairableRunError, match="^run 2026-12-20.*--reviewed"):
            compare(run, reference)
    compare(plain, plain)
