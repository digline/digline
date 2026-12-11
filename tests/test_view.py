"""The four screens, and the route that writes where there is one.

The screens are pure functions, so they are tested as functions: no socket, no
port, no waiting. The server is tested end to end in a subprocess for the
things only a real server can show — that the routes are wired, that a POST
from another origin is refused, and that `POST /promote` is a 404 on the
default server that leaves the store where it was.

Two fixtures, because there are two servers and the default is the one that
ships: `served` is `digline view`, `served_promoting` is `digline view
--allow-promote`. A test that lands on the wrong one still passes for the
reading routes, which is why the promotion tests name the flagged fixture
explicitly rather than taking whatever the module hands them. (ADR 0032 §1)

The flagged fixture also hands over the **launch cookie** its server minted,
and every promotion test sends it unless the test is about its absence. A test
of the origin check that sent no cookie would be refused by the key instead,
and go on passing with the origin check deleted. (ADR 0033)
"""

from __future__ import annotations

import ast
import http.client
import json
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from dataclasses import replace
from html import unescape
from pathlib import Path

import pytest
from tests._helpers import (
    REGISTER,
    baseline_in,
    cli,
    hand_over,
    run_key,
    runs_page_as_served,
    write_suite,
)

from digline.core import (
    Artifact,
    CalibrationBand,
    CaseResult,
    RecordedResponse,
    Run,
    Score,
    SystemConfig,
    Verdict,
    artifacts_sha,
    compare,
    key_of,
)
from digline.core.reviewed import Reviewed
from digline.report import (
    SHEET,
    LeftOutPart,
    Locale,
    case_history,
    case_page,
    compare_page,
    human_time,
    render_html,
    render_run_html,
    run_page,
    runs_page,
    suspend_page,
    suspension_snippet,
)
from digline.report import escape as report_escape
from digline.report.pages import SHEET_ADDRESS
from digline.report.text import LOCALES, phrase
from digline.store import FileResultStore

#: The sheet as the report carries it, and as a served page links to it.
INLINE = f"<style>\n{SHEET}</style>\n"
LINKED = f'<link rel="stylesheet" href="{SHEET_ADDRESS}">\n'
CASE_LINK = re.compile(
    r'<a href="/case/[^"]*\?locale=[a-z]+">(<code class="case">[^<]+</code>)</a>'
)


def unlinked(page: str) -> str:
    """The page with each case's link taken off its id, which a served page
    adds and the document does not: there is no server behind a file. At
    least one is required, so a page that lost its links cannot pass here
    by having nothing to remove."""
    stripped, count = CASE_LINK.subn(r"\1", page)
    assert count > 0, "no case link on the page"
    return stripped


AGREES = "agrees_with_mark"


def make_run(created_at: str, *, scores: dict[str, float], precision: float) -> Run:
    """A run with one case per score and one aggregate, built directly: these
    tests are about rendering, and going through a driver would make them about
    the driver."""
    results = tuple(
        CaseResult(
            case_id=case_id,
            verdicts=(
                Verdict(
                    score=Score(
                        name=AGREES,
                        score=value,
                        metadata={"scores": [1.0, 0.0, 1.0]} if value == 0.67 else {},
                    ),
                    threshold=0.5,
                    status="pass" if value >= 0.5 else "fail",
                    reason="judged",
                    assertion_id="id-agrees",
                ),
            ),
        )
        for case_id, value in scores.items()
    )
    return Run(
        tenant="acme",
        environment="dev",
        suite="brief",
        config_hash="cfg",
        created_at=created_at,
        git_commit="abc1234",
        results=results,
        aggregate=(
            Verdict(
                score=Score(name="precision", score=precision, metadata={}),
                threshold=0.6,
                tolerance=0.05,
                status="pass" if precision >= 0.6 else "fail",
                reason="precision",
                assertion_id="id-precision",
            ),
        ),
    )


RUN_A = make_run(
    "2026-08-20T10:00:00+00:00", scores={"a": 1.0, "b": 0.0}, precision=0.625
)
RUN_B = make_run(
    "2026-08-21T10:00:00+00:00", scores={"a": 0.67, "b": 1.0}, precision=0.714
)


# --------------------------------------------------------------------------- #
# 1. The run list
# --------------------------------------------------------------------------- #


