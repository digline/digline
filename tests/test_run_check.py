"""`digline run --check`: the run planned and announced, and stopped before
the first call. (#1174)

It goes the way `run` goes, through `plan_run`, up to the first call, and
stops: the plan and the estimate in the lines `run` prints, exit 0 where the
run would start, and where `run` would be refused before its first call, the
same refusal with the same exit code. No target, judge or client is built
into a call, and nothing is written.

The suite here calls a "client" from its target and from its judge, and
building it raises: a command that reached either would exit 70, not 0. And
every file under the root is listed, with its size and its modification time,
before and after.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from tests._helpers import cli

from digline.core.run import SCHEMA_VERSION

SUITE_PY = """\
import json
from pathlib import Path

from digline.core import LlmRubric, Repeated, Usage
from digline.run import Case, Response, Suite
from digline.targets import Completion, ModelPrice, Pricing
from digline.targets.judge import ScoreJudge

#: Set by the test's environment: with it, building the client raises.
ARMED = Path(__file__).with_name("armed")


def client():
    if ARMED.exists():
        raise AssertionError("a client was built by a command that calls nothing")
    return None


class Judge(ScoreJudge):
    provider = "fake"
    system = "unused"

    def __init__(self):
        # 10 000 USD a million input tokens: one token is 0.01 USD.
        super().__init__(
            model="j-1", max_tokens=16,
            pricing=Pricing({"j-1": ModelPrice(10_000.0, 0.0)}),
        )

    def preflight(self):
        client()
        super().preflight()

    def _complete(self, system, prompt):
        client()
        return Completion(text=json.dumps({"score": 1.0, "reason": "ok"}),
                          usage=Usage(1, 0))


class Target:
    def preflight(self, cases):
        client()

    def __call__(self, case):
        client()
        return Response(output="yes", cost_usd=0.01, usage=Usage(1, 0))


target = Target()

