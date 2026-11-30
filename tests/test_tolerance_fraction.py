"""A tolerance written as a fraction of cases, read over another count.
(P-1734)

`tolerance="2/21"` on an aggregate reads as *two cases of twenty-one*, and is
that only while the aggregate counts twenty-one. Proposed by a judged suite on
a Java application, whose suite grew from 21 cases to 27 under a tolerance
written for 21: `compare` says so, on standard error, and moves nothing.
"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

from tests._helpers import cli

from digline.cli import EXIT_OK
from digline.core import Accuracy, Contains, EvaluatorInputs, Run
from digline.core.aggregate import CaseOutcome, expand_by_group
from digline.report.render import tolerance_fraction_lines


def outcomes(count: int) -> list[CaseOutcome]:
    check = Contains(needle="yes")
    verdict = check(EvaluatorInputs(output="yes"))
    return [CaseOutcome(f"c{i}", "positive", verdict) for i in range(count)]


def a_run(metric: Accuracy, count: int) -> Run:
    return Run(
        tenant="acme",
        environment="dev",
        suite="qa",
        config_hash="h",
        created_at="2026-11-30T00:00:00+00:00",
        aggregate=(metric(outcomes(count)),),
    )


def test_the_fraction_is_kept_as_written_outside_the_identity() -> None:
    written = Accuracy(over="contains", threshold=0.5, tolerance="4/42")
    number = Accuracy(over="contains", threshold=0.5, tolerance=4 / 42)
    assert written.tolerance_written == "4/42"
    assert number.tolerance_written is None
    assert written.tolerance == number.tolerance
    assert written.identity == number.identity
    assert (
        Accuracy(
            over="contains", threshold=0.5, tolerance=Fraction(2, 21)
        ).tolerance_written
        == "2/21"
    )


def test_a_count_other_than_the_denominator_is_said() -> None:
    metric = Accuracy(over="contains", threshold=0.5, tolerance="2/21")
    assert tolerance_fraction_lines([metric], a_run(metric, 27), "en") == (
        "accuracy: tolerance 2/21 over 27 counted cases. Written as a fraction "
        "of 21 cases, it allows 2.57 of these 27, not 2.",
    )
    assert tolerance_fraction_lines([metric], a_run(metric, 27), "it") == (
        "accuracy: tolleranza 2/21 su 27 casi contati. Scritta come frazione di "
        "21 casi, ne ammette 2.57 di questi 27, non 2.",
    )


def test_the_denominator_counted_or_a_number_written_says_nothing() -> None:
    metric = Accuracy(over="contains", threshold=0.5, tolerance="2/21")
    assert tolerance_fraction_lines([metric], a_run(metric, 21), "en") == ()
    plain = Accuracy(over="contains", threshold=0.5, tolerance=0.1)
    assert tolerance_fraction_lines([plain], a_run(plain, 27), "en") == ()


def test_a_grouped_instance_keeps_the_fraction() -> None:
    metric = Accuracy(over="contains", threshold=0.5, tolerance="2/21", by_group=True)
    _whole, scoped = expand_by_group([metric], ["travel"])
    assert getattr(scoped, "tolerance_written", None) == "2/21"


SUITE = """
from digline.core import Accuracy, Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="dev",
    name="qa",
    assertions=[Contains(needle="yes")],
    run_assertions=[Accuracy(over="contains", threshold=0.5, tolerance="2/21")],
    cases=[Case(id=f"c{i}", label="positive") for i in range(COUNT)],
)


def target(case):
    return Response(output="yes")
"""


def test_compare_says_it_on_standard_error(tmp_path: Path) -> None:
    (tmp_path / "suite.py").write_text(SUITE.replace("COUNT", "21"), encoding="utf-8")
    first = cli(tmp_path, "run", "--suite", "suite.py")
    assert first.returncode == EXIT_OK, first.stderr
    promoted = cli(
        tmp_path,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--replacing",
        "none",
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr
    quiet = cli(tmp_path, "compare", "--suite", "suite.py", "--run", "latest")
    assert "counted cases" not in quiet.stderr
    (tmp_path / "suite.py").write_text(SUITE.replace("COUNT", "27"), encoding="utf-8")
    assert cli(tmp_path, "run", "--suite", "suite.py").returncode == EXIT_OK
    done = cli(tmp_path, "compare", "--suite", "suite.py", "--run", "latest")
    assert (
        "digline: accuracy: tolerance 2/21 over 27 counted cases. Written as a "
        "fraction of 21 cases, it allows 2.57 of these 27, not 2.\n"
    ) in done.stderr
