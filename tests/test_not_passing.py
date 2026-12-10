"""Promoting a case that does not pass. (ADR 0072, its first pull request)

Measured at `e5c554d5` before this was built: a reference promoted from a run
in which a case fails took that failure as the norm, and `promote` did not
name it. Here, through the command line:

- `promote` and `promote --check` name, on standard error, the cases that
  measure the system and the run-level checks the reference does not pass,
  and `--check --json` carries them as `failing`; nothing is refused and no
  exit code moves (§2);
- nothing is said of a reference that passes everything it measured, nor of
  a canary that fails, which watches the model (§2);
- `--exclude CASE --by NAME` takes a case the suite still declares, of the
  kind that measures the system, and `compare`, `explain` and the report name
  it as measured in the run and not in the reference, never as added (§3);
- a canary and a calibration case the suite still declares are refused by
  name; a reviewed answer's refusal is in `test_exclude_at_promotion.py`
  (§3);
- `compare`, the report in both languages and `--json` say what the
  reference itself does not pass, and which of the cases added since it this
  run fails, each by name, and nothing where there is nothing to say; no exit
  code moves (§6). The MCP server's `compare` is in
  `packages/digline-mcp/tests/test_reference_failing.py`. `explain` says
  both sentences as `compare` does, and the state page the first;
- `digline view` says §2's warning beside the promote button, escaped.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest
from tests._helpers import cli

from digline.cli import EXIT_OK, EXIT_USAGE, EXIT_WORSE, recorder_pages
from digline.core import key_of
from digline.host import load_suite, suite_state
from digline.report import pages
from digline.store import FileResultStore

SUITE = """\
from digline.core import Accuracy, Contains, JudgeReply, LlmRubric
from digline.run import Calibration, Case, Response, Suite


def judge(prompt):
    return JudgeReply(score=0.5, reason="fine")


def target(case):
    return Response(output="no" if case.id.startswith("bad") else "yes", cost_usd=0.0)


