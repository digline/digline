"""What a first reading of `digline view` and of the commands around it got
wrong: a reason that was not the true one, a word that was an identifier, a
remedy that was not a command, and a menu entry that answered 400.

Each test reads the sentence a newcomer meets and holds the one that was
there before as absent, so the old wording cannot come back unnoticed.
"""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import pytest
from tests._helpers import cli, run_key
from tests.test_partial_measurement import NOW, a_suite
from tests.test_register_page import PARTIAL
from tests.test_report import a_comparison
from tests.test_view import RUN_B, act_cell, get, promoted, runs_html, server

from digline.cli.main import _short_commit  # pyright: ignore[reportPrivateUsage]
from digline.core import RefusedError
from digline.core.diff import DifferentSuitesError, diff
from digline.core.run import Partial, Run
from digline.report import render_html, render_run_html
from digline.report.diff import header_lines, sentence
from digline.report.partial import partial_line
from digline.run import Case, Response, execute

LABELS = ("before", "after")


def yes(case: Case) -> Response:
    return Response(output="yes", cost_usd=0.01)


def no_on_c2(case: Case) -> Response:
    return Response(output="no" if case.id == "c2" else "yes", cost_usd=0.01)


def a_partial(samples: int = 10, floor: str | None = "7/10") -> Run:
    chosen = a_suite().partial(cases=["c1"], samples=samples, min_agreement=floor)
    return execute(chosen, yes, created_at=NOW)


# --------------------------------------------------------------------------- #
# A partial measurement read alone says why
# --------------------------------------------------------------------------- #


def test_a_partial_measurement_beside_a_baseline_gives_the_true_reason(
    repo: Path,
) -> None:
    """With a reference promoted, the page of a partial measurement said "No
    reference to compare against", which was false and sent the reader to
    promote. It says the measurement is partial, that compare refuses it, and
    to run the suite whole."""
    promoted(repo)
    partial = run_key(repo, *PARTIAL)
    whole = run_key(repo)
    with server(repo) as (base, _line):
        status, measured = get(f"{base}compare?run={partial}")
        assert status == 200, measured
        status, compared = get(f"{base}compare?run={whole}")
        assert status == 200, compared
    assert "No reference to compare against" not in measured
    assert "Not compared with the reference" in measured
    assert "compare refuses it" in measured
    assert "run the suite whole" in measured
    # The control: a run of the suite beside the reference is compared.
    assert "Not compared with the reference" not in compared


def test_a_run_with_no_reference_still_says_there_is_none() -> None:
    """The control on the document: a run of the suite read alone keeps its
    sentence, and both locales name the partial reason."""
    _, run, _ = a_comparison()
    assert "No reference to compare against" in render_run_html(run, locale="en")
    measured = render_run_html(a_partial(), locale="it")
    assert "Non confrontata con il riferimento" in measured


def test_a_partial_measurement_names_its_own_configuration() -> None:
    run = a_partial()
    assert run.partial is not None
    page = render_run_html(run, locale="en")
    assert f"Its configuration is {run.config_hash}" in page
    assert f"{run.partial.suite_config_hash}: the samples and the floor" in page
    # The control: a run of the suite says nothing of the kind.
    _, whole, _ = a_comparison()
    assert "Its configuration is" not in render_run_html(whole, locale="en")


# --------------------------------------------------------------------------- #
# What diff reads it beside, and the remedy as a command
# --------------------------------------------------------------------------- #


def test_the_partial_line_says_what_diff_reads_it_beside() -> None:
    other = Partial(cases=("c1",), samples=10, suite_samples=3, suite_config_hash="h")
    line = partial_line(other, None, "en")
    assert line.endswith(
        "diff reads it beside another partial measurement at 10 samples"
    )
    own = replace(other, samples=3)
    assert partial_line(own, None, "en").endswith(
        "diff reads it beside another partial measurement at 3 samples, or "
        "beside a run of the suite where it kept the suite's floor"
    )


