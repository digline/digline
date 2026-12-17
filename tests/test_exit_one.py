"""An exit 1 never appears without its reason in the same place. (ADR 0012 §2,
as amended 2026-12-17)

The reason was worked out by each reading for itself, most of them from `worse`
alone, and twice one said nothing got worse beside a 1. `causes_of_one` is the
one answer now, and `exit_code` reads it. So the property here is over every
combination of the three causes: the list is empty exactly where the code is
not 1, and every reading that shows a 1 names every cause that holds.
"""

from __future__ import annotations

import itertools
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
from tests._tags import archived_source

from digline.cli import recorder_pages
from digline.core import (
    CaseResult,
    Reviewed,
    Run,
    Score,
    Verdict,
    causes_of_one,
    causes_of_one_alone,
    compare,
    key_of,
)
from digline.host.register import entry_for
from digline.host.state import suite_state
from digline.host.where import compared, where
from digline.report import headline, identity_log, render_html
from digline.report.log import log_text
from digline.report.pages import Against, runs_page
from digline.report.render import exit_one_why
from digline.report.text import LOCALES, Locale
from digline.run import Case, Response, Suite
from digline.store import FileResultStore
from digline.wire import compare_json, exit_code, log_json, run_exit_code
from digline.wire.where import Where, where_json, where_replay, where_said, where_title

BEFORE = "2026-01-01T00:00:00+00:00"
NOW = "2026-01-02T00:00:00+00:00"
LATER = "2026-01-03T00:00:00+00:00"
HASH = "0" * 16

COMBINATIONS = list(itertools.product((False, True), repeat=3))
locales = pytest.mark.parametrize("locale", sorted(LOCALES))
combinations = pytest.mark.parametrize(("worse", "canary", "judge"), COMBINATIONS)


def verdict(score: float) -> Verdict:
    return Verdict(
        score=Score(name="tone", score=score),
        threshold=0.7,
        status="pass" if score >= 0.7 else "fail",
        reason="judged",
        assertion_id="tone-1",
    )


def side(
    created: str,
    *,
    worse: bool = False,
    canary: bool = False,
    judge: bool = False,
    good: bool = True,
) -> Run:
    """One subject case, one canary and one reviewed answer. The canary that
    moves goes up, which is the movement that is not a worsening; the reference
    has it low."""
    return Run(
        tenant="acme",
        environment="dev",
        suite="qa",
        config_hash=HASH,
        created_at=created,
        results=(
            CaseResult("one", (verdict(0.3 if worse else 0.9),)),
            CaseResult("probe", (verdict(0.95 if canary else 0.75),), canary=True),
            CaseResult(
                "said",
                (verdict(0.3 if judge else 0.9),),
                reviewed=Reviewed(check="tone", assertion_id="tone-1", good=good),
            ),
        ),
    )


#: What each cause reads as, in the words no other cause's sentence uses.
SAID: dict[Locale, dict[str, str]] = {
    "en": {
        "worse": "a check got worse",
        "canary": "a canary moved, so the measure is not reliable",
        "judge": "the judge contradicted a person",
    },
    "it": {
        "worse": "un controllo è peggiorato",
        "canary": "una sentinella si è mossa, quindi la misura non è affidabile",
        "judge": "il giudice ha contraddetto una persona",
    },
}
PROSE: dict[Locale, dict[str, str]] = {
    "en": {
        "worse": "1 check got worse",
        "canary": "this measure is not reliable",
        "judge": "The judge contradicted a person",
    },
    "it": {
        "worse": "1 controllo è peggiorato",
        "canary": "questa misura non è affidabile",
        "judge": "Il giudice ha contraddetto una persona",
    },
}


def holding(worse: bool, canary: bool, judge: bool) -> set[str]:
    named = {"worse": worse, "canary": canary, "judge": judge}
    return {cause for cause, holds in named.items() if holds}


def named_in(text: str, words: dict[str, str]) -> set[str]:
    return {cause for cause, word in words.items() if word in text}


def answer_of(html: str) -> str:
    found = re.search(r'<section class="answer.*?</section>', html, re.DOTALL)
    assert found is not None
    return found.group(0)


# --------------------------------------------------------------------------- #
# The list, and the code read from it
# --------------------------------------------------------------------------- #


