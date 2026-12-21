"""`digline rejudge --from-suite`: another suite's recorded answers, judged here.

Two suites that measure two aspects of one output ask the target once. What a
reader then meets is a run whose `rejudged_from` names a run of another suite,
so each place that reads the key reads `rejudged_from_suite` with it.
(ADR 0083)

The store is a real one: `run`, `rejudge` and the readers, as a person types
them, over two suite files in one tenant.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.request
from dataclasses import replace
from html import escape
from pathlib import Path
from typing import Any, cast

import pytest
from tests._helpers import cli
from tests.test_projection import Table, promoted

from digline.cli import EXIT_OK, EXIT_USAGE
from digline.core import (
    Artifact,
    Contains,
    Disclosure,
    Run,
    SourceSuite,
    SystemConfig,
    compare,
    key_of,
    project,
    redact,
    rubric_comparison,
    run_from_json,
    run_to_json,
)
from digline.report import Locale, explain_text, facts, headline, render_run_html
from digline.run import (
    Case,
    ReplayError,
    Response,
    Suite,
    execute,
    rejudge,
    reviewed_round,
    source_identity,
)
from digline.store import FileResultStore, RunRef
from digline.wire import run_document

T1 = "2026-12-01T10:00:00.000000+00:00"
T2 = "2026-12-02T10:00:00.000000+00:00"

#: The suite whose runs hold the answers: one target, one check of its own.
CORRECTNESS = """\
import os
from digline.core import Contains, CostBudget
from digline.run import Case, Response, Suite

{target}
suite = Suite(
    tenant="acme",
    environment="dev",
    name="correctness",
    assertions=[Contains(needle="yes")],
    cases=[Case(id="one"), Case(id="two"), Case(id="only-here")],
    record_responses=True,
    artifacts={artifacts},
)
"""

#: The suite that judges them: the same target, two of the cases.
POLICY = """\
import os
from digline.core import Contains, CostBudget, LlmRubric, JudgeReply
from digline.run import Case, Response, Suite

{target}

def judge(prompt):
    with open("judged", "a") as asked:
        asked.write("x")
    return JudgeReply(score=0.9, reason="r")


suite = Suite(
    tenant="acme",
    environment="dev",
    name="policy",
    assertions=[
        LlmRubric(rubric="polite?", judge=judge, threshold=0.5, tolerance=0.0),
        CostBudget(max_usd={budget}, tolerance=0.0),
    ],
    cases=[Case(id="one"), Case(id="two"), *{more}],
    record_responses=True,
    artifacts={artifacts},
)
"""

FUNCTION = """\
def target(case):
    with open("asked", "a") as asked:
        asked.write("x")
    return Response(output="yes", input="?", cost_usd=0.01)
"""

CONFIGURED = """\
class Target:
    config = {{"provider": "openai", "model": "{model}"}}

    def __call__(self, case):
        return Response(output="yes", input="?", cost_usd=0.01)


