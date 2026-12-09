"""A case asked no check is judged, with an empty outcome.

A check that reads its value from a key of the case's `expect` is not asked of
a case that does not declare the key (ADR 0069 §2). A case whose every check is
of that kind holds no verdict, and the driver writes it so. It is not a case
that could not be judged: no check was there to fail to answer. So it counts as
judged, as it did before 1.6.0, and a run of such cases beside judged ones
exits `0` from `compare` against its own reference.

*Could not be judged* stays what it was: at least one check was there and
could not answer, because a judge was down or a check raised. And a run in
which no case that counts holds a `pass` or a `fail` still judged nothing:
a case asked no check measured nothing either, and a run of them only is not a
measurement (fixed decision 3). (ADR 0049 §3, as amended 2026-12-07 and
corrected the same day)
"""

from __future__ import annotations

import json
from pathlib import Path

from tests._helpers import cli

from digline.cli import EXIT_OK, EXIT_UNJUDGED
from digline.core import (
    CaseResult,
    Declared,
    Run,
    Score,
    Verdict,
    case_judged,
    nothing_judged,
    unjudged_cases,
)

# One check, read from a key of `expect`. Case `x` declares the key and passes;
# case `y` declares no `expect`, so it is asked nothing and holds no verdict.
SUITE = """
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme-bank",
    environment="staging",
    name="keyed",
    assertions=[Contains(needle_from="must")],
    cases=[
        Case(id="x", expect={"must": "Rome"}),
        Case(id="y"),
    ],
)


def target(case):
    return Response(output="Rome")
"""

# The same check, and no case declares its key: every case is asked nothing.
NONE_ASKED_SUITE = SUITE.replace(
    'Case(id="x", expect={"must": "Rome"})', 'Case(id="x")'
)


def a_run(*cases: CaseResult) -> Run:
    return Run(
        suite="s",
        tenant="t",
        environment="e",
        created_at="2026-12-07T00:00:00+00:00",
        config_hash="0" * 16,
        results=list(cases),
    )


def test_a_case_that_holds_no_verdict_is_judged() -> None:
    empty = CaseResult(case_id="y", verdicts=())
    assert case_judged(empty)
    assert unjudged_cases(a_run(empty)) == 0


def test_a_run_of_cases_asked_no_check_only_still_judged_nothing() -> None:
    """Judged, and nothing measured: no case that counts holds a `pass` or a
    `fail`, so the run is not a measurement and is not green."""
    run = a_run(
        CaseResult(case_id="x", verdicts=()), CaseResult(case_id="y", verdicts=())
    )
    declared = Declared(subject=frozenset({"x", "y"}), watching=frozenset())
    assert nothing_judged(run, declared)
    assert nothing_judged(run, None)
    assert unjudged_cases(run) == 0


def _key(stdout: str) -> str:
    lines = stdout.strip().splitlines()
    assert len(lines) == 1, stdout
    return lines[0]


def test_compare_against_its_own_reference_exits_zero(repo: Path) -> None:
    """Run, promote, run again, compare: every case was judged, nothing moved.
    On 1.6.0 `compare` exited `2` here and said *1 of 2 cases judged*."""
    (repo / "suite_keyed.py").write_text(SUITE, encoding="utf-8")
    first = cli(repo, "run", "--suite", "suite_keyed.py")
    assert first.returncode == EXIT_OK, first.stderr
    promoted = cli(
        repo,
        "promote",
        "--suite",
        "suite_keyed.py",
        "--run",
        _key(first.stdout),
        "--replacing",
        "none",
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr
    second = cli(repo, "run", "--suite", "suite_keyed.py")
    assert second.returncode == EXIT_OK, second.stderr

    stored = json.loads(
        (
            repo
            / ".digline"
            / "acme-bank"
            / "runs"
            / "keyed"
            / f"{_key(second.stdout)}.json"
        ).read_text(encoding="utf-8")
    )
    held = {case["case_id"]: len(case["verdicts"]) for case in stored["results"]}
    assert held == {"x": 1, "y": 0}, "the probe needs a case that holds no verdict"

    key = _key(second.stdout)
    compared = cli(repo, "compare", "--suite", "suite_keyed.py", "--run", key)
    assert compared.returncode == EXIT_OK, compared.stdout + compared.stderr
    assert "could not be" not in compared.stdout

    head = json.loads(
        cli(repo, "compare", "--suite", "suite_keyed.py", "--run", key, "--json").stdout
    )
    assert head["unjudged"] == 0
    assert head["nothing_judged"] is False
    assert head["exit_code"] == EXIT_OK


def test_a_run_whose_every_case_was_asked_no_check_exits_two(repo: Path) -> None:
    (repo / "suite_none.py").write_text(NONE_ASKED_SUITE, encoding="utf-8")
    ran = cli(repo, "run", "--suite", "suite_none.py")
    assert ran.returncode == EXIT_UNJUDGED, ran.stderr
    assert "None of the cases this suite measures was judged" in ran.stderr


def test_the_report_counts_it_apart_from_a_pass() -> None:
    """The report's tally counts cases and checks apart, so a case asked no
    check shows as a case with no check under it, never as one more pass: two
    cases, one check, none that could not be judged."""
    from digline.report.render import run_tally

    run = a_run(
        CaseResult(
            case_id="x",
            verdicts=(
                Verdict(
                    score=Score(name="contains", score=1.0),
                    threshold=0.5,
                    status="pass",
                    reason="found",
                    assertion_id="id-c",
                ),
            ),
        ),
        CaseResult(case_id="y", verdicts=()),
    )
    tally = run_tally(run)
    assert (tally.cases, tally.checks, tally.unjudged, tally.suspended) == (2, 1, 0, 0)
    assert tally.asked_nothing == 1


def _passed(case_id: str) -> CaseResult:
    return CaseResult(
        case_id=case_id,
        verdicts=(
            Verdict(
                score=Score(name="contains", score=1.0),
                threshold=0.5,
                status="pass",
                reason="found",
                assertion_id="id-c",
            ),
        ),
    )


def test_the_tally_counts_only_judged_cases_that_hold_no_verdict() -> None:
    """A suspended case also holds no verdict, and it is set aside, not asked
    nothing; an errored case holds a verdict. Neither is counted here."""
    from digline.report.render import run_tally

    errored = CaseResult(
        case_id="e",
        verdicts=(
            Verdict(
                score=Score(name="contains", score=None),
                threshold=0.5,
                status="error",
                reason="down",
                assertion_id="id-c",
            ),
        ),
    )
    suspended = CaseResult(
        case_id="s",
        verdicts=(),
        suspended="flaky",
    )
    run = a_run(_passed("x"), errored, suspended, CaseResult(case_id="y", verdicts=()))
    tally = run_tally(run)
    assert (tally.unjudged, tally.suspended, tally.asked_nothing) == (1, 1, 1)
    assert run_tally(a_run(_passed("x"))).asked_nothing == 0


def test_the_report_names_them_only_when_there_are_some() -> None:
    from digline.report.render import render_run_html

    run = a_run(_passed("x"), CaseResult(case_id="y", verdicts=()))
    english = render_run_html(run, locale="en")
    assert "<li>cases asked no check <b>1</b></li>" in english
    italian = render_run_html(run, locale="it")
    assert "<li>casi a cui nessun controllo è posto <b>1</b></li>" in italian
    clean = render_run_html(a_run(_passed("x")), locale="en")
    assert "<li>cases set aside <b>0</b></li>" in clean, "the probe lost the tally"
    assert "asked no check" not in clean