suite = Suite(
    tenant="acme", environment="dev", name="support",
    assertions=[
        LlmRubric(rubric="ok?", judge=judge, threshold=0.4, tolerance=0.05),
        Contains(needle="yes", name="agrees"),
    ],
    run_assertions=[{aggregate}],
    cases=[{cases}],
    samples=2, min_agreement="2/2",
)
"""
OK = 'Case(id="ok", label="positive")'
BAD = 'Case(id="bad", label="positive")'
BAD_TWO = 'Case(id="bad-two", label="positive")'
#: A canary that fails `agrees`: it watches the model, and is never named.
CANARY = 'Case(id="bad-canary", canary=True)'
HALF = (
    'Case(id="half", calibration=Calibration(output="half", check="llm_rubric", '
    'low=0.3, high=0.7, input="q"))'
)
#: Fails at 2 of 3: 0.67 against 0.9.
ACCURACY = 'Accuracy(over="agrees", threshold=0.9, tolerance=0.05)'
RUNS = Path(".digline") / "acme" / "runs" / "support"
BASELINE = Path(".digline") / "acme" / "baselines" / "support.json"
NOT_PASS = "the reference does not pass"


def write(root: Path, *cases: str, aggregate: str = "") -> None:
    (root / "suite.py").write_text(
        SUITE.format(cases=", ".join(cases), aggregate=aggregate), encoding="utf-8"
    )


def ran(root: Path) -> str:
    done = cli(root, "run", "--suite", "suite.py")
    assert done.returncode in (0, 1, 2), done.stderr
    return done.stdout.strip().splitlines()[-1]


def promote(root: Path, key: str, *extra: str, replacing: str = "none"):
    return cli(
        root,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        key,
        "--replacing",
        replacing,
        *extra,
    )


def baseline_key(root: Path) -> str:
    reference = json.loads((root / BASELINE).read_text("utf-8"))
    return key_of(reference["created_at"], reference["config_hash"])


# -- §2: the warning --------------------------------------------------------- #


def test_promote_names_the_cases_and_run_level_checks_the_reference_fails(
    tmp_path: Path,
) -> None:
    """The mixed case first: a case that passes, two that fail, a failing
    canary that is not named, and a failing aggregate."""
    write(tmp_path, OK, BAD, BAD_TWO, CANARY, aggregate=ACCURACY)
    done = promote(tmp_path, ran(tmp_path))
    assert done.returncode == EXIT_OK, done.stderr
    assert (
        "the reference does not pass 2 cases and 1 run-level check: "
        "bad (agrees); bad-two (agrees); run-level: accuracy. From its "
        "promotion on, compare reads these failures as the norm"
    ) in done.stderr
    # On standard error and nowhere else, and the canary is never named.
    assert NOT_PASS not in done.stdout
    assert "bad-canary" not in done.stderr
    assert (tmp_path / BASELINE).exists()


def test_a_case_alone_is_named_with_no_run_level_check(tmp_path: Path) -> None:
    write(tmp_path, OK, BAD)
    done = promote(tmp_path, ran(tmp_path))
    assert done.returncode == EXIT_OK, done.stderr
    assert (
        "the reference does not pass 1 case and 0 run-level checks: bad (agrees)."
        in done.stderr
    )


def test_a_reference_that_passes_says_nothing(tmp_path: Path) -> None:
    """The control: nothing fails but the canary, which watches the model."""
    write(tmp_path, OK, CANARY)
    done = promote(tmp_path, ran(tmp_path))
    assert done.returncode == EXIT_OK, done.stderr
    assert NOT_PASS not in done.stderr + done.stdout


def test_check_says_it_and_carries_it_in_its_json(tmp_path: Path) -> None:
    write(tmp_path, OK, BAD, aggregate=ACCURACY)
    key = ran(tmp_path)
    text = promote(tmp_path, key, "--check")
    assert text.returncode == EXIT_OK, text.stderr
    assert f"{NOT_PASS} 1 case and 1 run-level check" in text.stderr
    payload = json.loads(promote(tmp_path, key, "--check", "--json").stdout)
    assert payload["would_write"] is True
    assert payload["failing"] == {
        "cases": [{"case_id": "bad", "checks": ["agrees"]}],
        "run_level": ["accuracy"],
    }
    assert not (tmp_path / BASELINE).exists()


def test_check_of_a_clean_run_carries_nothing_failing(tmp_path: Path) -> None:
    write(tmp_path, OK)
    key = ran(tmp_path)
    text = promote(tmp_path, key, "--check")
    assert NOT_PASS not in text.stderr
    payload = json.loads(promote(tmp_path, key, "--check", "--json").stdout)
    assert payload["failing"] == {"cases": [], "run_level": []}


def test_check_that_would_refuse_carries_null(tmp_path: Path) -> None:
    write(tmp_path, OK, BAD)
    key = ran(tmp_path)
    write(tmp_path, OK)
    done = promote(tmp_path, key, "--check", "--json")
    assert done.returncode == EXIT_WORSE
    payload = json.loads(done.stdout)
    assert payload["refusal"]["name"] == "CasesChangedError"
    assert payload["failing"] is None


# -- §3: a case the suite still declares, excluded --------------------------- #


@pytest.fixture
def excluded(tmp_path: Path) -> tuple[Path, str]:
    """`bad` still declared and left out of the reference by name; then the
    suite run again, which measures it."""
    write(tmp_path, OK, BAD)
    key = ran(tmp_path)
    [run_file] = (tmp_path / RUNS).glob("*.json")
    before = run_file.read_bytes()
    done = promote(tmp_path, key, "--exclude", "bad", "--by", "Ada Rossi")
    assert done.returncode == EXIT_OK, done.stderr
    assert "excluded at promotion: bad, by Ada Rossi" in done.stdout
    # Excluded, so not in the reference, so not named as failing it.
    assert NOT_PASS not in done.stderr
    assert run_file.read_bytes() == before
    return tmp_path, ran(tmp_path)


def test_a_declared_case_is_excluded_and_recorded(
    excluded: tuple[Path, str],
) -> None:
    root, _ = excluded
    reference = json.loads((root / BASELINE).read_text("utf-8"))
    assert [case["case_id"] for case in reference["results"]] == ["ok"]
    [item] = reference["excluded_at_promotion"]
    assert (item["case_id"], item["by"]) == ("bad", "Ada Rossi")
    assert item["at"] == reference["promoted_at"] != ""


def test_compare_names_it_as_measured_and_not_as_added(
    excluded: tuple[Path, str],
) -> None:
    root, after = excluded
    done = cli(root, "compare", "--suite", "suite.py", "--run", after)
    assert done.returncode == EXIT_OK, done.stdout + done.stderr
    assert (
        "1 case was excluded at promotion from the reference: bad, by Ada Rossi, "
        "measured in this run and not in the reference."
    ) in done.stdout
    assert "cases changed" not in done.stdout
    full = json.loads(
        cli(
            root, "compare", "--suite", "suite.py", "--run", after, "--json", "full"
        ).stdout
    )
    assert full["excluded_measured"] == ["bad"]
    assert full["cases_changed"] == {"added": [], "removed": []}
    assert (full["cases_added"], full["cases_excluded"], full["exit_code"]) == (
        0,
        1,
        0,
    )


def test_explain_says_it_as_compare_does(excluded: tuple[Path, str]) -> None:
    root, after = excluded
    done = cli(root, "explain", "--suite", "suite.py", "--run", after)
    assert (
        "1 case was excluded at promotion from the reference: bad, by Ada Rossi, "
        "measured in this run and not in the reference."
    ) in done.stdout
    assert "cases changed" not in done.stdout


def test_the_report_names_it_in_italian(excluded: tuple[Path, str]) -> None:
    root, after = excluded
    out = root / "report.html"
    done = cli(
        root,
        "report",
        "--suite",
        "suite.py",
        "--run",
        after,
        "--locale",
        "it",
        "--out",
        str(out),
    )
    assert done.returncode == EXIT_OK, done.stderr
    assert (
        "bad, da Ada Rossi, misurato in questa esecuzione e non nel riferimento"
        in out.read_text("utf-8")
    )


def test_the_control_a_run_without_the_case_is_not_measured(
    excluded: tuple[Path, str],
) -> None:
    """The case leaves the suite; the next run does not carry it, and the
    exclusion is said as ADR 0065 says it, with no *measured*."""
    root, _ = excluded
    write(root, OK)
    after = ran(root)
    done = cli(root, "compare", "--suite", "suite.py", "--run", after)
    assert (
        "1 case was excluded at promotion from the reference: bad, by Ada Rossi."
        in done.stdout
    )
    assert "measured in this run" not in done.stdout


def test_the_exclusion_holds_for_one_promotion(excluded: tuple[Path, str]) -> None:
    """The next promotion takes the case in, unless it is excluded again, and
    the warning names it."""
    root, after = excluded
    done = promote(root, after, replacing=baseline_key(root))
    assert done.returncode == EXIT_OK, done.stderr
    assert f"{NOT_PASS} 1 case and 0 run-level checks: bad (agrees)" in done.stderr
    reference = json.loads((root / BASELINE).read_text("utf-8"))
    assert "excluded_at_promotion" not in reference


@pytest.mark.parametrize(
    ("case", "kind"),
    [(CANARY, "a canary"), (HALF, "a calibration case")],
    ids=["canary", "calibration"],
)
def test_a_case_that_watches_is_refused_by_name(
    tmp_path: Path, case: str, kind: str
) -> None:
    write(tmp_path, OK, case)
    key = ran(tmp_path)
    case_id = "bad-canary" if kind == "a canary" else "half"
    done = promote(tmp_path, key, "--exclude", case_id, "--by", "Ada Rossi")
    assert done.returncode == EXIT_USAGE
    assert "ExclusionRefusedError" in done.stderr
    assert f"the suite still declares {case_id}, {kind}" in done.stderr
    assert "(ADR 0067 §6)" in done.stderr
    assert not (tmp_path / BASELINE).exists()


# -- §6: what compare says of the reference ---------------------------------- #

REFERENCE_FAILS = (
    "The reference itself does not pass 2 cases and 1 run-level check: "
    "bad (agrees); bad-two (agrees)."
)


def compared(root: Path, *extra: str):
    return cli(root, "compare", "--suite", "suite.py", "--run", "latest", *extra)


@pytest.fixture
def failing_reference(tmp_path: Path) -> Path:
    """A reference that fails two cases and its aggregate, and a run of the
    same suite after it."""
    write(tmp_path, OK, BAD, BAD_TWO, CANARY, aggregate=ACCURACY)
    assert promote(tmp_path, ran(tmp_path)).returncode == EXIT_OK
    ran(tmp_path)
    return tmp_path


def test_compare_says_what_the_reference_does_not_pass(
    failing_reference: Path,
) -> None:
    done = compared(failing_reference)
    # The failures did not move, so nothing got worse, and the exit says so.
    assert done.returncode == EXIT_OK, done.stdout + done.stderr
    assert "Nothing got worse" in done.stdout
    assert REFERENCE_FAILS in done.stdout
    # The run-level check is counted and not named: the clause ends at the
    # cases. The canary watches the model and is in neither.
    assert "bad-canary" not in done.stdout


def test_compare_json_counts_it_and_full_names_it(failing_reference: Path) -> None:
    head = json.loads(compared(failing_reference, "--json").stdout)
    assert (
        head["reference_failing_cases"],
        head["reference_failing_checks"],
        head["added_failing"],
        head["exit_code"],
    ) == (2, 1, 0, 0)
    assert REFERENCE_FAILS in head["sentence"]
    full = json.loads(compared(failing_reference, "--json", "full").stdout)
    assert full["reference_failing"] == {
        "cases": [
            {"case_id": "bad", "checks": ["agrees"]},
            {"case_id": "bad-two", "checks": ["agrees"]},
        ],
        "run_level": ["accuracy"],
    }
    assert full["added_failing_cases"] == []


@pytest.mark.parametrize(
    ("locale", "said"),
    [
        ("en", REFERENCE_FAILS),
        (
            "it",
            "Il riferimento stesso non supera 2 casi e 1 controllo di run: "
            "bad (agrees); bad-two (agrees).",
        ),
    ],
)
def test_the_report_says_it_once(
    failing_reference: Path, locale: str, said: str
) -> None:
    """In both languages, and the run-level check once: the report's own
    paragraph on measures below their bar is the one sentence about it."""
    out = failing_reference / f"report-{locale}.html"
    done = cli(
        failing_reference,
        "report",
        *("--suite", "suite.py", "--run", "latest"),
        *("--locale", locale, "--out", str(out)),
    )
    assert done.returncode == EXIT_OK, done.stderr
    page = out.read_text("utf-8")
    assert page.count(said) == 1
    paragraph = {
        "en": "Some measures are below their threshold",
        "it": "Alcune misure sono sotto la loro soglia",
    }[locale]
    assert page.count(paragraph) == 1


def test_a_reference_that_passes_says_nothing_of_it(tmp_path: Path) -> None:
    """The control: a reference whose only failure is a canary's."""
    write(tmp_path, OK, CANARY)
    assert promote(tmp_path, ran(tmp_path)).returncode == EXIT_OK
    ran(tmp_path)
    done = compared(tmp_path)
    assert "does not pass" not in done.stdout
    head = json.loads(compared(tmp_path, "--json").stdout)
    assert (head["reference_failing_cases"], head["reference_failing_checks"]) == (
        0,
        0,
    )