@combinations
def test_the_code_is_one_exactly_where_the_list_is_not_empty(
    worse: bool, canary: bool, judge: bool
) -> None:
    before = side(BEFORE)
    run = side(NOW, worse=worse, canary=canary, judge=judge)
    head = headline(compare(run, before), run, before, locale="en", declared=None)
    causes = causes_of_one(head)
    assert (exit_code(head) == 1) is bool(causes) is bool(worse or canary or judge)
    assert set(causes) == (
        ({"worse"} if worse else set())
        | ({"canary_moved"} if canary else set())
        | ({"reviewed_failed_yes"} if judge else set())
    )
    alone = causes_of_one_alone(run)
    assert (run_exit_code(run, declared=None) == 1) is bool(alone) is judge


def test_the_other_direction_of_a_contradiction_is_named_too() -> None:
    """The judge passes an answer the person said no to."""
    before, run = side(BEFORE, judge=True, good=False), side(NOW, good=False)
    head = headline(compare(run, before), run, before, locale="en", declared=None)
    assert exit_code(head) == 1
    assert causes_of_one(head) == ("reviewed_passed_no",)
    assert causes_of_one_alone(run) == ("reviewed_passed_no",)


# --------------------------------------------------------------------------- #
# Every reading that shows the code
# --------------------------------------------------------------------------- #


@locales
@combinations
def test_the_sentence_and_the_reports_answer_name_every_cause(
    worse: bool, canary: bool, judge: bool, locale: Locale
) -> None:
    before = side(BEFORE)
    run = side(NOW, worse=worse, canary=canary, judge=judge)
    comparison = compare(run, before)
    head = headline(comparison, run, before, locale=locale, declared=None)
    assert named_in(head.sentence, PROSE[locale]) == holding(worse, canary, judge)
    code = exit_code(head)
    html = render_html(
        comparison, run, before, locale=locale, declared=None, exit_code=code
    )
    box = answer_of(html)
    assert named_in(box, PROSE[locale]) == holding(worse, canary, judge)
    # Never the fine one beside a 1, and always beside a 0.
    assert ('class="answer fine"' in box) is (code == 0)
    # Without its sentence the box still says what is not a check got worse.
    beside = box.replace(head.sentence, "")
    assert holding(False, canary, judge) <= named_in(beside, PROSE[locale])


@locales
@combinations
def test_the_run_list_where_and_the_register_name_every_cause(
    worse: bool, canary: bool, judge: bool, locale: Locale
) -> None:
    before = side(BEFORE)
    run = side(NOW, worse=worse, canary=canary, judge=judge)
    causes = holding(worse, canary, judge)
    reading = compared(run, before, None, locale=locale)

    key = key_of(NOW, HASH)
    page = runs_page(
        [(key, run), (key_of(BEFORE, HASH), before)],
        baseline_key=key_of(BEFORE, HASH),
        config_hash=HASH,
        locale=locale,
        suite="qa",
        allow_promote=False,
        refused={},
        partial=frozenset(),
        launch=None,
        against={
            key: Against(
                reading.exit_code, reading.regressed, reading.sentence, reading.causes
            )
        },
    )
    (cell,) = re.findall(r"<td[^>]*>([^<]*(?:exits|esce con)[^<]*)</td>", page)
    # Beside a count of what got worse, the count is that cause's word.
    in_cell = {**SAID[locale], "worse": {"en": "1 got", "it": "peggiorati: 1"}[locale]}
    assert named_in(cell, in_cell) == causes

    store_entry = entry_for(
        run,
        key,
        before,
        key_of(BEFORE, HASH),
        disposition="accepted",
        recorded_at=LATER,
        digline_version="1.9.0",
        declared=None,
    )
    log = identity_log([(key, run)], tenant="acme", suite="qa", register=[store_entry])
    assert named_in("\n".join(log_text(log, locale=locale)), SAID[locale]) == causes
    document = json.loads(json.dumps(log_json(log)))
    (line,) = document["register"]
    assert bool(line["exit_one_causes"]) is (line["exit_code"] == 1) is bool(causes)

    beaten = Where(
        "worse_than_reference",
        "acme",
        count=reading.regressed,
        suite="qa",
        exit_code=0,
        compared_exit_code=reading.exit_code,
        compared_causes=reading.causes,
    )
    if causes:
        said = where_said(beaten, suite_named=True, locale=locale)
        assert named_in(said, SAID[locale]) == causes
    # *Worse than the reference* is the title only where a check got worse.
    assert where_title(beaten).endswith(".none.title") is not worse
    replayed = Where(
        "nothing_to_do",
        "acme",
        suite="qa",
        replayed_from="k",
        measured=("k", reading.exit_code, True),
        measured_causes=reading.causes,
    )
    assert named_in(" ".join(where_replay(replayed, locale)), SAID[locale]) == causes