suite = Suite(
    tenant="acme", environment="dev", name="support",
    assertions=[Repeated(
        LlmRubric(rubric="ok?", judge=Judge(), threshold=0.5, tolerance=0.0),
        samples=3, min_agreement="2/3",
    )],
    cases=[Case(id="one"), Case(id="two"), Case(id="three")],
)
"""

LAST = (
    "digline: nothing was called and nothing was written: this was run "
    "--check, which does not ask the target's preflight or a judge's"
)
PLAN = (
    "digline: tenant 'acme' · 3 cases × 1 sample = 3 calls to the target; "
    "each answer is judged 3 times by llm_rubric"
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "suite.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def arm(root: Path) -> None:
    (root / "armed").write_text("", encoding="utf-8")


def disarm(root: Path) -> None:
    (root / "armed").unlink()


def tree(root: Path) -> dict[str, tuple[int, int]]:
    """Every file and directory under `root`, with its size and its
    modification time: a file written, rewritten or removed moves it."""
    return {
        str(path.relative_to(root)): (path.stat().st_size, path.stat().st_mtime_ns)
        for path in sorted(root.rglob("*"))
    }


def checked(root: Path, *args: str) -> tuple[int, list[str]]:
    """`run --check` with the client armed, its exit and its standard error,
    and the tree unmoved by it."""
    arm(root)
    before = tree(root)
    done = cli(root, "run", "--suite", "suite.py", "--check", *args)
    assert tree(root) == before, done.stderr
    assert done.stdout == "", done.stdout
    disarm(root)
    return done.returncode, done.stderr.splitlines()


def ran(root: Path, *args: str) -> tuple[int, list[str]]:
    """`run`, with the client disarmed: what `--check` is held to."""
    done = cli(root, "run", "--suite", "suite.py", *args)
    return done.returncode, done.stderr.splitlines()


def test_the_whole_suite_with_no_run_to_estimate_from(root: Path) -> None:
    """The calls are known and the cost is not, and it says why; exit 0,
    because `run` starts without an estimate."""
    code, said = checked(root)
    assert code == 0, said
    assert said == [
        PLAN,
        "digline: no cost estimate: this suite has no stored run to read one "
        "from, and nothing before the first call can say what a run will cost",
        "digline: the calls are known and the cost is not: this suite has no "
        "stored run to read one from",
        LAST,
    ]


def test_the_plan_and_the_estimate_are_the_lines_run_prints(root: Path) -> None:
    """After a run, the estimate `--check` gives is the one the next `run`
    gives, word for word, and so is the plan: the same function made both."""
    code, _ = ran(root)
    assert code == 0
    code, said = checked(root, "--max-cost", "1")
    assert code == 0, said
    assert said[-1] == LAST
    code, then = ran(root, "--max-cost", "1")
    assert code == 0, then
    estimate = [line for line in said if line.startswith("digline: estimated from")]
    assert len(estimate) == 1, said
    assert estimate[0] in then
    assert estimate[0].endswith("an estimate, not a ceiling"), estimate
    assert said[0] == then[0] == PLAN


def test_a_partial_measurement_is_planned_as_run_plans_it(root: Path) -> None:
    code, said = checked(root, "--case", "one", "--case", "two")
    assert code == 0, said
    assert said[0] == (
        "digline: tenant 'acme' · 2 cases × 1 sample = 2 calls to the target; "
        "each answer is judged 3 times by llm_rubric"
    )
    assert said[1].startswith("digline: A partial measurement: 2 of 3 cases"), said
    assert said[-1] == LAST


def test_a_missing_floor_is_refused_as_run_refuses_it(root: Path) -> None:
    code, said = checked(root, "--samples", "3")
    assert code == 64, said
    assert said == [
        "digline: suite 'support': 3 samples need a floor, how many of the 3 "
        "must pass for the check to pass, and the suite declares none: give "
        "one, for example --min-agreement 2/3"
    ]
    assert ran(root, "--samples", "3") == (code, said)


def test_a_series_whose_ceiling_is_spent_is_refused_as_run_refuses_it(
    root: Path,
) -> None:
    code, _ = ran(root, "--series", "s")
    assert code == 0
    given = ("--series", "s", "--max-cost-series", "0.1")
    code, said = checked(root, *given)
    assert code == 64, said
    assert "nothing was called" in said[-1], said
    assert LAST not in said
    assert ran(root, *given) == (code, said)


def test_a_ceiling_nothing_can_stay_under_is_refused_as_run_refuses_it(
    root: Path,
) -> None:
    code, said = checked(root, "--max-cost", "-1")
    assert code == 64, said
    assert said[-1] == (
        "digline: RefusedError: max_cost is -1.0: a cost ceiling is a positive "
        "number of USD"
    )
    assert ran(root, "--max-cost", "-1") == (code, said)


def test_a_baseline_this_digline_cannot_read_is_refused_as_run_refuses_it(
    root: Path,
) -> None:
    """The refusal `measure` gives before it opens the journal. (#621)"""
    code, _ = ran(root)
    assert code == 0
    done = cli(
        root, "promote", "--suite", "suite.py", "--run", "latest", "--replacing", "none"
    )
    assert done.returncode == 0, done.stderr
    (baseline,) = (root / ".digline").glob("*/baselines/support.json")
    document = json.loads(baseline.read_text(encoding="utf-8"))
    document["schema_version"] = SCHEMA_VERSION + 1
    baseline.write_text(json.dumps(document), encoding="utf-8")
    code, said = checked(root)
    assert code == 64, said
    assert f"schema {SCHEMA_VERSION + 1}" in said[-1], said
    assert LAST not in said
    assert ran(root) == (code, said)


def test_a_finished_journal_is_named_and_left_for_run_to_remove(
    root: Path,
) -> None:
    """Killed between writing the run and removing its journal: `run` removes
    the journal and says so, `--check` names it and leaves it. The journal is
    made the way it is left: a run stopped by its ceiling, finished with
    `--resume`, and its legs put back."""
    code, _ = ran(root, "--max-cost", "0.001")
    assert code == 2
    (pending,) = (root / ".digline").glob("*/runs/support/.pending")
    kept = root / "legs"
    shutil.copytree(pending, kept)
    code, then = ran(root, "--resume")
    assert code == 0, then
    assert not pending.exists() or not any(pending.iterdir())
    shutil.copytree(kept, pending, dirs_exist_ok=True)
    shutil.rmtree(kept)
    (leg,) = pending.iterdir()
    key = leg.name.split(".")[0]

    code, said = checked(root)
    assert code == 0, said
    assert f"note: the journal of {key} is already written; run removes it" in said
    code, then = ran(root)
    assert code == 0, then
    assert f"note: removed the journal of {key}, already written" in then
    assert not pending.exists() or not any(pending.iterdir())


def test_json_prints_the_plan_and_still_writes_nothing(root: Path) -> None:
    """`--check --json`, refused until ADR 0087 §4: the plan on stdout, every
    line `--check` says still on stderr, nothing called and nothing written.
    Then, after a run the check can read, the estimate it read."""
    arm(root)
    before = tree(root)
    done = cli(root, "run", "--suite", "suite.py", "--check", "--json")
    assert tree(root) == before, done.stderr
    disarm(root)
    assert done.returncode == 0, done.stderr
    assert done.stderr.splitlines()[-1] == LAST
    plan = json.loads(done.stdout)
    assert {k: plan[k] for k in ("tenant", "suite", "cases", "samples")} == {
        "tenant": "acme",
        "suite": "support",
        "cases": 3,
        "samples": 1,
    }
    assert plan["target_calls"] == 3
    assert plan["sentence"] == PLAN.removeprefix("digline: ")
    assert plan["estimate"] is None
    assert plan["no_estimate"] == "this suite has no stored run to read one from"

    code, _ = ran(root)
    assert code == 0
    (written,) = (root / ".digline" / "acme" / "runs" / "support").glob("*.json")
    arm(root)
    again = cli(root, "run", "--suite", "suite.py", "--check", "--json")
    disarm(root)
    assert again.returncode == 0, again.stderr
    estimate = json.loads(again.stdout)["estimate"]
    assert estimate["from_run"] == written.stem
    assert estimate["usd"] > 0
    assert estimate["every_cost_known"] is True
    assert json.loads(again.stdout)["no_estimate"] is None


def test_the_control_the_armed_client_fails_a_run(root: Path) -> None:
    """The control for every test above: armed, `run` does build the client,
    and exits 70. Without it, an unarmed client would pass them all."""
    arm(root)
    done = cli(root, "run", "--suite", "suite.py")
    assert done.returncode == 70, done.stderr
    assert "a client was built by a command that calls nothing" in done.stderr
