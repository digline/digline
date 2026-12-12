"""The comparison page says the exit code, what decides it, and where a check
that got worse stands now.

Under *Did it get worse?* the page says the code `digline compare` returns for
the pair, the same line in the file `digline report` writes and on the page
`digline view` serves, and what decides it. A row of *What got worse* says
whether the check passes or fails now, read from the verdict the run
recorded. The section of uncertain verdicts stays where it was, opened by a
sentence saying that none of it moves an exit code or changes a verdict, and
a check under both refers each entry to the other.

`render_html` says none of it without the code: a library caller that does
not pass one gets the document it got before.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pytest
from tests._helpers import cli
from tests.test_view_run import get, view

from digline.core import JudgeReply, LlmRubric, Run, compare
from digline.report import render_html, render_run_html
from digline.report.text import phrase
from digline.run import Case, Response, Suite, execute

# --------------------------------------------------------------------------- #
# Through the commands: the code the page says is the one compare returns
# --------------------------------------------------------------------------- #

SUITE_PY = """\
import json
from pathlib import Path

from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, Suite

#: Each case's score, read at every call: the same suite gives the reference
#: and the run. "error" makes the judge raise.
SCORES = Path(__file__).with_name("scores.json")


def judge(prompt):
    for case, score in json.loads(SCORES.read_text()).items():
        if case in prompt:
            if score == "error":
                raise RuntimeError("the judge could not answer")
            return JudgeReply(score=score, reason="fixed")
    return JudgeReply(score=1.0, reason="fixed")


def target(case):
    return Response(output=case.id, cost_usd=0.0)


suite = Suite(
    tenant="acme",
    environment="dev",
    name="support",
    assertions=[
        LlmRubric(rubric="helpful?", judge=judge, threshold=0.7, tolerance=0.05),
    ],
    cases=[Case(id="moves"), Case(id="stays")],
)
"""

EXIT_LINE = re.compile(r'<p class="exit">([^<]*)</p>')


def _scores(root: Path, moves: float | str) -> None:
    (root / "scores.json").write_text(
        json.dumps({"moves": moves, "stays": 1.0}), encoding="utf-8"
    )


def _key(done: object) -> str:
    out = getattr(done, "stdout", "")
    assert getattr(done, "returncode", None) == 0, getattr(done, "stderr", "")
    return str(out).strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A reference promoted at 1.0 on every case, in a repository of its own."""
    (tmp_path / ".git").mkdir()
    (tmp_path / "suite_qa.py").write_text(SUITE_PY, encoding="utf-8")
    _scores(tmp_path, 1.0)
    reference = _key(cli(tmp_path, "run", "--suite", "suite_qa.py"))
    promoted = cli(
        tmp_path,
        "promote",
        "--suite",
        "suite_qa.py",
        "--run",
        reference,
        "--replacing",
        "none",
    )
    assert promoted.returncode == 0, promoted.stderr
    return tmp_path


@pytest.mark.parametrize(
    ("moves", "code"),
    [(1.0, 0), (0.6, 1), ("error", 2)],
    ids=["nothing-moved", "got-worse", "not-judged"],
)
def test_the_exit_line_is_the_code_compare_returns_on_both_pages(
    repo: Path, moves: float | str, code: int
) -> None:
    """0, 1 and 2, each read three ways: `compare`'s exit, the line in the file
    `report` writes, and the line on the page `view` serves for the same pair.
    """
    _scores(repo, moves)
    done = cli(repo, "run", "--suite", "suite_qa.py", "--keep-errors")
    key = done.stdout.strip()
    assert key, done.stderr

    compared = cli(repo, "compare", "--suite", "suite_qa.py", "--run", key)
    assert compared.returncode == code, compared.stdout + compared.stderr

    out = repo / "report.html"
    reported = cli(
        repo,
        "report",
        "--suite",
        "suite_qa.py",
        "--run",
        key,
        "--locale",
        "en",
        "--out",
        str(out),
    )
    assert reported.returncode == code, reported.stderr
    written = EXIT_LINE.findall(out.read_text(encoding="utf-8"))
    said = phrase("en", "answer.exit", code=code)
    assert written == [html.escape(said)]

    with view(repo) as served:
        status, page = get(served, f"/compare?run={key}&locale=en")
    assert status == 200, page
    assert EXIT_LINE.findall(page) == written


# --------------------------------------------------------------------------- #
# In process: the document itself
# --------------------------------------------------------------------------- #

CREATED = ("2026-12-12T10:00:00+00:00", "2026-12-12T11:00:00+00:00")