target = Target()
"""


def write(
    root: Path,
    *,
    target: str = FUNCTION,
    other: str | None = None,
    files: str = "[]",
    other_files: str | None = None,
    budget: str = "0.02",
    more: str = "()",
) -> None:
    (root / "correctness.py").write_text(
        CORRECTNESS.format(target=target, artifacts=files), encoding="utf-8"
    )
    (root / "policy.py").write_text(
        POLICY.format(
            target=other or target,
            artifacts=files if other_files is None else other_files,
            budget=budget,
            more=more,
        ),
        encoding="utf-8",
    )


def ran(root: Path, suite: str, *extra: str) -> str:
    done = cli(root, "run", "--suite", suite, *extra)
    assert done.returncode == EXIT_OK, done.stderr
    return done.stdout.strip()


def again(
    root: Path, *extra: str, run: str = "latest"
) -> subprocess.CompletedProcess[str]:
    return cli(
        root,
        *("rejudge", "--suite", "policy.py"),
        *("--from-suite", "correctness", "--run", run, *extra),
    )


def document(root: Path, suite: str, key: str) -> dict[str, Any]:
    path = root / ".digline" / "acme" / "runs" / suite / f"{key}.json"
    return cast("dict[str, Any]", json.loads(path.read_text(encoding="utf-8")))


def asked(root: Path, name: str) -> int:
    path = root / name
    return len(path.read_text()) if path.exists() else 0


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write(tmp_path)
    return tmp_path


# --------------------------------------------------------------------------- #
# What it writes
# --------------------------------------------------------------------------- #


def test_another_suites_answers_are_judged_and_the_target_is_not_asked(
    root: Path,
) -> None:
    source = ran(root, "correctness.py")
    assert asked(root, "asked") == 3
    done = again(root)
    assert done.returncode == EXIT_OK, done.stderr
    assert asked(root, "asked") == 3
    key = done.stdout.strip()
    written = document(root, "policy", key)
    assert written["suite"] == "policy"
    assert written["rejudged_from"] == source
    assert written["rejudged_from_suite"] == {"suite": "correctness", "verified": []}
    # Its own cases, and not the one the source alone declares.
    assert [case["case_id"] for case in written["results"]] == ["one", "two"]
    # The target's line is zero calls, and the judge's is what it spent.
    assert written["usage"]["target"]["calls"] == 0
    assert (
        f"digline: the answers are those of {source} of suite 'correctness', paired "
        "by case id. That the target is the same is declared, not verified."
    ) in done.stderr


@pytest.mark.parametrize(("budget", "status"), [("0.02", "pass"), ("0.005", "fail")])
def test_a_cost_budget_reads_what_the_source_measured(
    root: Path, budget: str, status: str
) -> None:
    write(root, budget=budget)
    ran(root, "correctness.py")
    written = document(root, "policy", again(root).stdout.strip())
    (found,) = {
        verdict["status"]
        for case in written["results"]
        for verdict in case["verdicts"]
        if verdict["assertion"] == "cost_budget"
    }
    assert found == status


def test_a_re_judge_of_its_own_suite_writes_no_such_key(root: Path) -> None:
    """Absent is *this suite's*, as on every document before schema 27."""
    key = ran(root, "policy.py")
    done = cli(root, "rejudge", "--suite", "policy.py", "--run", key)
    assert done.returncode == EXIT_OK, done.stderr
    written = document(root, "policy", done.stdout.strip())
    assert written["rejudged_from"] == key
    assert "rejudged_from_suite" not in written


# --------------------------------------------------------------------------- #
# Whether the two suites ask one target
# --------------------------------------------------------------------------- #


def gpt(model: str) -> str:
    return CONFIGURED.format(model=model)


def test_one_configuration_and_one_file_are_both_verified(root: Path) -> None:
    (root / "prompt.md").write_text("answer", encoding="utf-8")
    write(root, target=gpt("a"), files='["prompt.md"]')
    ran(root, "correctness.py")
    done = again(root)
    assert done.returncode == EXIT_OK, done.stderr
    written = document(root, "policy", done.stdout.strip())
    assert written["rejudged_from_suite"]["verified"] == ["artifacts", "target_config"]
    assert "configuration and files were checked against that run's" in done.stderr


def test_another_model_is_refused_before_a_judge_is_paid(root: Path) -> None:
    write(root, target=gpt("a"), other=gpt("b"))
    ran(root, "correctness.py")
    done = again(root)
    assert done.returncode == EXIT_USAGE
    assert "target_config: model is 'b' in this suite's target and 'a' in" in (
        done.stderr
    )
    assert asked(root, "judged") == 0
    assert not (root / ".digline/acme/runs/policy").exists()


def test_a_prompt_edited_since_is_refused(root: Path) -> None:
    (root / "prompt.md").write_text("answer", encoding="utf-8")
    write(root, files='["prompt.md"]')
    ran(root, "correctness.py")
    (root / "prompt.md").write_text("answer briefly", encoding="utf-8")
    done = again(root)
    assert done.returncode == EXIT_USAGE
    assert "artifacts: prompt.md holds another text than run" in done.stderr
    assert asked(root, "judged") == 0


