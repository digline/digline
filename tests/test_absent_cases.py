"""A case the suite declares and the run does not carry is named, and the
exit code does not move. (Ruled 2026-12-16, P-1915)

`compare` said *"Every case could be judged."* over a run that lacked a
declared case, which was false: that case was not judged. The code stays
what ADR 0049 §3 and ADR 0076 make it, `0` where nothing else moved, and
`promote` still refuses the run (ADR 0065 §2). What changes is that
`compare`, `explain` and `view`'s comparison page say how many and which,
and that `compare --json` and `explain --json` list them.

The run and the reference are a real `digline run` and `digline promote`;
the case is then added to the suite file, as a suite grows.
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
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="dev",
    name="grown",
    assertions=[Contains(needle="yes")],
    cases=[Case(id="first"), Case(id="second")CASES],
)


def target(case):
    return Response(output="yes", cost_usd=0.0)
"""

EVERY = "Every case could be judged."
ABSENT = "1 case the suite declares is not in this run: added-later."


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


def suite_with(root: Path, extra: str) -> None:
    (root / "suite.py").write_text(SUITE.replace("CASES", extra), encoding="utf-8")


@pytest.fixture
def grown(tmp_path: Path) -> tuple[Path, str]:
    """Two runs of two cases, the first promoted, and the suite then
    declaring a third. The second run's key is returned."""
    suite_with(tmp_path, "")
    keys: list[str] = []
    for _ in range(2):
        done = digline(tmp_path, "run", "--suite", "suite.py")
        assert done.returncode == 0, done.stderr
        keys.append(done.stdout.strip().splitlines()[-1])
    first, key = keys
    promoted = digline(
        tmp_path,
        "promote",
        "--suite",
        "suite.py",
        "--run",
        first,
        "--replacing",
        "none",
    )
    assert promoted.returncode == 0, promoted.stderr
    # The control: before the suite grows, the sentence is said.
    compared = digline(tmp_path, "compare", "--suite", "suite.py", "--run", key)
    assert compared.returncode == 0, compared.stderr
    assert EVERY in compared.stdout
    suite_with(tmp_path, ', Case(id="added-later")')
    return tmp_path, key


def test_compare_names_the_case_and_keeps_its_code(grown: tuple[Path, str]) -> None:
    root, key = grown
    compared = digline(root, "compare", "--suite", "suite.py", "--run", key)
    assert compared.returncode == 0, compared.stderr
    assert ABSENT in compared.stdout
    assert EVERY not in compared.stdout

    as_json = digline(root, "compare", "--suite", "suite.py", "--run", key, "--json")
    assert as_json.returncode == 0, as_json.stderr
    document = json.loads(as_json.stdout)
    assert document["absent_cases"] == ["added-later"]
    assert document["exit_code"] == 0
    assert ABSENT in document["sentence"]


def test_explain_names_the_case_and_keeps_its_code(grown: tuple[Path, str]) -> None:
    root, key = grown
    explained = digline(root, "explain", "--suite", "suite.py", "--run", key)
    assert explained.returncode == 0, explained.stderr
    assert ABSENT in explained.stdout
    assert EVERY not in explained.stdout

    as_json = digline(root, "explain", "--suite", "suite.py", "--run", key, "--json")
    assert as_json.returncode == 0, as_json.stderr
    (absent,) = [
        fact
        for fact in json.loads(as_json.stdout)["facts"]
        if fact.get("kind") == "absent"
    ]
    assert absent["count"] == 1
    assert absent["absent_cases"] == ["added-later"]


def test_promote_still_refuses_the_run(grown: tuple[Path, str]) -> None:
    root, key = grown
    reference = json.loads(
        digline(root, "compare", "--suite", "suite.py", "--run", key, "--json").stdout
    )["baseline_key"]
    refused = digline(
        root, "promote", "--suite", "suite.py", "--run", key, "--replacing", reference
    )
    assert refused.returncode == 64
    assert "CasesChangedError" in refused.stderr


def test_view_s_comparison_page_says_the_same(grown: tuple[Path, str]) -> None:
    root, key = grown
    process = subprocess.Popen(
        [
            sys.executable,
            "-u",
            "-m",
            "digline.cli",
            "view",
            "--suite",
            "suite.py",
            "--port",
            "0",
        ],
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
    assert ABSENT in body
    assert EVERY not in body
