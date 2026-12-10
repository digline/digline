"""A partial measurement launched from the page, under `view --allow-run`.

ADR 0081's test plan for Part A, line by line: each refusal by name, the count
the form must carry, the ceiling with the line that resumes, what the suite's
code prints, and a partial measurement launched from the page refused by
`promote` and `compare`. The server is a real `digline view` in a subprocess,
over the shared suite of `tests/_helpers.py`, whose target and judge are
functions: no provider is called. The pages are pure functions and are tested
as functions at the end, with ADR 0076 §3's marks on the lists.
"""

from __future__ import annotations

import html
import http.client
import json
import re
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from tests._helpers import cli, hand_over, run_key, write_suite

from digline.cli.main import build_parser
from digline.core import CaseResult, Partial, Run
from digline.host import load_suite, suite_runs
from digline.report import case_history
from digline.report.pages import (
    LaunchForm,
    LaunchState,
    case_page,
    launch_page,
    probe_page,
    runs_page,
)
from digline.run import planned_calls
from digline.store import FileResultStore

EXIT_USAGE = 64
TENANT = "acme-bank"
SUITE = "qa"
#: The ceiling every server here is started with, high enough that no run of
#: the shared suite meets it, except where a test asks for the stop.
CEILING = "5"


# --------------------------------------------------------------------------- #
# The server
# --------------------------------------------------------------------------- #


@dataclass
class Served:
    base: str
    line: str
    cookie: str
    process: subprocess.Popen[str]

    @property
    def origin(self) -> str:
        return self.base.rstrip("/")


@contextmanager
def view(repo: Path, *flags: str, opened: bool = True) -> Generator[Served]:
    """A real `digline view --suite suite_qa.py` on an ephemeral port, with the
    session of the browser that opened its address unless `opened` is false.
    The startup line is read off standard output; the rest of both streams is
    read after the process ends, by `ended`."""
    process = subprocess.Popen(
        [
            sys.executable,
            "-u",
            "-m",
            "digline.cli",
            "view",
            "--suite",
            "suite_qa.py",
            "--port",
            "0",
            *flags,
        ],
        cwd=repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        line: str = process.stdout.readline()
        assert "http://" in line, (
            line,
            process.stderr.read() if process.stderr else "",
        )
        address: str = line.split()[3]
        base = address.split("?")[0]
        query: dict[str, list[str]] = urllib.parse.parse_qs(
            urllib.parse.urlparse(address).query
        )
        launch = (query.get("launch") or [""])[0]
        port: int | None = urllib.parse.urlparse(base).port
        assert port is not None
        cookie = hand_over(port, launch) if opened and launch else ""
        yield Served(base=base, line=line, cookie=cookie, process=process)
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)


def ended(served: Served) -> tuple[str, str]:
    """What the server wrote after its startup line, on each stream, once it
    is stopped."""
    served.process.terminate()
    out, err = served.process.communicate(timeout=10)
    return out, err


class _Unfollowed(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        return None


UNFOLLOWED = urllib.request.build_opener(_Unfollowed)


def post(
    served: Served, path: str, fields: list[tuple[str, str]], *, cookie: bool = True
) -> tuple[int, str, str]:
    """A same-origin POST, answered with its status, page and `Location`."""
    request = urllib.request.Request(
        f"{served.origin}{path}",
        data=urllib.parse.urlencode(fields).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": served.origin,
            **({"Cookie": served.cookie} if cookie and served.cookie else {}),
        },
    )
    try:
        with UNFOLLOWED.open(request, timeout=30) as response:
            return response.status, response.read().decode("utf-8"), ""
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8"), exc.headers.get("Location") or ""


def get(served: Served, path: str) -> tuple[int, str]:
    connection = http.client.HTTPConnection(
        "127.0.0.1", urllib.parse.urlparse(served.base).port, timeout=10
    )
    connection.request(
        "GET", path, headers={"Cookie": served.cookie} if served.cookie else {}
    )
    answer = connection.getresponse()
    body = answer.read().decode("utf-8")
    connection.close()
    return answer.status, body


