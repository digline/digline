"""No reading says *Nothing got worse* when a judged check went from pass to
fail, whatever kind of case it is on. (P-1929)

A check on a reviewed answer or a calibration case measures the judge and is
counted apart from the system's checks (ADR 0059 §1, ADR 0024 §4.4): it is in
no `counts`, its gate is the person's verdict, and the code it moves is
right. But the headline chose its sentence from the system's count alone, so a
suite of reviewed answers whose judge turned against twenty of them exited 1
and said *Nothing got worse compared with the reference*.

Driven from the command line, on a suite file, with a local judge that a file
turns; no model is called.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from tests._helpers import cli

from digline.core import compare
from digline.report.pages import compare_page
from digline.store import FileResultStore

REVIEWED = """
from pathlib import Path

from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, ReviewedAnswer, Suite

FLIP = Path(__file__).with_name("flip.txt")


def judge(prompt):
    if "bad-answer." in prompt:
        return JudgeReply(score=0.0, reason="agrees with the person's no")
    if FLIP.exists():
        for n in range(TURNED):
            if f"answer-{n:02d}." in prompt:
                return JudgeReply(score=0.0, reason="changed its mind")
    return JudgeReply(score=1.0, reason="fine")


def target(case):
    return Response(output="Fourteen days.", input="How long?")


suite = Suite(
    tenant="acme",
    environment="dev",
    name="reviewed",
    assertions=[
        LlmRubric(
            rubric="polite?", judge=judge, threshold=0.5, tolerance=0.05, name="tone"
        )
    ],
    cases=SUBJECT + [
        Case(
            id=f"r{n:02d}",
            reviewed_answer=ReviewedAnswer(
                output=f"answer-{n:02d}.", check="tone", good=True, input="q"
            ),
        )
        for n in range(30)
    ]
    # A person's no, which the judge fails in both runs: it agrees with the
    # person, and failing twice is not going from pass to fail.
    + [
        Case(
            id="no",
            reviewed_answer=ReviewedAnswer(
                output="bad-answer.", check="tone", good=False, input="q"
            ),
        )
    ],
    samples=3,
    min_agreement="2/3",
)
"""

NOTHING = "Nothing got worse compared with the reference."
ALONE = (
    "20 checks that measure the judge went from pass to fail compared with the "
    "reference; no check of the system was compared."
)
BESIDE = (
    "No check of the system got worse compared with the reference, but 20 "
    "checks that measure the judge went from pass to fail."
)


def turned(root: Path, *, subject: bool, turned: int = 20, flip: bool = True) -> None:
    """Run, promote, turn the judge against `turned` answers, run again."""
    cases = '[Case(id=f"s{n}") for n in range(5)]' if subject else "[]"
    (root / "suite.py").write_text(
        REVIEWED.replace("SUBJECT", cases).replace("TURNED", str(turned)),
        encoding="utf-8",
    )
    first = cli(root, "run", "--suite", "suite.py")
    assert first.returncode == 0, first.stderr
    promoted = cli(
        root, "promote", "--suite", "suite.py", "--run", "latest", "--replacing", "none"
    )
    assert promoted.returncode == 0, promoted.stderr
    if flip:
        (root / "flip.txt").write_text("", encoding="utf-8")
    second = cli(root, "run", "--suite", "suite.py")
    assert second.returncode == 0, second.stderr


def said(root: Path, *extra: str) -> tuple[int, str]:
    done = cli(root, "compare", "--suite", "suite.py", "--run", "latest", *extra)
    return done.returncode, done.stdout


def test_a_suite_of_reviewed_answers_alone_does_not_say_nothing_got_worse(
    tmp_path: Path,
) -> None:
    turned(tmp_path, subject=False)
    code, text = said(tmp_path)
    assert code == 1
    assert NOTHING not in text
    assert ALONE in text
    code, shown = said(tmp_path, "--json")
    document = json.loads(shown)
    assert code == 1
    assert document["reviewed_failed_yes"] == 20
    assert NOTHING not in document["sentence"]
    assert ALONE in document["sentence"]


def test_the_report_and_explain_say_the_same(tmp_path: Path) -> None:
    turned(tmp_path, subject=False)
    out = tmp_path / "report.html"
    done = cli(
        tmp_path,
        "report",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--locale",
        "en",
        "--out",
        str(out),
    )
    assert done.returncode == 1, done.stderr
    html = out.read_text(encoding="utf-8")
    assert NOTHING not in html
    assert ALONE in html
    # The answer above the sentence says the same: not *No* in the fine style.
    assert '<section class="answer worse">' in html
    assert '<p class="verdict">Did it get worse? Yes</p>' in html
    explained = cli(tmp_path, "explain", "--suite", "suite.py", "--run", "latest")
    assert explained.returncode == 1, explained.stderr
    assert NOTHING not in explained.stdout
    read = cli(tmp_path, "explain", "--suite", "suite.py", "--run", "latest", "--json")
    assert json.loads(read.stdout)["exit_one_causes"] == ["reviewed_failed_yes"]


def test_the_views_comparison_page_says_the_same(tmp_path: Path) -> None:
    turned(tmp_path, subject=False)
    store = FileResultStore(tmp_path)
    refs = store.list_runs("acme", "reviewed")
    run = store.read_run(max(refs, key=lambda ref: ref.key))
    baseline = store.read_baseline("acme", "reviewed")
    assert baseline is not None
    assert compare(run, baseline).counts.get("regressed", 0) == 0
    page = compare_page(
        run, baseline, locale="en", suite="reviewed", declared=None, register=()
    )
    assert NOTHING not in page
    assert ALONE in page


def test_beside_unchanged_checks_of_the_system_it_says_both(tmp_path: Path) -> None:
    turned(tmp_path, subject=True)
    code, text = said(tmp_path)
    assert code == 1
    assert NOTHING not in text
    assert BESIDE in text


def test_one_is_said_in_the_singular(tmp_path: Path) -> None:
    turned(tmp_path, subject=False, turned=1)
    _, text = said(tmp_path)
    assert (
        "1 check that measures the judge went from pass to fail compared with the "
        "reference; no check of the system was compared." in text
    )


@pytest.mark.parametrize("subject", [False, True])
def test_where_nothing_turned_nothing_got_worse_is_still_said(
    tmp_path: Path, subject: bool
) -> None:
    """The control: the same suites, the judge unchanged, and the sentence is
    the one it always was, because it is true."""
    turned(tmp_path, subject=subject, flip=False)
    code, text = said(tmp_path)
    assert code == 0
    assert NOTHING in text
    assert "measure the judge" not in text
    out = tmp_path / "report.html"
    cli(
        tmp_path,
        "report",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--locale",
        "en",
        "--out",
        str(out),
    )
    html = out.read_text(encoding="utf-8")
    assert '<section class="answer fine">' in html
    assert '<p class="verdict">Did it get worse? No</p>' in html


def test_in_italian_too(tmp_path: Path) -> None:
    turned(tmp_path, subject=False)
    _, text = said(tmp_path, "--locale", "it")
    assert "Nulla è peggiorato" not in text
    assert (
        "20 controlli che misurano il giudice sono passati da superato a fallito "
        "rispetto al riferimento; nessun controllo del sistema è stato confrontato."
        in text
    )


#: The reproduction as it was measured on 1.9.0: twenty answers a person said
#: yes to and ten they said no to, two samples, and a judge that an environment
#: variable breaks against the yeses.
MEASURED = """
import os

