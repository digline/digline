"""A resumed run does not say every judge call was seen. (#1208)

The journal carries each case's target bill and not its judges', so a resumed
run's judges' line holds its last leg's calls only. It used to say
`every_call_seen: true` all the same. Now the line says it is a lower bound,
`digline run` says why, and the report gives the figure as a lower bound: a
run document records no resume, so the report can say the calls were not all
seen and not that a resume is the reason.

Each store here is written by a real `digline run`, with a target and a judge
that are local classes: no provider and no model is called. The judge prices
one token at 0.01 USD, so every call it makes is a cent.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from digline.report import render_run_html
from digline.store import FileResultStore
from digline.wire import RESUMED_JUDGES

SUITE_PY = """\
import json
import os

from digline.core import Contains, LlmRubric, Usage
from digline.run import Case, Response, Suite
from digline.targets import Completion, ModelPrice, Pricing
from digline.targets.judge import ScoreJudge


class Judge(ScoreJudge):
    provider = "fake"
    system = "unused"

    def __init__(self):
        super().__init__(model="j-1", max_tokens=16,
                         pricing=Pricing({"j-1": ModelPrice(10_000.0, 0.0)}))

    def _complete(self, system, prompt):
        if os.environ.get("JUDGE_DOWN"):
            raise RuntimeError("the judge is down")
        return Completion(text=json.dumps({"score": 1.0, "reason": "ok"}),
                          usage=Usage(1, 0))


def target(case):
    return Response(output="yes", cost_usd=0.02, usage=Usage(5, 0))


JUDGED = [LlmRubric(rubric="ok?", judge=Judge(), threshold=0.5, tolerance=0.0)]

suite = Suite(
    tenant="acme",
    environment="dev",
    name="bill",
    assertions=JUDGED if os.environ.get("JUDGED") else [Contains(needle="yes")],
    cases=[Case(id="c1"), Case(id="c2"), Case(id="c3")],
)
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "suite_bill.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def run(
    root: Path, *args: str, judged: bool = True, down: bool = False
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.pop("JUDGED", None)
    env.pop("JUDGE_DOWN", None)
    if judged:
        env["JUDGED"] = "1"
    if down:
        env["JUDGE_DOWN"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "digline.cli", "run", "--suite", "suite_bill.py", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def resumed(root: Path, *, judged: bool = True) -> tuple[dict[str, object], str]:
    """A run stopped by its ceiling after two cases and finished with
    `--resume`: its `--json` document and what it said on stderr."""
    stopped = run(root, "--json", "--max-cost", "0.03", judged=judged)
    assert stopped.returncode == 2, stopped.stderr
    key = json.loads(stopped.stdout)["journal"]
    finished = run(root, "--resume", key, judged=judged)
    assert finished.returncode == 0, finished.stderr
    document = json.loads(
        (root / ".digline" / "acme" / "runs" / "bill" / f"{key}.json").read_text(
            encoding="utf-8"
        )
    )
    return document, finished.stderr


def test_a_resumed_runs_judge_line_is_not_said_to_be_whole(repo: Path) -> None:
    document, said = resumed(repo)
    usage = document["usage"]
    assert isinstance(usage, dict)
    # Three judge calls were made; the line holds the last leg's one.
    assert usage["judge"]["calls"] == 1
    assert usage["judge"]["every_call_seen"] is False
    # The target's line is restated across legs, as before.
    assert usage["target"]["calls"] == 3
    assert usage["target"]["every_call_seen"] is True
    assert "judge: at least 1 call, not every call seen" in said
    assert f"digline: {RESUMED_JUDGES}" in said.splitlines()

    store = FileResultStore(repo)
    (ref,) = store.scan_runs("acme", "bill").runs
    page = render_run_html(store.read_run(ref), locale="en")
    assert "judge at least 0.01 USD: not every call was seen" in page


def test_a_run_that_was_not_resumed_keeps_its_whole_judge_line(repo: Path) -> None:
    """The control: one leg, every judge call on the line, and no note."""
    done = run(repo)
    assert done.returncode == 0, done.stderr
    assert RESUMED_JUDGES not in done.stderr
    store = FileResultStore(repo)
    (ref,) = store.scan_runs("acme", "bill").runs
    usage = store.read_run(ref).usage
    assert usage is not None
    assert (usage.judge.calls, usage.judge.every_call_seen) == (3, True)
    assert "not every call was seen" not in render_run_html(
        store.read_run(ref), locale="en"
    )


def test_a_resumed_run_with_no_judged_check_says_nothing_of_judges(
    repo: Path,
) -> None:
    document, said = resumed(repo, judged=False)
    usage = document["usage"]
    assert isinstance(usage, dict)
    assert usage["judge"]["every_call_seen"] is True
    assert RESUMED_JUDGES not in said


def test_a_judge_line_whose_completeness_was_not_recorded_is_a_lower_bound(
    repo: Path,
) -> None:
    """A first leg whose judge raised on every case, and a resume whose judge
    answers: the reused cases show no judge answering, so whether the earlier
    leg's judge calls were all seen is not recorded, and the line says so.
    The report printed its figure as the whole; it is a lower bound, with that
    reason, the counterpart of *not every call was seen*."""
    stopped = run(repo, "--json", "--max-cost", "0.03", down=True)
    assert stopped.returncode == 2, stopped.stderr
    key = json.loads(stopped.stdout)["journal"]
    finished = run(repo, "--resume", key)
    assert finished.returncode == 0, finished.stderr

    store = FileResultStore(repo)
    (ref,) = store.scan_runs("acme", "bill").runs
    usage = store.read_run(ref).usage
    assert usage is not None
    assert usage.judge.calls == 3
    assert usage.judge.every_call_seen is None
    assert usage.judge.every_cost_known is True
    assert "judge: at least 3 calls, completeness not recorded" in finished.stderr

    run_page = store.read_run(ref)
    english = render_run_html(run_page, locale="en")
    assert (
        "judge at least 0.03 USD: whether every call was seen was not recorded"
        in english
    )
    assert "judge 0.03 USD" not in english
    assert "non è registrato se ogni chiamata sia stata vista" in render_run_html(
        run_page, locale="it"
    )