@combinations
def test_every_document_that_carries_a_one_carries_its_causes(
    worse: bool, canary: bool, judge: bool
) -> None:
    before = side(BEFORE)
    run = side(NOW, worse=worse, canary=canary, judge=judge)
    comparison = compare(run, before)
    head = headline(comparison, run, before, locale="en", declared=None)
    for full in (False, True):
        shown = compare_json(comparison, head, baseline=before, full=full)
        assert shown["exit_one_causes"] == list(causes_of_one(head))
        assert (shown["exit_code"] == 1) is bool(shown["exit_one_causes"])


def stored(root: Path, run: Run) -> FileResultStore:
    store = FileResultStore(root)
    ref = store.write_run(side(BEFORE))
    store.promote_baseline(
        ref, HASH, expected_baseline=None, declared=None, promoted_at=BEFORE
    )
    store.write_run(run)
    return store


@combinations
def test_where_and_explain_read_the_causes_off_the_store(
    worse: bool, canary: bool, judge: bool, tmp_path: Path
) -> None:
    run = side(NOW, worse=worse, canary=canary, judge=judge)
    stored(tmp_path, run)
    causes = holding(worse, canary, judge)
    found = where(tmp_path, "acme", suite=None, module=None)
    assert found.state == "suites_ran"
    (listed,) = found.suites
    assert (listed.compared_exit_code == 1) is bool(listed.compared_causes)
    assert (listed.exit_code == 1) is bool(listed.causes) is judge
    said = where_said(found, suite_named=False, locale="en")
    assert named_in(said, SAID["en"]) == causes
    document = where_json(found, suite_arg=None, root=[])
    (item,) = document["suites"]  # type: ignore[misc]
    assert item["run_exit_one_causes"] == list(listed.causes)
    assert item["compared_exit_one_causes"] == list(listed.compared_causes)


def declared() -> Suite:
    from digline.core import Contains

    return Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains("x", name="tone")],
        cases=[Case(id="one")],
    )


def target(case: Case) -> Response:
    return Response(output="x")


@locales
def test_the_suites_state_says_why_its_newest_run_exits_one(
    tmp_path: Path, locale: Locale
) -> None:
    stored(tmp_path, side(NOW, judge=True))
    found = suite_state(tmp_path, declared(), None)
    assert found.newest is not None
    assert found.newest[1] == 1
    page = recorder_pages.state_page(
        found, suite="qa", suite_arg="suite.py", root=[], locale=locale
    )
    assert f"1 ({SAID[locale]['judge']})" in page


# --------------------------------------------------------------------------- #
# What each cause says, and what it does not
# --------------------------------------------------------------------------- #


def box_of(run: Run, before: Run) -> str:
    comparison = compare(run, before)
    head = headline(comparison, run, before, locale="en", declared=None)
    return answer_of(
        render_html(
            comparison,
            run,
            before,
            locale="en",
            declared=None,
            exit_code=exit_code(head),
        )
    )


def test_a_canary_alone_leaves_the_answer_at_no_and_not_fine() -> None:
    """ADR 0016 §5 does not change: the canary is not a worsening, and the
    answer says *No* beside the reason it exits 1."""
    box = box_of(side(NOW, canary=True), side(BEFORE))
    assert "Did it get worse? No" in box
    assert '<section class="answer">' in box
    assert "It does not say the system got worse." in box
    assert "counted among the checks that got worse" not in box


def test_a_canary_that_dropped_is_said_to_be_in_the_count() -> None:
    """A canary's deltas are counted (ADR 0016 §2), so one that dropped makes
    the answer *Yes*, and the reason says where the count comes from."""
    box = box_of(side(NOW), side(BEFORE, canary=True))
    assert "Did it get worse? Yes" in box
    assert "counted among the checks that got worse" in box


