"""Helpers shared by the tests that drive the CLI in a subprocess.

Plain functions, deliberately not fixtures and deliberately not a test module.
A test module that imports another test module makes collection order matter:
`conftest.py` is imported before any test, so a fixture reached through
`tests.test_cli` is a fixture that depends on a file pytest has not read yet.
Everything shared lives here, `conftest.py` builds the fixtures on top, and no
test module imports another.
"""

from __future__ import annotations

import copy
import http.client
import json
import secrets
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, cast

from digline.cli import EXIT_OK
from digline.core import (
    NO_BASELINE,
    CaseProgress,
    JudgedUnder,
    Run,
    key_of,
    project,
)
from digline.core.declared import Declared
from digline.core.run import run_from_json, run_to_json
from digline.host import promotion_refusal
from digline.report import runs_page
from digline.run import Suite, Target, execute
from digline.store import FileResultStore

__all__ = [
    "SUITE_SOURCE",
    "cli",
    "configured_repo",
    "copy_tracked",
    "git",
    "hand_over",
    "judged_under",
    "as_written_before_26",
    "migrated_to_twenty_six",
    "printing_repo",
    "run_key",
    "runs_page_as_served",
    "stamp_journal_format",
    "suite_source",
    "write_suite",
]

SUITE_SOURCE = """\
from digline.core import Contains, CostBudget, Disclosure, JudgeReply, LlmRubric
from digline.run import Case, Response, Suite

%(preamble)s
QUALITY = {"capital-fr": %(fr)s}


def _judge(prompt):
    score = QUALITY.get(_judge.case, 1.0)
    return JudgeReply(score=score, reason="judged: " + prompt[:12])


_judge.case = "capital-it"

suite = Suite(
    tenant="acme-bank",
    environment="staging",
    name="qa",
    assertions=[
        Contains(needle="Rome"),
        CostBudget(max_usd=0.10, tolerance=0.02),
        LlmRubric(rubric="answers?", judge=_judge, threshold=0.7, tolerance=0.05),
    ],
    cases=[Case(id="capital-it"), Case(id="capital-fr")%(extra)s],
    disclosure=Disclosure(run_metadata=frozenset({"model"})),
)


def target(case):
    if case.id == "flaky":
        raise TimeoutError("provider did not answer")
    _judge.case = case.id
    return Response(
        output="The capital is Rome.",
        input="What is the capital?",
        cost_usd=0.01,
        latency_ms=100.0,
    )
"""


def suite_source(*, fr_score: str = "1.0", extra: str = "", preamble: str = "") -> str:
    """The shared suite as text, with every seam defaulted.

    The one place `SUITE_SOURCE` is interpolated. A test that formatted the
    template itself had to name every placeholder, so adding one broke it —
    which is how `preamble` arrived. `extra` adds cases; `preamble` adds
    statements that run when the module is imported, which is how a test
    observes how many times a loader executed it.
    """
    return SUITE_SOURCE % {"fr": fr_score, "extra": extra, "preamble": preamble}


def write_suite(
    root: Path, *, fr_score: str = "1.0", extra: str = "", preamble: str = ""
) -> Path:
    path = root / "suite_qa.py"
    path.write_text(
        suite_source(fr_score=fr_score, extra=extra, preamble=preamble),
        encoding="utf-8",
    )
    return path


def baseline_in(root: Path) -> str:
    """What `promote --replacing` names in a test repository: the key of the one
    baseline under `root/.digline/`, or `none` before the first promotion.

    The honest value for a test that has just compared against that baseline,
    which is what every caller of this is doing on its way to testing something
    else. The check itself is exercised where a wrong key is named on purpose.
    A repository holding two baselines has no "the" baseline, and is refused.
    """
    found = sorted((root / ".digline").glob("*/baselines/*.json"))
    if not found:
        return NO_BASELINE
    assert len(found) == 1, f"more than one baseline under {root}: {found}"
    document = json.loads(found[0].read_text(encoding="utf-8"))
    return key_of(document["created_at"], document["config_hash"])


