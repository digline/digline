"""A resumed run's judges' line holds every leg's calls, and so do the ceilings.
(#1208, ADR 0085 §3)

The journal carries each case's judges' bill beside its target's. Before, it
carried the target's alone, so a resumed run's judges' line held its last leg's
calls, `--max-cost` did not see what the earlier legs' judges were paid, and a
series' sum saw nothing of a run that did not finish.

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
from tests._helpers import stamp_journal_format

from digline.host import series_spent
from digline.report import render_run_html
from digline.store import FileResultStore
from digline.wire import RESUMED_JUDGES
from digline.wire.series import Series, series_said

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


def test_a_resumed_runs_judge_line_is_every_legs(repo: Path) -> None:
    document, said = resumed(repo)
    usage = document["usage"]
    assert isinstance(usage, dict)
    # Three judge calls were made, two of them before the resume.
    assert (usage["judge"]["calls"], usage["judge"]["every_call_seen"]) == (3, True)
    assert usage["judge"]["spent_usd"] == pytest.approx(0.03)
    assert (usage["target"]["calls"], usage["target"]["every_call_seen"]) == (3, True)
    assert RESUMED_JUDGES not in said
    assert "not every call seen" not in said

    store = FileResultStore(repo)
    (ref,) = store.scan_runs("acme", "bill").runs
    page = render_run_html(store.read_run(ref), locale="en")
    assert "judge 0.03 USD" in page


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


def test_a_judge_call_that_raised_before_the_resume_is_still_missing(
    repo: Path,
) -> None:
    """A first leg whose judge raised on every case, and a resume whose judge
    answers: the calls that raised are on no line, the journal says so, and the
    line is a lower bound."""
    stopped = run(repo, "--json", "--max-cost", "0.03", down=True)
    assert stopped.returncode == 2, stopped.stderr
    key = json.loads(stopped.stdout)["journal"]
    finished = run(repo, "--resume", key)
    assert finished.returncode == 0, finished.stderr

    store = FileResultStore(repo)
    (ref,) = store.scan_runs("acme", "bill").runs
    usage = store.read_run(ref).usage
    assert usage is not None
    assert (usage.judge.calls, usage.judge.every_call_seen) == (3, False)
    assert "judge: at least 3 calls, not every call seen" in finished.stderr


def test_the_ceiling_of_a_resumed_run_counts_what_its_judges_were_paid(
    repo: Path,
) -> None:
    """Two cases cost 0.06, 0.02 of it the judge's. Resumed under 0.08, the third
    brings the run to 0.09 and stops it; counting the target's part alone it
    would have ended at 0.07 and never known."""
    stopped = run(repo, "--json", "--max-cost", "0.03")
    key = json.loads(stopped.stdout)["journal"]
    again = run(repo, "--json", "--resume", key, "--max-cost", "0.05")
    assert again.returncode == 2, again.stderr
    document = json.loads(again.stdout)
    assert document["spent_usd"] == pytest.approx(0.09)


# -- a series, and the run that did not finish ------------------------------- #


def spent(root: Path) -> Series:
    return series_spent(FileResultStore(root), "acme", "bill", "s")


def test_a_series_counts_the_run_that_did_not_finish_once(repo: Path) -> None:
    """While it is unfinished from its journal, and from its document once it is
    written: never both, and never neither."""
    stopped = run(repo, "--json", "--series", "s", "--max-cost", "0.05")
    key = json.loads(stopped.stdout)["journal"]
    found = spent(repo)
    assert (found.runs, found.unfinished, found.unfinished_counted) == (0, 1, 1)
    assert found.usd == pytest.approx(0.06)
    assert found.every_cost_known is True

    # Resumed with no series named, it stays in the one it started in.
    finished = run(repo, "--resume", key)
    assert finished.returncode == 0, finished.stderr
    found = spent(repo)
    assert (found.runs, found.unfinished, found.unfinished_counted) == (1, 0, 0)
    assert found.usd == pytest.approx(0.09)


def test_a_run_of_another_series_or_of_none_is_not_in_the_sum(repo: Path) -> None:
    for named in (("--series", "other"), ()):
        assert run(repo, *named, "--max-cost", "0.05").returncode == 2
    found = spent(repo)
    assert (found.unfinished, found.unfinished_counted) == (2, 0)
    assert found.usd == 0.0
    assert "did not finish" not in series_said(found, "en")


def test_the_ceiling_of_a_series_counts_the_run_that_did_not_finish(
    repo: Path,
) -> None:
    """The last open half of #1208: a run stopped at 0.06, then a run in the same
    series with a ceiling of 0.05, refused before its first call."""
    assert run(repo, "--series", "s", "--max-cost", "0.05").returncode == 2
    refused = run(repo, "--series", "s", "--max-cost-series", "0.05")
    assert refused.returncode == 64, refused.stderr
    assert "0.0600 USD over 1 run" in refused.stderr
    assert "is counted on the cases it recorded" in refused.stderr


def test_a_resume_under_the_series_ceiling_does_not_count_itself_twice(
    repo: Path,
) -> None:
    """0.06 spent, all of it this run's: under a series ceiling of 0.10 the run
    may reach 0.10 whole, and it ends at 0.09. Held to the 0.04 the series has
    left it would have stopped at once, over money it had already counted."""
    stopped = run(repo, "--json", "--series", "s", "--max-cost", "0.05")
    key = json.loads(stopped.stdout)["journal"]
    finished = run(repo, "--resume", key, "--max-cost-series", "0.10")
    assert finished.returncode == 0, finished.stderr
    assert "with the 0.0600 USD it spent before the resume" in finished.stderr
    assert spent(repo).usd == pytest.approx(0.09)


def test_a_run_moved_into_a_series_brings_its_whole_bill(repo: Path) -> None:
    """0.06 spent in another series, then resumed into `s` under 0.08: what it
    spent is in no sum of `s`, so nothing is added back and the run may reach
    0.08 whole, not 0.14. Its last case takes it to 0.09 and it is stopped or
    written there, with the ceiling named as it is."""
    stopped = run(repo, "--json", "--series", "other", "--max-cost", "0.05")
    key = json.loads(stopped.stdout)["journal"]
    done = run(repo, "--resume", key, "--series", "s", "--max-cost-series", "0.08")
    assert "which leaves 0.0800 USD" in done.stderr
    assert "spent before the resume" not in done.stderr


def test_a_journal_that_cannot_be_read_is_said_and_never_resumed_into(
    repo: Path,
) -> None:
    """Written by 1.10 or before: what it spent and for which series is not
    known, so it is in no sum and the sentence says so. And a plain `run` names
    what can finish it, where it used to offer a `--resume` that is refused."""
    stopped = run(repo, "--json", "--series", "s", "--max-cost", "0.05")
    key = json.loads(stopped.stdout)["journal"]
    stamp_journal_format(repo, "acme", "bill", key, 4)
    found = spent(repo)
    assert (found.unfinished, found.unfinished_counted) == (1, 0)
    assert (found.unfinished_unread, found.usd) == (1, 0.0)
    assert "left a journal this digline cannot read, and is not counted" in (
        series_said(found, "en")
    )

    plain = run(repo)
    assert plain.returncode == 0, plain.stderr
    assert "journal format 4" in plain.stderr
    assert "Finish this run with digline" in plain.stderr
    assert f"--resume {key}" not in plain.stderr
    assert "Finish it with" not in plain.stderr


# -- how far past its ceiling a run can go ----------------------------------- #


def test_a_stopped_run_goes_past_its_ceiling_by_less_than_one_case(
    repo: Path,
) -> None:
    """The ceiling is read between two cases, so what it can miss is one case's
    calls, the target's and the judge's: here 0.03. Over every ceiling between
    one case and three, with the judge's calls counted as the run goes and again
    after a resume."""
    worst = 0.0
    for cents in (1, 2, 3, 4, 5):
        ceiling = cents / 100 + 0.001
        stopped = run(repo, "--json", "--max-cost", f"{ceiling}")
        assert stopped.returncode == 2, stopped.stderr
        worst = max(worst, json.loads(stopped.stdout)["spent_usd"] - ceiling)
    assert 0.0 < worst < 0.03
    assert worst == pytest.approx(0.029)