def test_the_tally_is_the_systems_and_the_judge_has_its_own() -> None:
    quiet = box_of(side(NOW, worse=True), side(BEFORE))
    assert "The checks of the system, canaries included:" in quiet
    assert "tally judge" not in quiet
    assert "counted apart" not in quiet
    loud = box_of(side(NOW, judge=True), side(BEFORE))
    assert "got worse <b>0</b>" in loud
    assert "where it contradicted a person <b>1</b>" in loud


def test_a_judge_that_comes_to_agree_did_not_get_worse() -> None:
    """The person said no, the judge passed it in the reference and fails it
    now: from pass to fail, and right. No 1, no *Yes*, and no sentence that
    says a check which measures the judge turned."""
    before, run = side(BEFORE, good=False), side(NOW, judge=True, good=False)
    head = headline(compare(run, before), run, before, locale="en", declared=None)
    assert exit_code(head) == 0
    assert "from pass to fail" not in head.sentence
    box = box_of(run, before)
    assert "Did it get worse? No" in box
    assert 'class="answer fine"' in box


# --------------------------------------------------------------------------- #
# The register: additive under format 1
# --------------------------------------------------------------------------- #


def recorded(root: Path) -> Path:
    run = side(NOW, judge=True)
    entry = entry_for(
        run,
        key_of(NOW, HASH),
        side(BEFORE),
        key_of(BEFORE, HASH),
        disposition="rejected",
        recorded_at=LATER,
        digline_version="1.9.0",
        declared=None,
    )
    FileResultStore(root).append_register("acme", "qa", entry)
    return root / ".digline" / "acme" / "register" / "qa.jsonl"


def test_a_register_line_carries_every_cause_of_its_one(tmp_path: Path) -> None:
    line = json.loads(recorded(tmp_path).read_text(encoding="utf-8"))
    assert line["register_version"] == 1
    assert line["exit_code"] == 1
    assert (line["outcome"]["worse"], line["outcome"]["canary_moved"]) == (False, False)
    assert line["outcome"]["reviewed_failed_yes"] == 1
    assert line["outcome"]["reviewed_passed_no"] == 0
    (entry,) = FileResultStore(tmp_path).read_register("acme", "qa").entries
    assert causes_of_one(entry.outcome) == ("reviewed_failed_yes",)


def test_a_line_from_before_says_its_reason_was_not_recorded(tmp_path: Path) -> None:
    """Absent is not declared, never 0: the 1 is kept and the reason is said
    to be missing, not guessed."""
    path = recorded(tmp_path)
    line = json.loads(path.read_text(encoding="utf-8"))
    del line["outcome"]["reviewed_failed_yes"]
    del line["outcome"]["reviewed_passed_no"]
    path.write_text(json.dumps(line) + "\n", encoding="utf-8")
    (entry,) = FileResultStore(tmp_path).read_register("acme", "qa").entries
    assert entry.outcome.reviewed_failed_yes is None
    log = identity_log([], tenant="acme", suite="qa", register=[entry])
    assert exit_one_why(None, "en") in "\n".join(log_text(log, locale="en"))
    (shown,) = log_json(log)["register"]  # type: ignore[misc]
    assert shown["exit_one_causes"] is None


@pytest.mark.parametrize("tag", ["v1.7.1", "v1.9.0"])
def test_an_old_reader_reads_a_register_line_that_names_the_judge(
    tag: str, tmp_path: Path
) -> None:
    """Additive by the format's own rule: a reader that ignores the keys misses
    them and misreads nothing, so `register_version` stays 1 (ADR 0049 §4)."""
    source = archived_source(tag, tmp_path / "old")
    recorded(tmp_path)
    read = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            "import digline, sys; print(digline.__file__); "
            "from digline.store import FileResultStore as S; "
            "from pathlib import Path; "
            "(e,) = S(Path(sys.argv[1])).read_register('acme', 'qa').entries; "
            "print(e.disposition, e.exit_code, e.outcome.worse, "
            "e.outcome.canary_moved, e.outcome.unchanged)",
            str(tmp_path),
        ],
        env={**os.environ, "PYTHONPATH": str(source)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert read.returncode == 0, read.stderr
    # Proof the old source is what ran, not this checkout's editable install.
    assert read.stdout.startswith(str(source)), read.stdout + read.stderr
    assert read.stdout.splitlines()[1] == "rejected 1 False False 2"
