"""What a sample of the target cost and took, in `compare` and in `diff`.

A reference keeps no recorded answer (ADR 0015 §5), so `compare` reads its
mean from its bill, says it has no median and no time, and sets this run's
bill against it: never this run's recorded answers against the reference's
bill. `diff` reads two runs that recorded their answers, and says the means,
the medians and what moved. Terminal text only. (P-1794)
"""

from __future__ import annotations

import dataclasses
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from tests._helpers import cli

from digline.core import Contains, Run
from digline.core.run import without_responses
from digline.report.per_sample import (
    compare_per_sample,
    diff_per_sample,
    per_sample,
)
from digline.run import Case, Response, Suite, execute


def a_run(costs: dict[str, float], *, record: bool = True, ms: float = 100.0) -> Run:
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="spend",
        record_responses=record,
        assertions=[Contains(needle="ok")],
        cases=[Case(id=case) for case in costs],
    )
    return execute(
        suite,
        lambda case: Response(
            output="ok", cost_usd=costs[case.id], latency_ms=ms * costs[case.id] * 1000
        ),
        created_at="2026-12-06T00:00:00Z",
    )


def test_recorded_answers_give_a_mean_and_a_median() -> None:
    figures = per_sample(a_run({"a": 0.001, "b": 0.002, "c": 0.006}))
    assert figures is not None
    assert figures.recorded == 3
    assert figures.mean_usd == pytest.approx(0.003)
    assert figures.median_usd == 0.002
    assert figures.median_ms == 200.0


def test_a_reference_has_the_bill_s_mean_alone() -> None:
    figures = per_sample(without_responses(a_run({"a": 0.001, "b": 0.003})))
    assert figures is not None
    assert figures.recorded == 0 and figures.calls == 2
    assert figures.mean_usd == pytest.approx(0.002)
    assert figures.median_usd is None and figures.mean_ms is None


def test_compare_says_the_reference_has_only_the_mean() -> None:
    now = a_run({"a": 0.003, "b": 0.006})
    reference = without_responses(a_run({"a": 0.001, "b": 0.002}))
    line = compare_per_sample(now, reference, locale="en")
    assert line == (
        "Per sample, this run: cost mean 0.004500 USD, median 0.004500 USD, "
        "time mean 450.0 ms, median 450.0 ms, over 2 recorded answers. The "
        "reference: cost mean 0.001500 USD from its bill, over 2 calls, and "
        "only the mean: a reference keeps no recorded answer, so it has no "
        "median and no time. Moved: cost mean +0.003000 USD, bill against bill."
    )


def test_one_call_is_one_call() -> None:
    line = compare_per_sample(
        a_run({"a": 0.002}, record=False),
        without_responses(a_run({"a": 0.001})),
        locale="en",
    )
    assert line == (
        "Per sample, this run: cost mean 0.002000 USD from its bill, over 1 "
        "call; no median and no time, because it recorded no answers. The "
        "reference: cost mean 0.001000 USD from its bill, over 1 call, and only "
        "the mean: a reference keeps no recorded answer, so it has no median "
        "and no time. Moved: cost mean +0.001000 USD, bill against bill."
    )


def test_compare_sets_the_bill_against_the_bill() -> None:
    """This run's mean from its recorded answers and its mean from its bill
    differ where a call is on the bill and not among the answers. The move
    is read bill against bill, from both sides: reading the cost from this
    run's side alone, for both, says nothing moved. Mutation: passing `now`
    for `before` in `compare_per_sample`'s move turns it red."""
    now = a_run({"a": 0.004})
    reference = without_responses(a_run({"a": 0.001}))
    line = compare_per_sample(now, reference, locale="en")
    assert line is not None
    assert line.endswith("Moved: cost mean +0.003000 USD, bill against bill.")


def test_compare_is_silent_where_neither_side_knows_its_cost() -> None:
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="spend",
        assertions=[Contains(needle="ok")],
        cases=[Case(id="a")],
    )
    unknown = execute(
        suite, lambda case: Response(output="ok"), created_at="2026-12-06T00:00:00Z"
    )
    assert compare_per_sample(unknown, without_responses(unknown), locale="en") is None