def test_the_cases_added_that_fail_are_named(tmp_path: Path) -> None:
    """The mixed case: two cases added, one of which fails."""
    write(tmp_path, OK)
    assert promote(tmp_path, ran(tmp_path)).returncode == EXIT_OK
    write(tmp_path, OK, BAD, 'Case(id="fine", label="positive")')
    ran(tmp_path)
    done = compared(tmp_path)
    assert done.returncode == EXIT_OK, done.stdout + done.stderr
    assert "The cases changed since the reference: 2 added (bad, fine)." in (
        done.stdout
    )
    assert (
        "1 of the cases added since the reference fails in this run: bad."
        in done.stdout
    )
    full = json.loads(compared(tmp_path, "--json", "full").stdout)
    assert (full["added_failing"], full["added_failing_cases"]) == (1, ["bad"])
    assert "does not pass" not in full["sentence"]


def test_cases_added_that_pass_are_not_named(tmp_path: Path) -> None:
    write(tmp_path, OK)
    assert promote(tmp_path, ran(tmp_path)).returncode == EXIT_OK
    write(tmp_path, OK, 'Case(id="fine", label="positive")')
    ran(tmp_path)
    done = compared(tmp_path)
    assert "1 added (fine)" in done.stdout
    assert "added since the reference fail" not in done.stdout