def test_run_and_list_say_what_diff_reads_a_partial_beside(repo: Path) -> None:
    launched = cli(repo, "run", "--suite", "suite_qa.py", *PARTIAL)
    assert launched.returncode == 0, launched.stderr
    assert (
        "diff reads it beside another partial measurement taken with the same "
        "--case, --samples and --min-agreement" in launched.stderr
    )
    listed = cli(repo, "list", "--suite", "suite_qa.py")
    assert listed.returncode == 0, listed.stderr
    assert (
        "diff reads it beside another partial measurement at the same samples "
        "and floor" in listed.stdout
    )


def test_a_refused_diff_of_a_partial_gives_the_command_that_makes_its_pair() -> None:
    partial = a_partial()
    whole = execute(a_suite(), yes, created_at=NOW)
    with pytest.raises(DifferentSuitesError) as refused:
        diff(whole, partial)
    said = str(refused.value)
    assert "digline run --suite SUITE --case c1 --samples 10" in said
    assert "with SUITE the suite's file" in said
    assert "the --min-agreement it was launched with" in said


def test_a_refused_diff_of_two_runs_of_the_suite_gives_a_command() -> None:
    left = execute(a_suite(), yes, created_at=NOW)
    right = execute(a_suite(samples=2, min_agreement="2/2"), yes, created_at=NOW)
    with pytest.raises(DifferentSuitesError) as refused:
        diff(left, right)
    said = str(refused.value)
    assert "digline run --suite SUITE, with SUITE the suite's file" in said
    assert "--case" not in said


# --------------------------------------------------------------------------- #
# The diff's words
# --------------------------------------------------------------------------- #


def test_identical_checks_are_unchanged_not_within_tolerance() -> None:
    left = execute(a_suite(), yes, created_at=NOW)
    right = execute(a_suite(), no_on_c2, created_at=NOW)
    said = sentence(diff(left, right), locale="en", labels=LABELS)
    assert "unchanged" in said
    assert "within tolerance" not in said


def test_the_aggregate_clause_needs_an_aggregate() -> None:
    """No check of the run's scope, so nothing about how an aggregate is read."""
    left = a_partial()
    right = execute(
        a_suite().partial(cases=["c1"], samples=10, min_agreement="7/10"),
        no_on_c2,
        created_at=NOW,
    )
    difference = diff(left, right)
    assert not any(check.scope == "run" for check in difference.checks)
    lines = header_lines(difference, locale="en", labels=LABELS)
    assert any("is a partial measurement" in line for line in lines)
    assert not any("aggregate" in line for line in lines)


# --------------------------------------------------------------------------- #
# The page's words
# --------------------------------------------------------------------------- #


def test_the_comparison_tally_is_in_words() -> None:
    comparison, run, baseline = a_comparison()
    page = render_html(comparison, run, baseline, locale="en", declared=None)
    tally = page.split('<ul class="tally">')[1].split("</ul>")[0]
    assert "<li>got worse <b>" in tally
    assert "<li>not compared <b>" in tally
    for identifier in ("regressed", "not_compared", "errored", "improved"):
        assert f"<li>{identifier} " not in tally


def test_a_partial_rows_link_is_named_for_what_it_does() -> None:
    partial = replace(
        RUN_B,
        partial=Partial(
            cases=("a",), samples=2, suite_samples=1, suite_config_hash="c"
        ),
    )
    cell = act_cell(runs_html(extra=partial), "key-e")
    assert ">Read alone</a>" in cell
    assert ">Compare</a>" not in cell
    # The control: a run of the suite beside the baseline is compared.
    assert ">Compare</a>" in act_cell(runs_html(), "key-b")


def test_list_says_no_commit_rather_than_a_dash() -> None:
    assert _short_commit(None) == "no commit"
    assert _short_commit("0123456789abcdef-dirty") == "0123456-dirty"


# --------------------------------------------------------------------------- #
# The floor's refusal carries its format
# --------------------------------------------------------------------------- #


def test_the_missing_floor_refusal_shows_the_format() -> None:
    with pytest.raises(RefusedError) as refused:
        a_suite(samples=1, min_agreement=None, cases=[Case(id="c1")]).partial(
            cases=["c1"], samples=3
        )
    said = str(refused.value)
    assert "--min-agreement 2/3" in said
    assert "how many of the 3 must pass" in said


