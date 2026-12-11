"""A partial measurement: the cases and the samples chosen at launch. (ADR 0076)

The test plan of ADR 0076, line by line: `Suite.partial` and its refusals, the
`partial` key, what reads it, `--resume`, and the reading `diff` makes on the
common cases. The command line is driven in a real process, as `test_cli.py`
drives it, because exit codes and the split between stdout and stderr are what
a pipeline reads. No provider is called: every target here is a function.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import pytest
from tests.test_projection import Table

from digline.core import (
    Contains,
    JudgeReply,
    LlmRubric,
    Partial,
    PassRate,
    RefusedError,
    Run,
    diff,
    project_served,
    run_from_json,
    run_to_json,
)
from digline.core.diff import CheckDifference
from digline.core.run import key_of
from digline.host import measure, prepare
from digline.host.estimate import estimate
from digline.host.series import series_spent
from digline.host.where import runs_of
from digline.report.partial import partial_line
from digline.run import Case, Response, Suite, execute, planned_calls
from digline.run.driver import price_digest_of
from digline.run.replay import ReplayError, rejudge
from digline.store import FileResultStore, PartialMeasurementError, RunRef, journal_key
from digline.wire.contract import run_exit_code

TENANT = "acme"
NAME = "part"
NOW = "2026-12-09T10:00:00.000000+00:00"
LATER = "2026-12-09T11:00:00.000000+00:00"
LATEST = "2026-12-09T12:00:00.000000+00:00"
EXIT_USAGE = 64


def answering(case: Case) -> Response:
    return Response(output="no" if case.id == "bad" else "yes", cost_usd=0.01)


def a_suite(**changes: object) -> Suite:
    fields: dict[str, object] = {
        "tenant": TENANT,
        "environment": "staging",
        "name": NAME,
        "assertions": [Contains(needle="yes")],
        "cases": [
            Case(id="c1"),
            Case(id="c2"),
            Case(id="c3"),
            Case(id="held", suspended="waiting for the data"),
            Case(id="watch", canary=True),
        ],
        "samples": 3,
        "min_agreement": "2/3",
    }
    fields.update(changes)
    return Suite(**fields)  # pyright: ignore[reportArgumentType]


# --------------------------------------------------------------------------- #
# Suite.partial: the refusals, each with its control (§1)
# --------------------------------------------------------------------------- #


def test_an_id_the_suite_does_not_declare_is_refused_by_name() -> None:
    with pytest.raises(RefusedError, match="declares no case c9"):
        a_suite().partial(cases=["c1", "c9"])
    assert [c.id for c in a_suite().partial(cases=["c1"]).cases] == ["c1"]


def test_a_suspended_case_is_refused() -> None:
    with pytest.raises(RefusedError, match="held suspended"):
        a_suite().partial(cases=["held"])


def test_the_selection_keeps_the_declared_order() -> None:
    chosen = a_suite().partial(cases=["c3", "c1"])
    assert [c.id for c in chosen.cases] == ["c1", "c3"]


def test_an_unreachable_floor_is_refused_naming_min_agreement() -> None:
    """2/3 cannot be reached at ten samples, and a floor is never rescaled:
    the person gives the floor of this measurement."""
    with pytest.raises(RefusedError, match="give --min-agreement"):
        a_suite().partial(cases=["c1"], samples=10)
    given = a_suite().partial(cases=["c1"], samples=10, min_agreement="7/10")
    assert (given.samples, given.min_agreement) == (10, 0.7)
    # A floor the suite's count reaches is kept: six samples reach 2/3.
    six = a_suite().partial(cases=["c1"], samples=6)
    assert six.min_agreement == pytest.approx(2 / 3)


def test_the_floor_given_enters_the_measurements_config_hash() -> None:
    seven = a_suite().partial(cases=["c1"], samples=10, min_agreement="7/10")
    eight = a_suite().partial(cases=["c1"], samples=10, min_agreement="8/10")
    assert seven.config_hash() != eight.config_hash()


def test_an_at_least_with_another_n_is_refused_naming_the_check() -> None:
    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=0.9, reason="r")

    rubric = LlmRubric(
        rubric="ok?",
        judge=judge,
        threshold=0.7,
        tolerance=0.05,
        at_least="2/3",
        name="tone",
    )
    judged = a_suite(assertions=[rubric])
    with pytest.raises(RefusedError, match="check 'tone' declares at_least"):
        judged.partial(cases=["c1"], samples=4, min_agreement="2/4")
    # The control: the same count the check was written for.
    assert judged.partial(cases=["c1"]).samples == 3


def test_one_sample_of_a_canary_is_refused() -> None:
    with pytest.raises(RefusedError, match="watch watches the model"):
        a_suite().partial(cases=["c1", "watch"], samples=1)
    assert a_suite().partial(cases=["c1"], samples=1).samples == 1


def test_a_partial_measurement_is_not_derived_twice() -> None:
    with pytest.raises(RefusedError, match="already a partial measurement"):
        a_suite().partial(cases=["c1"]).partial(samples=6)


# --------------------------------------------------------------------------- #
# the document (§2)
# --------------------------------------------------------------------------- #


def test_the_document_carries_partial_and_a_run_of_the_suite_none() -> None:
    whole = a_suite()
    chosen = whole.partial(cases=["c1"], samples=10, min_agreement="7/10")
    run = execute(chosen, answering, created_at=NOW)
    assert run.partial == Partial(
        cases=("c1",),
        samples=10,
        suite_samples=3,
        suite_config_hash=whole.config_hash(pricing=price_digest_of(answering)),
    )
    assert run.partial is not None
    # The measurement's own hash, at its own count.
    assert run.config_hash != run.partial.suite_config_hash
    assert run_from_json(run_to_json(run)).partial == run.partial
    of_the_suite = execute(whole, answering, created_at=NOW)
    assert of_the_suite.partial is None
    assert "partial" not in json.loads(run_to_json(of_the_suite))


def test_a_selection_at_the_suites_count_keeps_the_suites_hash() -> None:
    """`--case` alone: the samples are the suite's, so `diff` pairs it with a
    run of the suite."""
    whole = a_suite()
    run = execute(whole.partial(cases=["c1", "c2"]), answering, created_at=NOW)
    assert run.partial is not None
    assert run.config_hash == run.partial.suite_config_hash


def test_under_projection_the_cases_are_tokens_and_the_digest_in_clear() -> None:
    run = execute(a_suite().partial(cases=["c1"]), answering, created_at=NOW)
    projected = project_served(run, Table())
    assert projected.partial is not None and run.partial is not None
    assert projected.partial.cases != ("c1",)
    assert projected.partial.suite_config_hash == run.partial.suite_config_hash
    assert projected.partial.samples == run.partial.samples


# --------------------------------------------------------------------------- #
# the run's own exit code (§3)
# --------------------------------------------------------------------------- #


def test_a_subject_case_beside_a_canary_exits_on_the_subject_case() -> None:
    """The mixed case first: a partial measurement of a subject case and a
    canary judged the subject case, and exits on it; the canary alone judged
    nothing of the system, and exits 2."""
    whole = a_suite(
        cases=[Case(id="bad"), Case(id="c1"), Case(id="watch", canary=True)]
    )
    mixed = execute(whole.partial(cases=["bad", "watch"]), answering, created_at=NOW)
    assert run_exit_code(mixed, declared=whole.declared().of(mixed)) == 0
    alone = execute(whole.partial(cases=["watch"]), answering, created_at=NOW)
    assert run_exit_code(alone, declared=whole.declared().of(alone)) == 2
    # The control: read with no declaration, the document's canary counts,
    # and it judged. The declaration is what says it measured nothing.
    assert run_exit_code(alone, declared=None) == 0


# --------------------------------------------------------------------------- #
# what reads it: promotion, latest, where, the estimate, the series (§3)
# --------------------------------------------------------------------------- #


def written(root: Path, suite: Suite, *, at: str, metadata: object = None) -> str:
    store = FileResultStore(root)
    run = execute(suite, answering, created_at=at, run_metadata=metadata)  # pyright: ignore[reportArgumentType]
    store.write_run(run)
    return key_of(run.created_at, run.config_hash)


def test_promotion_refuses_a_partial_measurement_first(tmp_path: Path) -> None:
    """Before condition 13, which would refuse it too for a reason that does
    not name it. The control, a run of the suite, promotes."""
    whole = a_suite()
    store = FileResultStore(tmp_path)
    partial = written(tmp_path, whole.partial(cases=["c1"]), at=NOW)
    with pytest.raises(PartialMeasurementError, match="is a partial measurement"):
        store.promote_baseline(
            RunRef(tenant=TENANT, suite=NAME, key=partial),
            whole.config_hash(pricing=price_digest_of(answering)),
            expected_baseline=None,
            declared=whole.declared(),
            promoted_at=LATEST,
        )
    measured = written(tmp_path, whole, at=LATER)
    store.promote_baseline(
        RunRef(tenant=TENANT, suite=NAME, key=measured),
        whole.config_hash(pricing=price_digest_of(answering)),
        expected_baseline=None,
        declared=whole.declared(),
        promoted_at=LATEST,
    )


def test_where_and_the_estimate_step_over_a_partial_measurement(tmp_path: Path) -> None:
    whole = a_suite()
    measured = written(tmp_path, whole, at=NOW)
    written(tmp_path, whole.partial(cases=["c1"], samples=6), at=LATER)
    store = FileResultStore(tmp_path)
    assert [key for key, _ in runs_of(store, TENANT, whole)] == [measured]
    plan = planned_calls(whole)
    guessed = estimate(
        store, whole, plan, whole.config_hash(pricing=price_digest_of(answering))
    )
    assert guessed.key == measured


@pytest.mark.parametrize(
    "selection",
    [
        pytest.param({"cases": ["c1", "c2", "c3", "watch"]}, id="every-case"),
        pytest.param({"samples": 3}, id="the-suites-count"),
    ],
)
def test_a_re_judge_refuses_a_partial_measurement(
    selection: dict[str, object],
) -> None:
    """A partial measurement that covers what the suite asks, every case it
    does not set aside or each case at the suite's count, recorded every
    answer a re-judge reads. Until this a re-judge of it judged them as a run
    of the suite and carried no `partial`, so `compare` accepted what it
    refuses from the run the answers came from. Refused, by name, before the
    first judge is paid. The control, a run of the suite, is re-judged.
    (ADR 0076 §3)"""
    whole = a_suite(record_responses=True)
    chosen = whole.partial(**selection)  # pyright: ignore[reportArgumentType]
    source = execute(chosen, answering, created_at=NOW)
    assert source.partial is not None
    with pytest.raises(ReplayError, match="is a partial measurement"):
        rejudge(
            whole,
            source,
            key=key_of(source.created_at, source.config_hash),
            created_at=LATER,
        )
    measured = execute(whole, answering, created_at=NOW)
    again = rejudge(
        whole,
        measured,
        key=key_of(measured.created_at, measured.config_hash),
        created_at=LATER,
    )
    assert again.partial is None
    assert again.rejudged_from is not None


def test_a_series_counts_a_partial_measurement(tmp_path: Path) -> None:
    """Its money was spent. (ADR 0073)"""
    written(
        tmp_path,
        a_suite().partial(cases=["c1"]),
        at=NOW,
        metadata={"series": "probe"},
    )
    assert series_spent(FileResultStore(tmp_path), TENANT, NAME, "probe").runs == 1


# --------------------------------------------------------------------------- #
# --resume (§4)
# --------------------------------------------------------------------------- #


class Dying:
    def __init__(self, die_at: int) -> None:
        self.calls: list[str] = []
        self.die_at = die_at

    def __call__(self, case: Case) -> Response:
        self.calls.append(case.id)
        if len(self.calls) == self.die_at:
            raise SystemExit(9)
        return answering(case)


def test_the_header_records_the_selection_and_the_floor_given(tmp_path: Path) -> None:
    whole = a_suite()
    chosen = whole.partial(cases=["c1", "c2"], samples=10, min_agreement="7/10")
    target = Dying(die_at=11)
    store = FileResultStore(tmp_path)
    prepared = prepare(chosen, target, now=NOW, git_commit=None, artifacts={})
    with pytest.raises(SystemExit):
        measure(chosen, target, store=store, prepared=prepared, marker_root=None)
    [pending] = store.pending(TENANT, NAME)
    assert pending.header is not None
    assert pending.header.partial is not None
    assert pending.header.partial.cases == ("c1", "c2")
    assert pending.header.partial_min_agreement == "7/10"
    assert pending.key == journal_key(prepared.header)
    # Rebuilt from the header, the measurement resumes as the same one; the
    # suite as declared is refused, naming what moved.
    rebuilt = whole.partial(
        cases=list(pending.header.partial.cases),
        samples=pending.header.partial.samples,
        min_agreement=pending.header.partial_min_agreement,
    )
    again = prepare(
        rebuilt, answering, now=LATER, git_commit=None, artifacts={}, resume=pending
    )
    assert again.created_at == NOW
    with pytest.raises(Exception, match="partial"):
        prepare(
            whole, answering, now=LATER, git_commit=None, artifacts={}, resume=pending
        )


# --------------------------------------------------------------------------- #
# diff on the common cases (§3; ADR 0078 §6)
# --------------------------------------------------------------------------- #


def _rated(*cases: str) -> Suite:
    return a_suite(
        cases=[Case(id=c) for c in cases],
        run_assertions=[PassRate(over="contains", threshold=0.5, tolerance=0)],
        samples=1,
        min_agreement=None,
    )


def _pass_rate(rows: Sequence[CheckDifference]) -> CheckDifference:
    [row] = [row for row in rows if row.scope == "run"]
    return row


def test_diff_reads_a_partial_against_a_whole_run_on_the_common_cases() -> None:
    """The whole run passes two of three; the partial measurement measured
    one that passes. Over the whole runs that is 0.667 against 1.0 and a
    difference; over the one case both judged it is the same."""
    whole = _rated("c1", "c2", "bad")
    of_the_suite = execute(whole, answering, created_at=NOW)
    chosen = execute(whole.partial(cases=["c1"]), answering, created_at=LATER)
    row = _pass_rate(diff(of_the_suite, chosen).checks)
    assert row.common is not None
    assert row.common.cases == 1
    assert row.outcome == "same"
    assert row.delta == 0.0
    # Symmetric: swapped, the same reading.
    swapped = _pass_rate(diff(chosen, of_the_suite).checks)
    assert swapped.outcome == "same"
    # The control: two runs of the suite read the whole-run figures.
    other = execute(_rated("c1", "c2", "bad"), answering, created_at=LATER)
    assert _pass_rate(diff(of_the_suite, other).checks).common is None


def test_diff_names_the_side_that_is_partial() -> None:
    from digline.report import diff as diff_report

    whole = _rated("c1", "c2", "bad")
    of_the_suite = execute(whole, answering, created_at=NOW)
    chosen = execute(whole.partial(cases=["c1"]), answering, created_at=LATER)
    lines = diff_report.header_lines(
        diff(of_the_suite, chosen), locale="en", labels=("left", "right")
    )
    assert lines[0].startswith("right is a partial measurement: 1 case × 1 samples")
    assert not any(line.startswith("left is a partial") for line in lines)


def test_the_first_line_in_english_and_in_italian() -> None:
    chosen = Partial(
        cases=("c1",), samples=10, suite_samples=3, suite_config_hash="f" * 16
    )
    assert partial_line(chosen, 40, "en").startswith(
        "A partial measurement: 1 of 40 cases × 10 samples, where the suite asks 3."
    )
    assert partial_line(chosen, 40, "it").startswith(
        "Una misura parziale: 1 di 40 casi × 10 campioni, dove la suite ne chiede 3."
    )


# --------------------------------------------------------------------------- #
# through the command line
# --------------------------------------------------------------------------- #

SUITE_PY = """\
import os