def _run(scores: dict[str, float], *, at: str) -> Run:
    """One judged check over the cases `scores` names, each scored as given,
    at a threshold of 0.7 and a tolerance of 0.05."""

    def judge(prompt: str) -> JudgeReply:
        for case, score in scores.items():
            if case in prompt:
                return JudgeReply(score=score, reason="fixed")
        raise AssertionError(f"no score for {prompt!r}")

    suite = Suite(
        tenant="acme",
        environment="dev",
        name="support",
        assertions=[
            LlmRubric(rubric="helpful?", judge=judge, threshold=0.7, tolerance=0.05)
        ],
        cases=[Case(id=case) for case in scores],
    )
    return execute(
        suite, lambda case: Response(output=case.id, cost_usd=0.0), created_at=at
    )


def _page(
    before: dict[str, float],
    now: dict[str, float],
    *,
    exit_code: int | None = 1,
) -> str:
    reference = _run(before, at=CREATED[0])
    run = _run(now, at=CREATED[1])
    document = render_html(
        compare(run, reference),
        run,
        reference,
        locale="en",
        declared=None,
        exit_code=exit_code,
    )
    return html.unescape(document)


def _row(page: str, case: str) -> str:
    """The row of `case` under *What got worse*, as text."""
    start = page.index("<summary>What got worse")
    end = page.index("</details>", start)
    found = re.search(
        rf'<tr><td><code class="case">{case}</code></td>.*?</tr>', page[start:end]
    )
    assert found is not None, f"no row of {case} under What got worse"
    return re.sub(r"<[^>]+>", " ", found.group(0))


def _uncertain(page: str) -> str:
    start = page.index('<details open class="uncertain">')
    return page[start : page.index("</details>", start)]


def _entry(page: str, case: str) -> str:
    found = re.search(rf"<li>{case} · llm_rubric: (.*?)</li>", _uncertain(page))
    assert found is not None, f"no uncertain entry for {case}"
    return found.group(1)


ALSO_UNCERTAIN = phrase("en", "detail.also_uncertain", section="Uncertain verdicts")
ALSO_WORSE = phrase("en", "uncertain.also_worse", section="What got worse")
MOVES_NOTHING = phrase("en", "uncertain.moves_nothing")


def test_without_the_code_the_page_says_no_exit_line() -> None:
    """A library caller that passes no code gets no line and no word of what
    decides it: the default says nothing it was not told."""
    page = _page({"moves": 1.0}, {"moves": 0.6}, exit_code=None)
    assert 'class="exit"' not in page
    assert "What decides it" not in page
    assert "Exit code" not in page


def test_the_rows_that_got_worse_say_whether_the_check_passes_or_fails_now() -> None:
    """1.0 to 0.7 against 0.7 still passes; 1.0 to 0.5 fails. Said after the
    sentence `compare` prints, which is unchanged."""
    page = _page({"holds": 1.0, "falls": 1.0}, {"holds": 0.7, "falls": 0.5})
    assert "Score fell from 1.000000 to 0.700000. It passes now." in _row(page, "holds")
    assert "It fails now." in _row(page, "falls")
    assert "It passes now." not in _row(page, "falls")


def test_a_check_under_both_sections_is_referred_from_each_to_the_other() -> None:
    """`both` fell to 0.7, near its threshold: worse and uncertain, and each
    entry names the other. `worse` fell far below it and is not uncertain;
    `near` stayed at 0.72 and did not get worse. Neither refers anywhere."""
    page = _page(
        {"both": 1.0, "worse": 1.0, "near": 0.72},
        {"both": 0.7, "worse": 0.3, "near": 0.72},
    )
    assert ALSO_UNCERTAIN in _row(page, "both")
    assert ALSO_WORSE in _entry(page, "both")

    assert ALSO_UNCERTAIN not in _row(page, "worse")
    assert "worse" not in [
        found.group(1) for found in re.finditer(r"<li>(\w+) · ", _uncertain(page))
    ]
    assert ALSO_WORSE not in _entry(page, "near")


def test_the_uncertain_section_opens_saying_it_moves_no_exit_code() -> None:
    """On the comparison page and on the run read alone, which otherwise does
    not change: it refers to no other section."""
    page = _page({"near": 0.72}, {"near": 0.72})
    assert f"<p>{MOVES_NOTHING}</p>" in _uncertain(page)

    alone = html.unescape(
        render_run_html(_run({"near": 0.72}, at=CREATED[1]), locale="en")
    )
    assert f"<p>{MOVES_NOTHING}</p>" in _uncertain(alone)
    assert "What got worse" not in _uncertain(alone)


def test_the_uncertain_section_is_still_absent_when_nothing_is_uncertain() -> None:
    page = _page({"firm": 1.0}, {"firm": 1.0}, exit_code=0)
    assert 'class="uncertain"' not in page
    assert MOVES_NOTHING not in page