# -- §2 on digline view's page ----------------------------------------------- #


def _page(root: Path, *, rename: str = "") -> str:
    """The runs page for the suite's one run, with nothing promoted, so the
    row carries the promote button. `rename` gives `bad` another id, to see
    it escaped."""
    store = FileResultStore(root)
    [ref] = store.scan_runs("acme", "support").runs
    run = store.read_run(ref)
    if rename:
        run = dataclasses.replace(
            run,
            results=tuple(
                dataclasses.replace(case, case_id=rename)
                if case.case_id == "bad"
                else case
                for case in run.results
            ),
        )
    return pages.runs_page(
        [(ref.key, run)],
        baseline_key=None,
        config_hash=run.config_hash,
        locale="it",
        suite="support",
        allow_promote=True,
        refused={},
        partial=frozenset(),
        launch=None,
    )


def test_the_page_says_the_warning_beside_the_button(tmp_path: Path) -> None:
    write(tmp_path, OK, BAD, aggregate=ACCURACY)
    ran(tmp_path)
    page = _page(tmp_path)
    button = page.index('action="/promote"')
    said = page.index("il riferimento non supera 1 caso e 1 controllo di run")
    # In the same cell, after the button.
    assert button < said < page.index("</td>", button)
    assert "bad (agrees); di run: accuracy" in page


