"""Whether a run asked the system for the answers it judged. (ADR 0089)

A target that reads captured answers back says so, the run records it, and every
reading says one sentence. A suite no case of which asks the target is the same
fact, read from its cases. `compare` pairs a run only with a reference of its
kind. One function answers the question for all of them.
"""

from __future__ import annotations

import functools
import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from tests._helpers import cli
from tests.test_projection import Table
from tests.test_view import get, server

from digline.cli import EXIT_OK, EXIT_USAGE, EXIT_WORSE
from digline.cli.recorder_pages import where_page
from digline.core import (
    CalibrationBand,
    CaseResult,
    Contains,
    Disclosure,
    Reviewed,
    Run,
    Score,
    UnpairableRunError,
    Verdict,
    compare,
    measured_the_system,
    project_served,
    redact,
    run_from_json,
    run_to_json,
    unpairable,
)
from digline.host.where import Where, where
from digline.report import facts
from digline.report.text import Locale
from digline.run import (
    Case,
    Response,
    Suite,
    TargetShapeError,
    execute,
    rejudge,
    replays_captured,
)

SAID = (
    "This run asked the system nothing: every answer it judged was given before "
    "the run. It measures the checks and the judge, not the system."
)
SAID_IT = "Questa esecuzione non ha chiesto nulla al sistema"
SUITE_AT = ("--suite", "suite.py")

#: `KIND` picks the target: one that asks the system, or one that reads back.
SUITE = """\
import os
from digline.core import Contains
from digline.run import Case, Response, Suite, replays_captured


def ask(case):
    return Response(output=os.environ.get("ANSWER", "yes"))


target = replays_captured(ask) if os.environ.get("KIND") == "captured" else ask
suite = Suite(
    tenant="acme",
    environment="dev",
    name="qa",
    assertions=[Contains(needle="yes")],
    cases=[Case(id="one"), Case(id="two")],
    record_responses=True,
)
"""

#: No case of it asks a target, and it declares none.
NO_TARGET = """\
from digline.core import JudgeReply, LlmRubric
from digline.run import Calibration, Case, ReviewedAnswer, Suite


def judge(prompt):
    return JudgeReply(score=0.9, reason="r")


suite = Suite(
    tenant="acme",
    environment="dev",
    name="qa",
    assertions=[LlmRubric(rubric="r", judge=judge, threshold=0.7, tolerance=0.05)],
    cases=[
        Case(id="said", reviewed_answer=ReviewedAnswer(
            output="fourteen days", check="llm_rubric", good=True, input="How long?")),
        Case(id="band", calibration=Calibration(
            output="half", check="llm_rubric", low=0.8, high=0.95, input="How long?")),
    ],
    samples=2,
    min_agreement="2/2",
)
"""