SET_UP = SystemConfig(values={"provider": "openai", "model": "a"}, reported="declared")


def source_run(**fields: Any) -> Run:
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="correctness",
        assertions=[Contains(needle="yes")],
        cases=[Case(id="one")],
        record_responses=True,
    )
    made = execute(suite, lambda case: Response(output="yes"), created_at=T1)
    return replace(made, digline_version="1.11.0", **fields)


def prompt(text: str) -> Artifact:
    return Artifact(sha=f"{len(text):064x}", text=text)


@pytest.mark.parametrize(
    ("there", "here", "verified"),
    [
        (SET_UP, SET_UP, ("target_config",)),
        # What the provider answered is not what a target declares before a call.
        (
            replace(SET_UP, values={**SET_UP.values, "resolved_model": "a-1"}),
            SET_UP,
            ("target_config",),
        ),
        # One side recorded nothing: the person's word, and no refusal.
        (SystemConfig(reported="nothing"), SET_UP, ()),
        (SET_UP, SystemConfig(reported="answer"), ()),
        (SystemConfig(), SystemConfig(), ()),
        # A named endpoint is never compared in clear, so it is not verified.
        (
            replace(SET_UP, values={**SET_UP.values, "base_url": "https://one.test"}),
            replace(SET_UP, values={**SET_UP.values, "base_url": "https://two.test"}),
            (),
        ),
    ],
)
def test_the_configuration_is_verified_where_both_sides_recorded_it(
    there: SystemConfig, here: SystemConfig, verified: tuple[str, ...]
) -> None:
    found = source_identity(
        source_run(target_config=there), target_config=here, artifacts={}
    )
    assert (found.suite, found.verified) == ("correctness", verified)


@pytest.mark.parametrize(
    ("here", "said"),
    [
        ({"provider": "openai", "model": "b", "temperature": 0.0}, "model is 'b'"),
        ({"provider": "openai", "model": "a"}, "temperature is nothing"),
        (
            {"provider": "openai", "model": "a", "temperature": 0.0, "seed": 1},
            "seed is 1",
        ),
    ],
)
def test_a_field_that_differs_is_named(here: dict[str, Any], said: str) -> None:
    with pytest.raises(ReplayError, match=said):
        source_identity(
            source_run(
                target_config=replace(
                    SET_UP, values={**SET_UP.values, "temperature": 0.0}
                )
            ),
            target_config=SystemConfig(values=here),
            artifacts={},
        )


@pytest.mark.parametrize(
    ("there", "here", "said"),
    [
        ({"p": prompt("a")}, {"p": prompt("ab")}, "p holds another text than"),
        ({"p": prompt("a")}, {"q": prompt("a")}, "p is not under test here and is in"),
        (
            {"p": prompt("a")},
            {"p": prompt("a"), "q": prompt("a")},
            "q is under test here and not in",
        ),
    ],
)
def test_a_file_that_differs_is_named(
    there: dict[str, Artifact], here: dict[str, Artifact], said: str
) -> None:
    with pytest.raises(ReplayError, match=said):
        source_identity(
            source_run(artifacts=there), target_config=SystemConfig(), artifacts=here
        )


def test_files_on_one_side_alone_are_not_verified() -> None:
    """A suite that declared none recorded none, and nothing tells the two
    apart: not a difference, and not a check either."""
    for there, here in (({"p": prompt("a")}, {}), ({}, {"p": prompt("a")})):
        found = source_identity(
            source_run(artifacts=there),
            target_config=SystemConfig(),
            artifacts=here,
        )
        assert found.verified == ()