def test_the_page_escapes_the_names(tmp_path: Path) -> None:
    write(tmp_path, OK, BAD)
    ran(tmp_path)
    page = _page(tmp_path, rename="<b>bad</b>")
    assert "<b>bad</b>" not in page
    assert "&lt;b&gt;bad&lt;/b&gt; (agrees)" in page


def test_the_page_says_nothing_beside_a_clean_run(tmp_path: Path) -> None:
    write(tmp_path, OK, CANARY)
    ran(tmp_path)
    page = _page(tmp_path)
    assert 'action="/promote"' in page
    assert "non supera" not in page


def test_explain_says_both_as_compare_does(tmp_path: Path) -> None:
    write(tmp_path, OK, BAD)
    assert promote(tmp_path, ran(tmp_path)).returncode == EXIT_OK
    write(tmp_path, OK, BAD, BAD_TWO)
    ran(tmp_path)
    done = cli(tmp_path, "explain", "--suite", "suite.py", "--run", "latest")
    assert (
        "The reference itself does not pass 1 case and 0 run-level checks: "
        "bad (agrees)." in done.stdout
    )
    assert (
        "1 of the cases added since the reference fails in this run: bad-two."
        in done.stdout
    )
    # As every sentence of `explain`'s about the cases: the terminal alone.
    assert (
        "does not pass"
        not in cli(
            tmp_path, "explain", "--suite", "suite.py", "--run", "latest", "--json"
        ).stdout
    )


def test_the_state_page_says_what_the_reference_does_not_pass(
    failing_reference: Path,
) -> None:
    suite, found = load_suite(
        str(failing_reference / "suite.py"), root=failing_reference
    )
    page = recorder_pages.state_page(
        suite_state(failing_reference, suite, found.module),
        suite="support",
        suite_arg="suite.py",
        root=[],
        locale="en",
    )
    assert REFERENCE_FAILS in page


def test_the_state_page_of_a_clean_reference_says_nothing_of_it(
    tmp_path: Path,
) -> None:
    write(tmp_path, OK)
    assert promote(tmp_path, ran(tmp_path)).returncode == EXIT_OK
    suite, found = load_suite(str(tmp_path / "suite.py"), root=tmp_path)
    page = recorder_pages.state_page(
        suite_state(tmp_path, suite, found.module),
        suite="support",
        suite_arg="suite.py",
        root=[],
        locale="en",
    )
    assert "does not pass" not in page