def ran(root: Path, kind: str, monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    """A run of `SUITE` with that target: its key, and what it printed on
    standard error."""
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    monkeypatch.setenv("KIND", kind)
    done = cli(root, "run", *SUITE_AT)
    assert done.returncode == EXIT_OK, done.stderr
    return done.stdout.strip(), done.stderr


def promote(root: Path, key: str, replacing: str = "none") -> None:
    done = cli(root, "promote", *SUITE_AT, "--run", key, "--replacing", replacing)
    assert done.returncode == EXIT_OK, done.stderr


def page(root: Path, key: str, locale: str) -> str:
    out = root / f"{locale}.html"
    cli(
        *(root, "report", *SUITE_AT, "--run", key, "--locale", locale),
        *("--out", str(out)),
    )
    return out.read_text(encoding="utf-8")


# -- what each reading says -------------------------------------------------- #


def test_every_reading_says_the_one_sentence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, stderr = ran(tmp_path, "captured", monkeypatch)
    assert f"digline: {SAID}" in stderr
    # Read alone, before any reference.
    alone = cli(tmp_path, "explain", *SUITE_AT, "--run", first)
    assert alone.returncode == EXIT_OK
    assert alone.stdout.splitlines()[:2] == ["What ran", SAID]
    assert SAID in page(tmp_path, first, "en")
    assert SAID_IT in page(tmp_path, first, "it")

    # Promoted as any run is, and the reference says what the run did.
    promote(tmp_path, first)
    reference = tmp_path / ".digline" / "acme" / "baselines" / "qa.json"
    assert json.loads(reference.read_text(encoding="utf-8"))["answers"] == "captured"

    # And within the kind the gate is the verdicts'.
    second, _ = ran(tmp_path, "captured", monkeypatch)
    compared = cli(tmp_path, "compare", *SUITE_AT, "--run", second)
    assert compared.returncode == EXIT_OK, compared.stderr
    assert SAID in compared.stdout
    assert SAID in page(tmp_path, second, "en")
    monkeypatch.setenv("ANSWER", "no")
    worse = cli(tmp_path, "run", *SUITE_AT)
    key = worse.stdout.strip()
    assert cli(tmp_path, "compare", *SUITE_AT, "--run", key).returncode == EXIT_WORSE

    for command in ("compare", "explain"):
        done = cli(tmp_path, command, *SUITE_AT, "--run", second, "--json")
        assert json.loads(done.stdout)["answers"] == "captured", command
    monkeypatch.delenv("ANSWER")
    written = cli(tmp_path, "run", *SUITE_AT, "--json")
    assert json.loads(written.stdout)["answers"] == "captured"


def test_a_run_that_asked_the_system_says_none_of_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    key, stderr = ran(tmp_path, "system", monkeypatch)
    promote(tmp_path, key)
    assert "asked the system nothing" not in stderr
    for command in ("compare", "explain"):
        done = cli(tmp_path, command, *SUITE_AT, "--run", key)
        assert "asked the system nothing" not in done.stdout
        as_json = cli(tmp_path, command, *SUITE_AT, "--run", key, "--json")
        assert "answers" not in json.loads(as_json.stdout)
    assert "asked the system nothing" not in page(tmp_path, key, "en")


def test_a_suite_with_no_target_says_it_from_its_cases(tmp_path: Path) -> None:
    (tmp_path / "suite.py").write_text(NO_TARGET, encoding="utf-8")
    done = cli(tmp_path, "run", *SUITE_AT)
    assert done.returncode == EXIT_OK, done.stderr
    assert SAID in done.stderr
    key = done.stdout.strip()
    path = tmp_path / ".digline" / "acme" / "runs" / "qa" / f"{key}.json"
    # No key is written: the cases already say it.
    assert "answers" not in json.loads(path.read_text(encoding="utf-8"))
    promote(tmp_path, key)
    compared = cli(tmp_path, "compare", *SUITE_AT, "--run", key)
    assert compared.returncode == EXIT_OK, compared.stderr
    assert SAID in compared.stdout


# -- the pairing ------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("reference", "newest"), [("system", "captured"), ("captured", "system")]
)
def test_compare_refuses_across_kinds_and_the_rest_read_the_run_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reference: str, newest: str
) -> None:
    # A red run first, so that `where` gets past *no run has ever failed*.
    monkeypatch.setenv("ANSWER", "no")
    ran(tmp_path, reference, monkeypatch)
    monkeypatch.delenv("ANSWER")
    before, _ = ran(tmp_path, reference, monkeypatch)
    promote(tmp_path, before)
    key, _ = ran(tmp_path, newest, monkeypatch)
    refused = cli(tmp_path, "compare", *SUITE_AT, "--run", key)
    assert refused.returncode == EXIT_USAGE, refused.stdout
    assert refused.stdout == ""
    # Which side asked, and which did not.
    sides = {reference: f"the reference {before}", newest: f"run {key}"}
    assert (
        f"{sides['system']} asked the system for its answers, and every answer "
        f"of {sides['captured']} was given before the run"
    ) in refused.stderr
    assert f"digline explain --run {key}" in refused.stderr

    read = cli(tmp_path, "explain", *SUITE_AT, "--run", key)
    assert read.returncode == EXIT_OK, read.stderr
    assert "The reference is of another kind" in read.stdout
    assert "The reference is of another kind" in page(tmp_path, key, "en")
    assert "Il riferimento è di un altro tipo" in page(tmp_path, key, "it")

    # `where` gives no code for a comparison that is not made, and says why.
    at = ("--tenant", "acme", "--json")
    found = json.loads(cli(tmp_path, "where", *SUITE_AT, *at).stdout)
    assert "compared_exit_code" not in found
    assert "The reference is of another kind" in found["next"]["say"]
    whole = cli(tmp_path, "where", "--tenant", "acme")
    assert whole.returncode == EXIT_OK, whole.stderr
    assert "compare does not pair it with the reference" in whole.stdout

    # The browser's two pages of it: the comparison's reads the run alone, and
    # the tenant's says why there is no code.
    shutil.copy(tmp_path / "suite.py", tmp_path / "suite_qa.py")
    with server(tmp_path) as (base, _line):
        status, body = get(f"{base}compare?run={key}")
        assert status == 200
        assert "The reference is of another kind" in body
    pages: tuple[tuple[Locale, str], ...] = (
        ("en", "compare does not pair it with the reference"),
        ("it", "compare non la confronta con il riferimento"),
    )
    for locale, sentence in pages:
        said = where_page(
            where(tmp_path, "acme", suite=None, module=None),
            suite=None,
            suite_arg=None,
            root=(),
            locale=locale,
            writes=None,
        )
        assert sentence in said

    # And a suite's own page says why its newest run carries no second code.
    alone = Where(
        *("nothing_to_do", "acme"),
        suite="qa",
        run_key=key,
        exit_code=0,
        unpaired="run_before",
    )
    own = where_page(
        *(alone,), suite="qa", suite_arg="suite.py", root=(), locale="en", writes=None
    )
    assert "The reference is of another kind" in own

    # And `where` on a replay of it reads the newest measured run alone too.
    again = cli(tmp_path, "rejudge", *SUITE_AT, "--run", key)
    assert again.returncode == EXIT_OK, again.stderr
    after = cli(tmp_path, "where", *SUITE_AT, *at)
    assert after.returncode == EXIT_OK, after.stderr

    # A reference is replaced by a run of the other kind as by any.
    promote(tmp_path, key, replacing=before)
    assert cli(tmp_path, "compare", *SUITE_AT, "--run", key).returncode == EXIT_OK