# --------------------------------------------------------------------------- #
# What is refused, each with 64 and before a judge is paid
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("args", "said"),
    [
        (("--from-suite", "policy"), "which is the suite of --suite: leave it out"),
        (("--from-suite", "correctness", "--reviewed"), "ask for two things"),
        (("--from-suite", "../correctness"), "PathRefusedError"),
        (("--from-suite", "nobody"), "no runs stored for suite 'nobody'"),
    ],
)
def test_a_request_that_makes_no_sense_is_refused(
    root: Path, args: tuple[str, ...], said: str
) -> None:
    ran(root, "correctness.py")
    ran(root, "policy.py")
    before = asked(root, "judged")
    done = cli(root, "rejudge", "--suite", "policy.py", "--run", "latest", *args)
    assert done.returncode == EXIT_USAGE, done.stderr
    assert said in done.stderr, done.stderr
    assert asked(root, "judged") == before


def test_a_run_the_other_suite_does_not_hold_is_refused(root: Path) -> None:
    ran(root, "correctness.py")
    mine = ran(root, "policy.py")
    done = again(root, run=mine)
    assert done.returncode == EXIT_USAGE
    assert mine in done.stderr


def test_a_case_the_other_suite_never_asked_is_refused(root: Path) -> None:
    write(root, more='(Case(id="three"),)')
    ran(root, "correctness.py")
    done = again(root)
    assert done.returncode == EXIT_USAGE
    assert "case 'three' has no recorded answer in the stored run" in done.stderr
    assert asked(root, "judged") == 0


def test_a_replays_own_refusal_comes_before_the_comparison_of_targets(
    root: Path,
) -> None:
    """A case never asked and another model: the order a replay always had."""
    write(root, target=gpt("a"), other=gpt("b"), more='(Case(id="three"),)')
    ran(root, "correctness.py")
    done = again(root)
    assert done.returncode == EXIT_USAGE
    assert "case 'three' has no recorded answer" in done.stderr
    assert "target_config" not in done.stderr


def test_a_partial_measurement_is_refused_by_its_key(root: Path) -> None:
    partial = ran(root, "correctness.py", "--case", "one", "--case", "two")
    done = again(root, run=partial)
    assert done.returncode == EXIT_USAGE
    assert "is a partial measurement" in done.stderr


def test_a_run_of_another_suite_nobody_declared_is_refused() -> None:
    """A caller of the function, who would write a key its reader looks for in
    the wrong suite. The control is the same call with the declaration."""
    source = source_run()
    policy = Suite(
        tenant="acme",
        environment="dev",
        name="policy",
        assertions=[Contains(needle="yes")],
        cases=[Case(id="one")],
    )
    key = key_of(source.created_at, source.config_hash)
    with pytest.raises(ReplayError, match="is of suite 'correctness'"):
        rejudge(policy, source, key=key, created_at=T2)
    with pytest.raises(ReplayError, match="is of suite 'correctness'"):
        reviewed_round(policy, source)
    # Another tenant's run is refused as that, before any suite's name.
    foreign = replace(source, tenant="other")
    for call in (
        lambda: rejudge(policy, foreign, key=key, created_at=T2),
        lambda: reviewed_round(policy, foreign),
    ):
        with pytest.raises(ReplayError, match="does not cross a perimeter"):
            call()
    made = rejudge(
        policy, source, key=key, created_at=T2, from_suite=SourceSuite("correctness")
    )
    assert made.rejudged_from_suite == SourceSuite("correctness")


# --------------------------------------------------------------------------- #
# Which run `latest` is
# --------------------------------------------------------------------------- #


def test_latest_is_the_other_suites_newest_run_that_measured(root: Path) -> None:
    source = ran(root, "correctness.py")
    replayed = cli(root, "rejudge", "--suite", "correctness.py", "--run", source)
    partial = ran(root, "correctness.py", "--case", "one")
    done = again(root)
    written = document(root, "policy", done.stdout.strip())
    assert written["rejudged_from"] == source
    (note,) = [line for line in done.stderr.splitlines() if line.startswith("note")]
    assert note.startswith("note: suite 'correctness': ")
    assert replayed.stdout.strip() in note and partial in note