from digline.core import Contains, PassRate
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="part",
    assertions=[Contains(needle="yes")],
    run_assertions=[PassRate(over="contains", threshold=0.5, tolerance=0)],
    cases=[
        Case(id="c1"),
        Case(id="c2"),
        Case(id="c3"),
        Case(id="held", suspended="waiting for the data"),
    ],
    samples=3,
    min_agreement="2/3",
    record_responses=True,
)


def target(case):
    if os.environ.get("DIE_AT") == case.id:
        raise SystemExit(9)
    return Response(output="yes", cost_usd=0.01)
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "suite_part.py").write_text(SUITE_PY, encoding="utf-8")
    return tmp_path


def cli(
    root: Path, *args: str, die_at: str | None = None
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.pop("DIE_AT", None)
    if die_at is not None:
        env["DIE_AT"] = die_at
    return subprocess.run(
        [sys.executable, "-m", "digline.cli", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def run(root: Path, *args: str) -> str:
    done = cli(root, "run", "--suite", "suite_part.py", *args)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_run_refuses_before_the_first_call(repo: Path) -> None:
    unknown = cli(repo, "run", "--suite", "suite_part.py", "--case", "c9")
    assert unknown.returncode == EXIT_USAGE, unknown.stderr
    assert "declares no case c9" in unknown.stderr
    floor = cli(
        repo, "run", "--suite", "suite_part.py", "--case", "c1", "--samples", "10"
    )
    assert floor.returncode == EXIT_USAGE
    assert "--min-agreement" in floor.stderr
    # Nothing was written: no run, no journal.
    assert not (repo / ".digline" / "acme" / "runs").exists()


def test_run_announces_the_measurement_and_compare_refuses_it(repo: Path) -> None:
    key = run(repo, "--case", "c1", "--samples", "10", "--min-agreement", "7/10")
    done = cli(repo, "compare", "--suite", "suite_part.py", "--run", key)
    assert done.returncode == EXIT_USAGE
    assert "is a partial measurement" in done.stderr
    assert "digline diff" in done.stderr
    announced = cli(repo, "run", "--suite", "suite_part.py", "--case", "c1", "--json")
    assert announced.returncode == 0, announced.stderr
    # At the suite's own samples, so diff also reads it beside a run of the
    # suite, and the line says so.
    assert (
        "A partial measurement: 1 of 4 cases × 3 samples, as the suite asks. "
        "It is not a run of the suite: promote and compare refuse it, and diff "
        "reads it beside another partial measurement at 3 samples, or beside a "
        "run of the suite where it kept the suite's floor" in announced.stderr
    )
    written = json.loads(announced.stdout)
    assert written["partial"]["cases"] == ["c1"]
    # Read back by its key: `latest` steps over it.
    assert f"--run {written['key']}  # reads this partial measurement back" in (
        announced.stderr
    )


def test_promote_refuses_it_naming_it(repo: Path) -> None:
    key = run(repo, "--case", "c1")
    done = cli(
        repo, "promote", "--replacing", "none", "--suite", "suite_part.py", "--run", key
    )
    assert done.returncode == EXIT_USAGE, done.stderr
    assert "is a partial measurement (1 case × 3 samples)" in done.stderr


def test_latest_steps_over_a_newer_partial_and_a_newer_replay(repo: Path) -> None:
    measured = run(repo)
    # The control: with neither, `latest` is the newest run.
    alone = cli(
        repo, "explain", "--suite", "suite_part.py", "--run", "latest", "--json"
    )
    assert json.loads(alone.stdout)["run_key"] == measured
    partial = run(repo, "--case", "c1")
    replay = cli(repo, "rejudge", "--suite", "suite_part.py", "--run", measured)
    assert replay.returncode == 0, replay.stderr
    read = cli(repo, "explain", "--suite", "suite_part.py", "--run", "latest", "--json")
    assert json.loads(read.stdout)["run_key"] == measured
    assert f"a newer partial measurement exists: {partial}" in read.stderr
    assert "a newer re-judge exists: " in read.stderr


def test_diff_pairs_two_at_one_count_and_refuses_two_at_two(repo: Path) -> None:
    ten = run(repo, "--case", "c1", "--samples", "10", "--min-agreement", "7/10")
    ten_again = run(
        repo,
        "--case",
        "c1",
        "--case",
        "c2",
        "--samples",
        "10",
        "--min-agreement",
        "7/10",
    )
    six = run(repo, "--case", "c1", "--samples", "6")
    paired = cli(repo, "diff", "--suite", "suite_part.py", ten, ten_again)
    assert paired.returncode == 0, paired.stderr
    assert "is a partial measurement" in paired.stdout
    refused = cli(repo, "diff", "--suite", "suite_part.py", ten, six)
    assert refused.returncode == EXIT_USAGE


def test_list_marks_it_and_report_and_explain_read_it_alone(repo: Path) -> None:
    measured = run(repo)
    promoted = cli(
        repo,
        "promote",
        "--replacing",
        "none",
        "--suite",
        "suite_part.py",
        "--run",
        measured,
    )
    assert promoted.returncode == 0, promoted.stderr
    key = run(repo, "--case", "c1")
    listed = cli(repo, "list", "--suite", "suite_part.py")
    assert f"% {key}" in listed.stdout
    assert "% = partial measurement" in listed.stdout
    explained = cli(repo, "explain", "--suite", "suite_part.py", "--run", key, "--json")
    assert json.loads(explained.stdout)["reading"] == "run"
    said = cli(repo, "explain", "--suite", "suite_part.py", "--run", key)
    assert said.stdout.startswith("A partial measurement: 1 of 4 cases")
    out = repo / "report.html"
    reported = cli(
        repo,
        "report",
        "--suite",
        "suite_part.py",
        "--run",
        key,
        "--locale",
        "it",
        "--out",
        str(out),
    )
    assert reported.returncode == 0, reported.stderr
    assert "Una misura parziale: 1 caso × 3 campioni" in out.read_text(encoding="utf-8")


def test_log_leaves_it_out_of_the_spread_by_name(repo: Path) -> None:
    run(repo)
    run(repo, "--case", "c1")
    run(repo)
    done = cli(repo, "log", "--suite", "suite_part.py", "--json")
    assert done.returncode == 0, done.stderr
    assert '"partial": 1' in done.stdout


def test_resume_finishes_it_as_the_same_measurement(repo: Path) -> None:
    killed = cli(
        repo,
        "run",
        "--suite",
        "suite_part.py",
        "--case",
        "c1",
        "--case",
        "c2",
        "--samples",
        "6",
        die_at="c2",
    )
    assert killed.returncode != 0
    beside = cli(repo, "run", "--suite", "suite_part.py", "--resume", "--case", "c1")
    assert beside.returncode == EXIT_USAGE
    assert "not taken beside --resume" in beside.stderr
    finished = cli(repo, "run", "--suite", "suite_part.py", "--resume")
    assert finished.returncode == 0, finished.stderr
    document = next((repo / ".digline" / "acme" / "runs" / "part").glob("*.json"))
    written_run = run_from_json(document.read_text(encoding="utf-8"))
    assert isinstance(written_run, Run)
    assert written_run.partial is not None
    assert written_run.partial.cases == ("c1", "c2")
    assert written_run.partial.samples == 6
