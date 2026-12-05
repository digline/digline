"""What passing every sample does not rule out. (P-1790)

*3 of 3 passed* is no evidence of a failure rate of zero. Where a measured
case passed every check in every sample, the report and `promote --check`
say the per-sample failure rate those passes do not exclude at 95 %: for the
run where every measured case did, and by case. The bound is the exact one
for no failure seen, `1 - 0.05 ** (1 / n)`, of which the rule of three,
`3 / n`, is the approximation for large `n`.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from tests._helpers import cli

from digline.core import CaseResult, Run, Score, Status, Verdict
from digline.report import render_run_html
from digline.report.render import failure_bound, unfailed_lines

CREATED = "2026-12-05T10:00:00+00:00"


def verdict(status: Status = "pass", **metadata: object) -> Verdict:
    return Verdict(
        score=Score(
            name="check",
            score=1.0 if status == "pass" else 0.0,
            metadata=metadata,
        ),
        threshold=0.5,
        status=status,
        reason="r",
        assertion_id="id-check",
    )


def a_run(*cases: CaseResult) -> Run:
    return Run(
        tenant="acme",
        environment="dev",
        suite="support",
        config_hash="cfg",
        created_at=CREATED,
        results=cases,
    )


def case(
    case_id: str,
    *verdicts: Verdict,
    suspended: str | None = None,
    canary: bool = False,
) -> CaseResult:
    return CaseResult(
        case_id=case_id, verdicts=verdicts, suspended=suspended, canary=canary
    )


def test_the_bound_is_the_exact_one_and_under_the_rule_of_three() -> None:
    for n in (1, 3, 10, 30, 100, 1000):
        bound = failure_bound(n)
        assert (1 - bound) ** n == pytest.approx(0.05)
        assert bound < 3 / n
    assert failure_bound(100) == pytest.approx(0.0295, abs=1e-4)
    with pytest.raises(ValueError):
        failure_bound(0)


def test_a_run_that_passed_everywhere_states_the_rate_it_does_not_exclude() -> None:
    run = a_run(case("a", verdict()), case("b", verdict()), case("c", verdict()))
    assert unfailed_lines(run, "en") == (
        "3 of 3 samples passed: that does not rule out a per-sample failure rate "
        "up to 63.2 % at 95 %.",
        "3 cases passed 1 of 1 sample(s) each (a, b, c): for any one of them that "
        "does not rule out a per-sample failure rate up to 95.0 % at 95 %.",
    )


def test_samples_count_and_a_split_pass_is_not_every_sample() -> None:
    """Three samples each: a pass whose samples all agreed counts; one that
    passed on the mean with a sample failing does not, and the run's line is
    then not said."""
    agreed = verdict(samples=3, agreement=1.0, errored_samples=0)
    split = verdict(samples=3, agreement=2 / 3, errored_samples=0)
    run = a_run(case("a", agreed), case("b", agreed), case("c", split))
    assert unfailed_lines(run, "en") == (
        "2 cases passed 3 of 3 sample(s) each (a, b): for any one of them that "
        "does not rule out a per-sample failure rate up to 63.2 % at 95 %.",
    )
    every = a_run(case("a", agreed), case("b", agreed))
    assert unfailed_lines(every, "en")[0] == (
        "6 of 6 samples passed: that does not rule out a per-sample failure rate "
        "up to 39.4 % at 95 %."
    )


def test_cases_that_measured_nothing_are_left_out() -> None:
    """A suspended case, a canary and a failing case: the canary and the
    suspension do not count, the failure keeps the run's line away."""
    run = a_run(
        case("a", verdict()),
        case("held", suspended="set aside"),
        case("watch", verdict("fail"), canary=True),
    )
    assert unfailed_lines(run, "en")[0].startswith("1 of 1 samples passed")
    failing = a_run(case("a", verdict()), case("b", verdict("fail")))
    assert unfailed_lines(failing, "en") == (
        "a passed 1 of 1 sample(s): that does not rule out a per-sample failure "
        "rate up to 95.0 % at 95 % for it.",
    )
    assert unfailed_lines(a_run(case("b", verdict("fail"))), "en") == ()


def test_the_report_carries_it_in_both_languages() -> None:
    run = a_run(case("a", verdict()))
    english = render_run_html(run, locale="en")
    assert "What passing every sample does not rule out" in english
    italian = render_run_html(run, locale="it")
    assert (
        "1 campioni su 1 passati: non esclude un tasso di fallimento per campione "
        "fino al 95.0 % al 95 %."
    ) in italian
    nothing = render_run_html(replace(run, results=()), locale="en")
    assert "does not rule out" not in nothing


SUITE_PY = """\
from digline.core import Contains
from digline.run import Case, Response, Suite


def target(case):
    return Response(output="Northwind", cost_usd=0.0)


suite = Suite(
    tenant="acme", environment="dev", name="support",
    assertions=[Contains(needle="North")],
    cases=[Case(id="one"), Case(id="two")],
)
"""


def test_promote_check_says_it_before_its_closing_line(tmp_path: Path) -> None:
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    done = cli(tmp_path, "run", "--suite", "suite.py")
    assert done.returncode == 0, done.stderr
    checked = cli(
        tmp_path,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--replacing",
        "none",
        "--check",
    )
    assert checked.returncode == 0, checked.stderr
    lines = checked.stdout.splitlines()
    assert lines[-3:] == [
        "2 of 2 samples passed: that does not rule out a per-sample failure rate "
        "up to 77.7 % at 95 %.",
        "2 cases passed 1 of 1 sample(s) each (one, two): for any one of them "
        "that does not rule out a per-sample failure rate up to 95.0 % at 95 %.",
        "nothing was written: this was promote --check",
    ]
