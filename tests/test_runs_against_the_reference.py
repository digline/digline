"""The run list says each run against the reference.

With a suite that declares no aggregate, a run that got worse and the
baseline used to read the same on `digline view`'s list: a date, a key, a
commit, a count. A column now says what `digline compare` would answer for
each run, by the reading `compare`, `where` and the comparison page make:
`exits 1 · 1 got worse`, `exits 0`, `exits 2`, with `compare`'s sentence as
the cell's title. The baseline's own row says `reference`; a partial
measurement says `—` with the sentence of its mark; a re-judge says the code
`compare` gives it. A comparison that is refused stops at its row, and the
list stays. (ADR 0066 §1, as noted 2026-12-12)

Computed at each opening and written nowhere: the store holds the same files
before and after the page is drawn.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import replace
from pathlib import Path

import pytest
from tests._helpers import cli
from tests.test_page_says_its_exit_code import SUITE_PY
from tests.test_projection import Table
from tests.test_view_run import get, view

from digline.core import Reviewed, key_of
from digline.core.projection import project_served
from digline.core.run import run_from_dict, run_to_dict
from digline.report.text import phrase

RUNS = Path(".digline/acme/runs/support")

#: The suite of the page's own test, recording its answers: a re-judge reads
#: them.
RECORDING = SUITE_PY.replace(
    '    cases=[Case(id="moves"), Case(id="stays")],\n',
    '    cases=[Case(id="moves"), Case(id="stays")],\n    record_responses=True,\n',
)
assert RECORDING != SUITE_PY


def _scores(root: Path, moves: float | str) -> None:
    (root / "scores.json").write_text(
        json.dumps({"moves": moves, "stays": 1.0}), encoding="utf-8"
    )


def _run(root: Path, *extra: str) -> str:
    done = cli(root, "run", "--suite", "suite_qa.py", "--keep-errors", *extra)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def _compare(root: Path, key: str) -> tuple[int, str]:
    """`compare`'s exit code for `key`, and the first line it prints."""
    done = cli(root, "compare", "--suite", "suite_qa.py", "--run", key)
    return done.returncode, done.stdout.splitlines()[0]


class Listed:
    def __init__(self, root: Path, keys: dict[str, str], page: str) -> None:
        self.root = root
        self.keys = keys
        self.page = page

    def cell(self, name: str) -> tuple[str, str]:
        """The text and the title of the cell *Against the reference* on the
        row of the run called `name`."""
        heads = re.findall(r"<th[^>]*>(.*?)</th>", self.page)
        column = heads.index("Against the reference")
        key = f'<code class="key">{self.keys[name]}</code>'
        row = re.search(
            rf"<tr[^>]*>(?:(?!</tr>).)*{key}.*?</tr>", self.page, flags=re.S
        )
        assert row is not None, f"no row for {name}"
        cells = re.findall(r"<td([^>]*)>(.*?)</td>", row.group(0), flags=re.S)
        attributes, text = cells[column]
        title = re.search(r'title="([^"]*)"', attributes)
        return (
            html.unescape(re.sub(r"<[^>]+>", "", text)),
            html.unescape(title.group(1)) if title else "",
        )


