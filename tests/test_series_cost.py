"""The cost of a series of runs, and the ceiling over it. (ADR 0073 §3)

Proposed by a judged suite on a Java application, whose three rounds toward
one comparison were each under their own `--max-cost` and nobody could say
*stop at this much in all*. The suite is ADR 0064's: 3 cases, 2 samples each,
every answer judged 3 times, every call 0.01 USD, so a case costs 0.08 USD
and a whole run 0.24.

- `--series NAME` writes the name in `Run.metadata` under `series`, which is
  what `--meta series=NAME` writes; the two naming different series are
  refused, and so is a name that is not one.
- `--max-cost-series USD` adds up the series' finished runs before the first
  call. At or above the ceiling the run is refused, 64, with what was spent,
  the ceiling and what is left, and nothing is called. Otherwise what is left
  is the run's own ceiling, or `--max-cost` where that is lower, said either
  way, and a stop during the run is ADR 0064's, 2.
- A run that did not finish wrote no document, so it is in no sum, and every
  sentence that states the sum says so where the suite holds one.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests._helpers import cli
from tests.test_cost_estimate_and_ceiling import SUITE_PY, calls

RUNS = Path(".digline") / "acme" / "runs" / "support"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def run(root: Path, *extra: str) -> tuple[int, str]:
    done = cli(root, "run", "--suite", "suite.py", *extra)
    return done.returncode, done.stderr


def documents(root: Path) -> list[dict[str, object]]:
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((root / RUNS).glob("*.json"))
    ]


def test_the_name_is_written_where_meta_writes_it(root: Path) -> None:
    code, err = run(root, "--series", "prompt-v3", "--meta", "ticket=42")
    assert code == 0, err
    [document] = documents(root)
    assert document["metadata"] == {"series": "prompt-v3", "ticket": "42"}


def test_the_same_name_twice_is_one_series(root: Path) -> None:
    code, err = run(root, "--series", "v3", "--meta", "series=v3")
    assert code == 0, err


def test_two_names_for_one_run_are_refused(root: Path) -> None:
    code, err = run(root, "--series", "v3", "--meta", "series=v4")
    assert code == 64
    assert "--series 'v3' and --meta series='v4' name two series" in err
    assert calls(root) == []


@pytest.mark.parametrize("given", [["--series", "../up"], ["--meta", "series=a b"]])
def test_a_series_that_is_not_a_name_is_refused(root: Path, given: list[str]) -> None:
    code, err = run(root, *given)
    assert code == 64
    assert "invalid series name" in err
    assert calls(root) == []


def test_the_total_is_three_runs_and_nothing_else(root: Path) -> None:
    """Three runs of the series, one run in another and one in none: the
    ceiling's sentence adds up the three, 0.72 USD, and leaves 0.28."""
    for extra in (["--series", "v3"], ["--series", "v3"], ["--series", "other"], []):
        code, err = run(root, *extra)
        assert code == 0, err
    code, err = run(root, "--series", "v3")
    assert code == 0, err
    code, err = run(root, "--series", "v3", "--max-cost-series", "1.0")
    assert code == 0, err
    assert (
        "digline: series v3 has spent 0.7200 USD over 3 runs of its ceiling of "
        "1.0000 USD, which leaves 0.2800 USD: this run's ceiling is that "
        "remainder\n"
    ) in err
    # Said before the first call, beside the plan and the estimate.
    assert err.index("series v3 has spent") < err.index("judge:")


def test_a_spent_series_is_refused_before_the_first_call(root: Path) -> None:
    for _ in range(2):
        code, err = run(root, "--series", "v3")
        assert code == 0, err
    before = len(calls(root))
    code, err = run(root, "--series", "v3", "--max-cost-series", "0.48")
    assert code == 64
    assert (
        "digline: series v3 has spent 0.4800 USD over 2 runs, at or above its "
        "ceiling of 0.4800 USD, which leaves 0.0000 USD: nothing was called\n"
    ) in err
    assert len(calls(root)) == before
    assert len(documents(root)) == 2


