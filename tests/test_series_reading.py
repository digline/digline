"""What a series spent, read in `where`, `explain` and the state page.
(ADR 0073 §3)

The series is the one the run read names: the newest in `where` and the
state page, the explained one in `explain`. Its finished runs are added up
from the store, with the number of runs, and every reading says where a run
of the suite did not finish and so is in no sum. The suite is ADR 0064's test
suite, 0.24 USD a run.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests._helpers import cli
from tests.test_cost_estimate_and_ceiling import SUITE_PY

from digline.cli.recorder_pages import state_page
from digline.host import load_suite, suite_state
from digline.wire.series import Series, series_said


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def ran(root: Path, *extra: str) -> None:
    done = cli(root, "run", "--suite", "suite.py", *extra)
    assert done.returncode in (0, 2), done.stderr


def where(root: Path, *extra: str) -> dict[str, object]:
    done = cli(root, "where", "--tenant", "acme", "--suite", "suite.py", *extra)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout) if "--json" in extra else {"text": done.stdout}


def explain(root: Path, *extra: str) -> str:
    done = cli(root, "explain", "--suite", "suite.py", "--run", "latest", *extra)
    assert done.returncode in (0, 1), done.stderr
    return done.stdout


THREE = (
    "Series v3: 3 runs, 0.7200 USD measured, the target's calls and the "
    "judges' together."
)


def three_runs(root: Path) -> None:
    """Three runs of `v3`, one of another series before them, none after."""
    ran(root, "--series", "other")
    for _ in range(3):
        ran(root, "--series", "v3")


def test_where_adds_up_the_newest_run_s_series(root: Path) -> None:
    three_runs(root)
    assert where(root, "--json")["series"] == {
        "name": "v3",
        "runs": 3,
        "usd": pytest.approx(0.72),
        "every_cost_known": True,
        "unfinished_runs": 0,
        "unfinished_counted": 0,
        "unfinished_unread": 0,
    }
    assert f"\n{THREE}\n" in str(where(root)["text"])


def test_a_newest_run_in_no_series_reads_none(root: Path) -> None:
    three_runs(root)
    ran(root)
    assert where(root, "--json")["series"] is None
    assert "Series" not in str(where(root)["text"])


def test_a_run_that_did_not_finish_is_said_and_counted(root: Path) -> None:
    three_runs(root)
    ran(root, "--series", "v3", "--max-cost", "0.10")
    document = where(root, "--json")["series"]
    assert isinstance(document, dict)
    assert (document["runs"], document["unfinished_runs"]) == (3, 1)
    assert (document["unfinished_counted"], document["unfinished_unread"]) == (1, 0)
    assert document["usd"] == pytest.approx(0.88)
    assert (
        "Series v3: 4 runs, 0.8800 USD measured, the target's calls and the "
        "judges' together; 1 run of it did not finish, and is counted on the "
        "cases it recorded.\n"
    ) in str(where(root)["text"])


def test_explain_adds_up_the_explained_run_s_series(root: Path) -> None:
    three_runs(root)
    assert f"\n{THREE}\n" in explain(root)
    document = json.loads(explain(root, "--json"))
    assert document["series"]["runs"] == 3
    assert document["series"]["name"] == "v3"


def test_explain_of_a_run_in_no_series_carries_null(root: Path) -> None:
    ran(root)
    assert json.loads(explain(root, "--json"))["series"] is None
    assert "Series" not in explain(root)


def test_the_state_page_says_it_under_the_newest_run(root: Path) -> None:
    three_runs(root)
    suite, loaded = load_suite(str(root / "suite.py"), root=root)
    state = suite_state(root, suite, loaded.module)
    page = state_page(
        state, suite="support", suite_arg="suite.py", root=[], locale="en"
    )
    newest = page.index("The newest run")
    said = page.index(THREE.replace("'", "&#x27;"))
    assert newest < said < page.index("The reference in force")


def test_the_sentence_in_italian() -> None:
    said = series_said(Series("v3", 2, 0.48, False, 3, 2, 1), "it")
    assert said == (
        "Serie v3: 4 run, 0.4800 USD misurati, le chiamate al target e quelle "
        "dei giudici insieme; almeno: un suo run non ha dato un prezzo a ogni "
        "chiamata; 2 suoi run non sono finiti, e sono contati sui casi che hanno "
        "registrato; 1 run di questa suite non finito ha lasciato un journal che "
        "questo digline non sa leggere, e non è contato."
    )


def test_a_sum_whose_runs_did_not_record_the_price_says_at_least() -> None:
    said = series_said(Series("v3", 1, 0.24, None, 0), "en")
    assert said == (
        "Series v3: 1 run, 0.2400 USD measured, the target's calls and the "
        "judges' together; at least: a run of it did not record whether it "
        "priced every call."
    )