def copy_tracked(
    source: Path, dest: Path, *, leave_out: frozenset[str] = frozenset()
) -> None:
    """The files git tracks under `source`, copied to `dest`, and nothing else.

    A checkout that has run an example holds runs, journals, caches and its
    environment beside it, which git does not track, and a copy of the whole
    directory makes them the copy's own: a test then measures what it
    inherited. `leave_out` names tracked files, by name, a caller does not want.
    """
    listed = subprocess.run(
        ["git", "-C", str(source), "ls-files", "-z"],
        check=True,
        capture_output=True,
    ).stdout.decode("utf-8")
    dest.mkdir(parents=True, exist_ok=True)
    for name in filter(None, listed.split("\0")):
        origin = source / name
        if Path(name).name in leave_out or not origin.is_file():
            continue
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, target)


def cli(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "digline.cli", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def run_key(root: Path, *extra: str) -> str:
    done = cli(root, "run", "--suite", "suite_qa.py", *extra)
    assert done.returncode == EXIT_OK, done.stderr
    return done.stdout.strip()


def stamp_journal_format(
    root: Path, tenant: str, suite: str, key: str, version: int
) -> None:
    """Rewrite every leg's header to claim journal format `version`.

    So a test can build the file an *older* digline wrote out of the one this
    digline writes — a format-1 journal, of which every 0.15.x one is an
    example. The header is edited, and the case lines keep whatever they hold,
    which is what a reader that ignores unknown keys would have met anyway, but
    for one thing: below format 4 a leg was written by a digline before schema
    26, which wrote a `"tolerance"` on every verdict, so a verdict without one
    gets `0` (#1062, ADR 0080 §2).

    It asserts that it found a leg. A rewrite that silently matched nothing
    would leave the test asserting the *current* format while claiming to assert
    the old one — a check that answers without having looked.
    """
    directory = FileResultStore(root).journal_dir(tenant, suite)
    legs = sorted(directory.glob(f"{key}.*.jsonl"))
    assert legs, f"no journal leg under {directory}: the stamp would do nothing"
    for leg in legs:
        lines = leg.read_text(encoding="utf-8").splitlines()
        header = json.loads(lines[0])
        header["journal_version"] = version
        body = lines[1:]
        if version < 5:
            # No leg below 5 wrote when it ended, and a reader of one refuses a
            # record whose kind it does not know. (ADR 0088 §2)
            body = [line for line in body if json.loads(line)["kind"] != "ended"]
        if version < 4:
            body = [json.dumps(_with_tolerances(json.loads(line))) for line in body]
        leg.write_text("\n".join([json.dumps(header), *body]) + "\n", encoding="utf-8")


def _with_tolerances(value: Any) -> Any:
    """`value` with `"tolerance": 0` on every verdict that has none, at any
    depth: a verdict is a mapping under a `verdicts` list."""
    if isinstance(value, dict):
        out = {k: _with_tolerances(v) for k, v in cast(dict[str, Any], value).items()}
        for verdict in cast(list[object], out.get("verdicts") or []):
            if isinstance(verdict, dict):
                cast(dict[str, Any], verdict).setdefault("tolerance", 0)
        return out
    if isinstance(value, list):
        return [_with_tolerances(v) for v in cast(list[Any], value)]
    return value


def hand_over(port: int, launch: str) -> str:
    """Open the printed address the way a browser does, and return the `Cookie`
    header the browser will send from then on.

    A real hand-over rather than a cookie built from the key: since 0.21.1 the
    cookie carries a session minted here and the key is spent, so a test that
    built `digline-view-PORT=KEY` by hand would be sending the one value the
    server now refuses (ADR 0033 §11).
    """
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    connection.request("GET", f"/?launch={launch}")
    answer = connection.getresponse()
    answer.read()
    connection.close()
    assert answer.status == 303, f"the hand-over answered {answer.status}"
    set_cookie = answer.getheader("Set-Cookie") or ""
    return set_cookie.split(";", 1)[0]


CONFIGURED_TARGET = """

_plain = target


class _Configured:
    config = {config!r}

    def __call__(self, case):
        return _plain(case)


target = _Configured()
"""


def configured_repo(
    root: Path, values: Mapping[str, object], *, projected: bool
) -> Path:
    """The shared suite with a target that declares `values`, run and promoted
    through the CLI. With `projected`, the baseline is then replaced by its
    projection, which is the file the software house commits: nothing in
    digline writes a projected reference into a store, it arrives. (#402)

    The minter is one random token per name, which is all a reading needs: the
    table that could resolve them is never on this side.
    """
    git(root, "init", "-q")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "Test")
    suite = write_suite(root)
    with suite.open("a", encoding="utf-8") as handle:
        handle.write(CONFIGURED_TARGET.format(config=dict(values)))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "initial")
    key = run_key(root)
    done = cli(
        root, "promote", "--suite", "suite_qa.py", "--run", key, "--replacing", "none"
    )
    assert done.returncode == EXIT_OK, done.stderr
    if projected:
        (path,) = (root / ".digline").glob("*/baselines/*.json")
        clear = run_from_json(path.read_text(encoding="utf-8"))
        rows: dict[tuple[str, str], str] = {}

        def mint(kind: str, text: str) -> str:
            return rows.setdefault((kind, text), secrets.token_urlsafe(16))

        path.write_text(run_to_json(project(clear, mint)), encoding="utf-8")
    return root


