"""The register from the page, as a command, and a register that refuses a
partial measurement. (ADR 0082)

The comparison page against the reference shows `digline register` for each
disposition and writes nothing; no other page shows it; no server has a
`/register` route. `digline register` refuses a partial measurement at 64, in
`compare`'s sentence, and leaves the register as it was.
"""

from __future__ import annotations

import html
import http.client
import re
import shlex
from pathlib import Path

import pytest
from tests._helpers import REGISTER, cli, hand_over, run_key
from tests.test_view import (
    RUN_A,
    RUN_B,
    get,
    launch_of,
    port_of,
    promoted,
    server,
)

from digline.cli.main import build_parser
from digline.core import DISPOSITIONS
from digline.report.pages import compare_page, register_block

EXIT_USAGE = 64
TENANT = "acme-bank"
SUITE = "qa"
PARTIAL = ("--case", "capital-it", "--samples", "3", "--min-agreement", "2/3")


def commands(page: str) -> list[list[str]]:
    """Every `digline register` line the page shows, split as a shell would."""
    found = re.findall(r'<pre class="snippet command">([^<]*)</pre>', page)
    return [
        words
        for words in (shlex.split(html.unescape(line)) for line in found)
        if words[:2] == ["digline", "register"]
    ]


def register_lines(repo: Path) -> bytes:
    path = repo / ".digline" / TENANT / "register" / f"{SUITE}.jsonl"
    return path.read_bytes() if path.exists() else b""


# --------------------------------------------------------------------------- #
# The page
# --------------------------------------------------------------------------- #


def test_the_block_offers_each_disposition_and_chooses_none() -> None:
    """One command per disposition, in the order the CLI declares them, and
    nothing on the page that could carry a choice: no form, no input, no
    `selected`, no `checked`. (ADR 0082 §1)"""
    block = register_block(REGISTER, "en")
    found = commands(block)
    assert [words[-1] for words in found] == list(DISPOSITIONS)
    for marker in ("<form", "<input", "selected", "checked", "<button"):
        assert marker not in block, marker
    assert "the reason belongs in that commit's message" in html.unescape(block)


def test_each_command_is_register_for_digline_s_own_parser() -> None:
    """Read by `digline`'s parser, each line is `register` with the page's
    suite and run and one disposition."""
    page = compare_page(
        RUN_B, RUN_A, locale="en", suite="qa", declared=None, register=REGISTER
    )
    found = commands(page)
    assert len(found) == len(DISPOSITIONS)
    for words, disposition in zip(found, DISPOSITIONS, strict=True):
        args = build_parser().parse_args(words[1:])
        assert (args.suite, args.run, args.disposition) == (
            "suite.py",
            "KEY",
            disposition,
        )


def test_the_block_speaks_italian() -> None:
    block = register_block(REGISTER, "it")
    assert "la ragione va nel messaggio di quel commit" in block


# --------------------------------------------------------------------------- #
# The server
# --------------------------------------------------------------------------- #


def test_the_comparison_against_the_reference_names_this_run(repo: Path) -> None:
    """Served, the commands name the suite file the server was started with,
    the run on the page, and the store it reads."""
    promoted(repo)
    key = run_key(repo)
    with server(repo) as (base, _line):
        status, page = get(f"{base}compare?run={key}")
    assert status == 200, page
    found = commands(page)
    assert len(found) == len(DISPOSITIONS), page
    for words in found:
        args = build_parser().parse_args(words[1:])
        assert (args.suite, args.run) == ("suite_qa.py", key)


def test_no_other_page_shows_the_command(repo: Path) -> None:
    """Not before a reference, not on a diff between two runs, and not on a
    partial measurement: every place `register` would be refused, or would
    record a verdict nobody saw. (ADR 0082 §2)"""
    first = run_key(repo)
    with server(repo) as (base, _line):
        status, alone = get(f"{base}compare?run={first}")
    assert status == 200, alone
    assert "No reference to compare against" in alone
    assert commands(alone) == []
    promoted(repo)
    other = run_key(repo)
    partial = run_key(repo, *PARTIAL)
    with server(repo) as (base, _line):
        status, diffed = get(f"{base}compare?run={other}&against={first}")
        assert status == 200, diffed
        status, measured = get(f"{base}compare?run={partial}")
        assert status == 200, measured
        status, runs = get(base)
        assert status == 200, runs
    for page in (diffed, measured, runs):
        assert "digline register" not in page


@pytest.mark.parametrize(
    "flags",
    [(), ("--allow-promote",), ("--allow-record",)],
    ids=["default", "allow-promote", "allow-record"],
)
def test_no_server_has_a_register_route(repo: Path, flags: tuple[str, ...]) -> None:
    """The page writes no disposition, so `/register` is the 404 any unknown
    path gets, on every server, the opened ones included."""
    promoted(repo)
    before = register_lines(repo)
    with server(repo, *flags) as (base, line):
        cookie = ""
        if flags:
            cookie = hand_over(port_of(base), launch_of(line))
        connection = http.client.HTTPConnection("127.0.0.1", port_of(base), timeout=10)
        connection.request(
            "POST",
            "/register",
            body=b"disposition=accepted",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Origin": base.rstrip("/"),
                "Cookie": cookie,
            },
        )
        answer = connection.getresponse()
        body = answer.read().decode("utf-8")
        connection.close()
    assert answer.status == 404, body
    assert register_lines(repo) == before


# --------------------------------------------------------------------------- #
# The command
# --------------------------------------------------------------------------- #


def test_register_refuses_a_partial_measurement(repo: Path) -> None:
    """`compare` refuses a partial measurement at 64, and `register` records a
    disposition about the verdict `compare` gives: it refuses the same run, in
    the same sentence, and the register is left as it was. (ADR 0082 §3)"""
    promoted(repo)
    partial = run_key(repo, *PARTIAL)
    before = register_lines(repo)
    compared = cli(repo, "compare", "--suite", "suite_qa.py", "--run", partial)
    registered = cli(
        repo,
        "register",
        "--suite",
        "suite_qa.py",
        "--run",
        partial,
        "--disposition",
        "accepted",
    )
    assert compared.returncode == EXIT_USAGE, compared.stderr
    assert registered.returncode == EXIT_USAGE, registered.stderr
    assert "is a partial measurement" in registered.stderr
    assert "digline diff" in registered.stderr
    assert register_lines(repo) == before


def test_register_still_records_a_run_of_the_suite(repo: Path) -> None:
    """The control: the refusal is of a partial measurement, not of a run."""
    promoted(repo)
    key = run_key(repo)
    registered = cli(
        repo,
        "register",
        "--suite",
        "suite_qa.py",
        "--run",
        key,
        "--disposition",
        "unsure",
    )
    assert registered.returncode == 0, registered.stderr
    assert register_lines(repo).count(b"\n") == 1