def test_the_run_is_not_this_suites_latest(root: Path) -> None:
    ran(root, "correctness.py")
    mine = ran(root, "policy.py")
    made = again(root).stdout.strip()
    compared = cli(root, "explain", "--suite", "policy.py", "--run", "latest")
    assert made in compared.stderr
    source = document(root, "policy", made)["rejudged_from"]
    where = cli(root, "where", "--tenant", "acme", "--suite", "policy.py")
    assert f"a replay of {source} of suite 'correctness', which asked" in where.stdout
    assert mine in where.stdout


# --------------------------------------------------------------------------- #
# What a re-judge already was, held across suites
# --------------------------------------------------------------------------- #

PROMOTE = re.compile(r"promote --suite \S+ --run (\S+)")


@pytest.fixture
def beside(root: Path) -> tuple[Path, str, str]:
    """A reference of `policy` over three cases, then the third taken out of
    the suite, its rubric's threshold moved, and a re-judge of `correctness`:
    so the cases differ from the reference and a check is unpaired."""
    write(root, more='(Case(id="three"),)')
    reference = ran(root, "policy.py")
    cli(
        root,
        *("promote", "--suite", "policy.py", "--run", reference),
        *("--replacing", "none"),
    )
    write(root)
    text = (root / "policy.py").read_text(encoding="utf-8")
    (root / "policy.py").write_text(
        text.replace("polite?", "polite and short?"), encoding="utf-8"
    )
    source = ran(root, "correctness.py")
    done = again(root)
    assert done.returncode == EXIT_OK, done.stderr
    return root, source, done.stdout.strip()


CASES_CHANGED = "The cases changed since the reference"


def test_no_reading_says_the_cases_changed(beside: tuple[Path, str, str]) -> None:
    root, _, key = beside
    for command in ("compare", "explain"):
        read = cli(root, command, "--suite", "policy.py", "--run", key)
        assert "paired by case id" in read.stdout, read.stderr
        assert CASES_CHANGED not in read.stdout
    # The control: a run of the suite, over the same cases, says it.
    measured = ran(root, "policy.py")
    read = cli(root, "compare", "--suite", "policy.py", "--run", measured)
    assert CASES_CHANGED in read.stdout


def test_no_reading_suggests_promoting_it(beside: tuple[Path, str, str]) -> None:
    root, _, key = beside
    report = cli(
        root,
        *("report", "--suite", "policy.py", "--run", key),
        *("--locale", "en", "--out", "r.html"),
    )
    # The comparison's own code: a check of this suite has no pair.
    assert report.returncode == 2, report.stderr
    read = [
        cli(root, "compare", "--suite", "policy.py", "--run", key).stdout,
        cli(root, "explain", "--suite", "policy.py", "--run", key).stdout,
        (root / "r.html").read_text(encoding="utf-8"),
    ]
    assert "this run is a re-judge, which cannot be" in read[0]
    for text in (*read, again(root).stderr):
        assert key not in PROMOTE.findall(text)
    # The control: the pattern finds the step a measured run is given.
    measured = ran(root, "policy.py")
    compared = cli(root, "compare", "--suite", "policy.py", "--run", measured)
    assert measured in PROMOTE.findall(compared.stdout)


def test_no_case_is_named_as_absent(beside: tuple[Path, str, str]) -> None:
    """Neither the reference's third case, nor the one the source alone asked."""
    root, _, key = beside
    read = cli(root, "compare", "--suite", "policy.py", "--run", key, "--json")
    document = json.loads(read.stdout)
    assert document["absent_cases"] == []
    explained = cli(root, "explain", "--suite", "policy.py", "--run", key)
    for text in (document["sentence"], explained.stdout):
        assert "only-here" not in text