@pytest.fixture(scope="module")
def listed(tmp_path_factory: pytest.TempPathFactory) -> Listed:
    """A reference at 1.0, then: a run that got worse, one that could not be
    judged, a partial measurement, a re-judge of the run that got worse made
    after the judge recovered, and a projected copy of the worse run, which
    `compare` refuses to hold against a reference in clear."""
    root = tmp_path_factory.mktemp("listed")
    (root / ".git").mkdir()
    (root / "suite_qa.py").write_text(RECORDING, encoding="utf-8")
    keys: dict[str, str] = {}

    _scores(root, 1.0)
    keys["reference"] = _run(root)
    promoted = cli(
        root,
        "promote",
        "--suite",
        "suite_qa.py",
        "--run",
        keys["reference"],
        "--replacing",
        "none",
    )
    assert promoted.returncode == 0, promoted.stderr

    _scores(root, 0.6)
    keys["worse"] = _run(root)
    _scores(root, "error")
    keys["unjudged"] = _run(root)
    _scores(root, 0.6)
    keys["partial"] = _run(root, "--case", "moves")

    _scores(root, 1.0)
    rejudged = cli(root, "rejudge", "--suite", "suite_qa.py", "--run", keys["worse"])
    assert rejudged.returncode in (0, 1), rejudged.stderr
    keys["rejudge"] = rejudged.stdout.strip().splitlines()[-1]

    # The worse run, projected and filed under a moment of its own.
    stored = root / RUNS / f"{keys['worse']}.json"
    worse = run_from_dict(json.loads(stored.read_text(encoding="utf-8")))
    projected = replace(
        project_served(worse, Table()), created_at="2030-01-01T00:00:00+00:00"
    )
    keys["projected"] = key_of(projected.created_at, projected.config_hash)
    (root / RUNS / f"{keys['projected']}.json").write_text(
        json.dumps(run_to_dict(projected), indent=2, sort_keys=True),
        encoding="utf-8",
    )

    # The reference's own answers, one of them an answer a person said no to
    # and the judge passes: no check got worse, and the code is 1.
    stored = root / RUNS / f"{keys['reference']}.json"
    green = run_from_dict(json.loads(stored.read_text(encoding="utf-8")))
    contradicts = replace(
        green,
        created_at="2030-01-02T00:00:00+00:00",
        results=tuple(
            replace(
                case,
                reviewed=Reviewed(
                    check=case.verdicts[0].score.name,
                    assertion_id=case.verdicts[0].assertion_id,
                    good=False,
                ),
            )
            if case.case_id == "stays"
            else case
            for case in green.results
        ),
    )
    keys["contradicts"] = key_of(contradicts.created_at, contradicts.config_hash)
    (root / RUNS / f"{keys['contradicts']}.json").write_text(
        json.dumps(run_to_dict(contradicts), indent=2, sort_keys=True),
        encoding="utf-8",
    )

    before = sorted(p.name for p in (root / ".digline").rglob("*") if p.is_file())
    with view(root) as served:
        status, page = get(served, "/?locale=en")
    assert status == 200, page
    after = sorted(p.name for p in (root / ".digline").rglob("*") if p.is_file())
    assert after == before, "drawing the list wrote to the store"
    return Listed(root, keys, page)


def test_the_run_that_got_worse_says_exit_1_and_how_many(listed: Listed) -> None:
    code, first = _compare(listed.root, listed.keys["worse"])
    assert code == 1
    assert listed.cell("worse") == ("exits 1 · 1 got worse", first)


def test_a_one_that_no_check_got_worse_for_says_its_reason(listed: Listed) -> None:
    """(ADR 0012 §2, as amended 2026-12-17)"""
    code, first = _compare(listed.root, listed.keys["contradicts"])
    assert code == 1
    assert listed.cell("contradicts") == (
        "exits 1 · the judge contradicted a person",
        first,
    )


def test_a_run_that_could_not_be_judged_says_exit_2_with_the_reason(
    listed: Listed,
) -> None:
    code, first = _compare(listed.root, listed.keys["unjudged"])
    assert code == 2
    assert listed.cell("unjudged") == ("exits 2", first)


def test_the_baseline_row_says_reference(listed: Listed) -> None:
    assert listed.cell("reference") == ("reference", "")


def test_a_partial_measurement_says_a_dash_with_its_marks_sentence(
    listed: Listed,
) -> None:
    text, title = listed.cell("partial")
    assert text == "—"
    assert title == phrase("en", "view.mark.partial", samples=1)


def test_a_rejudge_says_the_code_compare_gives_it(listed: Listed) -> None:
    """Re-judged once the judge recovered, the answers that got worse pass
    again: `compare` exits 0 on it, and so does its cell."""
    code, first = _compare(listed.root, listed.keys["rejudge"])
    assert code == 0
    text, title = listed.cell("rejudge")
    assert text == f"exits {code}"
    assert title == first


def test_a_refused_comparison_stops_at_its_row_and_the_list_stays(
    listed: Listed,
) -> None:
    """The projected copy cannot be held against a reference in clear: its
    row says so, with `compare`'s refusal, and every other row is drawn."""
    text, title = listed.cell("projected")
    assert text == "not comparable"
    assert title.startswith("cannot compare a projected document with one that is not")
    for name in ("reference", "worse", "unjudged", "partial", "rejudge"):
        assert listed.cell(name)[0], name