def test_diff_says_means_medians_and_what_moved() -> None:
    left = a_run({"a": 0.001, "b": 0.002, "c": 0.003})
    right = a_run({"a": 0.002, "b": 0.004, "c": 0.009})
    line = diff_per_sample(left, right, labels=("L", "R"), locale="en")
    assert line == (
        "Per sample, L: cost mean 0.002000 USD, median 0.002000 USD, time mean "
        "200.0 ms, median 200.0 ms, over 3 recorded answers. Per sample, R: "
        "cost mean 0.005000 USD, median 0.004000 USD, time mean 500.0 ms, "
        "median 400.0 ms, over 3 recorded answers. Moved: cost mean +0.003000 "
        "USD; cost median +0.002000 USD; time mean +300.0 ms; time median "
        "+200.0 ms."
    )


def test_the_line_has_an_italian_reading() -> None:
    now = a_run({"a": 0.003})
    reference = without_responses(a_run({"a": 0.001}))
    line = compare_per_sample(now, reference, locale="it")
    assert line is not None
    assert line.startswith("Per campione, questa esecuzione: ")
    assert "solo la media" in line and "non ha mediana né tempo" in line


SUITE = """
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="dev",
    name="spend",
    record_responses=True,
    assertions=[Contains(needle="ok")],
    cases=[Case(id="a"), Case(id="b")],
)


def target(case):
    import os
    scale = float(os.environ.get("SCALE", "1"))
    return Response(output="ok", cost_usd=0.001 * scale, latency_ms=100.0 * scale)
"""


def test_the_commands_print_it_and_no_json_key_carries_it(tmp_path: Path) -> None:
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    assert cli(tmp_path, "run", "--suite", "suite.py").returncode == 0
    [first] = (tmp_path / ".digline" / "acme" / "runs" / "spend").glob("*.json")
    key = first.stem
    promoted = cli(
        tmp_path, "promote", "--suite", "suite.py", "--run", key, "--replacing", "none"
    )
    assert promoted.returncode == 0, promoted.stderr
    env_scaled = {**os.environ, "SCALE": "3"}
    again = subprocess.run(
        [sys.executable, "-m", "digline.cli", "run", "--suite", "suite.py"],
        cwd=tmp_path,
        env=env_scaled,
        capture_output=True,
        text=True,
        check=False,
    )
    assert again.returncode == 0, again.stderr
    compared = cli(tmp_path, "compare", "--suite", "suite.py", "--run", "latest")
    [spent] = [
        line for line in compared.stdout.splitlines() if line.startswith("Per sample")
    ]
    assert spent.startswith("Per sample, this run: cost mean 0.003000 USD")
    assert "Moved: cost mean +0.002000 USD, bill against bill." in compared.stdout
    diffed = cli(tmp_path, "diff", "--suite", "suite.py", key, "latest")
    assert "Moved: cost mean +0.002000 USD; cost median +0.002000 USD" in (
        diffed.stdout
    )
    as_json = cli(
        tmp_path, "compare", "--suite", "suite.py", "--run", "latest", "--json"
    )
    assert "Per sample" not in as_json.stdout
    assert "per_sample" not in json.dumps(json.loads(as_json.stdout))


def an_unwhole_run() -> Run:
    """Recorded answers, and a bill that does not know every call's cost."""
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="spend",
        record_responses=True,
        assertions=[Contains(needle="ok")],
        cases=[Case(id="a"), Case(id="b")],
    )
    return execute(
        suite,
        lambda case: Response(
            output="ok", cost_usd=0.002 if case.id == "a" else None, latency_ms=10.0
        ),
        created_at="2026-12-06T00:00:00Z",
    )


@pytest.mark.parametrize("whole", [True, False])
def test_a_reference_that_carries_answers_is_read_from_its_bill(whole: bool) -> None:
    """A reference file can carry recorded answers, though promotion strips
    them. `compare` reads it as it reads one without: from its bill, and not
    at all where the bill is not whole. It used to assert, and the command
    stopped on an internal error. Mutation: reading the reference through
    `per_sample()` again turns both red."""
    now = a_run({"a": 0.003, "b": 0.006})
    reference = a_run({"a": 0.001, "b": 0.002}) if whole else an_unwhole_run()
    assert compare_per_sample(now, reference, locale="en") == compare_per_sample(
        now, without_responses(reference), locale="en"
    )


UNWHOLE_SUITE = """
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="dev",
    name="spend",
    record_responses=True,
    assertions=[Contains(needle="ok")],
    cases=[Case(id="a"), Case(id="b")],
)


def target(case):
    return Response(
        output="ok", cost_usd=0.002 if case.id == "a" else None, latency_ms=10.0
    )
"""