def test_it_cannot_be_promoted_and_the_refusal_names_the_suite(
    beside: tuple[Path, str, str],
) -> None:
    root, source, key = beside
    done = cli(
        root,
        *("promote", "--suite", "policy.py", "--run", key),
        *("--replacing", "none"),
    )
    assert done.returncode == EXIT_USAGE
    assert f"{source}, a run of suite 'correctness', not from the target" in (
        done.stderr
    )


def test_compare_tells_a_program_whose_answers_they_are(
    beside: tuple[Path, str, str],
) -> None:
    root, _, key = beside
    for shape in ("headline", "full"):
        read = cli(
            root, "compare", "--suite", "policy.py", "--run", key, f"--json={shape}"
        )
        document = json.loads(read.stdout)
        assert document["rejudged"] is True
        assert document["rejudged_from_suite"] == "correctness"
    measured = ran(root, "policy.py")
    read = cli(root, "compare", "--suite", "policy.py", "--run", measured, "--json")
    assert "rejudged_from_suite" not in json.loads(read.stdout)


def test_log_says_which_suite_the_source_is_of(beside: tuple[Path, str, str]) -> None:
    root, source, key = beside
    own = cli(root, "rejudge", "--suite", "policy.py", "--run", "latest")
    assert own.returncode == EXIT_OK, own.stderr
    said = cli(root, "log", "--suite", "policy.py").stdout
    assert f"{key} re-judged {source} of suite 'correctness' and asked" in said
    document = json.loads(cli(root, "log", "--suite", "policy.py", "--json").stdout)
    assert {r["key"]: r["source_suite"] for r in document["replays"]} == {
        key: "correctness",
        own.stdout.strip(): None,
    }