# --------------------------------------------------------------------------- #
# Recordings and Review with no capture
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("screen", ["recordings", "review"])
def test_a_suite_with_no_capture_answers_a_page_not_a_400(
    repo: Path, screen: str
) -> None:
    """The menu carries both entries on every suite, and on one that declares no
    capture source they answered 400 with the import's refusal. They answer
    the page that says what would be needed."""
    with server(repo) as (base, _line):
        status, page = get(f"{base}{screen}/acme-bank/qa/")
    assert status == 200, page
    assert "declares no capture source" in page
    assert '<nav class="bar">' in page
    assert "record.md" in page


# --------------------------------------------------------------------------- #
# The register after the verdict, and optional
# --------------------------------------------------------------------------- #


def test_the_register_follows_the_verdict_and_says_it_is_optional() -> None:
    from tests._helpers import REGISTER
    from tests.test_view import RUN_A

    from digline.report.pages import compare_page

    page = compare_page(
        RUN_B, RUN_A, locale="en", suite="brief", declared=None, register=REGISTER
    )
    verdict = page.index('<section class="answer')
    block = page.index('<section class="register">')
    assert block > verdict
    assert block > page.index("</nav>")
    section = page[block : page.index("</section>", block)]
    assert "Optional: the verdict above stands without it." in section
    assert "https://digline.dev/product/register/#from-the-page" in section


# --------------------------------------------------------------------------- #
# Case ids link to their history
# --------------------------------------------------------------------------- #


def test_case_ids_link_to_their_history_on_the_served_pages_only() -> None:
    from tests._helpers import REGISTER
    from tests.test_view import RUN_A

    from digline.report.pages import compare_page, diff_page, run_page

    served = {
        "comparison": compare_page(
            RUN_B, RUN_A, locale="en", suite="brief", declared=None, register=REGISTER
        ),
        "alone": run_page(RUN_A, locale="en", suite="brief"),
        "diff": diff_page(RUN_A, RUN_B, locale="en", suite="brief", keys=("a", "b")),
    }
    for name, page in served.items():
        assert '<a href="/case/' in page, name
        assert '?locale=en"><code class="case">' in page, name
    # The control: the document `digline report` writes has no server behind
    # it, so it marks the ids and links none.
    _, run, baseline = a_comparison()
    from digline.core.compare import compare

    document = render_html(
        compare(run, baseline), run, baseline, locale="en", declared=None
    )
    assert '<code class="case">' in document
    assert "/case/" not in document


def test_the_suite_page_links_each_case(repo: Path) -> None:
    with server(repo) as (base, _line):
        status, page = get(f"{base}suite/acme-bank/qa/")
    assert status == 200, page
    assert (
        '<a href="/case/capital-it?locale=en"><code class="case">capital-it</code></a>'
        in page
    )


# --------------------------------------------------------------------------- #
# The quickstart ends on the page, and the page's guide reads for its users
# --------------------------------------------------------------------------- #

ROOT = Path(__file__).resolve().parents[1]


def test_the_quickstart_ends_by_opening_the_view() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    quickstart = readme.split("## Quickstart\n")[1].split("\n## ")[0]
    assert "digline view --suite suite.py" in quickstart
    blocks = re.findall(r"```[a-z =]*\n(.*?)```", quickstart, flags=re.S)
    assert blocks[-1] == "digline view --suite suite.py\n"


def test_the_view_guide_names_no_function_and_no_adr_in_its_body() -> None:
    """For the person at the page: the reasons and the records are at the end,
    under one heading, and the body names what is on the screen."""
    page = (ROOT / "docs" / "view.md").read_text(encoding="utf-8")
    body, reasons = page.split("## Why it works this way\n")
    assert "adr/" not in body
    assert "adr/" in reasons
    for name in (
        "render_html",
        "render_run_html",
        "promote_baseline",
        "import_listing",
        "import_elect",
        "record_compare",
        "recorder_status",
        "switch_on",
        "acknowledge_calls",
        "digline.host",
        "digline.report.pages",
        "compare()",
    ):
        assert name not in body, name
    # The run list as it is: the columns it draws, and none for an aggregate
    # unless the suite declares one.
    for column in ("*Run*", "*Environment*", "*Code version*", "*Cases*", "*Actions*"):
        assert column in body, column
    assert "only where the suite declares an aggregate" in body