def test_the_remainder_stops_the_run_during_it(root: Path) -> None:
    """0.48 spent of 0.60 leaves 0.12: 0.08 after the first case is under,
    0.16 after the second is over, so the run stops there, 2, and says the
    series and the remainder beside ADR 0064's sentence."""
    for _ in range(2):
        code, err = run(root, "--series", "v3")
        assert code == 0, err
    before = len(calls(root))
    code, err = run(root, "--series", "v3", "--max-cost-series", "0.60")
    assert code == 2, err
    assert (
        "digline: stopped by the cost ceiling of 0.1200 USD after 2 of 3 cases: "
        "0.1600 USD measured so far"
    ) in err
    assert (
        "digline: that ceiling was what series v3 had left of its 0.6000 USD: "
        "0.1200 USD.\n"
    ) in err
    assert "--resume" in err
    assert len(calls(root)) == before + 4


def test_a_run_that_did_not_finish_is_counted_and_is_said(root: Path) -> None:
    """A run of the series stopped by `--max-cost` spent 0.16 and wrote no
    document: its journal names the series and bills its cases, the judge's
    calls among them, so the sum is 0.40 and the sentence says what it counted.
    (ADR 0085 §3, #1208)"""
    code, err = run(root, "--series", "v3")
    assert code == 0, err
    code, err = run(root, "--series", "v3", "--max-cost", "0.10")
    assert code == 2, err
    code, err = run(root, "--series", "v3", "--max-cost-series", "1.0")
    assert code == 0, err
    assert (
        "digline: series v3 has spent 0.4000 USD over 2 runs of its ceiling of "
        "1.0000 USD, which leaves 0.6000 USD: this run's ceiling is that "
        "remainder; 1 run of it did not finish, and is counted on the cases it "
        "recorded\n"
    ) in err


def test_the_lower_of_the_two_ceilings_holds_and_is_said(root: Path) -> None:
    code, err = run(root, "--series", "v3")
    assert code == 0, err
    # --max-cost below the remainder: --max-cost holds, and stops the run.
    code, err = run(
        root, "--series", "v3", "--max-cost-series", "1.0", "--max-cost", "0.10"
    )
    assert code == 2, err
    assert (
        "which leaves 0.7600 USD: this run's ceiling is --max-cost 0.1000 USD, "
        "below that remainder\n"
    ) in err
    assert "stopped by the cost ceiling of 0.1000 USD" in err
    assert "that ceiling was what series" not in err


def test_the_remainder_below_max_cost_holds_and_is_said(root: Path) -> None:
    code, err = run(root, "--series", "v3")
    assert code == 0, err
    code, err = run(
        root, "--series", "v3", "--max-cost-series", "0.36", "--max-cost", "5"
    )
    assert code == 2, err
    assert (
        "which leaves 0.1200 USD: this run's ceiling is that remainder, below "
        "--max-cost 5.0000 USD\n"
    ) in err
    assert "stopped by the cost ceiling of 0.1200 USD" in err


def test_a_series_ceiling_needs_a_series(root: Path) -> None:
    code, err = run(root, "--max-cost-series", "1.0")
    assert code == 64
    assert "--max-cost-series: a ceiling over a series needs the series named" in err
    assert calls(root) == []


@pytest.mark.parametrize("ceiling", ["0", "-1", "nan", "inf"])
def test_a_series_ceiling_that_cannot_hold_is_refused(root: Path, ceiling: str) -> None:
    code, err = run(root, "--series", "v3", "--max-cost-series", ceiling)
    assert code == 64
    assert "a cost ceiling is a positive number of USD" in err
    assert calls(root) == []


def test_json_carries_the_ceiling_in_notes(root: Path) -> None:
    code, err = run(root, "--series", "v3")
    assert code == 0, err
    done = cli(
        root, "run", "--suite", "suite.py", "--series", "v3",
        "--max-cost-series", "1.0", "--json",
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    notes = json.loads(done.stdout)["notes"]
    assert notes[0] == (
        "series v3 has spent 0.2400 USD over 1 run of its ceiling of 1.0000 "
        "USD, which leaves 0.7600 USD: this run's ceiling is that remainder"
    )