#: What `printing_repo`'s user code prints, one mark per window (ADR 0043 §8,
#: amended 2026-10-18): none of them may reach digline's standard output.
MARKS = {
    "suite import": "MARK-SUITE-IMPORT",
    "module print": "MARK-MODULE-PRINT",
    "module os.write": "MARK-MODULE-OSWRITE",
    "target call": "MARK-TARGET-CALL",
    "judge call": "MARK-ASSERTION-CALL",
    "target file import": "MARK-TFILE-IMPORT",
    "target file call": "MARK-TFILE-CALL",
}

PRINTING_APP = """\
import os

print("MARK-MODULE-PRINT")
# Below Python's sys.stdout, at the descriptor: what a redirection of the
# `sys.stdout` object alone does not reach.
os.write(1, b"MARK-MODULE-OSWRITE\\n")
"""

PRINTING_TARGET = """\
from digline.run import Response

print("MARK-TFILE-IMPORT")


def target(case):
    print("MARK-TFILE-CALL")
    return Response(
        output="The capital is Rome.",
        input="What is the capital?",
        cost_usd=0.01,
        latency_ms=100.0,
    )
"""


def printing_repo(root: Path) -> Path:
    """The shared suite with user code that prints in every window, run and
    promoted through the CLI.

    The suite's own module prints when it is imported, and imports
    `printing_app`, which resolves in its directory and prints both through
    `print` and through `os.write(1, ...)`. The target prints at each call, and
    so does the judge, which is the user's code that runs while a verdict is
    made. `printing_target.py` is a second target for `--target`, which prints
    when it is imported and at each call.
    """
    git(root, "init", "-q")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "Test")
    suite = write_suite(
        root, preamble='import printing_app\n\nprint("MARK-SUITE-IMPORT")\n'
    )
    text = suite.read_text(encoding="utf-8")
    for old, new in (
        (
            "def _judge(prompt):\n",
            'def _judge(prompt):\n    print("MARK-ASSERTION-CALL")\n',
        ),
        ("def target(case):\n", 'def target(case):\n    print("MARK-TARGET-CALL")\n'),
    ):
        assert text.count(old) == 1, f"the shared suite no longer has {old!r}"
        text = text.replace(old, new)
    suite.write_text(text, encoding="utf-8")
    (root / "printing_app.py").write_text(PRINTING_APP, encoding="utf-8")
    (root / "printing_target.py").write_text(PRINTING_TARGET, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "a suite that prints")
    first = cli(root, "run", "--suite", "suite_qa.py")
    assert first.returncode == EXIT_OK, first.stderr
    # The key from the store and not from standard output: what reaches standard
    # output is what the tests built on this fixture examine, and a fixture
    # that read it would fail before the test meant to notice could.
    (stored,) = (root / ".digline").glob("*/runs/qa/*.json")
    key = stored.stem
    promoted = cli(
        root,
        "promote",
        "--replacing",
        baseline_in(root),
        "--suite",
        "suite_qa.py",
        "--run",
        key,
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr
    return root


#: The command up to `--disposition` a comparison page is drawn with, where a
#: test does not read it. (ADR 0082 §1)
REGISTER = ("digline", "register", "--suite", "suite.py", "--run", "KEY")


def runs_page_as_served(
    runs: Sequence[tuple[str, Run]],
    *,
    baseline_key: str | None,
    config_hash: str,
    declared: Declared | None = None,
    **drawn: object,
) -> str:
    """`runs_page`, with `refused` asked of the store as `digline view` asks
    it: `promotion_refusal` for every row, against the baseline's own run,
    and `partial` marked from the runs. No launch form unless `drawn` gives
    one.

    So a test of a marker reads the store's answer and not one written into
    the test, and a condition the store adds reaches these tests too.
    """
    baseline = dict(runs).get(baseline_key or "")
    refused = {
        key: type(refusal).__name__
        for key, run in runs
        if (refusal := promotion_refusal(run, baseline, config_hash, declared=declared))
        is not None
    }
    return runs_page(
        runs,
        baseline_key=baseline_key,
        config_hash=config_hash,
        refused=refused,
        # As `digline view` marks them, from the runs: `suite_runs`' field.
        partial=frozenset(key for key, run in runs if run.partial is not None),
        **{"launch": None, **drawn},  # pyright: ignore[reportArgumentType]
    )


def as_written_before_26(document: Mapping[str, Any]) -> dict[str, Any]:
    """A copy of `document`, a run this tree wrote, as a digline before 26
    wrote it: a per-case `"tolerance": 0` wherever none was declared, because
    every verdict wrote one (#1062, ADR 0080 §2). For a test that lowers a
    document's `schema_version`: without it, the step from 25 refuses the
    document, as it refuses any verdict that no digline before 26 wrote."""
    older = copy.deepcopy(dict(document))
    for case in cast(list[dict[str, Any]], older.get("results") or []):
        for verdict in cast(list[dict[str, Any]], case.get("verdicts") or []):
            verdict.setdefault("tolerance", 0)
    return older


def migrated_to_twenty_six(document: Mapping[str, object]) -> dict[str, object]:
    """`document` as the step from 25 leaves it: every per-case verdict's
    `"tolerance": 0` taken away, and nothing else (ADR 0080 §2, §5).

    For a test that holds a document an old digline wrote against what the
    migration makes of it: that digline wrote `0` for every per-case
    tolerance, declared or not.
    """
    result = copy.deepcopy(dict(document))
    for case in result.get("results") or []:  # type: ignore[union-attr]
        for verdict in case.get("verdicts") or []:  # type: ignore[union-attr]
            if verdict.get("tolerance") == 0:  # type: ignore[union-attr]
                del verdict["tolerance"]  # type: ignore[index]
    return result


def judged_under(suite: Suite, target: Target) -> JudgedUnder:
    """The evidence of a run of `suite`, taken as a program takes it: from
    `on_case`, while that run goes. (ADR 0017 §4.1)"""
    seen: list[CaseProgress] = []
    execute(suite, target, created_at="2026-01-01T00:00:00+00:00", on_case=seen.append)
    found = seen[0].judged_under
    assert found is not None
    return found