def test_the_run_list_carries_the_aggregates() -> None:
    """The reason the screen exists. Choosing which run to promote means reading
    precision down a column and taking the median; with key, date and commit
    alone the choice cannot be made, and the first green run gets frozen."""
    html = runs_page_as_served(
        [("key-a", RUN_A), ("key-b", RUN_B)],
        baseline_key="key-a",
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert "precision" in html
    assert "0.625" in html and "0.714" in html


def test_the_baseline_is_marked() -> None:
    html = runs_page_as_served(
        [("key-a", RUN_A), ("key-b", RUN_B)],
        baseline_key="key-a",
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert "baseline" in html


def test_the_newest_run_is_first() -> None:
    html = runs_page_as_served(
        [("key-a", RUN_A), ("key-b", RUN_B)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert html.index("key-b") < html.index("key-a")


def test_both_runs_can_be_chosen_not_only_the_reference() -> None:
    """Comparing against the baseline is the release question; comparing run 1
    with run 3 of a calibration is the noise question, and that is the one that
    says what tolerance to set."""
    html = runs_page_as_served(
        [("key-a", RUN_A), ("key-b", RUN_B)],
        baseline_key="key-a",
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert html.count('<select name="run">') == 1
    assert html.count('<select name="against">') == 1


def test_what_the_scan_ignored_is_said_on_the_page() -> None:
    html = runs_page_as_served(
        [("key-a", RUN_A)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        ignored="ignored: 3 run(s) at schema 5",
        allow_promote=True,
    )
    assert "schema 5" in html
    # The advice is the line's, where it applies (`left_out`), and not the
    # page's: since #314 the line also names refused runs, which no migration
    # recovers. (#339)
    assert "migrate" not in html


def page_with(parts: tuple[LeftOutPart, ...], locale: Locale = "en") -> str:
    return runs_page_as_served(
        [("key-a", RUN_A)],
        baseline_key=None,
        config_hash="cfg",
        locale=locale,
        suite="brief",
        ignored=parts,
        allow_promote=True,
    )


ADVICE = LeftOutPart("run `digline migrate` to bring them up to date")
SKIPPED = LeftOutPart("ignored: 3 run(s) at schema 5")


def test_the_page_puts_no_frame_over_what_was_left_out() -> None:
    """Each part says what it is. A frame over them said it twice, and over a
    piece of advice it said the advice was the thing not shown. (#440)"""
    for locale in ("en", "it"):
        html = page_with((SKIPPED, ADVICE), locale)

        assert "Not shown" not in html
        assert "Non mostrate" not in html
        assert "<li>Ignored: 3 run(s) at schema 5</li>" in html
        assert "<li>Run `digline migrate` to bring them up to date</li>" in html


def test_the_files_a_part_names_are_one_line_each() -> None:
    """The structure `_parts` builds and the one-line join flattens: one item
    per part, one sub-item per file, instead of five keys between semicolons
    on one line. (#440)"""
    misfiled = LeftOutPart(
        "left out for their name: 2 file(s) whose name is not their run's key",
        ("'k copy' holds a run already filed as k.json", "'x' holds a run …"),
    )

    html = page_with((misfiled,))

    assert html.count('<ul class="note">') == 1
    assert (
        "<li>Left out for their name: 2 file(s) whose name is not their run&#x27;s "
        "key<ul><li>&#x27;k copy&#x27; holds a run already filed as k.json</li>"
    ) in html


def test_one_line_is_still_shown_as_one_line() -> None:
    """`left_out` returns a string, and a caller that passes it keeps
    working: the page shows it as it is, with no frame. (#440)"""
    html = runs_page_as_served(
        [("key-a", RUN_A)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        ignored="ignored: 3 run(s) at schema 5",
        allow_promote=True,
    )

    assert '<p class="note">Ignored: 3 run(s) at schema 5</p>' in html
    assert "Not shown" not in html


def test_an_empty_store_says_so_instead_of_an_empty_table() -> None:
    html = runs_page_as_served(
        [],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert "No run has been recorded yet." in html
    assert "<table>" not in html


# --------------------------------------------------------------------------- #
# 2. The comparison — the same function as the exported report
# --------------------------------------------------------------------------- #


def test_the_page_is_the_report_plus_a_bar() -> None:
    """If the page and the exported document ever disagreed *about a run*, that
    would be a defect rather than a difference of medium.

    Four things change and nothing else: the bar is added, the block of
    `register` commands after the verdict (ADR 0082 §1, as noted 2026-12-11),
    each case's id links to its history, and the sheet the report carries
    inline is linked instead, because the server serves it and its policy
    admits no inline style (ADR 0061 §4.4). Undo all four and what is left
    must be byte for byte what `digline report` writes — same dates, same six
    decimals, same width.
    """
    page = compare_page(
        RUN_B, RUN_A, locale="en", suite="brief", declared=None, register=REGISTER
    )
    document = render_html(
        compare(RUN_B, RUN_A), RUN_B, RUN_A, locale="en", declared=None
    )

    start = page.index('<nav class="bar">')
    end = page.index("</nav>\n") + len("</nav>\n")
    # After the verdict, never inside it: the block starts where the answer
    # section ends. (ADR 0082, as noted 2026-12-11)
    answer = page.index('<section class="answer')
    verdict_end = page.index("</section>\n", answer) + len("</section>\n")
    assert page.index('<section class="register">') == verdict_end
    assert page.index('<section class="register">') > end
    stripped = page[:start] + page[end:]
    start = stripped.index('<section class="register">')
    end = stripped.index("</section>\n", start) + len("</section>\n")
    stripped = (stripped[:start] + stripped[end:]).replace(LINKED, INLINE, 1)
    assert unlinked(stripped) == document


def test_the_comparison_keeps_the_document_rules() -> None:
    """The screen may read dates its own way; this page may not, because this
    page *is* the document."""
    page = compare_page(
        RUN_B, RUN_A, locale="en", suite="brief", declared=None, register=REGISTER
    )
    assert "2026-08-21T10:00:00+00:00" in page  # ISO, not "21 Aug 10:00"
    assert 'class="wide"' not in page


def test_the_comparison_page_honours_the_locale() -> None:
    assert "È peggiorato?" in compare_page(
        RUN_B, RUN_A, locale="it", suite="brief", declared=None, register=REGISTER
    )
    assert "Did it get worse?" in compare_page(
        RUN_B, RUN_A, locale="en", suite="brief", declared=None, register=REGISTER
    )


def test_the_single_run_page_is_the_report_plus_a_bar() -> None:
    """Before the first promotion `/compare` serves the run on its own, and it
    is held to the comparison page's rule: take the bar and its rules away and
    what is left is byte for byte what `digline report` writes in the same
    state, the sheet put back inline where the page links to it."""
    page = run_page(RUN_A, locale="en", suite="brief")
    document = render_run_html(RUN_A, locale="en")

    start = page.index('<nav class="bar">')
    end = page.index("</nav>\n") + len("</nav>\n")
    stripped = (page[:start] + page[end:]).replace(LINKED, INLINE, 1)
    assert unlinked(stripped) == document


def test_the_single_run_page_honours_the_locale() -> None:
    assert "Esecuzioni" in run_page(RUN_A, locale="it", suite="brief")
    assert "No reference to compare against" in run_page(
        RUN_A, locale="en", suite="brief"
    )


# --------------------------------------------------------------------------- #
# 3. One case, down the runs
# --------------------------------------------------------------------------- #


def test_the_history_is_oldest_first() -> None:
    """The question is "how did it move", and a sequence read downward is read
    forward in time."""
    history = case_history([("key-b", RUN_B), ("key-a", RUN_A)], "a")
    assert [e.run_key for e in history.entries] == ["key-a", "key-b"]


def test_the_case_table_shows_the_raw_votes() -> None:
    """The view that had to be built by hand with a script: a combined 0.67 says
    the samples disagreed, and only the votes say how."""
    history = case_history([("key-a", RUN_A), ("key-b", RUN_B)], "a")
    html = case_page(history, baseline_key=None, locale="en", suite="brief")
    assert "0.670" in html
    assert "1.000 · 0.000 · 1.000" in html


def test_a_case_absent_from_a_run_says_so_rather_than_showing_a_blank() -> None:
    """A gap in a history is a fact about the suite. A blank cell that could
    mean "absent" or "zero" would hide it."""
    only_b = make_run("2026-08-22T10:00:00+00:00", scores={"b": 1.0}, precision=0.7)
    history = case_history([("key-a", RUN_A), ("key-c", only_b)], "a")
    assert [e.present for e in history.entries] == [True, False]
    assert "not in this run" in case_page(
        history, baseline_key=None, locale="en", suite="brief"
    )


def test_a_column_survives_the_assertion_that_was_removed() -> None:
    """Names come from the whole history, not from the newest run: an assertion
    dropped last week still has scores before it."""
    later = Run(
        tenant="acme",
        environment="dev",
        suite="brief",
        config_hash="cfg2",
        created_at="2026-08-25T10:00:00+00:00",
        git_commit=None,
        results=(CaseResult(case_id="a", verdicts=()),),
    )
    history = case_history([("key-a", RUN_A), ("key-z", later)], "a")
    assert history.assertion_names == (AGREES,)


# --------------------------------------------------------------------------- #
# 4. Suspension shows and does not write
# --------------------------------------------------------------------------- #


def test_the_suspension_page_produces_the_edit() -> None:
    page = suspend_page("a", reason="provider is down", locale="en", suite="brief")
    # Unescaped for the assertion: the page escapes its quotes, as it must, and
    # what the developer copies out of the browser is the unescaped line.
    assert "Case(id='a', suspended='provider is down')" in unescape(page)


def test_the_snippet_escapes_a_quoted_reason() -> None:
    """The reason goes into a Python string literal. A quote that closed it
    early would produce a snippet that does not parse — pasted, then debugged."""
    snippet = suspension_snippet("a", 'the "flaky" provider')
    assert snippet == "Case(id='a', suspended='the \"flaky\" provider')"

    # Evaluated, not just compared: the point is that the line *parses*, and a
    # test that only compared strings would pass on a snippet nobody can paste.
    def fake_case(**kwargs: str) -> dict[str, str]:
        return kwargs

    namespace: dict[str, object] = {"Case": fake_case}
    assert eval(snippet, namespace) == {"id": "a", "suspended": 'the "flaky" provider'}


def test_the_snippet_parses_whatever_the_case_id_and_reason_hold() -> None:
    """Both arguments are free text, and the line is pasted into a suite under
    review. Escaping two characters of one argument left a quote in the case id
    and a line break in the reason writing a line that does not parse (#352),
    which is the fragile copy #279 existed to prevent, in the original."""
    case_id, reason = 'a"b', "line one\nline two"
    snippet = suspension_snippet(case_id, reason)

    call = ast.parse(snippet, mode="eval").body
    assert isinstance(call, ast.Call)
    assert {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords} == {
        "id": case_id,
        "suspended": reason,
    }


def test_without_a_reason_there_is_no_snippet_to_copy() -> None:
    html = suspend_page("a", reason="", locale="en", suite="brief")
    assert "<pre" not in html


# --------------------------------------------------------------------------- #
# The server: wiring, and the one refusal
# --------------------------------------------------------------------------- #


@contextmanager
def server(repo: Path, *flags: str, before: str = "") -> Generator[tuple[str, str]]:
    """A real `digline view` on an ephemeral port, over a real store.

    The bound URL is read off the startup line, which is why that line keeps
    the URL as its fourth word whichever server it is: the mode goes after it.
    What is yielded is the address without its query — on the flagged server
    the printed one carries the launch key, which `launch_of` reads.

    `before` is Python run in the server's process ahead of the CLI: how a test
    injects a fault the store's contents can no longer produce, without a hook
    in the product for it.
    """
    entry = (
        ["-m", "digline.cli"]
        if not before
        else [
            "-c",
            f"{before}\nfrom digline.cli.main import main\nraise SystemExit(main())",
        ]
    )
    process = subprocess.Popen(
        [
            sys.executable,
            "-u",
            *entry,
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
        line = process.stdout.readline()
        assert "http://" in line, line
        yield line.split()[3].split("?")[0], line
    finally:
        process.terminate()
        process.wait(timeout=10)


def promoted(repo: Path) -> str:
    """One run promoted, and its key — the state every server test starts in."""
    key = run_key(repo)
    cli(
        repo,
        "promote",
        "--replacing",
        baseline_in(repo),
        "--suite",
        "suite_qa.py",
        "--run",
        key,
    )
    return key


@pytest.fixture
def served(repo: Path) -> Iterator[tuple[str, str]]:
    """The server a person gets by typing `digline view`: it promotes nothing.

    Every reading route is tested here rather than on the flagged server,
    because this is the one that ships as the default. (ADR 0032 §1)
    """
    key = promoted(repo)
    with server(repo) as (base, _line):
        yield base, key


def launch_of(line: str) -> str:
    """The launch key on a flagged server's startup line, or empty."""
    query = urllib.parse.urlparse(line.split()[3]).query
    return (urllib.parse.parse_qs(query).get("launch") or [""])[0]


def port_of(base: str) -> int:
    port = urllib.parse.urlparse(base).port
    assert port is not None, base
    return port


@pytest.fixture
def served_promoting(repo: Path) -> Iterator[tuple[str, str, str]]:
    """`digline view --allow-promote`: the server that has the write route,
    with the `Cookie` header of the browser it was opened in — obtained by
    opening the printed address, which spends its key (ADR 0033 §11)."""
    key = promoted(repo)
    with server(repo, "--allow-promote") as (base, line):
        yield base, key, hand_over(port_of(base), launch_of(line))


@pytest.fixture
def served_unopened(repo: Path) -> Iterator[tuple[str, str, str]]:
    """The flagged server before anybody opened its address: the baseline key
    and the launch key, still unspent."""
    key = promoted(repo)
    with server(repo, "--allow-promote") as (base, line):
        yield base, key, launch_of(line)


def raw_get(base: str, target: str, cookie: str = "") -> http.client.HTTPResponse:
    """One GET, redirects not followed: the hand-over *is* the redirect."""
    connection = http.client.HTTPConnection("127.0.0.1", port_of(base), timeout=10)
    connection.request("GET", target, headers={"Cookie": cookie} if cookie else {})
    answer = connection.getresponse()
    answer.read()
    connection.close()
    return answer


def baseline_of(repo: Path) -> dict[str, object]:
    path = repo / ".digline" / "acme-bank" / "baselines" / "qa.json"
    document: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return document


def get(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


def test_the_four_routes_answer(served: tuple[str, str], repo: Path) -> None:
    base, _key = served

    status, body = get(base)
    assert status == 200 and "<table>" in body

    # A run that is not the baseline. This asked for the baseline's own run and
    # asserted the verdict it got, which was the baseline compared with itself:
    # the defect, held in place as if it were the route's answer. (#498)
    newer = run_key(repo)
    status, body = get(f"{base}compare?run={newer}")
    assert status == 200 and "Did it get worse?" in body

    status, body = get(f"{base}case/capital-it")
    assert status == 200 and "capital-it" in body

    status, body = get(f"{base}suspend/capital-it?reason=flaky+provider")
    assert status == 200
    assert "Case(id='capital-it', suspended='flaky provider')" in unescape(body)

    # The state of the suite, whole (ADR 0066 §1).
    status, body = get(f"{base}suite/acme-bank/qa/")
    assert status == 200 and "capital-it" in body


def test_before_the_first_promotion_compare_shows_the_run(repo: Path) -> None:
    """It answered 404 "this suite has no baseline yet", which left the first
    promotion to be chosen from aggregates. Now the route serves what `digline
    report` writes in the same state: the run, its cases, and the sentence
    saying there is no reference."""
    key = run_key(repo)
    with server(repo) as (base, _line):
        status, body = get(f"{base}compare?run={key}")

    assert status == 200, body
    assert "No reference to compare against" in body
    assert "capital-it" in body
    assert "Did it get worse?" not in body


def compare_untouched(base: str) -> tuple[str, str, str]:
    """Press *Compare* on the runs page without touching either menu.

    A browser submits the first `<option>` of a `<select>` that marks none as
    `selected`, so that is what is read off the page here, rather than a pair
    the test picks: the defect is in what the page chooses on its own.
    """
    status, page = get(base)
    assert status == 200, page
    form = page.split('class="picker"')[1].split("</form>")[0]
    run, against = (
        form.split(f'<select name="{name}">')[1].split('value="')[1].split('"')[0]
        for name in ("run", "against")
    )
    query = urllib.parse.urlencode({"locale": "en", "run": run, "against": against})
    status, body = get(f"{base}compare?{query}")
    return run, against, f"{status}\n{body}"


def test_the_baseline_compared_with_itself_is_refused_like_any_other_run(
    repo: Path,
) -> None:
    """Right after the newest run is promoted, both menus open on it, and
    *Compare* asked for the baseline against itself. The refusal sat inside the
    branch that leaves the baseline out, so this one pair was served as a
    verdict with 200 — *nothing got worse*, about a run and itself. (#489)"""
    run_key(repo)
    newest = promoted(repo)
    with server(repo) as (base, _line):
        run, against, answer = compare_untouched(base)

    assert run == against == newest
    assert answer.startswith("400\n"), answer
    assert "A run compared with itself has nothing to report." in answer


def test_any_other_run_compared_with_itself_is_still_refused(repo: Path) -> None:
    """The control: the newest run is not the baseline, which is the case the
    refusal already covered, and it answers as it did."""
    baseline = promoted(repo)
    newest = run_key(repo)
    with server(repo) as (base, _line):
        run, against, answer = compare_untouched(base)

    assert newest != baseline
    assert run == against == newest
    assert answer.startswith("400\n"), answer
    assert "A run compared with itself has nothing to report." in answer


def compare_links(page: str) -> set[str]:
    """The run keys a case's page offers a comparison for."""
    return set(re.findall(r'href="/compare\?run=([^&"]+)&amp;', page))


def test_the_baseline_alone_is_refused_like_the_baseline_against_itself(
    repo: Path,
) -> None:
    """An omitted `against` means the baseline, so the baseline's own run with
    no `against` is the run compared with itself, named by leaving it out. It
    was served as a verdict with 200, and a case's page linked to it from the
    baseline's row. The page now offers no such link, and the request answers
    as #489's pair does. (#498)"""
    older = run_key(repo)
    baseline = promoted(repo)
    with server(repo) as (base, _line):
        status, page = get(f"{base}case/capital-it?locale=en")
        query = urllib.parse.urlencode({"run": baseline, "locale": "en"})
        refused, body = get(f"{base}compare?{query}")

    assert status == 200, page
    assert compare_links(page) == {older}
    assert refused == 400, body
    assert "A run compared with itself has nothing to report." in body


def test_any_other_run_alone_is_still_held_against_the_baseline(repo: Path) -> None:
    """The control: with no `against`, a run that is not the baseline is still
    the verdict against it, which is the comparison worth having, and a case's
    page still links it."""
    baseline = promoted(repo)
    newest = run_key(repo)
    with server(repo) as (base, _line):
        status, page = get(f"{base}case/capital-it?locale=en")
        query = urllib.parse.urlencode({"run": newest, "locale": "en"})
        served, body = get(f"{base}compare?{query}")

    assert newest != baseline
    assert status == 200, page
    assert newest in compare_links(page)
    assert served == 200, body
    assert "Did it get worse?" in body


def test_escaping_is_the_only_barrier_on_the_page_that_shares_the_promote_origin(
    repo: Path,
) -> None:
    """Before the first promotion `/compare` serves `render_run_html`, which
    until 0.23.0 was only ever a file opened from disk. Now it is served on the
    same origin as `POST /promote` and the cookie `--allow-promote` hands over,
    and `view` sends no `Content-Security-Policy`. So escaping is the only
    thing between a value in a run document and script on the one origin that
    can move a baseline.

    Every field the single-run page renders carries markup, a bidi override and
    control characters, each tagged with its own name. The run is written
    through the store and read back through the server, so the page under test
    is the one a browser gets. Each tag must reach the page, escaped: a field
    that stopped being rendered would otherwise pass this test having checked
    nothing. And no tag and no raw control character may survive anywhere.

    Two kinds are in the run and not in `fields`, because the page does not
    render them today: an assertion's metadata and the run's own metadata. If
    either starts being rendered, the page-wide checks at the end already hold
    it, and it belongs in `fields`.
    (0.23.0 delta-pass, the one gap it recorded)
    """

    def hostile(field: str) -> str:
        return f"<img src=x onerror=alert('{field}')>‮\x1b[2K\x9b{field}"

    fields = (
        "environment",
        "git_commit",
        "case_id",
        "verdict_name",
        "reason",
        "error_name",
        "error_reason",
        "model",
        "provider",
        "judge_model",
        "judge_provider",
        "input",
        "output",
        "artifact_path",
        "artifact_text",
        "calibration_check",
        "calibration_case",
    )
    case = CaseResult(
        hostile("case_id"),
        (
            Verdict(
                score=Score(
                    name=hostile("verdict_name"),
                    score=0.1,
                    metadata={"note": hostile("metadata")},
                ),
                threshold=0.7,
                status="fail",
                reason=hostile("reason"),
                assertion_id=hostile("verdict_name"),
            ),
            Verdict(
                score=Score(name=hostile("error_name"), score=None),
                threshold=0.7,
                status="error",
                reason=hostile("error_reason"),
                assertion_id=hostile("error_name"),
            ),
        ),
        responses=(
            RecordedResponse(
                output=hostile("output"), kind="text", input=hostile("input")
            ),
        ),
    )
    calibrated = CaseResult(
        hostile("calibration_case"),
        (
            Verdict(
                score=Score(name=hostile("calibration_check"), score=0.1),
                threshold=0.7,
                status="fail",
                reason="outside",
                assertion_id=hostile("calibration_check"),
            ),
        ),
        calibration=CalibrationBand(
            check=hostile("calibration_check"),
            low=0.8,
            high=0.95,
            assertion_id=hostile("calibration_check"),
        ),
    )
    run = Run(
        tenant="acme-bank",
        environment=hostile("environment"),
        suite="qa",
        config_hash="cfg-hostile",
        created_at="2026-09-29T14:00:00+00:00",
        git_commit=hostile("git_commit"),
        results=(case, calibrated),
        metadata={hostile("run_metadata_key"): hostile("run_metadata_value")},
        artifacts={
            hostile("artifact_path"): Artifact(
                sha="0" * 64, text=hostile("artifact_text")
            )
        },
        target_config=SystemConfig(
            {"model": hostile("model"), "provider": hostile("provider")}
        ),
        judge_config=SystemConfig(
            {"model": hostile("judge_model"), "provider": hostile("judge_provider")}
        ),
    )
    FileResultStore(repo).write_run(run)
    key = key_of(run.created_at, run.config_hash)

    with server(repo, "--allow-promote") as (base, _line):
        status, body = get(f"{base}compare?run={urllib.parse.quote(key)}")

    assert status == 200, body
    assert "No reference to compare against" in body
    missing = [field for field in fields if report_escape(hostile(field)) not in body]
    assert not missing, f"not rendered, so not checked: {missing}"
    assert "<img" not in body
    for raw in ("‮", "\x1b", "\x9b"):
        assert raw not in body, f"{raw!r} reached the page raw"


def test_the_locale_switch_is_a_link_not_a_preference(served: tuple[str, str]) -> None:
    base, _key = served
    assert "Esecuzioni" in get(f"{base}?locale=it")[1]
    # Nothing was remembered: the next request without the parameter is English.
    assert "Runs" in get(base)[1]


def test_an_unknown_path_is_a_page_not_a_file(served: tuple[str, str]) -> None:
    """The view serves pages it renders, never bytes off the disk."""
    base, _key = served
    assert get(f"{base}nope")[0] == 404
    assert get(f"{base}../../etc/passwd")[0] == 404


def test_a_run_key_cannot_climb_out_of_the_store(
    served: tuple[str, str], repo: Path
) -> None:
    """The traversal that mattered was in the query string, not the path.

    The test above holds the *route*, and passed throughout: `/compare` is a
    real route, so the escape rode in as its argument. `?run=../../../../x`
    resolved under `.digline/<tenant>/runs/<suite>/` and, before 0.7.1, was read
    and rendered with a 200. The file planted here is a valid run document, so
    what is being tested is the boundary and not a parse failure.
    """
    base, key = served
    stored = next((repo / ".digline").rglob(f"runs/qa/{key}.json"))
    (repo / "outside.json").write_text(stored.read_text(encoding="utf-8"), "utf-8")

    status, body = get(f"{base}compare?run=../../../../outside")
    assert status == 400
    assert "invalid run name" in body
    # The planted document is readable and really is a run: without this the
    # assertion above would also pass if the escape had merely failed to parse.
    assert stored.exists() and '"schema_version"' in (repo / "outside.json").read_text()


def test_a_run_that_links_out_of_the_store_is_refused_by_the_server(
    served: tuple[str, str], repo: Path
) -> None:
    """The second half of the same door. 0.7.1 checked the run *name*; a link
    planted under a legal name still reached out of the store, and this route
    rendered what it found with a 200. (0.7.2, from the adversarial pass.)"""
    base, key = served
    # Made before the link is planted, and not the baseline: the baseline's own
    # run with no `against` is the run compared with itself, refused. (#498)
    newer = run_key(repo)
    stored = next((repo / ".digline").rglob(f"runs/qa/{key}.json"))
    outside = repo.parent / "linked.json"
    document = json.loads(stored.read_text(encoding="utf-8"))
    document["environment"] = "exfiltrated"
    outside.write_text(json.dumps(document), encoding="utf-8")
    (stored.parent / "planted-key.json").symlink_to(outside)

    status, body = get(f"{base}compare?run=planted-key")
    assert status == 400
    assert "outside" in body
    assert "exfiltrated" not in body
    # The control, in the same server: a real key still renders.
    assert get(f"{base}compare?run={newer}")[0] == 200


class _Unfollowed(urllib.request.HTTPRedirectHandler):
    """A redirect answered, not followed: a POST's own status is the 303, and
    following it would report the page the GET draws instead."""

    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        return None


#: Every POST in these tests goes through this, so a write's 303 is read as a
#: 303 rather than as the 200 of the page it leads to. (ADR 0061 §4.2)
UNFOLLOWED = urllib.request.build_opener(_Unfollowed)


def post(url: str, data: str, *, origin: str | None, cookie: str = "") -> int:
    return send(url, data, origin=origin, cookie=cookie)[0]


def send(
    url: str, data: str, *, origin: str | None, cookie: str = ""
) -> tuple[int, str]:
    request = urllib.request.Request(
        url,
        data=data.encode("utf-8"),
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    if origin is not None:
        request.add_header("Origin", origin)
    if cookie:
        request.add_header("Cookie", cookie)
    try:
        with UNFOLLOWED.open(request, timeout=10) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


def test_a_post_from_another_origin_is_refused(
    served_promoting: tuple[str, str, str],
) -> None:
    """Loopback is not a boundary: any page the developer has open can POST to
    localhost. The cookie is sent, as a browser would send it, so what refuses
    here is the origin check and not the missing key — the sentence says which.
    """
    base, key, cookie = served_promoting
    status, page = send(
        f"{base}promote", f"run={key}", origin="https://evil.example", cookie=cookie
    )
    assert status == 403
    assert "another origin" in page


def test_a_post_from_the_page_itself_is_accepted(
    served_promoting: tuple[str, str, str],
) -> None:
    base, key, cookie = served_promoting
    host = base.removeprefix("http://").rstrip("/")
    # `replacing` is the key the page was drawn against: the served baseline.
    assert (
        post(
            f"{base}promote",
            f"run={key}&replacing={key}",
            origin=f"http://{host}",
            cookie=cookie,
        )
        == 303
    )


def test_promotion_goes_through_the_same_refusals(
    repo: Path,
    served_promoting: tuple[str, str, str],
) -> None:
    """It is the same `promote_baseline`, so a run produced under another
    configuration is refused here exactly as it is on the command line.

    Another configuration is a threshold moved. This wrote `fr_score="0.2"`,
    which is what the judge answers and not the configuration, so the run was
    promotable and the promotion went through; a 200 for a refusal and a 200
    for a write hid it, and the 303 showed it."""
    base, key, cookie = served_promoting
    suite = write_suite(repo)
    suite.write_text(
        suite.read_text(encoding="utf-8").replace("threshold=0.7", "threshold=0.6"),
        encoding="utf-8",
    )
    other = run_key(repo)
    write_suite(repo)  # the configuration in force is the original one again
    # A run key ends in its configuration's digest.
    assert other.rsplit("-", 1)[1] != key.rsplit("-", 1)[1], (other, key)

    host = base.removeprefix("http://").rstrip("/")
    status, page = send(
        f"{base}promote",
        f"run={other}&replacing={key}",
        origin=f"http://{host}",
        cookie=cookie,
    )
    assert status == 400, page
    assert "Refused:" in page
    # The baseline did not move: the refusal is real, not cosmetic.
    assert baseline_in(repo) == key


def post_page(base: str, data: str, *, cookie: str = "") -> tuple[int, str]:
    """A same-origin POST, answered with its status and page. A connection the
    server closed without answering is returned as status 0 rather than raised,
    because that is the outcome friction 59 is about."""
    host = base.removeprefix("http://").rstrip("/")
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Origin": f"http://{host}",
    }
    if cookie:
        headers["Cookie"] = cookie
    request = urllib.request.Request(
        f"{base}promote",
        data=data.encode("utf-8"),
        method="POST",
        headers=headers,
    )
    try:
        with UNFOLLOWED.open(request, timeout=10) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")
    except (ConnectionError, http.client.HTTPException):
        return 0, ""


def promoted_then_read(base: str, data: str, *, cookie: str) -> tuple[str, int, str]:
    """A promotion as a browser meets it: the POST answers a 303, and the page
    is the one its `Location` leads to, read with a GET. Returned with that
    `Location`, the GET's status and its page; a connection the server closed
    on the GET is status 0, as in `post_page`. (ADR 0061 §4.2)"""
    host = base.removeprefix("http://").rstrip("/")
    request = urllib.request.Request(
        f"{base}promote",
        data=data.encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": f"http://{host}",
            "Cookie": cookie,
        },
    )
    try:
        with UNFOLLOWED.open(request, timeout=10) as response:
            raise AssertionError(f"the promotion answered {response.status}")
    except urllib.error.HTTPError as exc:
        assert exc.code == 303, (exc.code, exc.read().decode("utf-8"))
        location = exc.headers["Location"]
    try:
        with urllib.request.urlopen(base + location.lstrip("/"), timeout=10) as page:
            return location, page.status, page.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return location, exc.code, exc.read().decode("utf-8")
    except (ConnectionError, http.client.HTTPException):
        return location, 0, ""


def plant(repo: Path, key: str, name: str, **changes: object) -> None:
    """A run file beside the real one, differing only by `changes`."""
    runs = repo / ".digline" / "acme-bank" / "runs" / "qa"
    document = json.loads((runs / f"{key}.json").read_text(encoding="utf-8"))
    (runs / f"{name}.json").write_text(
        json.dumps({**document, **changes}), encoding="utf-8"
    )


def test_the_first_day_one_run_opened_then_promoted_through_the_view(
    repo: Path,
) -> None:
    """The path nothing else walks: an empty store, one run, the flagged
    server. Every other promotion test starts from `promoted(repo)`, so the
    form's `replacing=none` — the value only the first promotion sends — never
    reached the route. The form is read off the page rather than written here,
    so what is posted is what a browser would post."""
    key = run_key(repo)
    assert baseline_in(repo) == "none"

    with server(repo, "--allow-promote") as (base, line):
        cookie = hand_over(port_of(base), launch_of(line))
        request = urllib.request.Request(base, headers={"Cookie": cookie})
        with urllib.request.urlopen(request, timeout=10) as response:
            listing = response.read().decode("utf-8")

        # The row opens its run before anything is promoted.
        opened = re.search(r'<a class="action" href="(/compare\?run=[^"]+)"', listing)
        assert opened is not None, listing
        status, body = get(base + unescape(opened.group(1)).lstrip("/"))
        assert status == 200 and "capital-it" in body

        form = re.search(
            r'<form method="post" action="/promote">(.*?)</form>', listing, re.S
        )
        assert form is not None, listing
        fields = dict(re.findall(r'name="(\w+)" value="([^"]*)"', form.group(1)))
        assert fields["run"] == key
        assert fields["replacing"] == "none"

        location, status, page = promoted_then_read(
            base, urllib.parse.urlencode(fields), cookie=cookie
        )

    assert location == "/?locale=en"
    assert status == 200, page
    assert baseline_in(repo) == key
    # The page the 303 leads to reads the baseline back: the row is marked.
    assert '<span class="chip">baseline</span>' in page, page


#: The sentence the injected fault raises, and so the `why` the fallback page
#: must carry. A marker, so the page can be searched for it, and the controls
#: F-2 is about, so the fallback's escaping is measured on its own sentence too.
INJECTED = "injected-scan-fault \x1b[2K\r\u202eFORGED\x9bEND"


@pytest.fixture
def served_with_a_list_that_fails(repo: Path) -> Iterator[tuple[str, str, str]]:
    """`served_promoting`, except that every scan of the store raises.

    **The fault is injected, in the server's process and by the test.** Since
    #350 nothing a store can hold fails the list whole: `scan_runs` counts a
    file it cannot place as unreadable, and `suite_runs` names a run or a
    baseline the reader refuses. The fallback below is for a list that raises
    after a write *anyway*, so it is tested with a list made to raise — not
    with a defect kept alive for the purpose, which is what these tests leaned
    on until #350 closed it. Nothing in the product reads a hook for this.

    The promotion itself never scans: it reads the named run and the baseline.
    So the fault reaches only the list drawn after the write.
    """
    key = promoted(repo)
    before = (
        "from digline.store import FileResultStore\n"
        "def _raise(self, tenant, suite):\n"
        f"    raise ValueError({INJECTED!r})\n"
        "FileResultStore.scan_runs = _raise"
    )
    with server(repo, "--allow-promote", before=before) as (base, line):
        yield base, key, hand_over(port_of(base), launch_of(line))


def test_a_promotion_that_happened_says_so_when_the_list_cannot_be_drawn(
    repo: Path, served_with_a_list_that_fails: tuple[str, str, str]
) -> None:
    """Friction 59's worst half. One unreadable run file anywhere in the store,
    and a promotion of a *good* run wrote the baseline and then answered with a
    closed connection: the list is re-read after the write, and that read raised.
    A promotion that looks failed and is not. The outcome must arrive whatever
    the list does.

    It arrives on the page the 303 leads to, which reads the baseline from the
    store on its own: the POST says nothing but where to go (ADR 0061 §4.2).
    The list fails here because the fixture makes it fail, and the page must
    say so **with the injected sentence**: a page that fell back for another
    reason, or drew the list, fails this test rather than passing it."""
    base, key, cookie = served_with_a_list_that_fails
    baseline = repo / ".digline" / "acme-bank" / "baselines" / "qa.json"
    before = json.loads(baseline.read_text(encoding="utf-8"))["promoted_at"]

    _location, status, page = promoted_then_read(
        base, f"run={key}&replacing={key}&locale=en", cookie=cookie
    )

    # And it did happen: the page is telling the truth about the write.
    after = json.loads(baseline.read_text(encoding="utf-8"))["promoted_at"]
    assert after != before
    assert status == 200
    assert f"The baseline is {key}, promoted at {after}." in page
    assert "The list of runs could not be drawn: injected-scan-fault" in page


def test_the_page_that_says_what_a_promotion_did_writes_no_control_character(
    repo: Path, served_with_a_list_that_fails: tuple[str, str, str]
) -> None:
    """The fallback page — the baseline, when the list of runs cannot be
    drawn — escaped with `html.escape`, which leaves C0, C1 and the bidi
    overrides alone. A committed baseline's `promoted_at` therefore wrote them
    raw: an RLO reverses the sentence that names which key was found. Every
    other page goes through `report.escape`. (0.20.0 delta-pass, F-2)

    Both sentences on the page carry the controls: the baseline, through
    `promoted_at`, and the reason the list is missing, through the injected
    fault (see the fixture). So does the refusal of the POST that comes first,
    which quotes `promoted_at` too."""
    base, key, cookie = served_with_a_list_that_fails
    baseline = repo / ".digline" / "acme-bank" / "baselines" / "qa.json"
    document = json.loads(baseline.read_text(encoding="utf-8"))
    document["promoted_at"] = "\x1b[2K\r\u202eFORGED\x9bEND"
    baseline.write_text(json.dumps(document), encoding="utf-8")

    # `none` over a baseline that exists: refused, naming what it found.
    status, refusal = post_page(
        base, f"run={key}&replacing=none&locale=en", cookie=cookie
    )
    assert status == 400
    assert refusal.count("FORGED") == 1, refusal

    status, page = get(f"{base}?locale=en")

    assert status == 200
    assert f"The baseline is {key}, promoted at " in page
    assert "The list of runs could not be drawn: injected-scan-fault" in page
    assert page.count("FORGED") == 2, page
    for raw in ("\x1b", "\r", "\u202e", "\x9b"):
        assert raw not in refusal, f"{raw!r} reached the refusal raw"
        assert raw not in page, f"{raw!r} reached the page raw"


def test_a_run_that_lies_about_its_suite_is_refused_in_words(
    repo: Path, served_promoting: tuple[str, str, str]
) -> None:
    """0.19.2 made the store refuse a document declaring another suite, and the
    route that writes never learned the refusal: the browser got a closed
    connection. v0.19.1 accepted the same POST, which is the defect 0.19.2 fixed
    — so the traceback was introduced by the fix. (friction 59)"""
    base, key, cookie = served_promoting
    plant(repo, key, "zz-other-suite", suite="another-suite")

    status, page = post_page(base, "run=zz-other-suite&replacing=" + key, cookie=cookie)

    assert status == 400
    assert "Refused:" in page
    assert "declares suite &#x27;another-suite&#x27;" in page


# --------------------------------------------------------------------------- #
# The wire half of the default refusal (ADR 0032 §§1-2)
# --------------------------------------------------------------------------- #


def test_the_default_server_has_no_promote_route_and_the_store_proves_it(
    repo: Path, served: tuple[str, str]
) -> None:
    """The half that carries the guarantee. A caller with a shell never renders
    the page, so absenting the button provides nothing on its own: the POST
    measured in ADR 0032 §*What was measured* carried no `Origin` and no
    credential of any kind, and moved the baseline.

    **The status alone would prove nothing**, which is why the baseline is read
    on both sides of it: a 404 in front of a write that happened is exactly the
    failure friction 59 was about, with the sign reversed.
    """
    base, key = served
    before = baseline_of(repo)
    write_suite(repo)
    other = run_key(repo)

    # No `Origin` — the door `_allowed_origin` deliberately leaves open for
    # curl, and the one this refusal has to hold without.
    assert post(f"{base}promote", f"run={other}&replacing={key}", origin=None) == 404
    assert baseline_of(repo) == before


def test_the_refusal_is_the_sentence_an_unknown_path_gets(
    served: tuple[str, str],
) -> None:
    """Not a 403 and not a 405. Both say *you may not*, which implies a someone
    who may, which is the policy ADR 0011 refused to create. On this server
    there is no promote, so it answers what it answers about any path it does
    not serve — in the same words, or the difference is a hint."""
    base, key = served
    host = base.removeprefix("http://").rstrip("/")
    status, page = post_page(base, f"run={key}&replacing={key}")
    assert status == 404
    assert "no such action: /promote" in page
    # The same sentence, from a path nobody ever claimed existed.
    nowhere = urllib.request.Request(
        f"{base}nowhere",
        data=b"",
        method="POST",
        headers={"Origin": f"http://{host}"},
    )
    try:
        urllib.request.urlopen(nowhere, timeout=10)
        raise AssertionError("a path this server does not serve answered 200")
    except urllib.error.HTTPError as exc:
        assert exc.code == 404
        assert "no such action: /nowhere" in exc.read().decode("utf-8")


def test_the_page_and_the_route_answer_from_one_fact(
    repo: Path, served: tuple[str, str]
) -> None:
    """A page that decided independently of the dispatcher is a page that will
    eventually show a button the route rejects. Read off one real server rather
    than from two functions, because that is where they could disagree.

    **The second run is what makes this test able to fail.** The fixture
    promotes the only run there is, so its one row is the baseline's and would
    carry a chip rather than a button on any server at all — a mutation removing
    the page's guard went green here before this line existed.
    """
    base, _key = served
    write_suite(repo)
    run_key(repo)  # a run that is not the baseline: the row a button would be on

    page = get(base)[1]
    assert 'action="/promote"' not in page
    assert "--allow-promote" in page


def test_the_flag_turns_both_halves_on_together(
    repo: Path, served_promoting: tuple[str, str, str]
) -> None:
    """The other side of the same fact, and the reason this test cannot stand
    in for the one above: it would pass unchanged on a server that promoted
    whatever it was told to."""
    base, key, cookie = served_promoting
    before = baseline_of(repo)
    write_suite(repo)
    other = run_key(repo)

    page = get(base)[1]
    assert 'action="/promote"' in page
    assert "--allow-promote" not in page

    assert (
        post(
            f"{base}promote", f"run={other}&replacing={key}", origin=None, cookie=cookie
        )
        == 303
    )
    assert baseline_of(repo) != before


def test_the_startup_line_names_the_flag_and_keeps_the_url_where_it_was(
    repo: Path,
) -> None:
    """Two places name `--allow-promote`, and this is the one a person reads
    before the page exists. The URL stays the fourth word: a caller reading the
    line for the bound port of `--port 0` should not have to parse a mood."""
    promoted(repo)
    with server(repo) as (base, line):
        assert "read-only" in line and "--allow-promote" in line
        assert line.split()[3] == base and base.startswith("http://")
    with server(repo, "--allow-promote") as (flagged, flagged_line):
        assert "read-only" not in flagged_line
        assert "promotion enabled" in flagged_line
        assert flagged_line.split()[3] == f"{flagged}?launch={launch_of(flagged_line)}"


# --------------------------------------------------------------------------- #
# The launch key: the flagged server promotes for one browser (ADR 0033)
# --------------------------------------------------------------------------- #


def test_a_shell_without_the_key_cannot_promote_on_a_flagged_server(
    repo: Path, served_promoting: tuple[str, str, str]
) -> None:
    """The measurement ADR 0033 exists for, as a test. A person starts
    `digline view --allow-promote`; any process of the same user then POSTs
    with no `Origin` — which `_allowed_origin` admits, on purpose, for `curl` —
    and before 0033 the baseline moved. The store is read on both sides, as in
    the default-server test, because a status in front of a write that happened
    is friction 59 with the sign reversed.

    And the control, in the same server: the same POST with the cookie moves
    it. Without that line a server that refused every POST would pass.
    """
    base, key, cookie = served_promoting
    before = baseline_of(repo)
    write_suite(repo)
    other = run_key(repo)

    status, page = send(f"{base}promote", f"run={other}&replacing={key}", origin=None)
    assert status == 403, "a POST with no key was not refused on the flagged server"
    assert "carries no cookie from this server" in page
    assert baseline_of(repo) == before

    forged = cookie.split("=")[0] + "=" + "x" * 43
    assert (
        post(
            f"{base}promote", f"run={other}&replacing={key}", origin=None, cookie=forged
        )
        == 403
    )
    assert baseline_of(repo) == before

    assert (
        post(
            f"{base}promote", f"run={other}&replacing={key}", origin=None, cookie=cookie
        )
        == 303
    )
    assert baseline_of(repo) != before


def test_the_refusal_on_the_flagged_server_is_a_403_not_the_404(
    served_promoting: tuple[str, str, str],
) -> None:
    """Same fact, two servers, two truthful answers. On the default server
    nobody may promote, so `/promote` is absent (404). Here somebody may — the
    person who started it — so a caller without the key is refused (403), and
    the sentence is not the unknown-path one."""
    base, key, _cookie = served_promoting
    status, page = post_page(base, f"run={key}&replacing={key}")
    assert status == 403
    assert "no such action" not in page


def test_the_printed_address_becomes_a_cookie_and_leaves_the_address(
    served_unopened: tuple[str, str, str],
) -> None:
    """The hand-over, as a browser meets it: a 303 to `/`, and the key in an
    `HttpOnly`, `SameSite=Strict` cookie named for the port. `?locale=it` does
    **not** survive it any more: `Location` is a constant, so no header carries
    what the request said. (ADR 0033 §2)"""
    base, _key, launch = served_unopened
    answer = raw_get(base, f"/?locale=it&launch={launch}")

    assert answer.status == 303
    assert answer.getheader("Location") == "/"
    set_cookie = answer.getheader("Set-Cookie") or ""
    name, _, value = set_cookie.split(";", 1)[0].partition("=")
    assert name == f"digline-view-{port_of(base)}"
    assert value and value != launch, "the cookie carries the key itself"
    assert "HttpOnly" in set_cookie and "SameSite=Strict" in set_cookie


def test_a_path_that_means_another_host_is_not_sent_back(
    served_unopened: tuple[str, str, str],
) -> None:
    """`/\\evil.example` with the right key. Before the constant, it went back
    out as `Location: /\\evil.example`, and a browser reads that backslash as a
    slash — `//evil.example`, a redirect off the machine. Asserted as the
    constant rather than as the host's absence: an absence also passes when the
    server mangles the path for some other reason, and a constant does not.
    (ADR 0033 §2)"""
    base, _key, launch = served_unopened
    answer = raw_get(base, f"/\\evil.example?launch={launch}")
    assert answer.status == 303
    assert answer.getheader("Location") == "/"


MARK = "zq7request7mark"


def test_no_response_header_carries_anything_the_request_said(
    repo: Path, served_unopened: tuple[str, str, str]
) -> None:
    """The property the constant `Location` buys, asserted over the server
    rather than over one line: a marker is put in every part of a request a
    caller controls — path, query names and values, the form, a header, the
    cookie — on every route, with and without the key, and no response header
    may contain it, raw or percent-encoded. A new header built from the request
    fails here whichever route it is on. (ADR 0033 §2)"""
    base, key, launch = served_unopened
    port = port_of(base)
    # The first target spends the key and is the one that answers 303 with a
    # `Set-Cookie`; the second meets the spent key. Both carry the marker.
    opening = raw_get(base, f"/{MARK}?{MARK}={MARK}&launch={launch}")
    assert opening.status == 303
    cookie = (opening.getheader("Set-Cookie") or "").split(";", 1)[0]
    targets = [
        f"/?{MARK}={MARK}&launch={launch}",
        f"/?{MARK}={MARK}",
        f"/compare?run={MARK}",
        f"/compare?run={key}&against={MARK}",
        f"/case/{MARK}",
        f"/suspend/{MARK}?reason={MARK}",
        f"/{MARK}",
        f"/?launch={MARK}",
    ]
    answers: list[tuple[str, list[tuple[str, str]]]] = []
    for method, target, body, with_cookie in [
        *[("GET", target, "", False) for target in targets],
        *[("GET", target, "", True) for target in targets],
        ("POST", "/promote", f"run={MARK}&replacing={MARK}", True),
        ("POST", "/promote", f"run={MARK}&replacing={MARK}", False),
        ("POST", f"/{MARK}", f"run={MARK}", True),
    ]:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        headers = {"X-Mark": MARK, "Referer": f"http://{MARK}/"}
        headers["Cookie"] = cookie if with_cookie else f"{MARK}={MARK}"
        if body:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        connection.request(method, target, body=body or None, headers=headers)
        answer = connection.getresponse()
        answer.read()
        connection.close()
        answers.append((f"{method} {target}", answer.getheaders()))

    assert len(answers) == 2 * len(targets) + 3
    answers.append(("GET (the hand-over)", opening.getheaders()))
    for request, sent in answers:
        for name, value in sent:
            assert MARK not in value.lower(), (
                f"{request} answered with a header built from the request: "
                f"{name}: {value}"
            )


def test_an_address_from_another_start_is_refused_by_name(
    served_promoting: tuple[str, str, str],
) -> None:
    """A tab left open across a restart carries the old key. It is refused in
    words that say what happened, and no cookie is set."""
    base, _key, _cookie = served_promoting
    status, page = get(f"{base}?launch=" + "y" * 43)
    assert status == 403
    assert "another start" in page


def test_no_page_the_flagged_server_renders_contains_the_key(
    repo: Path, served_unopened: tuple[str, str, str]
) -> None:
    """The half of the design that is easy to lose. Every reading route answers
    anybody with a shell, so a key written into a page — a hidden field, a link,
    a script — is handed to exactly the caller it exists to refuse. Walked over
    every route, after a promotion so the outcome page is included."""
    base, key, launch = served_unopened
    cookie = hand_over(port_of(base), launch)
    session = cookie.split("=", 1)[1]
    write_suite(repo)
    other = run_key(repo)
    for url in (
        base,
        f"{base}?locale=it",
        # `other` and not `key`: the baseline's own run with no `against` is
        # the run compared with itself, refused with a 400. (#498)
        f"{base}compare?run={other}",
        f"{base}compare?run={other}&against={key}",
        f"{base}case/capital-it",
        f"{base}suspend/capital-it?reason=x",
    ):
        status, page = get(url)
        assert status == 200, url
        assert launch not in page, f"{url} rendered the launch key"
        assert session not in page, f"{url} rendered the session"
    _location, status, outcome = promoted_then_read(
        base, f"run={other}&replacing={key}", cookie=cookie
    )
    assert status == 200 and baseline_in(repo) == other
    assert launch not in outcome
    assert session not in outcome


def test_the_launch_key_opens_one_browser_and_then_nothing(
    repo: Path, served_unopened: tuple[str, str, str]
) -> None:
    """K-1 of the 0.21.0 delta-pass, as a test (ADR 0033 §11). The printed
    address reaches the browser's history; read back and opened a second time,
    it used to hand over a second cookie that promoted. Now it is refused by
    name, sets nothing, and the baseline stays where it was.

    The control is the first opening, in the same test: without it, a server
    that refused every hand-over would pass."""
    base, key, launch = served_unopened
    first = raw_get(base, f"/?launch={launch}")
    assert first.status == 303 and first.getheader("Set-Cookie")

    second = raw_get(base, f"/?launch={launch}")
    assert second.status == 403
    assert second.getheader("Set-Cookie") is None
    status, page = get(f"{base}case/x?launch={launch}")
    assert status == 403
    assert "already been opened" in page

    before = baseline_of(repo)
    write_suite(repo)
    other = run_key(repo)
    # Whatever the second opening might have carried, it has no cookie to send.
    assert post(f"{base}promote", f"run={other}&replacing={key}", origin=None) == 403
    assert baseline_of(repo) == before


def test_the_key_itself_is_not_a_cookie(
    repo: Path, served_unopened: tuple[str, str, str]
) -> None:
    """The half of §11 that is easy to miss. Spending the key closes nothing if
    the key is still a valid cookie: read it out of the history, skip the
    hand-over, send `digline-view-PORT=KEY`, and promote. Refused before and
    after the browser opened the address; the session it got still works."""
    base, key, launch = served_unopened
    write_suite(repo)
    other = run_key(repo)
    before = baseline_of(repo)
    as_cookie = f"digline-view-{port_of(base)}={launch}"
    data = f"run={other}&replacing={key}"

    assert post(f"{base}promote", data, origin=None, cookie=as_cookie) == 403
    cookie = hand_over(port_of(base), launch)
    status, page = send(f"{base}promote", data, origin=None, cookie=as_cookie)
    assert status == 403
    assert "not issued by this start" in page
    assert baseline_of(repo) == before

    assert post(f"{base}promote", data, origin=None, cookie=cookie) == 303
    assert baseline_of(repo) != before


def test_two_hand_overs_racing_for_one_key_give_one_cookie(
    served_unopened: tuple[str, str, str],
) -> None:
    """`ThreadingHTTPServer` answers each request on a thread of its own, so a
    check-then-spend without a lock lets two openings both win. Four, not more:
    `http.server` listens with a backlog of five, and a connection refused by
    the backlog would fail this test for a reason that is not the lock."""
    base, _key, launch = served_unopened
    statuses: list[int] = []
    failures: list[BaseException] = []
    gate = threading.Barrier(4)

    def open_it() -> None:
        gate.wait()
        try:
            statuses.append(raw_get(base, f"/?launch={launch}").status)
        except OSError as exc:
            failures.append(exc)

    threads = [threading.Thread(target=open_it) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    assert not failures, failures
    assert sorted(statuses) == [303, 403, 403, 403], statuses


def test_the_spend_is_one_step_under_the_lock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The race test above cannot see a missing lock: four requests rarely land
    inside a window of microseconds. This one widens the window on purpose —
    minting the session is made slow — so a check-then-spend that is not one
    step under the lock lets every thread through, and the assertion says so."""
    import time

    import digline.cli.view as view

    def slow(nbytes: int | None = None) -> str:
        time.sleep(0.05)
        return "s" * 43

    launch = view.Launch(key="k" * 43)
    monkeypatch.setattr(view.secrets, "token_urlsafe", slow)
    outcomes: list[str] = []
    gate = threading.Barrier(4)

    def trade() -> None:
        gate.wait()
        outcomes.append(launch.trade("k" * 43))

    threads = [threading.Thread(target=trade) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=20)
    assert sorted(outcomes) == ["issued", "spent", "spent", "spent"], outcomes


def test_the_holder_of_the_secrets_does_not_print_them() -> None:
    """D-1 of the 0.21.1 delta-pass. `Launch` is a dataclass, and a dataclass's
    repr prints every field: the key and the session went into any log line,
    `%r` or traceback that formatted the object. Nothing formats it today; the
    day a debug line does, this is what keeps the secrets out of it. Asserted
    after the hand-over, when both exist."""
    from digline.cli.view import Launch

    launch = Launch.minted()
    assert launch.trade(launch.key) == "issued"
    shown = repr(launch)
    assert launch.key not in shown
    assert launch.session not in shown


def test_a_foreign_cookie_before_ours_does_not_hide_it(
    repo: Path, served_promoting: tuple[str, str, str]
) -> None:
    """K-3 of the 0.21.0 delta-pass. A browser sends every cookie the host has,
    whoever set it, and `SimpleCookie` stopped at the first value it could not
    parse. So the person who had opened the address was refused and told they
    had not. Each of these was measured to hide ours under 0.21.0."""
    base, _key, cookie = served_promoting
    write_suite(repo)
    for foreign in ('prefs={"theme":"dark","n":1}', "a=b c", "garbage"):
        other = run_key(repo)
        status, page = send(
            f"{base}promote",
            f"run={other}&replacing={baseline_in(repo)}",
            origin=None,
            cookie=f"{foreign}; {cookie}",
        )
        assert status == 303, (foreign, status, page[:200])


def test_the_refusal_says_what_the_request_carried(
    served_promoting: tuple[str, str, str],
) -> None:
    """Never what the browser did: the server cannot see a browser. No cookie
    of ours, and a cookie this start did not issue, are two different facts
    and get two different sentences."""
    base, key, cookie = served_promoting
    data = f"run={key}&replacing={key}"
    _status, none = send(f"{base}promote", data, origin=None)
    _status, stale = send(
        f"{base}promote", data, origin=None, cookie=cookie.split("=")[0] + "=stale"
    )
    assert "carries no cookie from this server" in none
    assert "not issued by this start" in stale
    # The stale cookie proves a browser opened *some* address; the sentence
    # must not tell that person they never did.
    assert "opened the address" not in stale


def test_the_default_server_ignores_a_launch_parameter(
    served: tuple[str, str],
) -> None:
    """On the server that does not promote there is nothing to hand over: the
    page is served and nothing is set."""
    base, _key = served
    parsed = urllib.parse.urlparse(base)
    connection = http.client.HTTPConnection("127.0.0.1", parsed.port, timeout=10)
    connection.request("GET", "/?launch=anything")
    answer = connection.getresponse()
    answer.read()
    connection.close()
    assert answer.status == 200
    assert answer.getheader("Set-Cookie") is None


# --------------------------------------------------------------------------- #
# Legibility (the second pass over the run list)
# --------------------------------------------------------------------------- #

ERRORED = Run(
    tenant="acme",
    environment="dev",
    suite="brief",
    config_hash="cfg",
    created_at="2026-08-22T10:00:00+00:00",
    git_commit=None,
    results=(
        CaseResult(
            case_id="a",
            verdicts=(
                Verdict(
                    score=Score(name=AGREES, score=None),
                    threshold=0.5,
                    status="error",
                    reason="the provider timed out",
                    assertion_id="id-agrees",
                ),
            ),
        ),
        # A case judged beside it, so the store's first refusal is the errored
        # case (condition 3) and not a run that judged nothing (condition 10),
        # which it asks first.
        CaseResult(
            case_id="b",
            verdicts=(
                Verdict(
                    score=Score(name=AGREES, score=1.0),
                    threshold=0.5,
                    status="pass",
                    reason="judged",
                    assertion_id="id-agrees",
                ),
            ),
        ),
    ),
)


def runs_html(
    locale: str = "en",
    *,
    extra: Run | None = None,
    config_hash: str = "cfg",
    allow_promote: bool = True,
) -> str:
    rows = [("key-a", RUN_A), ("key-b", RUN_B)]
    if extra is not None:
        rows.append(("key-e", extra))
    return runs_page_as_served(
        rows,
        baseline_key="key-a",
        config_hash=config_hash,
        locale=locale,  # type: ignore[arg-type]
        suite="brief",
        allow_promote=allow_promote,
    )


def act_cell(html: str, key: str) -> str:
    """The actions cell of one row, by the key printed inside that row."""
    row = html.split(f'<code class="key">{key}</code>')[1]
    return row.split('<td class="act">')[1].split("</td>")[0]


def test_the_moment_is_the_heading_and_the_key_is_underneath() -> None:
    """The key used to be the title, wrapping over four lines and doubling as a
    link. Now the moment names the run and the key identifies it."""
    html = runs_html()
    assert '<span class="when">21 Aug 10:00</span>' in html
    assert '<code class="key">key-b</code>' in html


def test_the_iso_column_is_gone_because_it_repeated_the_key() -> None:
    html = runs_html()
    assert "2026-08-21T10:00:00+00:00" not in html


def test_the_month_follows_the_locale_but_the_key_never_does() -> None:
    assert "21 ago 10:00" in runs_html("it")
    assert "21 Aug 10:00" in runs_html("en")
    for locale in ("en", "it"):
        assert '<code class="key">key-b</code>' in runs_html(locale)


def test_a_timestamp_we_do_not_recognise_is_shown_as_it_is() -> None:
    """Better a raw string than a confident rendering of a value that was not
    understood."""
    assert human_time("not a timestamp", "en") == "not a timestamp"
    assert human_time("2026-13-01T10:00:00+00:00", "en").startswith("2026-13")


def test_the_baseline_row_is_marked_and_offers_no_button() -> None:
    """Promoting the baseline to itself is not an action, so it is not offered
    and then refused — it is simply not there. Neither is comparing it with
    itself."""
    cell = act_cell(runs_html(), "key-a")
    assert ">baseline</span>" in cell
    assert "<button" not in cell and "/compare?" not in cell


def test_every_row_carries_its_own_actions() -> None:
    """No selection first. The row that is compared and the row that is promoted
    need not be the same row, and neither needs a tick before it can be either.
    """
    html = runs_html()
    assert 'type="radio"' not in html
    cell = act_cell(html, "key-b")
    assert '<a class="action" href="/compare?run=key-b&amp;locale=en"' in cell
    assert '<form method="post" action="/promote">' in cell
    assert '<input type="hidden" name="run" value="key-b">' in cell
    assert "Keep as reference" in cell


def test_the_promotion_button_is_absent_wherever_the_store_would_refuse() -> None:
    """Three runs, three answers: the baseline, one that cannot be judged, one
    produced under another configuration. Exactly one of them may be promoted.
    """
    html = runs_html(extra=ERRORED)
    assert html.count('action="/promote"') == 1
    assert '<input type="hidden" name="run" value="key-b">' in html


def test_a_run_with_errors_offers_no_promotion_and_says_why() -> None:
    """`promote_baseline` would refuse it anyway. Showing the refusal before it
    happens is the difference between explaining and arguing."""
    cell = act_cell(runs_html(extra=ERRORED), "key-e")
    assert "<button" not in cell
    # The marker is scannable, the title behind it is the fact about this run.
    assert ">1 not judged</span>" in cell
    assert "1 case(s) could not be judged" in cell
    # Still comparable: nothing about an unjudged case makes the numbers it did
    # produce unreadable.
    assert "/compare?run=key-e" in cell


def test_a_run_that_judged_nothing_says_so_and_not_how_many_errored() -> None:
    """Every case errored: the store refuses it for having measured nothing
    (condition 10), which it asks before the errors (condition 3), and the
    marker is that refusal's. Drawn by hand, this row said *1 not judged*,
    which is the refusal the store would not have given."""
    first = ERRORED.results[0]
    nothing = replace(ERRORED, results=(first,))
    cell = act_cell(runs_html(extra=nothing), "key-e")
    assert "<button" not in cell
    assert ">nothing judged</span>" in cell, cell
    assert "not judged</span>" not in cell.replace(">nothing judged</span>", "")
    assert "/compare?run=key-e" in cell


def test_a_run_whose_run_level_check_errored_says_it_was_not_measured() -> None:
    """`ErroredRunError` with no case to count: a run-level check that could
    not be computed. The store refuses it under condition 3 all the same, and
    the marker says what is missing rather than *0 not judged*."""
    [figure] = RUN_B.aggregate
    errored = replace(figure, status="error", score=replace(figure.score, score=None))
    cell = act_cell(runs_html(extra=replace(RUN_B, aggregate=(errored,))), "key-e")
    assert "<button" not in cell
    assert ">not measured</span>" in cell, cell
    assert "0 not judged" not in cell


def test_a_run_of_another_configuration_is_comparable_but_not_promotable() -> None:
    """The refusal `promote_baseline` would give, given before the click. The
    row stays — those numbers were measured — attenuated, because they were
    measured under other rules.
    """
    html = runs_html(config_hash="cfg-2")
    cell = act_cell(html, "key-b")
    assert "<button" not in cell
    assert ">older suite</span>" in cell
    assert "produced under an earlier version of the suite" in cell
    assert "/compare?run=key-b" in cell
    assert '<tr class="stale">' in html


def test_a_replayed_run_is_comparable_but_not_promotable() -> None:
    """`promote_baseline` refuses a run judged again from recorded answers,
    and the page says so before the click, where the button would be."""
    html = runs_page_as_served(
        [("key-a", RUN_A), ("key-b", replace(RUN_B, rejudged_from="key-a"))],
        baseline_key="key-a",
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    cell = act_cell(html, "key-b")
    assert "<button" not in cell
    assert ">replay</span>" in cell
    assert "judged again the recorded answers of key-a" in cell
    assert "/compare?run=key-b" in cell
    assert 'action="/promote"' not in html


def test_a_replayed_run_says_why_in_italian_too() -> None:
    """The marker's reason in the other locale: the chip is the same word,
    and the sentence behind it is the Italian table's."""
    html = runs_page_as_served(
        [("key-a", RUN_A), ("key-b", replace(RUN_B, rejudged_from="key-a"))],
        baseline_key="key-a",
        config_hash="cfg",
        locale="it",
        suite="brief",
        allow_promote=True,
    )
    cell = act_cell(html, "key-b")
    assert ">replay</span>" in cell
    assert "giudicato di nuovo le risposte registrate di key-a" in cell
    assert "<button" not in cell


def _contradicted(run: Run) -> Run:
    """`run`, with a person's no on its first case, whose judge passed it."""
    first, *rest = run.results
    [verdict] = first.verdicts
    assert verdict.status == "pass" and verdict.assertion_id is not None
    said = Reviewed(
        check=verdict.score.name, assertion_id=verdict.assertion_id, good=False
    )
    return replace(run, results=(replace(first, reviewed=said), *rest))


def test_a_run_the_judge_contradicted_a_person_in_is_not_promotable() -> None:
    """Condition 12 (#910), asked of the store's own function: the marker
    stands where the button would be, says why in both locales, and the run
    stays comparable. The same run without the person's no is the control."""
    contradicted = _contradicted(RUN_B)
    said_in: tuple[tuple[Locale, str, str], ...] = (
        ("en", "contradicts a person", "The judge contradicted a person"),
        ("it", "contraddice una persona", "Il giudice ha contraddetto il sì o il no"),
    )
    for locale, chip, why in said_in:
        html = runs_page_as_served(
            [("key-a", RUN_A), ("key-b", contradicted)],
            baseline_key="key-a",
            config_hash="cfg",
            locale=locale,
            suite="brief",
            allow_promote=True,
        )
        cell = act_cell(html, "key-b")
        assert "<button" not in cell, locale
        assert f">{chip}</span>" in cell, cell
        assert why in cell, cell
        assert "/compare?run=key-b" in cell
    control = runs_page_as_served(
        [("key-a", RUN_A), ("key-b", RUN_B)],
        baseline_key="key-a",
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert "<button" in act_cell(control, "key-b")


def test_every_refusal_the_store_can_raise_before_the_write_has_a_marker() -> None:
    """The page's table, held equal to the types `promotion_refusal` can
    return: a refusal the store adds fails here until it is given its words,
    and is drawn meanwhile under the generic marker (the next test)."""
    from typing import get_args

    from digline.report.pages import REFUSAL_CHIPS
    from digline.store import PromotionRefusal, UnacceptedPinsError

    returned = {kind.__name__ for kind in get_args(PromotionRefusal.__value__)}
    assert set(REFUSAL_CHIPS) == returned | {UnacceptedPinsError.__name__}
    for locale in LOCALES:
        for chip, why in REFUSAL_CHIPS.values():
            assert phrase(locale, chip, count=1, run_key="k")
            assert phrase(locale, why, count=1, run_key="k")


def test_a_refusal_the_page_has_no_words_for_is_still_drawn_as_one() -> None:
    """A type the table does not hold yet still takes the button away: the
    store said no, and the page says that much in both locales."""
    chips: tuple[tuple[Locale, str], ...] = (("en", "refused"), ("it", "rifiutato"))
    for locale, chip in chips:
        html = runs_page(
            [("key-a", RUN_A), ("key-b", RUN_B)],
            baseline_key="key-a",
            config_hash="cfg",
            locale=locale,
            suite="brief",
            allow_promote=True,
            refused={"key-b": "AFutureRefusalError"},
            partial=frozenset(),
            launch=None,
        )
        cell = act_cell(html, "key-b")
        assert "<button" not in cell
        assert f">{chip}</span>" in cell, cell
        assert "digline promote" in cell


def test_the_baseline_keeps_its_own_marker_under_a_changed_configuration() -> None:
    """One marker per row, and the baseline's says what it is. That the
    configuration moved on since the reference is the report's sentence, not a
    second chip here."""
    html = runs_html(config_hash="cfg-2")
    assert ">baseline</span>" in act_cell(html, "key-a")
    assert "is-baseline stale" not in html


def test_before_there_is_a_baseline_every_row_opens_its_run() -> None:
    """The first baseline is chosen from this table, and the table carries
    aggregates only: without a link to the run, a promotion was made by
    somebody who had not seen one case. The link says *Open*, not *Compare* —
    there is nothing yet to compare with, and the page behind it says so."""
    html = runs_page_as_served(
        [("key-a", RUN_A), ("key-b", RUN_B)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert '<a class="action" href="/compare?run=key-a&amp;locale=en"' in html
    assert '<a class="action" href="/compare?run=key-b&amp;locale=en"' in html
    assert ">Open</a>" in html
    assert ">Compare</a>" not in html
    assert html.count('action="/promote"') == 2


def test_the_delta_against_the_baseline_is_beside_the_number() -> None:
    """The "which run do I promote" reading, in one glance: 0.714 against a
    baseline of 0.625 is +0.089."""
    html = runs_html()
    assert "0.714" in html
    assert "+0.089" in html
    assert 'class="delta up"' in html


def test_the_baseline_row_has_no_delta_against_itself() -> None:
    html = runs_html()
    baseline_row = html.split('<tr class="is-baseline">')[1].split("</tr>")[0]
    assert "delta" not in baseline_row


def test_a_missing_commit_says_which_kind_of_missing() -> None:
    """A dash said nothing, and the two cases call for different reactions.
    Not "no git repository": a repository with no commit yet records none
    either, and the run does not say which of the two it was."""
    page = runs_html(extra=ERRORED)
    assert "no commit recorded" in page
    assert "no git repository" not in page

    dirty = make_run("2026-08-23T10:00:00+00:00", scores={"a": 1.0}, precision=0.7)
    object.__setattr__(
        dirty, "git_commit", "3feea0e576470b6e4b5ae9f0f06bcc9df7836627-dirty"
    )
    html = runs_page_as_served(
        [("key-d", dirty)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert "uncommitted changes" in html
    assert "<code>3feea0e</code>" in html  # short, not forty characters


def test_the_pickers_read_as_moments_not_as_keys() -> None:
    """A select whose entries are forty-nine characters of slug is a select
    nobody chooses from."""
    html = runs_html()
    option = html.split('<select name="run">')[1].split("</select>")[0]
    assert "21 Aug 10:00 · dev" in option


def test_the_case_table_reads_the_same_way() -> None:
    history = case_history([("key-a", RUN_A), ("key-b", RUN_B)], "a")
    html = case_page(history, baseline_key=None, locale="en", suite="brief")
    assert '<span class="when">20 Aug 10:00</span>' in html
    assert "2026-08-20T10:00:00+00:00" not in html


def test_runs_in_the_same_minute_are_still_told_apart() -> None:
    """A calibration is four runs of one configuration launched back to back, so
    they land in the same minute — which is precisely the table this page is
    for. Caught by looking at the screenshot, not by thinking about it."""
    a = make_run("2026-08-26T12:40:33.032281+00:00", scores={"a": 1.0}, precision=0.5)
    b = make_run("2026-08-26T12:40:33.472519+00:00", scores={"a": 0.0}, precision=0.6)
    html = runs_page_as_served(
        [("key-a", a), ("key-b", b)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert html.count("26 Aug 12:40</span>") == 0
    assert '<span class="when">26 Aug 12:40:33</span>' in html


def test_the_whole_column_moves_to_seconds_not_only_the_pair() -> None:
    """Mixed precision down one column reads as data — as though two of the runs
    were more precisely known — when it is only formatting."""
    a = make_run("2026-08-26T12:40:33.032281+00:00", scores={"a": 1.0}, precision=0.5)
    b = make_run("2026-08-26T12:40:33.472519+00:00", scores={"a": 0.0}, precision=0.6)
    far = make_run("2026-08-24T09:00:00.000000+00:00", scores={"a": 1.0}, precision=0.5)
    html = runs_page_as_served(
        [("key-a", a), ("key-b", b), ("key-f", far)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert '<span class="when">24 Aug 09:00:00</span>' in html


def test_minutes_are_enough_when_nothing_collides() -> None:
    html = runs_html()
    assert '<span class="when">21 Aug 10:00</span>' in html


def test_a_run_that_cannot_be_promoted_says_so_without_being_hovered() -> None:
    """A disabled radio alone was invisible in the screenshot."""
    assert "chip warn" in act_cell(runs_html(extra=ERRORED), "key-e")


# --------------------------------------------------------------------------- #
# The page half of the default refusal (ADR 0032 §§1-2)
# --------------------------------------------------------------------------- #


def test_without_the_flag_no_row_offers_to_promote() -> None:
    """The refusal is an absence: not a disabled button, not a button that
    fails on click. A control that is present and refuses teaches every reader
    that promotion is something this surface does, subject to a policy — and it
    teaches it every time the page is read."""
    html = runs_html(allow_promote=False)
    assert 'action="/promote"' not in html
    assert "<button" not in html.split("</table>")[0]
    # The control, in the same shape of page: with the flag the button is there,
    # so what the assertions above measure is the flag and not the fixture.
    assert 'action="/promote"' in runs_html(allow_promote=True)


def test_the_promotable_row_keeps_its_comparison_and_gains_nothing() -> None:
    """Nothing takes the button's place. The reason the row can do less is not
    about the row, so saying it there would be a lie about its own subject."""
    cell = act_cell(runs_html(allow_promote=False), "key-b")
    assert "Compare" in cell
    assert "chip" not in cell and "<button" not in cell


def test_the_per_run_markers_survive_a_server_that_promotes_nothing() -> None:
    """They answer *why not this run*, which goes on being true and useful when
    the server would refuse every run anyway."""
    html = runs_html(extra=ERRORED, allow_promote=False)
    assert "chip warn" in act_cell(html, "key-e")  # not judged
    assert "chip" in act_cell(html, "key-a")  # baseline


def test_the_marker_is_said_once_about_the_server_not_once_per_run() -> None:
    """Three rows, one marker. Repeated down the column it would read as three
    per-run refusals rather than one property of what the person started — and
    the header is where a fact about the server belongs."""
    body = runs_html(extra=ERRORED, allow_promote=False).split("</head>")[1]
    assert body.count('<td class="act">') == 3  # three rows really are drawn
    assert body.count('class="readonly"') == 1
    # And it is in the header, beside the suite name, not in the table.
    header, table = body.split("</nav>", 1)
    assert "readonly" in header
    assert "--allow-promote" not in table


def test_the_marker_names_the_flag_in_the_open_not_in_a_tooltip() -> None:
    """This is the whole discovery path for somebody who did not know the flag
    existed, and a hint that needs hovering was already the bug once."""
    html = runs_html(allow_promote=False)
    visible = html.split('class="readonly"')[1].split(">", 1)[1].split("</span>")[0]
    assert "--allow-promote" in visible


def test_the_flag_is_not_translated_but_the_sentence_is() -> None:
    """A flag is not localised, for the reason an ISO date is not: the sentence
    around it is the document, the eight characters are the thing to type."""
    italian = runs_html("it", allow_promote=False)
    assert "sola lettura" in italian
    assert "--allow-promote" in italian


def test_a_server_that_promotes_says_nothing_about_being_one() -> None:
    """The marker is the refusal's, and a page that carried it either way would
    be telling nobody anything."""
    body = runs_html(allow_promote=True).split("</head>")[1]
    assert "readonly" not in body and "--allow-promote" not in body
    # The sheet carries the rule either way, and the page links to it, which is
    # why the assertions above read the body: a search of the page and its
    # sheet would pass on the wrong evidence.
    assert "nav.bar .readonly" in SHEET
    assert SHEET_ADDRESS in runs_html(allow_promote=True)


def test_the_free_comparison_is_below_the_table_and_drops_the_baseline() -> None:
    """Comparing with the baseline is a button on the row now, so the picker no
    longer offers it: two ways to ask one question, and the shorter one is
    already there. What is left is the pair no row can ask for."""
    html = runs_html()
    assert html.index("</table>") < html.index('class="picker"')
    against = html.split('<select name="against">')[1].split("</select>")[0]
    assert '<option value="">' not in against
    assert against.count("<option") == 2


def test_with_a_single_run_there_is_nothing_to_compare_it_with() -> None:
    html = runs_page_as_served(
        [("key-a", RUN_A)],
        baseline_key="key-a",
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    assert 'class="picker"' not in html


def test_nothing_on_the_page_asks_to_be_selected_first() -> None:
    """The hint under a control that no longer exists, and the control itself."""
    html = runs_html()
    assert "click the key to select it" not in html
    assert "Make the selected run the baseline" not in html


def test_only_the_moment_is_a_link_not_the_key() -> None:
    """A blue underlined key put a click that navigates on top of a click that
    selects, and the key is there to be selected."""
    history = case_history([("key-a", RUN_A)], "a")
    html = case_page(history, baseline_key=None, locale="en", suite="brief")
    # `&amp;` because the href is escaped, which is what an attribute needs.
    assert '<a href="/compare?run=key-a&amp;locale=en"><span class="when">' in html
    assert '</a><code class="key">key-a</code>' in html


def test_the_baseline_row_of_a_case_offers_no_comparison() -> None:
    """The row stays and its moment is shown, without the link: the page does
    not offer a comparison the server refuses. (#498)"""
    history = case_history([("key-a", RUN_A), ("key-b", RUN_B)], "a")
    html = case_page(history, baseline_key="key-a", locale="en", suite="brief")
    assert compare_links(html) == {"key-b"}
    assert '<td><span class="when">' in html
    assert '</span><code class="key">key-a</code>' in html


def test_the_two_hints_are_about_two_different_things() -> None:
    """One line said "click the key" under something that is not a key."""
    page = suspend_page("a", reason="down", locale="en", suite="brief")
    assert "click the line to select it" in page
    assert "click the key to select it" not in page


# --------------------------------------------------------------------------- #
# Which prompt produced this run (ADR 0003)
# --------------------------------------------------------------------------- #


def with_prompt(sha: str) -> Run:
    """RUN_B, plus the file that was under test when it happened."""
    run = make_run("2026-08-21T10:00:00+00:00", scores={"a": 1.0}, precision=0.7)
    object.__setattr__(run, "artifacts", {"prompt.md": Artifact(sha=sha, text="v")})
    return run


def test_the_run_carries_the_digest_of_what_was_under_test() -> None:
    """A label beside the moment, not a column: it is read to group runs, and
    the table is already wide."""
    html = runs_page_as_served(
        [("key-p", with_prompt("a" * 64))],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    stamp = artifacts_sha({"prompt.md": Artifact(sha="a" * 64, text="v")})
    assert '<span class="stamp"' in html
    assert f"prompt {stamp}" in html
    assert "<th>prompt</th>" not in html  # no new column


def test_two_prompts_get_two_stamps_and_one_prompt_gets_one() -> None:
    """The whole point of the label: telling at a glance which runs share a
    prompt, which is the question a calibration table is read for."""
    same_a = ("key-a", with_prompt("a" * 64))
    same_b = ("key-b", with_prompt("a" * 64))
    other = ("key-c", with_prompt("b" * 64))
    html = runs_page_as_served(
        [same_a, same_b, other],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    stamps = re.findall(r'<span class="stamp"[^>]*>([^<]+)</span>', html)
    assert len(stamps) == 3
    assert len(set(stamps)) == 2


def test_a_suite_with_no_artifacts_shows_no_label() -> None:
    """Most suites declare none, and a label that is always there is a label
    nobody reads."""
    html = runs_page_as_served(
        [("key-a", RUN_A)],
        baseline_key=None,
        config_hash="cfg",
        locale="en",
        suite="brief",
        allow_promote=True,
    )
    # The element, not the stylesheet: `.stamp` is in the CSS on every page.
    assert '<span class="stamp"' not in html
