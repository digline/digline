"""What `compare`, `explain` and `view` say of a re-judge, beside the
reference. (Ruled 2026-12-16, P-1919)

Two sentences were said of a run that declares `rejudged_from` and should not
be:

- *"The cases changed since the reference"*: a re-judge carries its source's
  answers (ADR 0015 §6), and under `--reviewed` its source's reviewed answers
  alone (ADR 0067 §1 (d)), so the cases it lacks are said where the source
  is read;
- *"make this run the reference … digline promote --run <this run>"*, on a
  check the comparison could not pair: `promote` refuses a re-judge (ADR
  0015 §7). The way back named instead is a run of the suite, made the
  reference.

Text only: the exit code is what it was, `2` here, which the ruling keeps
until the field that says a run is a round on the reviewed answers rides the
schema train (ADR 0085, noted 2026-12-16).

The runs are real: `run`, `promote`, the rubric edited, `rejudge --reviewed`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

import pytest

SUITE = """\
from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, ReviewedAnswer, Suite


def judge(prompt):
    return JudgeReply(score=1.0 if "judged right" in prompt else 0.0, reason="r")


def answer(case_id, output, good):
    return Case(
        id=case_id,
        reviewed_answer=ReviewedAnswer(
            output=output, check="llm_rubric", good=good, input="How long?"
        ),
    )


suite = Suite(
    tenant="acme",
    environment="dev",
    name="support",
    assertions=[LlmRubric(rubric="RUBRIC", judge=judge, threshold=0.7, tolerance=0.05)],
    cases=[
        Case(id="by-hand"),
        answer("yes-good", "Fourteen days. (judged right)", True),
        answer("no-bad", "A year.", False),
    ],
    samples=2,
    min_agreement="2/2",
)


def target(case):
    return Response(output="(judged right)", input="How long?")
"""

CASES_CHANGED = "The cases changed since the reference"
REJUDGED_STEP = "this run is a re-judge, which cannot be"


def promotes(key: str, text: str) -> bool:
    """Whether `text` names `promote` for the run `key`, in the form a
    document writes (`<suite>`) or the one a terminal could (`suite.py`). The
    page also names the run in `register`'s commands, which are not this."""
    return any(
        f"promote --suite {suite} --run {key}" in text
        for suite in ("<suite>", "suite.py")
    )


def digline(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env.pop("DIGLINE_RECORD", None)
    return subprocess.run(
        [sys.executable, "-m", "digline.cli", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


def write(root: Path, rubric: str) -> None:
    (root / "suite.py").write_text(SUITE.replace("RUBRIC", rubric), encoding="utf-8")


@pytest.fixture
def round_key(tmp_path: Path) -> tuple[Path, str]:
    """A reference, then the rubric edited and a round on the reviewed
    answers: the round's key. The edited rubric is a new identity, so the
    comparison cannot pair the checks, which is when the way back is said."""
    write(tmp_path, "strict")
    done = digline(tmp_path, "run", "--suite", "suite.py")
    assert done.returncode == 0, done.stderr
    source = done.stdout.strip().splitlines()[-1]
    promoted = digline(
        tmp_path,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        source,
        "--replacing",
        "none",
    )
    assert promoted.returncode == 0, promoted.stderr
    write(tmp_path, "strict, edited")
    again = digline(
        tmp_path, "rejudge", "--suite", "suite.py", "--run", source, "--reviewed"
    )
    assert again.returncode == 0, again.stderr
    return tmp_path, again.stdout.strip().splitlines()[-1]


def test_compare_says_neither_sentence_of_a_re_judge(
    round_key: tuple[Path, str],
) -> None:
    root, key = round_key
    as_json = digline(root, "compare", "--suite", "suite.py", "--run", key, "--json")
    # The code is what it was: nothing of the system was judged.
    assert as_json.returncode == 2, as_json.stderr
    document = json.loads(as_json.stdout)
    assert document["unpaired"] == 2
    sentence = document["sentence"]
    assert CASES_CHANGED not in sentence
    assert not promotes(key, sentence)
    assert REJUDGED_STEP in sentence
    # The count beside it is still read: it is a fact of the two documents.
    assert document["cases_removed"] == 1

    text = digline(root, "compare", "--suite", "suite.py", "--run", key)
    assert text.returncode == 2, text.stderr
    assert CASES_CHANGED not in text.stdout
    assert not promotes(key, text.stdout)


def test_explain_does_not_say_the_cases_changed_of_a_re_judge(
    round_key: tuple[Path, str],
) -> None:
    root, key = round_key
    explained = digline(root, "explain", "--suite", "suite.py", "--run", key)
    assert explained.returncode == 2, explained.stderr
    assert CASES_CHANGED not in explained.stdout
    assert not promotes(key, explained.stdout)


def test_view_s_comparison_page_says_the_same(round_key: tuple[Path, str]) -> None:
    root, key = round_key
    process = subprocess.Popen(
        [sys.executable, "-u", "-m", "digline.cli", "view", "--suite", "suite.py"]
        + ["--port", "0"],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout is not None
        line = process.stdout.readline()
        assert "http://" in line, line
        base = line.split()[3].split("?")[0]
        with urllib.request.urlopen(f"{base}compare?run={key}", timeout=10) as page:
            body = page.read().decode("utf-8")
    finally:
        process.terminate()
        process.wait(timeout=10)
    assert CASES_CHANGED not in body
    assert not promotes(key, body)
    assert REJUDGED_STEP in body


def test_a_measured_run_still_says_both(tmp_path: Path) -> None:
    """The control: a run the target measured, with the rubric edited and a
    case dropped from the suite, still says the cases changed and names
    itself as the reference to make."""
    write(tmp_path, "strict")
    done = digline(tmp_path, "run", "--suite", "suite.py")
    source = done.stdout.strip().splitlines()[-1]
    digline(
        tmp_path,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        source,
        "--replacing",
        "none",
    )
    (tmp_path / "suite.py").write_text(
        SUITE.replace("RUBRIC", "strict, edited").replace(
            '        Case(id="by-hand"),\n', ""
        ),
        encoding="utf-8",
    )
    measured = digline(tmp_path, "run", "--suite", "suite.py")
    assert measured.returncode == 0, measured.stderr
    key = measured.stdout.strip().splitlines()[-1]
    compared = digline(tmp_path, "compare", "--suite", "suite.py", "--run", key)
    assert CASES_CHANGED in compared.stdout
    assert promotes(key, compared.stdout)
    assert REJUDGED_STEP not in compared.stdout