from digline.core import JudgeReply, LlmRubric
from digline.run import Case, ReviewedAnswer, Suite

BAD = ["rude reply"]


def judge(prompt):
    bad = BAD + (["polite reply"] if os.environ.get("BREAK_JUDGE") else [])
    return JudgeReply(
        score=0.0 if any(phrase in prompt for phrase in bad) else 1.0, reason="list"
    )


suite = Suite(
    tenant="repro",
    environment="local",
    name="reviewed",
    assertions=[
        LlmRubric(rubric="polite?", judge=judge, threshold=0.5, tolerance=0.05)
    ],
    cases=[
        Case(
            id=f"yes-{n:02d}",
            reviewed_answer=ReviewedAnswer(
                output="polite reply", check="llm_rubric", good=True, input="q"
            ),
        )
        for n in range(20)
    ]
    + [
        Case(
            id=f"no-{n:02d}",
            reviewed_answer=ReviewedAnswer(
                output="rude reply", check="llm_rubric", good=False, input="q"
            ),
        )
        for n in range(10)
    ],
    samples=2,
    min_agreement="2/2",
)
"""


def test_the_sentence_the_keys_and_the_code_say_one_thing(tmp_path: Path) -> None:
    """What each says, and why they agree. The code is 1, because the judge
    contradicted a person. `worse` and `counts` are the system's and stay at
    nothing, because a reviewed answer's row is flagged `reviewed` and counted
    in no outcome (ADR 0059 §1); its twenty rows read `regressed`, each
    flagged. And the sentence says the twenty, never *nothing got worse*."""
    (tmp_path / "suite.py").write_text(MEASURED, encoding="utf-8")
    assert cli(tmp_path, "run", "--suite", "suite.py").returncode == 0
    promoted = cli(
        tmp_path,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--replacing",
        "none",
    )
    assert promoted.returncode == 0, promoted.stderr
    broken = subprocess.run(
        [sys.executable, "-m", "digline.cli", "run", "--suite", "suite.py"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "BREAK_JUDGE": "1"},
    )
    assert broken.returncode == 0
    assert "the judge contradicted a person on 20 reviewed answers." in broken.stderr
    done = cli(
        tmp_path,
        "compare",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--json",
        "full",
    )
    assert done.returncode == 1
    document = json.loads(done.stdout)
    assert document["exit_code"] == 1
    assert document["reviewed_failed_yes"] == 20
    assert document["worse"] is False
    assert all(count == 0 for count in document["counts"].values())
    regressed = [d for d in document["deltas"] if d["outcome"] == "regressed"]
    assert len(regressed) == 20
    assert all(d["reviewed"] for d in regressed)
    assert NOTHING not in document["sentence"]
    assert ALONE in document["sentence"]