# -- the declaration --------------------------------------------------------- #


def suite(*ids: str) -> Suite:
    return Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains(needle="yes")],
        cases=[Case(id=one) for one in ids or ("one",)],
        record_responses=True,
    )


def said_yes(case: Case) -> Response:
    """The answer on file."""
    return Response(output="yes")


class Captured:
    answers = "captured"

    def __call__(self, case: Case) -> Response:
        return Response(output="yes")


def run_of(target: Any, at: str = "2026-12-20T10:00:00+00:00") -> Run:
    return execute(suite(), target, created_at=at)


def test_a_class_and_a_wrapped_function_declare_it_alike() -> None:
    assert run_of(Captured()).answers == "captured"
    wrapped = replays_captured(said_yes)
    assert run_of(wrapped).answers == "captured"
    assert run_of(functools.partial(said_yes)).answers is None
    assert run_of(replays_captured(functools.partial(said_yes))).answers == "captured"
    # Nothing else of the run moves, the hash first.
    plain = run_of(said_yes)
    assert plain.answers is None
    assert replace(run_of(wrapped), answers=None) == plain
    assert wrapped.__name__ == "said_yes"  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    "wrong", ["Captured", "recorded", "", None, True, ["captured"]]
)
def test_a_member_of_the_wrong_shape_is_refused_before_any_call(wrong: object) -> None:
    asked: list[str] = []

    class Wrong:
        answers = wrong

        def __call__(self, case: Case) -> Response:
            asked.append(case.id)
            return Response(output="yes")

    with pytest.raises(TargetShapeError, match='answers = "captured"'):
        run_of(Wrong())
    assert asked == []


def test_the_wrapper_takes_a_function_and_not_a_target_with_members() -> None:
    """It would hide what the object declares beside its answers."""
    # A function with an argument already given is a function.
    assert run_of(replays_captured(functools.partial(said_yes))).answers == "captured"
    with pytest.raises(TargetShapeError, match="takes a function"):
        replays_captured(Captured())


def test_a_re_judge_carries_what_its_source_declared() -> None:
    later = "2026-12-20T11:00:00+00:00"
    for target, answers in ((Captured(), "captured"), (said_yes, None)):
        again = rejudge(suite(), run_of(target), key="k", created_at=later)
        assert again.answers == answers


# -- the reading ------------------------------------------------------------- #


def verdict() -> Verdict:
    return Verdict(
        score=Score(name="llm_rubric", score=0.9),
        assertion_id="id",
        status="pass",
        threshold=0.7,
        tolerance=0.0,
        reason="r",
        judged=True,
    )