def test_compare_answers_with_its_own_code_on_a_reference_that_carries_answers(
    tmp_path: Path,
) -> None:
    """The reference file is given its run's recorded answers by hand, as a
    store that does not strip them would write it, over a bill that is not
    whole. `compare` exits with its verdict's code, never 70."""
    (tmp_path / "suite.py").write_text(UNWHOLE_SUITE, encoding="utf-8")
    assert cli(tmp_path, "run", "--suite", "suite.py").returncode == 0
    [first] = (tmp_path / ".digline" / "acme" / "runs" / "spend").glob("*.json")
    promoted = cli(
        tmp_path,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        first.stem,
        "--replacing",
        "none",
    )
    assert promoted.returncode == 0, promoted.stderr
    reference = tmp_path / ".digline" / "acme" / "baselines" / "spend.json"
    document = json.loads(reference.read_text(encoding="utf-8"))
    answers = {
        case["case_id"]: case["responses"]
        for case in json.loads(first.read_text(encoding="utf-8"))["results"]
    }
    for case in document["results"]:
        case["responses"] = answers[case["case_id"]]
    reference.write_text(json.dumps(document), encoding="utf-8")
    assert cli(tmp_path, "run", "--suite", "suite.py").returncode == 0
    compared = cli(tmp_path, "compare", "--suite", "suite.py", "--run", "latest")
    assert compared.returncode == 0, compared.stderr
    assert "not anticipated" not in compared.stderr
    assert "Per sample, this run:" in compared.stdout
    assert "The reference:" not in compared.stdout


def test_diff_leaves_out_a_time_that_is_not_a_time(tmp_path: Path) -> None:
    """A recorded time that is negative is not recorded, as `case_latency`
    reads it: a run written by 1.8.0 can hold one, and the mean took it in,
    saying *"time mean 3.5 ms"* over -5.0 and 12.0. The runs are a real
    `digline run`'s, the time edited in the stored file as that release could
    have written it. A time that is not finite does not reach this reading:
    the store refuses the document."""
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    assert cli(tmp_path, "run", "--suite", "suite.py").returncode == 0
    assert cli(tmp_path, "run", "--suite", "suite.py").returncode == 0
    first, second = sorted(
        (tmp_path / ".digline" / "acme" / "runs" / "spend").glob("*.json")
    )
    document = json.loads(second.read_text(encoding="utf-8"))
    times = [-500.0, -1.0]
    for case in document["results"]:
        for response in case["responses"]:
            response["latency_ms"] = times.pop(0)
    assert times == []
    second.write_text(json.dumps(document), encoding="utf-8")

    diffed = cli(tmp_path, "diff", "--suite", "suite.py", first.stem, second.stem)
    assert diffed.returncode == 0, diffed.stderr
    per_sample_line = diffed.stdout.rstrip("\n").splitlines()[-1]
    assert per_sample_line.startswith("Per sample, ")
    # The edited side holds no time left, so it says none; before, its mean
    # was -250.5 ms.
    left, right = per_sample_line.split(". Per sample, ", 1)
    assert "time mean 100.0 ms" in left
    assert "time mean" not in right.split(". Moved:")[0]
    # And it says why there is none, beside the two answers it counts.
    assert "no time: the 2 recorded are not times, over 2 recorded answers" in right
    assert "-250.5" not in per_sample_line


def test_the_time_says_how_many_answers_it_is_read_from() -> None:
    """The mixed case: one time left out and one read. The line counted two
    recorded answers beside a time read from one, so the time and its count
    said two different things. (P-1915)"""
    run = a_run({"a": 0.001, "b": 0.002})
    left_out = dataclasses.replace(
        run.results[0],
        responses=(dataclasses.replace(run.results[0].responses[0], latency_ms=-5.0),),
    )
    run = dataclasses.replace(run, results=(left_out, run.results[1]))
    figures = per_sample(run)
    assert figures is not None
    assert (figures.recorded, figures.timed, figures.times_left_out) == (2, 1, 1)
    line = diff_per_sample(run, run, labels=("L", "R"), locale="en")
    assert line is not None
    assert (
        "time mean 200.0 ms, median 200.0 ms from 1 of them, over 2 recorded answers"
        in line
    )
    whole = per_sample(a_run({"a": 0.001, "b": 0.002}))
    assert whole is not None and (whole.timed, whole.times_left_out) == (2, 0)