def settled(served: Served, *, timeout: float = 60.0) -> str:
    """The state page once the run launched from the page is no longer
    running."""
    deadline = time.monotonic() + timeout
    while True:
        status, page = get(served, "/run")
        assert status == 200, page
        if "Running:" not in page:
            return page
        assert time.monotonic() < deadline, page
        time.sleep(0.2)


def stored(repo: Path) -> list[str]:
    """The keys of the runs the store holds for the shared suite."""
    runs = repo / ".digline" / TENANT / "runs" / SUITE
    return sorted(path.stem for path in runs.glob("*.json")) if runs.is_dir() else []


def expected_calls(
    repo: Path, cases: list[str], samples: int, floor: str = "2/3"
) -> int:
    """`CallPlan.target_calls` of the selection, worked out here from the
    suite and `planned_calls`, not read off the page under test."""
    suite, _loaded = load_suite(str(repo / "suite_qa.py"), root=repo)
    return planned_calls(
        suite.partial(cases=cases, samples=samples, min_agreement=floor)
    ).target_calls


def refused(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """`digline ARGS`, expected to be refused before anything is served: with
    a timeout, because a refusal that went missing starts a server that never
    ends, and a test that waited on it would hang rather than fail."""
    try:
        return subprocess.run(
            [sys.executable, "-m", "digline.cli", *args],
            cwd=repo,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    except subprocess.TimeoutExpired as exc:
        raise AssertionError(
            f"not refused: digline {' '.join(args)} kept serving"
        ) from exc


#: One case at three samples. The shared suite declares no floor, and three
#: samples need one, so the form gives it, as `--min-agreement` would.
CHOICE = [("case", "capital-it"), ("samples", "3"), ("min_agreement", "2/3")]


# --------------------------------------------------------------------------- #
# Each refusal by name (ADR 0081, test plan)
# --------------------------------------------------------------------------- #


def test_without_the_flag_run_is_a_404_on_every_server(repo: Path) -> None:
    """No flag, no route: the 404 every unknown path gets, on the read-only
    server and on the one that promotes. (ADR 0081 §2, ADR 0032 §2)"""
    run_key(repo)
    for flags in ((), ("--allow-promote",)):
        with view(repo, *flags) as served:
            status, page, _ = post(served, "/run", CHOICE)
            assert status == 404, (flags, page)
            assert "no such action: /run" in page
            assert get(served, "/run")[0] == 404
            assert 'action="/run"' not in get(served, "/")[1]
    # And under the flag the same POST is a route: the control.
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        assert post(served, "/run", CHOICE)[0] == 200


def test_with_the_flag_a_request_without_the_session_is_a_403(repo: Path) -> None:
    """On a server that launches runs somebody may launch one, so a caller
    without the session is refused, not told there is nothing here.
    (ADR 0081 §2, ADR 0033 §3)"""
    run_key(repo)
    before = stored(repo)
    with view(repo, "--allow-run", "--max-cost", CEILING, opened=False) as served:
        status, page, _ = post(served, "/run", CHOICE, cookie=False)
        assert status == 403, page
        assert "launches a partial measurement" in page
    assert stored(repo) == before  # nothing written


def test_allow_run_is_refused_without_suite(repo: Path) -> None:
    """A server of a tenant's pages has no suite to measure, and a proposal
    with no suite is never run. (ADR 0081 §1, §9)"""
    run_key(repo)
    done = refused(repo, "view", "--allow-run", "--max-cost", CEILING, "--port", "0")
    assert done.returncode == EXIT_USAGE, done.stderr
    assert "--allow-run launches a partial measurement of a suite" in done.stderr
    assert "A proposal with no suite is never run" in done.stderr


def test_a_proposal_is_never_the_suite_a_page_runs(repo: Path) -> None:
    """`suite.proposed.toml` given as the suite is refused by its name before
    anything is served. (ADR 0081 §9, ADR 0063 §3)"""
    (repo / "suite.proposed.toml").write_text('name = "qa"\n', encoding="utf-8")
    done = refused(
        repo,
        "view",
        "--suite",
        "suite.proposed.toml",
        "--allow-run",
        "--max-cost",
        CEILING,
        "--port",
        "0",
    )
    assert done.returncode == EXIT_USAGE, done.stderr
    assert "suite.proposed.toml" in done.stderr


def test_allow_run_is_refused_without_max_cost(repo: Path) -> None:
    done = refused(repo, "view", "--suite", "suite_qa.py", "--allow-run", "--port", "0")
    assert done.returncode == EXIT_USAGE, done.stderr
    assert "--allow-run needs --max-cost USD" in done.stderr


def test_max_cost_is_refused_without_allow_run_and_must_be_positive(repo: Path) -> None:
    done = refused(
        repo, "view", "--suite", "suite_qa.py", "--max-cost", "1", "--port", "0"
    )
    assert done.returncode == EXIT_USAGE, done.stderr
    assert "and --allow-run was not given" in done.stderr
    done = refused(
        repo,
        "view",
        "--suite",
        "suite_qa.py",
        "--allow-run",
        "--max-cost",
        "0",
        "--port",
        "0",
    )
    assert done.returncode == EXIT_USAGE, done.stderr
    assert "a cost ceiling is a positive number of USD" in done.stderr


def test_the_flag_has_one_spelling(repo: Path) -> None:
    """`allow_abbrev` is false on `view`, so `--allow-r` is not `--allow-run`:
    the hook that asks about the word sees every spelling that works.
    (ADR 0032 §8)"""
    done = refused(
        repo, "view", "--suite", "suite_qa.py", "--allow-r", "--max-cost", "1"
    )
    assert done.returncode != 0
    assert "unrecognized arguments: --allow-r" in done.stderr


def test_the_start_line_names_the_flag_and_the_ceiling(repo: Path) -> None:
    run_key(repo)
    with view(repo, "--allow-run", "--max-cost", "0.25") as served:
        assert "under --allow-run, each stopped above 0.25 USD" in served.line
        assert "?launch=" in served.line
    with view(repo) as served:
        # The line the README quotes, word for word, on the default server.
        assert "read-only; --allow-promote to promote" in served.line


def test_a_form_that_names_a_ceiling_is_refused(repo: Path) -> None:
    """The ceiling is the server's: a form cannot raise it, or set one.
    (ADR 0081 §5)"""
    run_key(repo)
    before = stored(repo)
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        for name in ("max_cost", "max-cost", "ceiling"):
            calls = str(expected_calls(repo, ["capital-it"], 3))
            status, page, _ = post(
                served, "/run", [*CHOICE, (name, "1000"), ("calls", calls)]
            )
            assert status == 400, (name, page)
            assert "the ceiling is this server&#x27;s --max-cost, 5 USD" in page
    assert stored(repo) == before


def test_no_case_and_the_whole_suite_are_refused(repo: Path) -> None:
    """The page measures a few cases and never the suite. (ADR 0081 §3)"""
    run_key(repo)
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        status, page, _ = post(served, "/run", [("samples", "3")])
        assert status == 400 and "choose the cases to measure" in page
        whole = [("case", "capital-it"), ("case", "capital-fr")]
        status, page, _ = post(served, "/run", whole)
        assert status == 400 and "is a run of the suite" in page
        # The control: the same cases at another count is a partial measurement.
        status, page = post(
            served, "/run", [*whole, ("samples", "2"), ("min_agreement", "1/2")]
        )[:2]
        assert status == 200, page


def test_a_selection_the_suite_refuses_reaches_the_page_as_a_400(repo: Path) -> None:
    """`Suite.partial`'s refusal, in its own sentence, and nothing written:
    never a connection closed. (ADR 0081, Consequences)"""
    run_key(repo)
    before = stored(repo)
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        status, page, _ = post(served, "/run", [("case", "capital-xx")])
        assert status == 400, page
        assert "declares no case capital-xx" in page
    assert stored(repo) == before


# --------------------------------------------------------------------------- #
# The probe and the count (ADR 0081 §4)
# --------------------------------------------------------------------------- #


def test_the_probe_plans_and_calls_nothing(repo: Path) -> None:
    run_key(repo)
    before = stored(repo)
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        status, page, _ = post(served, "/run", CHOICE)
    assert status == 200, page
    assert "an estimate, not a ceiling" in page
    assert (
        "A partial measurement: 1 of 2 cases × 3 samples, where the suite asks 1"
        in page
    )
    # The count is typed, never filled in by the page.
    assert '<input type="text" inputmode="numeric" name="calls" value="">' in page
    # Under the button, the command that does the same.
    assert (
        "digline run --suite suite_qa.py --max-cost 5 --case capital-it --samples 3 "
        "--min-agreement 2/3" in page
    )
    assert stored(repo) == before


def test_a_count_that_does_not_match_is_refused_and_runs_nothing(repo: Path) -> None:
    run_key(repo)
    before = stored(repo)
    expected = expected_calls(repo, ["capital-it"], 3)
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        status, page, _ = post(served, "/run", [*CHOICE, ("calls", str(expected + 1))])
        assert status == 400, page
        assert (
            f"calls={expected + 1} does not match this suite, which plans {expected}"
            in page
        )
        assert get(served, "/run")[1].count("No run has been launched") == 1
    assert stored(repo) == before


def test_the_count_the_form_carries_is_the_plans_target_calls(repo: Path) -> None:
    """Typed back as `CallPlan.target_calls` of the selection, worked out
    here, the run starts, finishes, and is written marked partial; the state
    page offers the run alone and gives no verdict and no exit code."""
    run_key(repo)
    before = stored(repo)
    expected = expected_calls(repo, ["capital-it"], 3)
    assert expected == 3
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        status, page, location = post(
            served, "/run", [*CHOICE, ("calls", str(expected))]
        )
        assert status == 303, page
        assert location.startswith("/run")
        page = settled(served)
    new = [key for key in stored(repo) if key not in before]
    assert len(new) == 1, new
    assert f"Finished: run {new[0]}." in page
    assert f"/compare?run={new[0]}" in page
    assert "No verdict and no exit code" in page
    document = json.loads(
        (repo / ".digline" / TENANT / "runs" / SUITE / f"{new[0]}.json").read_text(
            encoding="utf-8"
        )
    )
    assert document["partial"]["cases"] == ["capital-it"]
    assert document["partial"]["samples"] == 3


def test_a_second_launch_diffs_against_the_first_and_is_refused_by_promote_and_compare(
    repo: Path,
) -> None:
    """The newest partial measurement at the same samples is offered to diff,
    and a partial measurement launched from the page is refused by promotion
    and by `compare`, by ADR 0076 §3's refusals. (ADR 0081, test plan)"""
    run_key(repo)
    calls = str(expected_calls(repo, ["capital-it"], 3))
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        assert post(served, "/run", [*CHOICE, ("calls", calls)])[0] == 303
        first = settled(served)
        assert "No other partial measurement at these samples" in first
        assert post(served, "/run", [*CHOICE, ("calls", calls)])[0] == 303
        second = settled(served)
    keys = [
        key
        for key in stored(repo)
        if json.loads(
            (repo / ".digline" / TENANT / "runs" / SUITE / f"{key}.json").read_text(
                encoding="utf-8"
            )
        ).get("partial")
    ]
    assert len(keys) == 2, keys
    older, newer = keys
    assert f"/compare?run={newer}&amp;against={older}" in second

    promoted = cli(
        repo, "promote", "--suite", "suite_qa.py", "--run", newer, "--replacing", "none"
    )
    assert promoted.returncode == EXIT_USAGE, promoted.stderr
    assert "partial measurement" in promoted.stderr
    compared = cli(repo, "compare", "--suite", "suite_qa.py", "--run", newer)
    assert compared.returncode == EXIT_USAGE, compared.stderr
    assert "diff" in compared.stderr


def test_a_second_run_while_one_is_in_flight_is_refused(repo: Path) -> None:
    """One run at a time per server: the target waits on a file the test
    writes once the second launch has been refused. (ADR 0081 §6)"""
    gate = repo / "go"
    write_suite(
        repo,
        preamble=(f"import pathlib, time\n_GO = pathlib.Path({str(gate)!r})\n"),
    )
    source = (repo / "suite_qa.py").read_text(encoding="utf-8")
    (repo / "suite_qa.py").write_text(
        source + "\n\n_unblocked = target\n\n\ndef target(case):\n"
        "    deadline = time.monotonic() + 30\n"
        "    while not _GO.exists() and time.monotonic() < deadline:\n"
        "        time.sleep(0.05)\n"
        "    return _unblocked(case)\n",
        encoding="utf-8",
    )
    gate.write_text("", encoding="utf-8")
    run_key(repo)
    gate.unlink()
    calls = str(expected_calls(repo, ["capital-it"], 3))
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        assert post(served, "/run", [*CHOICE, ("calls", calls)])[0] == 303
        status, page, _ = post(served, "/run", [*CHOICE, ("calls", calls)])
        assert status == 409, page
        assert "launches one at a time" in page
        assert "Running: 1 × 3 samples" in get(served, "/run")[1]
        gate.write_text("", encoding="utf-8")
        assert "Finished: run" in settled(served)


# --------------------------------------------------------------------------- #
# The ceiling, and what the suite's code prints (ADR 0081 §5, §7)
# --------------------------------------------------------------------------- #


def test_the_ceiling_stops_a_run_from_the_page_and_shows_the_resume_line(
    repo: Path,
) -> None:
    """Each call costs 0.01 USD: under a ceiling of 0.005 the run stops after
    the first case with ADR 0064 §2's sentence, and the page shows the line
    that finishes it without running it."""
    run_key(repo)
    two = [
        ("case", "capital-it"),
        ("case", "capital-fr"),
        ("samples", "2"),
        ("min_agreement", "1/2"),
    ]
    calls = str(
        planned_calls(
            load_suite(str(repo / "suite_qa.py"), root=repo)[0].partial(
                cases=["capital-it", "capital-fr"], samples=2, min_agreement="1/2"
            )
        ).target_calls
    )
    with view(repo, "--allow-run", "--max-cost", "0.005") as served:
        assert post(served, "/run", [*two, ("calls", calls)])[0] == 303
        page = settled(served)
    assert "Stopped by the ceiling:" in page
    assert "stopped" in page and "0.005" in page
    journal = sorted(
        (repo / ".digline" / TENANT / "runs" / SUITE / ".pending").iterdir()
    )
    assert journal, "the journal holds what was paid for"
    assert "digline run --suite suite_qa.py --resume " in page
    assert "Finished: run" not in page


def test_what_the_suites_code_prints_reaches_standard_error(repo: Path) -> None:
    source = (repo / "suite_qa.py").read_text(encoding="utf-8")
    (repo / "suite_qa.py").write_text(
        source + "\n\n_quiet = target\n\n\ndef target(case):\n"
        "    print('PRINTED-BY-THE-TARGET')\n"
        "    return _quiet(case)\n",
        encoding="utf-8",
    )
    run_key(repo)
    calls = str(expected_calls(repo, ["capital-it"], 3))
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        assert post(served, "/run", [*CHOICE, ("calls", calls)])[0] == 303
        assert "Finished: run" in settled(served)
        out, err = ended(served)
    assert "PRINTED-BY-THE-TARGET" not in out
    assert "PRINTED-BY-THE-TARGET" in err


# --------------------------------------------------------------------------- #
# The pages, as functions
# --------------------------------------------------------------------------- #


def partial_run(created_at: str, *, cases: tuple[str, ...], samples: int) -> Run:
    return Run(
        tenant="acme",
        environment="dev",
        suite="brief",
        config_hash="cfg",
        created_at=created_at,
        git_commit="abc1234",
        results=tuple(CaseResult(case_id=case, verdicts=()) for case in cases),
        partial=Partial(
            cases=cases, samples=samples, suite_samples=1, suite_config_hash="whole"
        ),
    )


WHOLE = Run(
    tenant="acme",
    environment="dev",
    suite="brief",
    config_hash="cfg",
    created_at="2026-12-10T09:00:00+00:00",
    git_commit="abc1234",
    results=(
        CaseResult(case_id="a", verdicts=()),
        CaseResult(case_id="b", verdicts=()),
    ),
)
PART = partial_run("2026-12-10T10:00:00+00:00", cases=("a",), samples=10)


def test_the_runs_page_marks_a_partial_measurement_by_the_field() -> None:
    runs = [("key-whole", WHOLE), ("key-part", PART)]
    marked = runs_page(
        runs,
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=False,
        refused={},
        partial=frozenset({"key-part"}),
        launch=None,
    )
    assert marked.count('<span class="mark"') == 1
    assert "a partial measurement, 10 samples of the cases chosen at launch" in marked
    unmarked = runs_page(
        runs,
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=False,
        refused={},
        partial=frozenset(),
        launch=None,
    )
    assert '<span class="mark"' not in unmarked


def test_the_listing_marks_partial_measurements(tmp_path: Path) -> None:
    store = FileResultStore(tmp_path)
    store.write_run(WHOLE)
    store.write_run(PART)
    listed = suite_runs(store, "acme", "brief", mint=None)
    assert len(listed.runs) == 2
    assert [key for key, run in listed.runs if run.partial is not None] == sorted(
        listed.partial
    )
    assert len(listed.partial) == 1


def test_a_case_a_partial_measurement_did_not_choose_is_not_absent() -> None:
    history = case_history([("key-whole", WHOLE), ("key-part", PART)], "b")
    by_key = {entry.run_key: entry for entry in history.entries}
    assert by_key["key-part"].partial and by_key["key-part"].partial_samples == 10
    assert not by_key["key-whole"].partial
    page = case_page(history, baseline_key=None, locale="en", suite="brief")
    assert "not chosen in this partial measurement" in page
    assert page.count('<span class="mark"') == 1
    italian = case_page(history, baseline_key=None, locale="it", suite="brief")
    assert "non scelto in questa misura parziale" in italian


def test_the_form_is_drawn_only_with_the_launch_and_says_the_ceiling() -> None:
    form = LaunchForm(
        cases=("a", "b"),
        samples=1,
        max_cost=0.5,
        base=("digline", "run", "--suite", "s.py", "--max-cost", "0.5"),
    )
    page = runs_page(
        [("key-whole", WHOLE)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=False,
        refused={},
        partial=frozenset(),
        launch=form,
    )
    assert 'action="/run"' in page
    assert 'data-flag="--case" data-value="a"' in page
    assert "stops above 0.5 USD" in page
    assert "promotes nothing — restart with --allow-promote" in page
    assert "max_cost" not in page
    plain = runs_page(
        [("key-whole", WHOLE)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=False,
        refused={},
        partial=frozenset(),
        launch=None,
    )
    assert 'action="/run"' not in plain
    assert "read-only — restart with --allow-promote" in plain


def test_the_probe_and_state_pages_in_italian() -> None:
    probe = probe_page(
        suite="brief",
        locale="it",
        plan="tenant acme: 3 calls",
        partial="",
        estimate="no cost estimate",
        max_cost=1.0,
        base=("digline", "run"),
        cases=("a",),
        samples="3",
        min_agreement="",
    )
    assert "una stima, non un tetto" in probe
    state = launch_page(
        LaunchState(state="stopped", said="stopped", resume="digline run --resume K"),
        suite="brief",
        locale="it",
    )
    assert "Fermata dal tetto" in state
    assert "digline run --resume K" in state


def test_the_line_under_the_button_is_the_same_run_for_digline_s_parser(
    repo: Path,
) -> None:
    """The command the probe shows, read by `digline`'s own parser, names the
    same suite, cases, samples, floor and the server's ceiling. (ADR 0061 §2)"""
    run_key(repo)
    with view(repo, "--allow-run", "--max-cost", CEILING) as served:
        status, page, _ = post(served, "/run", CHOICE)
    assert status == 200, page
    found = re.findall(r'<pre class="snippet command"[^>]*>([^<]*)</pre>', page)
    assert len(found) == 1, found
    words = shlex.split(html.unescape(found[0]))
    assert words[:2] == ["digline", "run"]
    args = build_parser().parse_args(words[1:])
    assert args.suite == "suite_qa.py"
    assert args.case == ["capital-it"]
    assert (args.samples, args.min_agreement, args.max_cost) == (3, "2/3", 5.0)