def test_the_pages_name_the_suite(beside: tuple[Path, str, str]) -> None:
    root, source, key = beside
    process = subprocess.Popen(
        [sys.executable, "-u", "-m", "digline.cli", "view", "--suite", "policy.py"]
        + ["--port", "0", "--allow-promote"],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        line = process.stdout.readline()
        assert "http://" in line, line
        base = line.split()[3].split("?")[0]
        bodies: list[str] = []
        for path in ("", f"compare?run={key}"):
            with urllib.request.urlopen(f"{base}{path}", timeout=10) as page:
                bodies.append(page.read().decode("utf-8"))
    finally:
        process.terminate()
        process.wait(timeout=10)
    named = escape(f"{source} of suite 'correctness'")
    assert f"recorded answers of {named}, and never" in bodies[0]
    assert named in bodies[1]


def a_re_judge(source: SourceSuite | None, **fields: Any) -> Run:
    run = source_run()
    return replace(
        run,
        suite="policy",
        rejudged_from=key_of(run.created_at, run.config_hash),
        rejudged_from_suite=source,
        created_at=T2,
        **fields,
    )


@pytest.mark.parametrize(
    ("locale", "opening"),
    [
        ("en", "replayed from a run of suite 'correctness', paired by case id"),
        (
            "it",
            "riascoltate da una esecuzione della suite 'correctness', abbinate per id",
        ),
    ],
)
@pytest.mark.parametrize(
    ("verified", "en", "it"),
    [
        (
            ("artifacts", "target_config"),
            "The target's configuration and files were checked",
            "La configurazione e i file del sistema in prova sono stati",
        ),
        (
            ("artifacts",),
            "That the target's configuration is the same is declared, not verified",
            "Che la configurazione del sistema in prova sia la stessa è dichiarato",
        ),
        (
            ("target_config",),
            "That the files under test are the same is declared, not verified",
            "Che i file in prova siano gli stessi è dichiarato, non verificato",
        ),
        (
            (),
            "That the target is the same is declared, not verified",
            "Che il sistema in prova sia lo stesso è dichiarato, non verificato",
        ),
    ],
)
def test_compare_and_explain_say_what_was_checked_in_both_languages(
    locale: Locale, opening: str, verified: Any, en: str, it: str
) -> None:
    run = a_re_judge(SourceSuite("correctness", verified))
    reference = replace(a_re_judge(None), rejudged_from=None, promoted_at=T1)
    comparison = compare(run, reference)
    said = headline(comparison, run, reference, locale=locale, declared=None).sentence
    read = "\n".join(explain_text(facts(run, comparison), locale=locale))
    for text in (said, read):
        assert opening in text
        assert (en if locale == "en" else it) in text
    page = render_run_html(run, locale=locale)
    of = "of suite" if locale == "en" else "della suite"
    assert escape(f"{run.rejudged_from} {of} 'correctness'") in page


# --------------------------------------------------------------------------- #
# No comparison of two rubrics across suites
# --------------------------------------------------------------------------- #

REVIEWED = """\
from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, ReviewedAnswer, Suite


def judge(prompt):
    return JudgeReply(score={score}, reason="r")


suite = Suite(
    tenant="acme",
    environment="dev",
    name="{name}",
    assertions=[
        LlmRubric(rubric="{name}?", judge=judge, threshold=0.5, tolerance=0.0)
    ],
    cases=[
        Case(id="one"),
        Case(
            id="reviewed",
            reviewed_answer=ReviewedAnswer(
                output="yes", check="llm_rubric", good=True, input="?"
            ),
        ),
    ],
    record_responses=True,
    samples=2,
    min_agreement="2/2",
)


def target(case):
    return Response(output="yes", input="?")
"""


def test_two_suites_rubrics_of_one_name_are_not_compared(tmp_path: Path) -> None:
    """Both hold the reviewed answer and an `llm_rubric`, and the two disagree
    about it. The control is the same pair of runs without the declaration."""
    for name, score in (("correctness", "0.9"), ("policy", "0.1")):
        (tmp_path / f"{name}.py").write_text(
            REVIEWED.format(name=name, score=score), encoding="utf-8"
        )
    source = ran(tmp_path, "correctness.py")
    key = again(tmp_path).stdout.strip()
    read = cli(tmp_path, "explain", "--suite", "policy.py", "--run", key)
    assert "paired by case id" in read.stdout
    assert "Read against" not in read.stdout
    assert "re-judged from" not in read.stdout
    document = cli(tmp_path, "explain", "--suite", "policy.py", "--run", key, "--json")
    assert '"rubrics"' not in document.stdout

    store = FileResultStore(tmp_path)
    earlier = store.read_run(RunRef(tenant="acme", suite="correctness", key=source))
    later = store.read_run(RunRef(tenant="acme", suite="policy", key=key))
    assert rubric_comparison(earlier, later) is None
    own = rubric_comparison(earlier, replace(later, rejudged_from_suite=None))
    assert own is not None and len(own.changes) == 1


# --------------------------------------------------------------------------- #
# Deleting the source
# --------------------------------------------------------------------------- #


def test_deleting_the_source_removes_the_re_judge_in_the_other_suite(
    beside: tuple[Path, str, str],
) -> None:
    root, source, key = beside
    own = ran(root, "policy.py")
    done = cli(root, "delete", "--suite", "correctness.py", "--run", source)
    assert done.returncode == EXIT_OK, done.stderr
    assert f"removed replay {key} of suite policy" in done.stdout
    held = {path.stem for path in (root / ".digline/acme/runs/policy").glob("*.json")}
    assert key not in held and own in held


def test_a_run_of_another_suite_under_the_same_key_takes_nothing_with_it(
    tmp_path: Path,
) -> None:
    """Two suites hold a run under one key, and a third re-judged one of them:
    the pair says which. Then the chain goes on through the re-judge, whose own
    re-judge names no suite. (ADR 0083 §5, §9)"""
    store = FileResultStore(tmp_path)
    source = source_run()
    for suite in ("correctness", "style"):
        store.write_run(replace(source, suite=suite))
    key = key_of(source.created_at, source.config_hash)
    crossed = a_re_judge(SourceSuite("correctness"))
    ref = store.write_run(crossed)
    leaf = replace(
        crossed,
        created_at="2026-12-03T10:00:00.000000+00:00",
        rejudged_from=ref.key,
        rejudged_from_suite=None,
    )
    second = store.write_run(leaf)

    other = store.delete_run(RunRef(tenant="acme", suite="style", key=key))
    assert other.run.document and other.replays == ()
    removed = store.delete_run(RunRef(tenant="acme", suite="correctness", key=key))
    assert [replay.ref.key for replay in removed.replays] == [second.key, ref.key]


@pytest.mark.parametrize("named", ["policy", "elsewhere"])
def test_a_re_judge_of_a_misfiled_one_is_found_by_either_suite(
    tmp_path: Path, named: str
) -> None:
    """The middle of the chain declares `policy` and sits under `elsewhere`:
    what re-judged it may name either, and goes with it."""
    store = FileResultStore(tmp_path)
    source = source_run()
    ref = store.write_run(source)
    middle = store.write_run(a_re_judge(SourceSuite("correctness")))
    leaf = store.write_run(
        replace(
            a_re_judge(None),
            suite="third",
            rejudged_from_suite=SourceSuite(named),
            created_at="2026-12-03T10:00:00.000000+00:00",
            rejudged_from=middle.key,
        )
    )
    runs = tmp_path / ".digline" / "acme" / "runs"
    (runs / "elsewhere").mkdir()
    (runs / "policy" / f"{middle.key}.json").rename(
        runs / "elsewhere" / f"{middle.key}.json"
    )
    removed = store.delete_run(ref)
    assert [replay.ref.key for replay in removed.replays] == [leaf.key, middle.key]


# --------------------------------------------------------------------------- #
# The document
# --------------------------------------------------------------------------- #


def test_it_is_written_read_redacted_and_projected() -> None:
    run = a_re_judge(SourceSuite("correctness", ("target_config", "artifacts")))
    assert run.rejudged_from_suite is not None
    assert run.rejudged_from_suite.verified == ("artifacts", "target_config")
    assert run_from_json(run_to_json(run)) == run
    kept = redact(run, Disclosure())
    assert kept.rejudged_from_suite == run.rejudged_from_suite
    reference = replace(
        promoted(),
        rejudged_from=run.rejudged_from,
        rejudged_from_suite=run.rejudged_from_suite,
    )
    assert project(reference, Table()).rejudged_from_suite == run.rejudged_from_suite


def test_the_wire_says_the_suite_and_what_was_checked() -> None:
    run = a_re_judge(SourceSuite("correctness", ("artifacts",)))
    assert run_document(run, Disclosure())["rejudged_from_suite"] == {
        "suite": "correctness",
        "verified": ["artifacts"],
    }


@pytest.mark.parametrize(
    ("wrong", "said"),
    [
        (None, "must be an object"),
        ("correctness", "must be an object"),
        ({"verified": []}, "must be an object"),
        ({"suite": "correctness"}, "must be an object"),
        ({"suite": "correctness", "verified": "artifacts"}, "must be an object"),
        ({"suite": "correctness", "verified": [1]}, "a list of words"),
        ({"suite": "correctness", "verified": ["judge"]}, "not one of digline's"),
        ({"suite": "", "verified": []}, "must not be empty"),
        ({"suite": "policy", "verified": []}, "the run's own suite"),
    ],
)
def test_a_document_that_says_it_wrong_is_refused(wrong: object, said: str) -> None:
    raw = json.loads(run_to_json(a_re_judge(SourceSuite("correctness"))))
    raw["rejudged_from_suite"] = wrong
    with pytest.raises(ValueError, match=said):
        run_from_json(json.dumps(raw))


def test_a_source_suite_without_a_source_run_is_refused() -> None:
    raw = json.loads(run_to_json(a_re_judge(SourceSuite("correctness"))))
    del raw["rejudged_from"]
    with pytest.raises(ValueError, match="declares no rejudged_from"):
        run_from_json(json.dumps(raw))