ASKED = CaseResult("asked", (verdict(),))
SAID_CASE = CaseResult(
    "said",
    (verdict(),),
    reviewed=Reviewed(check="llm_rubric", assertion_id="id", good=True),
)
BAND = CaseResult(
    "band",
    (verdict(),),
    calibration=CalibrationBand(
        check="llm_rubric", low=0.8, high=0.95, assertion_id="id"
    ),
)


def held(*results: CaseResult, **fields: Any) -> Run:
    return Run(
        tenant="acme",
        environment="dev",
        suite="qa",
        config_hash="c",
        created_at="2026-12-20T10:00:00+00:00",
        results=results,
        **fields,
    )


FROM = "2026-12-19T10-00-00-00-00-c"


@pytest.mark.parametrize(
    ("run", "named", "kind"),
    [
        (held(ASKED), (), "system"),
        # A mixed suite measured the system, on the case that asked.
        (held(ASKED, SAID_CASE, BAND), (), "system"),
        # No case at all: nothing was judged, and nothing is claimed of it.
        (held(), (), "system"),
        (held(SAID_CASE), ("no_case_asked",), "before_the_run"),
        (held(BAND), ("no_case_asked",), "before_the_run"),
        (held(SAID_CASE, BAND), ("no_case_asked",), "before_the_run"),
        (held(ASKED, answers="captured"), ("captured",), "before_the_run"),
        # Its answers are the system's, judged again.
        (held(ASKED, rejudged_from=FROM), ("rejudged",), "system"),
        (
            held(ASKED, rejudged_from=FROM, answers="captured"),
            ("rejudged", "captured"),
            "before_the_run",
        ),
        (
            held(SAID_CASE, rejudged_from=FROM, rejudged_only="reviewed"),
            ("rejudged", "reviewed_round", "no_case_asked"),
            "before_the_run",
        ),
    ],
)
def test_one_function_answers_and_names_the_facts(
    run: Run, named: tuple[str, ...], kind: str
) -> None:
    found = measured_the_system(run)
    assert found.facts == named
    assert bool(found) is (named == ())
    assert found.answers_from == kind


def test_one_function_decides_both_refusals() -> None:
    system, captured = held(ASKED), held(ASKED, answers="captured")
    a_round = held(SAID_CASE, rejudged_from=FROM, rejudged_only="reviewed")
    again = held(ASKED, rejudged_from=FROM)
    assert unpairable(system, None) is None
    assert unpairable(captured, None) is None
    assert unpairable(system, system) is None
    assert unpairable(captured, captured) is None
    # A re-judge of a measured run pairs with a measured reference.
    assert unpairable(again, system) is None
    assert unpairable(captured, system) == "run_before"
    assert unpairable(system, captured) == "reference_before"
    # The round first, whatever the other side is, and with none.
    assert unpairable(a_round, None) == "reviewed_round"
    assert unpairable(a_round, system) == "reviewed_round"
    assert unpairable(a_round, held(SAID_CASE)) == "reviewed_round"


def test_the_core_refuses_across_kinds_unless_it_replaces_the_reference() -> None:
    system, captured = held(ASKED), held(ASKED, answers="captured")
    for run, reference in ((system, captured), (captured, system)):
        with pytest.raises(UnpairableRunError, match="asked the system"):
            compare(run, reference)
        assert compare(run, reference, across_kinds=True).deltas


def test_explain_says_it_first_and_once() -> None:
    for run in (held(ASKED, answers="captured"), held(SAID_CASE, BAND)):
        found = facts(run, declared=None)
        kinds = [getattr(fact, "kind", None) for fact in found]
        assert kinds.count("given_before") == 1
        assert kinds[0] == "given_before"


# -- the document ------------------------------------------------------------ #


@pytest.mark.parametrize("word", ["system", None, 1, ["captured"]])
def test_any_other_word_in_a_document_is_refused(word: object) -> None:
    document = json.loads(run_to_json(held(ASKED, answers="captured")))
    document["answers"] = word
    with pytest.raises(ValueError, match="answers"):
        run_from_json(json.dumps(document))
    if word is not None:  # in the value, `None` is a target that declared none
        with pytest.raises(ValueError, match="answers"):
            replace(held(ASKED), answers=word)  # type: ignore[arg-type]


def test_the_word_survives_the_document_the_redaction_and_the_projection() -> None:
    run = run_of(Captured())
    assert run_from_json(run_to_json(run)) == run
    assert redact(run, Disclosure()).answers == "captured"
    assert project_served(run, Table()).answers == "captured"
