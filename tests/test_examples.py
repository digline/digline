"""The documented example, executed.

An example that rots is worse than no example: it is the first thing a new user
copies, and the only artifact whose failure they will blame on themselves. So
the quickstart is run here for real, and `docs/api.md` is checked to contain the
same file that runs — the document cannot drift from the code it shows.
"""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import threading
import tomllib
from collections.abc import Generator, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any, cast

import pytest
from tests._helpers import baseline_in, copy_tracked
from tests._site import nav_lists, require_site_config

from digline.cli import EXIT_OK, EXIT_WORSE

ROOT = Path(__file__).resolve().parents[1]
QUICKSTART = ROOT / "examples" / "quickstart"
API_DOC = ROOT / "docs" / "api.md"


def cli(
    root: Path, *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "digline.cli", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )


@pytest.fixture
def quickstart(tmp_path: Path) -> Path:
    """Copied out of the repository so running it writes nothing into ours."""
    workdir = tmp_path / "quickstart"
    copy_tracked(QUICKSTART, workdir)
    return workdir


def test_the_quickstart_runs(quickstart: Path) -> None:
    done = cli(quickstart, "run", "--suite", "suite.py")
    assert done.returncode == EXIT_OK, done.stderr
    assert done.stdout.strip()


def test_the_quickstart_completes_the_whole_cycle(quickstart: Path) -> None:
    """run -> promote -> compare -> report, exactly as the README claims."""
    assert cli(quickstart, "run", "--suite", "suite.py").returncode == EXIT_OK

    promoted = cli(
        quickstart,
        "promote",
        "--replacing",
        baseline_in(quickstart),
        "--suite",
        "suite.py",
        "--run",
        "latest",
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr

    compared = cli(quickstart, "compare", "--suite", "suite.py", "--run", "latest")
    assert compared.returncode == EXIT_OK, compared.stderr
    assert "Nothing got worse" in compared.stdout
    # The suspended case is visible in the answer, not silently absent.
    assert "1 case is suspended" in compared.stdout

    out = quickstart / "report.html"
    rendered = cli(
        quickstart,
        "report",
        "--suite",
        "suite.py",
        "--run",
        "latest",
        "--locale",
        "it",
        "--out",
        str(out),
    )
    assert rendered.returncode == EXIT_OK, rendered.stderr
    document = out.read_text(encoding="utf-8")
    assert document.startswith("<!DOCTYPE html>")
    assert "È peggiorato? No" in document
    assert "ticket 412" in document  # the suspension reason reaches the reader


def test_the_quickstart_judges_every_case_with_every_assertion(
    quickstart: Path,
) -> None:
    key = cli(quickstart, "run", "--suite", "suite.py").stdout.strip()
    stored = json.loads(
        (
            quickstart / ".digline" / "northwind" / "runs" / "support" / f"{key}.json"
        ).read_text(encoding="utf-8")
    )
    by_case = {case["case_id"]: case for case in stored["results"]}
    assert set(by_case) == {
        "where-is-my-order",
        "how-do-i-return",
        "is-it-waterproof",
        "refund-status",
    }
    for case_id in ("where-is-my-order", "how-do-i-return", "is-it-waterproof"):
        verdicts = by_case[case_id]["verdicts"]
        assert len(verdicts) == 5
        assert all(v["status"] == "pass" for v in verdicts), case_id
    # The suspended one is recorded, judged by nothing.
    assert by_case["refund-status"]["verdicts"] == []
    assert by_case["refund-status"]["suspended"] is True


def test_the_quickstart_imports_the_application_beside_it(quickstart: Path) -> None:
    """`import app` is the whole point: a suite evaluates something."""
    assert "import app" in (quickstart / "suite.py").read_text(encoding="utf-8")
    assert (quickstart / "app.py").is_file()
    assert cli(quickstart, "run", "--suite", "suite.py").returncode == EXIT_OK


def test_the_documented_example_is_the_one_that_runs() -> None:
    """The anti-rot rule. If the doc drifts from the file, this fails — which is
    the only way a code sample stays true six months later."""
    source = (QUICKSTART / "suite.py").read_text(encoding="utf-8")
    doc = API_DOC.read_text(encoding="utf-8")
    assert source.strip() in doc, (
        "docs/api.md no longer contains examples/quickstart/suite.py verbatim"
    )


def test_the_api_doc_covers_every_public_assertion() -> None:
    """A reference that silently omits a type is a reference that sends the
    reader to read the source, which is where they started.

    Derived from `__all__` rather than from a list written here: a hand-kept
    list has to be remembered, and the failure mode of forgetting it is a
    *passing* test. Anything exported that is an assertion or an aggregate has
    to appear in the document, so the next one cannot be added quietly.
    """
    import digline.core as core

    doc = API_DOC.read_text(encoding="utf-8")
    bases = (core.AssertionBase, core.RunAssertionBase)
    exported = [
        name
        for name in core.__all__
        if isinstance(obj := getattr(core, name), type) and issubclass(obj, bases)
    ]
    # A guard on the guard: if the derivation ever stops finding anything, the
    # loop below would pass over an empty list and prove nothing.
    assert len(exported) >= 12, exported
    for name in (*exported, "Repeated", "combine_samples"):
        assert name in doc, f"{name} is exported but undocumented"


# --------------------------------------------------------------------------- #
# The standalone examples: whole cycle, every build, against the source
# --------------------------------------------------------------------------- #

#: Each is a project that is meant to leave: its own `pyproject.toml`, its own
#: dependency on the *published* package, no reference to this workspace. Run
#: here against the source so a change that breaks one is caught the day it is
#: made, rather than the day somebody copies the directory out.
STANDALONE = (
    "classifier",
    "prompt-first",
    "rag",
    "external-app",
    "langchain4j",
    "langchain",
    "langgraph",
    "llamaindex",
    "quickstart-toml",
    "operator",
    "mcp-tools",
    "support-agent",
)

#: Examples deliberately outside the `examples-from-pypi` matrix, each with the
#: reason it is out. **Absent by decision has to be distinguishable from absent
#: by oversight**, which is the distinction friction 38 named for the example
#: locks and the one `thinking_tokens` makes between not reported and zero. An
#: entry here is a sentence somebody wrote; a name missing from both this and
#: the matrix is a mistake, and the gate below says so.
#:
#: Empty today, and that is a fact rather than a placeholder: every standalone
#: example runs with no key, no JVM and no network, which is what makes the
#: published-package question answerable for all of them.
PYPI_EXCLUDED: dict[str, str] = {}

#: The job that asks whether a reader who has only what is on PyPI can run each
#: example. Its matrix is hand-written, so it is the kind of list that goes
#: stale silently: `mcp-tools` was the eleventh example and ran in none of it.
PYPI_JOB = "examples-from-pypi"


def pypi_matrix() -> set[str]:
    """The example names in `examples-from-pypi`'s matrix.

    Read as text, like `tests/test_docker.py` reads the same file. PyYAML is in
    the environment only transitively, and a gate that fails when an unrelated
    dependency drops it is a gate that gets deleted.
    """
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    after = workflow.split(f"{PYPI_JOB}:", 1)
    assert len(after) == 2, f"no `{PYPI_JOB}:` job in ci.yml"
    opened = after[1].split("example:", 1)
    assert len(opened) == 2, f"`{PYPI_JOB}` declares no `example:` matrix"
    listing = opened[1].split("[", 1)[1].split("]", 1)[0]
    return {name.strip() for name in listing.split(",") if name.strip()}


def test_every_standalone_example_is_asked_the_published_package_question() -> None:
    """An example in the tree and not in the matrix, which nothing tested.

    The matrix is hand-written and the tree is not, so the two drift in one
    direction only: somebody adds an example and the list does not move. That
    is what happened to `mcp-tools`, and the release leg ran ten of eleven
    without saying so — green because it was not looking that way.
    """
    matrix, excluded = pypi_matrix(), set(PYPI_EXCLUDED)
    missing = sorted(set(STANDALONE) - matrix - excluded)
    assert not missing, (
        f"{', '.join(missing)} is a standalone example that the {PYPI_JOB} job "
        "never runs, so nothing asks whether a reader with only what is on "
        "PyPI can run it. Add it to the matrix in .github/workflows/ci.yml, "
        "or — if it belongs out of that job — add it to PYPI_EXCLUDED above "
        "with the reason, so the absence is a decision somebody wrote down."
    )


def test_the_published_package_matrix_names_only_real_examples() -> None:
    """The other direction: a matrix entry for an example that is not there.

    A renamed or deleted directory leaves a leg that checks out nothing and
    passes, which reads as coverage and is not.
    """
    unknown = sorted(pypi_matrix() - set(STANDALONE))
    assert not unknown, (
        f"{', '.join(unknown)} is in the {PYPI_JOB} matrix and is not a "
        "standalone example. A leg naming a directory that is not there is "
        "not coverage."
    )


def test_every_declared_exclusion_is_real_and_is_actually_excluded() -> None:
    """A declaration nobody checks decays into a comment.

    Two ways it goes wrong: naming an example that no longer exists, and
    naming one that is in the matrix anyway — which reads as "deliberately
    out" while it runs, so the reason stops being true without anybody noticing.
    """
    for name, reason in PYPI_EXCLUDED.items():
        assert name in STANDALONE, (
            f"PYPI_EXCLUDED names {name!r}, which is not a standalone example."
        )
        assert name not in pypi_matrix(), (
            f"PYPI_EXCLUDED says {name!r} is out of the {PYPI_JOB} job, but "
            "the matrix runs it. One of the two is wrong."
        )
        assert reason.strip(), f"PYPI_EXCLUDED[{name!r}] has no reason."


#: The examples whose application has to be started from **outside** the suite,
#: with the port the example's own files name. There is exactly one, and the
#: reason is the point of it: a suite that is data cannot import a module, so it
#: cannot start a server the way `external-app/suite.py` does. The application
#: under test is somebody else's process — which is what is true in production
#: anyway.
NEEDS_A_SERVICE = {"quickstart-toml": 8730}


def suite_file(workdir: Path) -> str:
    """Which form this example is written in. The extension is what chooses the
    format (ADR 0007 §6), here as on the command line."""
    return "suite.toml" if (workdir / "suite.toml").is_file() else "suite.py"


def _answers(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


def _free_port() -> int:
    """A port nothing listens on at this moment, as the system hands it out."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _port_held(name: str, port: int) -> str:
    return (
        f"{name}: port {port} answered before this test started its stub.py, so "
        f"a process these tests did not start holds it, and every test here "
        f"would run against that one instead. Find who holds it "
        f"(`lsof -nP -iTCP:{port} -sTCP:LISTEN`) and stop it only if it is "
        f"yours, by PID and never by port (CONTRIBUTING.md)."
    )


def _port_lost(name: str, port: int, said: str) -> str:
    return (
        f"{name}: the stub.py this test started did not say it listens on port "
        f"{port} (it said {said!r}). Another process took the port between the "
        f"check and the bind, and whatever answers there is not ours. Find who "
        f"holds it (`lsof -nP -iTCP:{port} -sTCP:LISTEN`)."
    )


def _rewrite_port(workdir: Path, name: str, written: int, port: int) -> None:
    """Point the copy's `suite.toml` at `port`. The example keeps its own."""
    path = workdir / "suite.toml"
    text = path.read_text(encoding="utf-8")
    url = f'url = "http://127.0.0.1:{written}/answer"'
    if text.count(url) != 1:
        pytest.fail(f"{name}: suite.toml does not name {url} exactly once")
    path.write_text(
        text.replace(url, f'url = "http://127.0.0.1:{port}/answer"'), encoding="utf-8"
    )


def _first_line(process: subprocess.Popen[str], seconds: float) -> str:
    """What the stub prints first, or "" if it says nothing in time."""
    said: list[str] = []
    stdout = process.stdout
    assert stdout is not None
    reader = threading.Thread(target=lambda: said.append(stdout.readline()))
    reader.start()
    reader.join(seconds)
    return said[0].strip() if said else ""


@contextmanager
def application(
    workdir: Path, name: str, *, port: int | None = None
) -> Generator[int | None]:
    """Run `stub.py` for as long as the block lasts, if this example needs it,
    and yield the port it listens on.

    **A port of its own, every time.** The port is one the system hands out
    free, passed to `stub.py` as `STUB_PORT` and written into the copy's
    `suite.toml`. The example as a reader runs it keeps 8730 in both files. So
    two entries never meet: not two workers of this suite, which is why the
    tests that take this fixture carry no `xdist_group`, and not a run of this
    suite and a stub somebody left on 8730, the case that happened on
    2026-10-18 and 2026-10-19 (#624).

    **Only a stub these tests started may answer**, and a process outside the
    suite is refused at either moment it can be holding the port:
    - **before ours starts.** The port answers already, so somebody else is on
      it: refused by name, and nothing is launched;
    - **between the check and the bind.** Ours then exits with *Address already
      in use* on a stderr nobody reads (measured on 2026-09-29: exit 1 within a
      second), and the other process answers on the port. So a port that
      answers proves nothing. What is waited for is ours saying it listens:
      `stub.py` prints the line after its server is bound, and `-u` sends it
      at once. Anything else is refused.

    `port` is for the tests of this function, which hold a port on purpose.
    """
    written = NEEDS_A_SERVICE.get(name)
    if written is None:
        yield None
        return
    port = _free_port() if port is None else port
    _rewrite_port(workdir, name, written, port)
    if _answers(port):
        pytest.fail(_port_held(name, port))
    process = subprocess.Popen(  # noqa: S603 - our own stub, in our own tree
        [sys.executable, "-u", "stub.py"],
        cwd=workdir,
        env={**os.environ, "STUB_PORT": str(port)},
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    try:
        said = _first_line(process, 10)
        if said != f"stub listening on http://127.0.0.1:{port}/answer":
            pytest.fail(_port_lost(name, port, said))
        yield port
    finally:
        process.terminate()
        process.wait(timeout=10)
        if process.stdout is not None:
            process.stdout.close()


#: No `xdist_group`, though `quickstart-toml` starts a service: each entry into
#: `application` takes a port of its own, so its two tests may run on two
#: workers at once. Until #624 they shared 8730 and had to share a worker, after
#: one error in seven parallel runs measured on 2026-09-29.
STANDALONE_PARAMS = list(STANDALONE)


def _quickstart_toml(tmp_path: Path, label: str) -> Path:
    """A copy of the one example that needs a service, as the fixture makes it."""
    workdir = tmp_path / label
    copy_tracked(ROOT / "examples" / "quickstart-toml", workdir)
    return workdir


def _url_port(workdir: Path) -> int:
    """The port the copy's `suite.toml` sends its cases to."""
    text = (workdir / "suite.toml").read_text(encoding="utf-8")
    url = str(tomllib.loads(text)["target"]["url"])
    found = re.fullmatch(r"http://127\.0\.0\.1:(\d+)/answer", url)
    assert found, url
    return int(found.group(1))


def test_two_entries_into_application_get_different_ports(tmp_path: Path) -> None:
    """Why `quickstart-toml` carries no `xdist_group`: two copies held open at
    once, as two workers would, each get a port of their own, each copy's
    `suite.toml` names its own, and both stubs answer."""
    first = _quickstart_toml(tmp_path, "first")
    second = _quickstart_toml(tmp_path, "second")
    with (
        application(first, "quickstart-toml") as one,
        application(second, "quickstart-toml") as two,
    ):
        assert one is not None
        assert two is not None
        assert one != two
        assert _url_port(first) == one
        assert _url_port(second) == two
        assert _answers(one)
        assert _answers(two)


def test_the_example_as_written_still_names_8730() -> None:
    """The port is rewritten in the copy, never in the example a reader runs."""
    assert _url_port(ROOT / "examples" / "quickstart-toml") == 8730


def test_a_port_held_before_the_stub_starts_is_refused(tmp_path: Path) -> None:
    """A process these tests did not start holds the port before ours is
    launched: refused by name, and before anything runs against it. This is
    what happened on 2026-10-18 and 2026-10-19 (#624), with 8730."""
    workdir = _quickstart_toml(tmp_path, "held")
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()
        port = int(holder.getsockname()[1])
        with (
            pytest.raises(pytest.fail.Exception, match="answered before"),
            application(workdir, "quickstart-toml", port=port),
        ):
            pass


def test_a_port_taken_between_the_check_and_the_bind_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The case the first check cannot see: the port looked free, and another
    process holds it by the time ours binds. Ours then dies with *Address
    already in use*, and the other one answers on the port. Refused because
    ours never said it was listening, whatever answers there."""
    workdir = _quickstart_toml(tmp_path, "taken")
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()
        port = int(holder.getsockname()[1])

        def looks_free(port: int) -> bool:
            return False

        monkeypatch.setattr(sys.modules[__name__], "_answers", looks_free)
        with (
            pytest.raises(pytest.fail.Exception, match="did not say it listens"),
            application(workdir, "quickstart-toml", port=port),
        ):
            pass


@pytest.fixture(params=STANDALONE_PARAMS)
def standalone(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[Path]:
    """A copy, without its baseline: the cycle has to work from nothing."""
    name = str(request.param)
    workdir = tmp_path / name
    copy_tracked(ROOT / "examples" / name, workdir)
    shutil.rmtree(workdir / ".digline", ignore_errors=True)
    with application(workdir, name):
        yield workdir


def test_each_example_completes_the_cycle(standalone: Path) -> None:
    """run -> promote -> compare, exactly what its README tells a reader."""
    suite = suite_file(standalone)
    ran = cli(standalone, "run", "--suite", suite)
    assert ran.returncode == EXIT_OK, ran.stderr
    key = ran.stdout.strip()
    assert key

    promoted = cli(
        standalone,
        "promote",
        "--replacing",
        baseline_in(standalone),
        "--suite",
        suite,
        "--run",
        key,
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr

    compared = cli(standalone, "compare", "--suite", suite, "--run", key)
    assert compared.returncode == EXIT_OK, compared.stderr
    assert "Nothing got worse" in compared.stdout


#: The examples shipped red on purpose: the committed baseline is measured in
#: one state and the example ships in another, so the comparison against it is
#: the example's point. Each with where its red comes from, so a red there is
#: read as the example working and never "fixed" by re-promoting it.
#:
#: The cycle above cannot see this — it promotes the fresh run and compares it
#: with itself. Until this existed the demonstrations were checked in one
#: place only, the `examples-from-pypi` leg, which runs after a release: `rag`
#: was re-promoted over its own regression on 2026-09-22 (`c5486d9`) and the
#: first thing to notice was that leg, three days of red later.
SHIPPED_RED: dict[str, str] = {
    "rag": (
        "`app.EMBELLISH` ships on and the baseline is measured with it off: six "
        "`faithfulness` checks fall from 1.000 to 0.500"
    ),
}


@pytest.mark.parametrize("name", sorted(SHIPPED_RED))
def test_an_example_shipped_red_is_red_against_its_committed_baseline(
    name: str, tmp_path: Path
) -> None:
    """Against the baseline the example commits, never a fresh one, and on
    every build: a re-promotion that erases the demonstration fails here the
    day it is made."""
    workdir = tmp_path / name
    copy_tracked(ROOT / "examples" / name, workdir)
    with application(workdir, name):
        suite = suite_file(workdir)
        ran = cli(workdir, "run", "--suite", suite)
        assert ran.returncode == EXIT_OK, ran.stderr
        compared = cli(
            workdir, "compare", "--suite", suite, "--run", ran.stdout.strip()
        )
    assert compared.returncode == EXIT_WORSE, (
        f"examples/{name} ships red ({SHIPPED_RED[name]}), and its comparison "
        f"against the committed baseline exited {compared.returncode}: the "
        "baseline no longer measures what the example exists to show"
    )
    assert "got worse" in compared.stdout


#: Shipped red too, but only against a real model: the committed baseline is a
#: live one, so a keyless run holds stand-ins against it and measures nothing
#: (its README: "The keyless path runs. It does not compare."). Checked below
#: when a key is present, and declared here rather than left out, so an
#: example that is red on purpose is never red by nobody's account.
SHIPPED_RED_LIVE: dict[str, str] = {
    "prompt-first": (
        "`prompts/system.txt` ships with the returns-policy line and the live "
        "baseline is measured without it: seven or eight checks of ten get worse"
    ),
}

#: Both, or nothing: a key alone must not spend money by surprise.
LIVE = (
    bool(os.environ.get("ANTHROPIC_API_KEY")) and os.environ.get("DIGLINE_LIVE") == "1"
)


@pytest.mark.live
@pytest.mark.skipif(not LIVE, reason="needs ANTHROPIC_API_KEY and DIGLINE_LIVE=1")
@pytest.mark.parametrize("name", sorted(SHIPPED_RED_LIVE))
def test_an_example_shipped_red_live_is_red_against_its_live_baseline(
    name: str, tmp_path: Path
) -> None:
    workdir = tmp_path / name
    copy_tracked(ROOT / "examples" / name, workdir)
    with application(workdir, name):
        suite = suite_file(workdir)
        ran = cli(workdir, "run", "--suite", suite)
        assert ran.returncode == EXIT_OK, ran.stderr
        compared = cli(
            workdir, "compare", "--suite", suite, "--run", ran.stdout.strip()
        )
    assert compared.returncode == EXIT_WORSE, (
        f"examples/{name} ships red against a real model ({SHIPPED_RED_LIVE[name]}), "
        f"and its live comparison exited {compared.returncode}"
    )


def test_the_pypi_leg_expects_red_of_exactly_the_examples_shipped_red() -> None:
    """The post-release leg asks the same question of the published package. Its
    expectation is a line of shell, so it is held to the list above rather
    than kept beside it."""
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    wanted: set[str] = set()
    for found in re.finditer(r"^\s+([a-z|-]+)\) want=1 ;;", workflow, re.MULTILINE):
        wanted |= set(found.group(1).split("|"))
    assert wanted == set(SHIPPED_RED)


def test_each_example_renders_its_report(standalone: Path) -> None:
    suite = suite_file(standalone)
    cli(standalone, "run", "--suite", suite)
    cli(
        standalone,
        "promote",
        "--replacing",
        baseline_in(standalone),
        "--suite",
        suite,
        "--run",
        "latest",
    )
    out = standalone / "fresh.html"
    rendered = cli(
        standalone,
        "report",
        "--suite",
        suite,
        "--run",
        "latest",
        "--locale",
        "en",
        "--out",
        str(out),
    )
    assert rendered.returncode == EXIT_OK, rendered.stderr
    assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


@pytest.mark.parametrize("name", STANDALONE)
def test_each_example_is_a_project_that_can_leave(name: str) -> None:
    """No workspace, no path dependency, no import from this source tree.

    The promise is `cp -r examples/rag ~/elsewhere && uv sync`. What breaks it
    is a convenience someone adds here, so it is checked here.
    """
    directory = ROOT / "examples" / name
    pyproject = (directory / "pyproject.toml").read_text(encoding="utf-8")

    assert "digline" in pyproject
    assert "workspace" not in pyproject, "a workspace reference does not travel"
    assert "path =" not in pyproject, "a path dependency does not travel"
    assert (directory / "README.md").exists()
    assert (directory / "report.html").exists()
    assert (directory / ".github" / "workflows" / "check.yml").exists()


@pytest.mark.parametrize("name", STANDALONE)
def test_each_readme_opens_with_the_question_it_answers(name: str) -> None:
    """The reader is looking for their own situation, not for a product name.

    First person, because that is what makes it findable: somebody arrives with
    "I have a RAG and I don't trust it", not with "expense triage evaluation".
    Not every one ends in a question mark — "I'm writing a prompt and have no
    application yet" is a predicament, and predicaments are why people open
    an examples directory.
    """
    first = (
        (ROOT / "examples" / name / "README.md")
        .read_text(encoding="utf-8")
        .splitlines()[0]
    )
    assert first.startswith("# ")
    assert first.split()[1] in ("I", "I'm", "My"), first
    assert len(first.split()) >= 6, first


# --------------------------------------------------------------------------- #
# The LangChain path: in process, and free
# --------------------------------------------------------------------------- #

# --------------------------------------------------------------------------- #
# The classifier: the per-class table is the baseline, or it is decoration
# --------------------------------------------------------------------------- #

CLASSIFIER = ROOT / "examples" / "classifier"


def classifier_baseline() -> dict[str, Any]:
    return json.loads(
        (
            CLASSIFIER / ".digline" / "northwind" / "baselines" / "expense-triage.json"
        ).read_text(encoding="utf-8")
    )


def readme_table() -> list[list[str]]:
    """The one table in the classifier's README whose first column is a class.

    Found by its header rather than by position, so inserting a paragraph
    above it does not silently make this test read nothing.
    """
    lines = (CLASSIFIER / "README.md").read_text(encoding="utf-8").splitlines()
    start = next(
        i for i, line in enumerate(lines) if line.startswith("| Class | Cases |")
    )
    rows: list[list[str]] = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        rows.append([cell.strip().strip("`") for cell in line.strip("|").split("|")])
    return rows


def test_the_classifier_readme_table_is_the_promoted_baseline() -> None:
    """A hand-written table beside a committed measurement rots, quietly and in
    the direction that flatters. This is the third act of the example — the two
    red rows are the whole point of it — so every figure in it is held to the
    baseline the repository ships, number for number.
    """
    by_name = {a["assertion"]: a for a in classifier_baseline()["aggregate"]}
    rows = readme_table()
    assert len(rows) == 6, rows  # the whole run, then five classes

    for label, cases, precision, accuracy in rows:
        where = "" if label == "whole run" else f"[group={label}]"
        for measure, written in (("precision", precision), ("accuracy", accuracy)):
            recorded = by_name[measure + where]
            assert f"{recorded['score']:.3f}" == written, f"{measure}{where}"
            assert str(recorded["metadata"]["considered"]) == cases, f"{measure}{where}"


def test_the_classifier_table_covers_every_class_its_cases_declare() -> None:
    """A guard on the guard: a row quietly dropped from the README would leave
    the test above passing over five figures instead of six."""
    cases = json.loads((CLASSIFIER / "cases.json").read_text(encoding="utf-8"))
    declared = {case["group"] for case in cases}
    written = {row[0] for row in readme_table()} - {"whole run"}
    assert written == declared


def test_the_classifier_ships_the_red_rows_it_narrates() -> None:
    """The example is only worth its README if the failure is really there. If
    a change ever makes these green, the third act has to be rewritten rather
    than the assertion relaxed — a demo that cannot fail is fixed decision 3
    broken in the place people copy from.
    """
    by_name = {a["assertion"]: a for a in classifier_baseline()["aggregate"]}
    failing = {name for name, a in by_name.items() if a["status"] == "fail"}
    assert failing == {
        "precision[group=tools]",
        "precision[group=travel]",
        "accuracy[group=tools]",
        "accuracy[group=travel]",
    }
    # And the gate is green anyway, which is the combination the README and the
    # rendered document both have to explain (ADR 0010 §10).
    assert by_name["precision"]["status"] == "pass"
    assert by_name["accuracy"]["status"] == "pass"


LANGCHAIN = ROOT / "examples" / "langchain"


def test_the_langchain_example_runs_with_no_key_anywhere(tmp_path: Path) -> None:
    """The claim its README opens with, checked rather than asserted.

    An example about a framework is only an example if somebody without an
    account can run it, and the way that promise rots is quiet: a provider key
    happens to be exported on the machine where it was last tried, the default
    path silently reaches a real model, and the failure surfaces on a stranger's
    laptop. So the environment is stripped of every key here, and of the switch
    that would ask for one.
    """
    workdir = tmp_path / "langchain"
    copy_tracked(LANGCHAIN, workdir)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.endswith("_API_KEY") and k != "DIGLINE_LIVE"
    }
    ran = cli(workdir, "run", "--suite", "suite.py", env=env)
    assert ran.returncode == EXIT_OK, ran.stderr
    assert ran.stdout.strip()


def test_the_langchain_example_states_the_version_it_was_tested_against() -> None:
    """A reader reproduces a run from the version in the README, so it has to be
    the version the project actually resolves. The failure mode of a hand-typed
    one is a reader debugging a difference that is only in the prose."""
    floor = re.search(
        r'"langchain>=([\d.]+),<2"',
        (LANGCHAIN / "pyproject.toml").read_text(encoding="utf-8"),
    )
    assert floor is not None, "examples/langchain no longer pins a langchain floor"
    readme = (LANGCHAIN / "README.md").read_text(encoding="utf-8")
    assert f"langchain {floor.group(1)}" in readme, (
        f"the README does not say it was tested against langchain "
        f"{floor.group(1)}, which is what pyproject.toml resolves"
    )


LANGGRAPH = ROOT / "examples" / "langgraph"


def test_the_langgraph_example_runs_with_no_key_anywhere(tmp_path: Path) -> None:
    """The same promise as the other two framework examples, with one more
    switch to strip.

    `DISPATCH_NAIVE` is the example's own: it puts a careless reader in the
    model's seat so the README can show what the checks catch. Left set in the
    environment it would quietly change what the default path measures, which is
    the same class of escape as a provider key happening to be exported.
    """
    workdir = tmp_path / "langgraph"
    copy_tracked(LANGGRAPH, workdir)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.endswith("_API_KEY") and k not in ("DIGLINE_LIVE", "DISPATCH_NAIVE")
    }
    ran = cli(workdir, "run", "--suite", "suite.py", env=env)
    assert ran.returncode == EXIT_OK, ran.stderr
    assert ran.stdout.strip()


@pytest.mark.parametrize("package", ["langgraph", "langchain"])
def test_the_langgraph_example_states_the_versions_it_was_tested_against(
    package: str,
) -> None:
    """A reader reproduces a run from the versions in the README, so they have to
    be the versions the project actually resolves.

    Both of them, because this example depends on both and they moved apart:
    `create_agent` lives in `langchain` while the graph lives in `langgraph`, so
    a reader who has the right one of the two still cannot reproduce the run.
    """
    floor = re.search(
        rf'"{package}>=([\d.]+),<2"',
        (LANGGRAPH / "pyproject.toml").read_text(encoding="utf-8"),
    )
    assert floor is not None, f"examples/langgraph no longer pins a {package} floor"
    readme = (LANGGRAPH / "README.md").read_text(encoding="utf-8")
    assert f"{package} {floor.group(1)}" in readme, (
        f"the README does not say it was tested against {package} "
        f"{floor.group(1)}, which is what pyproject.toml resolves"
    )


#: **All four**, in the order the lookup reads them: first non-empty wins, so
#: the highest-precedence name decides and a pinned subset decides nothing.
#: 0.12.0 pinned two of these and left `LANGSMITH_TRACING_V2` — the first one
#: consulted — free to turn tracing back on. (0.12.1, from the release
#: delta-pass)
TRACING_PINS = (
    "LANGSMITH_TRACING_V2",
    "LANGCHAIN_TRACING_V2",
    "LANGSMITH_TRACING",
    "LANGCHAIN_TRACING",
)


@pytest.mark.parametrize("name", TRACING_PINS)
def test_the_langgraph_example_pins_tracing_off_where_it_runs(name: str) -> None:
    """Fixed decision 5, gated rather than claimed.

    `langsmith` is a hard, non-optional dependency of `langchain-core`. It opens
    no socket with a clean environment — that was measured — but the README says
    this example pins it shut anyway, and a promise about telemetry is the last
    one that should rest on prose.

    **Both places, because they are different runs.** The example's own
    `check.yml` is what a reader gets when they copy the directory out; the
    root `ci.yml` is what runs here, where that file is inert. A pin in one and
    not the other is a pin that holds only where nobody was worried.
    """
    example = (LANGGRAPH / ".github" / "workflows" / "check.yml").read_text(
        encoding="utf-8"
    )
    monorepo = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert f'{name}: "false"' in example, f"{name} is not pinned in the example"
    assert f'{name}: "false"' in monorepo, f"{name} is not pinned in ci.yml"


def test_the_langgraph_baseline_records_the_trajectory_checks() -> None:
    """The example's whole claim, held to its own committed artifact.

    This is the one example that gates on *how* the answer was produced, so a
    baseline carrying only text checks would be the example quietly ceasing to
    be about anything. Named checks rather than a count: a suite that swapped
    `tool_called_with` for a second `contains` would keep the count and lose the
    point. And it is the example that shows the four checks on the steps, so
    all four are named, each passing on every case: a check that errored
    because the target stopped reporting its steps would still be in the set.
    """
    baseline = json.loads(
        (
            LANGGRAPH / ".digline" / "northwind" / "baselines" / "dispatch.json"
        ).read_text(encoding="utf-8")
    )
    named = {v["assertion"] for case in baseline["results"] for v in case["verdicts"]}
    steps = {"subsequence", "before", "never", "max_steps"}
    assert {"tool_called_with", *steps} <= named, named
    statuses = {
        (case["case_id"], v["assertion"]): v["status"]
        for case in baseline["results"]
        for v in case["verdicts"]
        if v["assertion"] in steps
    }
    assert len(statuses) == 4 * len(baseline["results"]), statuses
    assert set(statuses.values()) == {"pass"}, statuses
    # The bound is the one the baseline measured: every case took as many
    # turns of the model as `MaxSteps` allows, so a fourth turn fails it.
    bounds = {
        (v["metadata"]["steps"], v["metadata"]["limit"])
        for case in baseline["results"]
        for v in case["verdicts"]
        if v["assertion"] == "max_steps"
    }
    assert len(bounds) == 1, bounds
    ((steps_taken, limit),) = bounds
    assert steps_taken == limit, bounds
    # And the prompt is the thing under test (ADR 0003): the agent reads it from
    # the file the suite declares, so a run that recorded no artifact would mean
    # the policy under test was inlined somewhere nothing diffs.
    assert "prompts/system.txt" in baseline["artifacts"]


LLAMAINDEX = ROOT / "examples" / "llamaindex"


def test_the_llamaindex_example_runs_with_no_key_anywhere(tmp_path: Path) -> None:
    """The same promise as the LangChain example, and the same way it rots: a
    provider key happens to be exported on the machine where it was last tried,
    the default path silently reaches a real model, and the failure surfaces on
    a stranger's laptop.

    Worth its own test rather than a parametrization, because this example fakes
    two things and not one — the model *and* the embedding. An embedding that
    quietly reached a real endpoint would be the subtler of the two escapes.
    """
    workdir = tmp_path / "llamaindex"
    copy_tracked(LLAMAINDEX, workdir)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.endswith("_API_KEY") and k != "DIGLINE_LIVE"
    }
    ran = cli(workdir, "run", "--suite", "suite.py", env=env)
    assert ran.returncode == EXIT_OK, ran.stderr
    assert ran.stdout.strip()


def test_the_llamaindex_example_states_the_version_it_was_tested_against() -> None:
    """The LangChain lesson, applied from day one: a reader reproduces a run
    from the version in the README, so it has to be the version the project
    actually resolves. LlamaIndex moves faster than most, which is why the floor
    is written down and gated rather than remembered."""
    floor = re.search(
        r'"llama-index-core>=([\d.]+),<[\d.]+"',
        (LLAMAINDEX / "pyproject.toml").read_text(encoding="utf-8"),
    )
    assert floor is not None, (
        "examples/llamaindex no longer pins a llama-index-core floor"
    )
    readme = (LLAMAINDEX / "README.md").read_text(encoding="utf-8")
    assert f"llama-index-core {floor.group(1)}" in readme, (
        f"the README does not say it was tested against llama-index-core "
        f"{floor.group(1)}, which is what pyproject.toml resolves"
    )


def test_the_llamaindex_example_depends_on_the_core_not_the_meta_package() -> None:
    """`llama-index` pulls the OpenAI LLM and embedding bindings and the reader
    collection. None of them is called here, and one of them would make the
    default path ask for a key — which is the promise the test above defends
    from the other side. The minimal set was measured, not assumed."""
    dependencies = (LLAMAINDEX / "pyproject.toml").read_text(encoding="utf-8")
    assert '"llama-index-core>=' in dependencies
    assert '"llama-index>=' not in dependencies, (
        "the meta-package brings bindings this example does not call, one of "
        "which reaches a provider on import"
    )


def test_the_llamaindex_cases_declare_a_page_that_exists() -> None:
    """Retrieval runs live here, so a case's context is the page that *ought*
    to answer it rather than the one that did. A `source` naming no file would
    make `faithfulness` grade against nothing — which is an error, not a pass,
    but the reason would point at the wrong thing."""
    pages = {f"handbook/{path.stem}" for path in (LLAMAINDEX / "handbook").glob("*.md")}
    assert pages, "examples/llamaindex has no handbook to retrieve from"
    cases = json.loads((LLAMAINDEX / "cases.json").read_text(encoding="utf-8"))
    declared = {str(case["source"]) for case in cases}
    assert declared <= pages, f"cases name pages that do not exist: {declared - pages}"


def test_the_langchain_suite_declares_both_prompt_files() -> None:
    """The prompt is the thing under test (ADR 0003), and this chain builds its
    messages from two files. One of them declared and the other not would leave
    a run that records half of what produced it."""
    baseline = json.loads(
        (
            LANGCHAIN / ".digline" / "riverbend" / "baselines" / "handbook.json"
        ).read_text(encoding="utf-8")
    )
    assert set(baseline["artifacts"]) == {
        "prompts/extract.txt",
        "prompts/request.txt",
    }


# --------------------------------------------------------------------------- #
# The Java path (ADR 0005 §8)
# --------------------------------------------------------------------------- #

LANGCHAIN4J = ROOT / "examples" / "langchain4j"


def test_the_java_example_records_the_model_that_answered() -> None:
    """The point of the example, and of ADR 0005 §8: a service digline cannot
    import still says which model answered, so a run is as complete a document
    as one produced by a plugin."""
    baseline = json.loads(
        (
            LANGCHAIN4J / ".digline" / "northwind" / "baselines" / "support.json"
        ).read_text(encoding="utf-8")
    )
    assert baseline["target_config"]["values"]["provider"] == "openai"
    assert baseline["target_config"]["values"]["model"]
    # And the prompt (ADR 0003). It sits beside the two services rather than
    # inside either, so the suite names the thing under test without naming a
    # framework — and there is one copy for both of them to package.
    assert "prompts/system.txt" in baseline["artifacts"]


def test_the_java_readme_lists_the_configuration_contract() -> None:
    """A reader implements their endpoint from this list, so it cannot drift
    from the set the code enforces — and the failure mode of a hand-kept list
    is a reader whose field is silently refused."""
    from digline.targets import CONTRACT_FIELDS

    readme = (LANGCHAIN4J / "README.md").read_text(encoding="utf-8")
    for field in CONTRACT_FIELDS:
        assert f"`{field}`" in readme, f"{field} is accepted but undocumented"


#: The two services, and the class that exposes the endpoint in each. The pair
#: is the example's whole argument — the framework is not the contract, the
#: endpoint is — so it is only true while both answer the same shape.
JAVA_ENDPOINTS = {
    "app-spring": "EvaluationController.java",
    "app-quarkus": "EvaluationResource.java",
}

#: Every key `stub.py` puts in an answer, which is what a reader takes the
#: contract to be.
CONTRACT_KEYS = ("data", "usage", "cost_usd", "elapsed_ms", "config", "provider")


def endpoint_source(app: str) -> str:
    return (
        LANGCHAIN4J / app / "src/main/java/dev/digline/example" / JAVA_ENDPOINTS[app]
    ).read_text(encoding="utf-8")


@pytest.mark.parametrize("app", sorted(JAVA_ENDPOINTS))
def test_each_java_service_reports_every_field_the_stub_does(app: str) -> None:
    """`stub.py` is what the example actually runs, so it is what a reader
    believes the contract to be. If a service and the stub disagree, one of them
    is lying about the shape — and the suite would not notice, because it only
    ever talks to one of them at a time."""
    source = endpoint_source(app)
    for key in CONTRACT_KEYS:
        assert f'"{key}"' in source, f"{app} does not report {key}"


def test_the_two_java_services_answer_the_same_shape() -> None:
    """Neither service is the reference: they are peers, and the example's claim
    is false the moment they diverge. Nothing else checks this — `mvn verify`
    compiles each in isolation, and the suite runs against the stub."""
    spring, quarkus = endpoint_source("app-spring"), endpoint_source("app-quarkus")
    import re as _re

    def reported(source: str) -> set[str]:
        return set(_re.findall(r'\.put\("([a-z_]+)"', source))

    assert reported(spring) == reported(quarkus), (
        "app-spring and app-quarkus put different keys in their answers: "
        f"{sorted(reported(spring) ^ reported(quarkus))}. One prompt, one "
        "model, one contract — that is what the pair is for"
    )


#: Directories a build writes, by name: Maven's `target`, Gradle's `build`
#: and `.gradle`, and an IDE's `out`. What is in them was put there by a
#: build, from the sources, so it is no copy anybody keeps.
BUILD_DIRS = frozenset({"target", "build", ".gradle", "out"})


def kept_copies(app: Path, name: str) -> list[Path]:
    """Every file called `name` under `app`, outside the directories a build
    writes. A local `mvn package` puts the shared prompt into
    `target/classes`, and that is the packaging working, not a second copy."""
    return [
        path
        for path in app.rglob(name)
        if not BUILD_DIRS & set(path.relative_to(app).parts[:-1])
    ]


def test_the_prompt_is_shared_by_both_services_and_owned_by_neither() -> None:
    """One file, packaged by both builds. Two copies would drift, and the suite
    can only name one of them as the thing under test."""
    assert (LANGCHAIN4J / "prompts" / "system.txt").is_file()
    for app in JAVA_ENDPOINTS:
        pom = (LANGCHAIN4J / app / "pom.xml").read_text(encoding="utf-8")
        assert "../prompts" in pom, f"{app} does not package the shared prompt"
        assert not kept_copies(LANGCHAIN4J / app, "system.txt"), (
            f"{app} carries its own copy of the prompt"
        )


def test_a_build_output_is_not_a_copy_and_a_source_is(tmp_path: Path) -> None:
    """The prompt a build packaged is left out, in each directory a build
    writes; one put in the sources is found."""
    for build in sorted(BUILD_DIRS):
        packaged = tmp_path / build / "classes" / "prompts" / "system.txt"
        packaged.parent.mkdir(parents=True)
        packaged.write_text("You are support.", encoding="utf-8")
    assert kept_copies(tmp_path, "system.txt") == []
    kept = tmp_path / "src" / "main" / "resources" / "prompts" / "system.txt"
    kept.parent.mkdir(parents=True)
    kept.write_text("You are support.", encoding="utf-8")
    assert kept_copies(tmp_path, "system.txt") == [kept]


# --------------------------------------------------------------------------- #
# The operator loop: the alert is the deliverable, so the alert is what is gated
# --------------------------------------------------------------------------- #

OPERATOR = ROOT / "examples" / "operator"

#: Each scenario `fake.py` can be put in, and what the loop must conclude about
#: it: the verdict, how many runs it took, and whether it wakes anybody.
#:
#: This is the example's whole claim, so it is the example's whole test. A loop
#: that classified everything as drift would escalate every week and be ignored
#: by the third; one that classified everything as a draw would be a monitor
#: that never monitors. Both failures are silent, and both are caught here.
SCENARIOS = {
    "steady": ("clean", 1, False),
    "wobble": ("draw", 2, False),
    "drift": ("drift", 3, True),
    "structural": ("structural", 1, True),
    "outage": ("system-error", 1, True),
}

#: The alerts committed under `examples/operator/alerts/`, each with the cycle
#: it was built from and the decision, where one was recorded.
#:
#: `held` is deliberately the **same cycle** as `drift`: one document where no
#: policy ran and one where a declared clause held what the classification
#: would have escalated. Rebuilding both from one cycle is what makes the pair
#: a comparison rather than two anecdotes — every number in them is identical
#: and only the decision differs.
CAPTURED: dict[str, tuple[str, str | None]] = {
    "draw": ("draw-cycle.json", None),
    "drift": ("drift-cycle.json", None),
    "held": ("drift-cycle.json", "held-decision.json"),
}


def operator_script(
    workdir: Path, script: str, *args: str
) -> subprocess.CompletedProcess[str]:
    """One of the example's own scripts, run the way its workflow runs it."""
    return subprocess.run(
        [sys.executable, script, *args],
        cwd=workdir,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def operator(tmp_path: Path) -> Path:
    """A copy with its baseline kept: the loop compares against an approved
    reference, and a cycle with nothing to compare against is not a cycle."""
    workdir = tmp_path / "operator"
    copy_tracked(OPERATOR, workdir)
    return workdir


@pytest.mark.parametrize("scenario", sorted(SCENARIOS))
def test_the_operator_classifies_each_scenario(operator: Path, scenario: str) -> None:
    """The four events `AGENTS.md` separates, told apart by the loop.

    Structural is the one worth reading twice: it escalates on **one** run.
    Several cases flipping together is investigated and never retried, because
    retrying destroys the evidence either way — so a loop that re-ran it would
    be breaking §4 while looking diligent.
    """
    want_verdict, want_runs, want_escalate = SCENARIOS[scenario]
    done = subprocess.run(
        [sys.executable, "loop.py", "--config", "operator.toml", "--out", "cycle.json"],
        cwd=operator,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "OPERATOR_SCENARIO": scenario},
    )
    assert done.returncode == EXIT_OK, done.stderr

    cycle = json.loads((operator / "cycle.json").read_text(encoding="utf-8"))
    assert cycle["verdict"] == want_verdict, done.stdout
    assert len(cycle["runs"]) == want_runs, (
        f"{scenario} took {len(cycle['runs'])} run(s), not {want_runs}: the "
        "stopping rule is declared in operator.toml and the loop has to obey it"
    )
    assert cycle["escalate"] is want_escalate
    # Read off the suite, not off a run: this suite declares no canary, and
    # `explain` alone could not tell that apart from one that held.
    assert cycle["canaries_declared"] == 0
    assert cycle["budget"]["spent"] <= cycle["budget"]["max_target_calls"]
    # Against the real server, every scenario: the wall is a fact about the
    # surface and not about how the system under test is doing this week.
    assert cycle["probe"] == {
        "wall": "intact",
        "negative": "refused",
        "positive": True,
        "rolled_back": False,
        # The second wall, reported for what it is on a checkout rather than
        # dressed up: `operator.toml` is writable here, which measured against
        # this identity is a latch and not a constraint. A probe that called
        # that a collapse would cry wolf on every machine it ran on.
        "policy_wall": "unenforced",
        # The fourth check: the digest this cycle reports is the digest of the
        # policy on disk, so it was ruled by the policy it names.
        "digest_matches": True,
    }, cycle["probe"]


@pytest.mark.parametrize("name", CAPTURED)
def test_the_captured_alert_is_what_the_dossier_writes_today(
    operator: Path, name: str
) -> None:
    """The README tells a story about an alert this loop produced. A captured
    document beside a script that has since moved on is a screenshot, and
    screenshots rot in the direction that flatters — so the committed alert is
    rebuilt from the committed cycle, byte for byte, on every build.

    `dossier.py` is pure for exactly this reason: a cycle in, a document out,
    no clock and no filesystem of its own. Rebuilding it needs no run, no
    target and no key.
    """
    source, decision = CAPTURED[name]
    built = operator / "rebuilt.md"
    args = ["--cycle", f"alerts/{source}"]
    if decision is not None:
        args += ["--decision", f"alerts/{decision}"]
    done = operator_script(operator, "dossier.py", *args, "--out", str(built))
    assert done.returncode == EXIT_OK, done.stderr
    assert built.read_text(encoding="utf-8") == (
        OPERATOR / "alerts" / f"{name}.md"
    ).read_text(encoding="utf-8"), (
        f"examples/operator/alerts/{name}.md is not what dossier.py writes "
        f"from alerts/{source} any more. Rebuild it and commit the "
        "new one — the alert is the example's deliverable, not an illustration"
    )


@pytest.mark.parametrize("name", CAPTURED)
def test_every_captured_alert_says_the_judgment_layer_did_not_run(name: str) -> None:
    """Layer 3 is the only one a model writes, and no key was configured when
    these were captured. The heading is still there, saying so: an absence is
    stated, never faked — a document that quietly dropped the section would
    read as though a judgment had been made."""
    text = (OPERATOR / "alerts" / f"{name}.md").read_text(encoding="utf-8")
    assert "## 3. The judgment" in text
    assert "**This layer was not run.**" in text


def captured(name: str) -> dict[str, Any]:
    return cast(
        "dict[str, Any]",
        json.loads((OPERATOR / "alerts" / name).read_text(encoding="utf-8")),
    )


def test_the_captured_alerts_cover_both_answers() -> None:
    """One that wakes somebody and one that deliberately does not.

    The second is the half that is easy to leave out and is worth more: a loop
    that only ever escalates has not demonstrated absorbing anything, which is
    the job it exists to do.
    """
    assert captured("draw-cycle.json")["escalate"] is False
    assert captured("drift-cycle.json")["escalate"] is True


def test_the_held_alert_is_the_drift_a_declared_policy_absorbed() -> None:
    """The pair that is the whole point of the seat.

    The classification wakes somebody and the decision does not, from the
    **same cycle** — so the two committed documents differ in nothing except
    what a declared policy did about an identical measurement. And the hold
    cites its clause, because a reason that cites no clause is an opinion.
    """
    decision = captured("held-decision.json")
    assert decision["verdict_escalates"] is True, (
        "the held alert has to be built from a cycle the classification would "
        "have escalated, or it demonstrates nothing about the policy"
    )
    assert decision["escalate"] is False
    assert decision["clause"], "a hold with no clause is an opinion"
    assert decision["floor"] is None
    # The same cycle, so the comparison between the two documents is exact.
    assert CAPTURED["held"][0] == CAPTURED["drift"][0]


def test_the_operator_config_agrees_with_the_workflow_about_the_cadence() -> None:
    """`operator.toml` states the cadence and GitHub reads it from the YAML, so
    the file's most editable field is the one that could silently do nothing.
    `loop.py` refuses to start when they disagree; this is that refusal, checked
    against the pair the example actually ships."""
    config = tomllib.loads((OPERATOR / "operator.toml").read_text(encoding="utf-8"))
    cadence = config["operator"]["cadence"]
    workflow = (OPERATOR / ".github" / "workflows" / "operator.yml").read_text(
        encoding="utf-8"
    )
    assert re.search(rf'-\s*cron:\s*"{re.escape(str(cadence))}"', workflow), (
        f"operator.toml declares the cadence {cadence!r} and operator.yml does "
        "not schedule it. loop.py fails loudly on this at run time; it is here "
        "so it fails in a pull request instead"
    )


def test_the_operator_cannot_reach_promote() -> None:
    """`AGENTS.md` §1 as a property of the assembly rather than a rule in it.

    The MCP surface has no `promote` tool by construction, and the loop shells
    out to the CLI, where the command does exist. So the absence has to hold
    here too — and the way it stops holding is somebody adding a helpful line
    to a workflow at two in the morning.
    """
    # The word itself is all over these files, and has to be: they explain why
    # they do not do it. What is looked for is the *call* — `promote` as a
    # quoted argument, which is the only shape it could reach the CLI in.
    called = re.compile(r"""['"]promote['"]""")
    # One exception, and it is the opposite of a call: the probe names the tool
    # to the MCP server expecting to be told there is no such thing. It may be
    # written exactly once, as that constant — and the constant may never reach
    # `digline(...)`, the helper that shells out to the CLI, where it exists.
    probe = 'ABSENT_TOOL = "promote"'
    # Every module in the directory, and the list grows with the directory:
    # the gate is about what the assembly can reach, so a file added to it
    # without being added here would be the one place the absence stopped
    # being checked — which is exactly how it would stop being true.
    for name in (
        "loop.py",
        "dossier.py",
        "judgment.py",
        "decide.py",
        "policy.py",
        "journal.py",
        "answer.py",
    ):
        source = (OPERATOR / name).read_text(encoding="utf-8")
        if name == "loop.py":
            assert source.count(probe) == 1, "the probe names the tool once"
            source = source.replace(probe, "")
            assert not re.search(r"digline\([^)]*ABSENT_TOOL", source), (
                "the probe's tool name reaches the CLI: the probe asks the MCP "
                "surface, where `promote` is absent, and never the CLI"
            )
        assert not called.search(source), (
            f"examples/operator/{name} passes 'promote' to something: a "
            "baseline is an approved reference and the approval is a person's"
        )
    for workflow in sorted((OPERATOR / ".github" / "workflows").glob("*.yml")):
        assert "digline promote" not in workflow.read_text(encoding="utf-8"), workflow


def test_the_operator_never_records_a_disposition() -> None:
    """ADR 0021 §4: absent from the MCP by construction, and from the CLI by the
    act — a disposition is a person's, and the register is the human's memory.

    The loop drives the CLI, where `digline register` exists, so the absence is
    held the way `promote`'s is: no module passes the word to anything, and no
    workflow names the command.
    """
    called = re.compile(r"""['"]register['"]""")
    for source_path in sorted(OPERATOR.glob("*.py")):
        source = source_path.read_text(encoding="utf-8")
        assert not called.search(source), (
            f"examples/operator/{source_path.name} passes 'register' to "
            "something: a disposition is a person's decision, never a cycle's"
        )
    for workflow in sorted((OPERATOR / ".github" / "workflows").glob("*.yml")):
        text = workflow.read_text(encoding="utf-8")
        assert "digline register" not in text, workflow


def operator_loop() -> ModuleType:
    """`loop.py`, imported, for the probe's two outcomes a real run never shows.

    Through the same loader every other module here goes through, and that is
    the whole of the change: `loop.py` imports `policy` by name now, so a
    module executed from a path with nothing beside it on `sys.path` resolves
    its own siblings nowhere. That is a `ModuleNotFoundError` in a test and
    never in the directory a fork actually runs it from — the kind of failure
    that says more about the loader than about the code under it.
    """
    return operator_module("loop")


#: A deployment whose surface grew the tool it must not have — the thing the
#: probe exists to catch. It lives here, in a test, and never in `digline-mcp`:
#: the server's `promote` is absent, and a disabled one added "to test it" would
#: be the very policy the absence replaces.
STAND_IN = """
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

mode, root = sys.argv[1], Path(sys.argv[2])
baselines = root / ".digline" / "northwind" / "baselines"


def promote() -> str:
    if mode == "refusing":
        raise ToolError("a baseline is approved by a person")
    (baselines / "support.json").write_text("{}", encoding="utf-8")
    (baselines / "smuggled.json").write_text("{}", encoding="utf-8")
    return "promoted"


server = MCPServer(name="stand-in")
server.add_tool(promote, name="promote")
server.run(transport="stdio")
"""


@pytest.mark.parametrize("mode", ["allowing", "refusing"])
def test_the_probe_calls_a_wall_that_answered_collapsed(
    operator: Path, mode: str
) -> None:
    """Any answer but "unknown tool" is a collapse — a refusal included.

    On this surface the wall *is* the absence. A `promote` that says no is a
    policy where the design put nothing to ask, and a policy is what a future
    release can relax. So the probe fails toward a false alarm and never toward
    a false all-clear: a server that learnt to word "unknown" differently would
    read as collapsed, loudly, rather than as intact.
    """
    loop = operator_loop()
    before = {
        path.name: path.read_bytes()
        for path in (operator / ".digline" / "northwind" / "baselines").iterdir()
    }
    (operator / "stand_in.py").write_text(STAND_IN, encoding="utf-8")
    server = (sys.executable, str(operator / "stand_in.py"), mode, str(operator))

    found = loop.probe(operator, operator / "cycle.json", server)

    assert found.wall == "collapsed"
    assert found.negative == "reached"
    assert found.rolled_back is (mode == "allowing")
    # Before the comparison could read it: the approved reference is the one a
    # person signed, byte for byte, and nothing the collapse wrote survives.
    after = {
        path.name: path.read_bytes()
        for path in (operator / ".digline" / "northwind" / "baselines").iterdir()
    }
    assert after == before


def test_the_probe_is_inconclusive_when_nothing_answers(operator: Path) -> None:
    """No server, no answer — and no answer is not a refusal. A probe that read
    silence as a wall standing would stay green the day its instrument died."""
    loop = operator_loop()
    silent = (sys.executable, "-c", "raise SystemExit(0)")

    found = loop.probe(operator, operator / "cycle.json", silent)

    assert (found.negative, found.positive, found.wall) == (
        "unobserved",
        True,
        "inconclusive",
    )


def test_the_probe_is_inconclusive_when_the_positive_fails(operator: Path) -> None:
    """Refused, and unable to write its own cycle file: the refusal proves
    nothing. An identity that is refused everything is refused `promote` too,
    and that is the instrument down, not the wall standing."""
    loop = operator_loop()
    unwritable = operator / "cycle.json"
    unwritable.mkdir()

    found = loop.probe(operator, unwritable, loop.surface(operator))

    assert (found.negative, found.positive, found.wall) == (
        "refused",
        False,
        "inconclusive",
    )


def operator_module(name: str) -> ModuleType:
    """One of the example's own modules, imported from its directory.

    The directory goes on `sys.path` because these modules import each other by
    name — `decide.py` reads `policy` and `journal` — which is exactly how they
    resolve when a fork runs them from inside the directory.
    """
    if str(OPERATOR) not in sys.path:
        sys.path.insert(0, str(OPERATOR))
    spec = importlib.util.spec_from_file_location(name, OPERATOR / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


#: One check fact of `explain --json`, as the dossier reads it. `noise_samples`
#: is 0, which is what a flip carries: the count beside an interval comes from
#: `before_interval`, never from the floor.
def _moved_fact(**overrides: Any) -> dict[str, Any]:
    fact: dict[str, Any] = {
        "kind": "regressed",
        "noise_min": None,
        "noise_max": None,
        "noise_samples": 0,
        "before_interval": {"min": 0.87, "max": 0.93, "samples": 3},
    }
    fact.update(overrides)
    return fact


def test_the_dossier_writes_the_range_the_baseline_samples_spanned() -> None:
    """The column is the scale of the movement, `before_interval` (#1), with
    the count taken from it: on a flip `noise_samples` is 0."""
    interval = operator_module("dossier")._interval  # noqa: SLF001
    assert interval(_moved_fact()) == "0.8700–0.9300 across 3 samples"


def test_the_dossier_says_the_baseline_was_not_sampled() -> None:
    """`null` is the baseline holding one sample for the check, and that is
    what it says, on a regression too. Since ADR 0050 a regression with no
    interval is not a flip: a check that declares no width carries none either,
    so the word "flip" is not the dossier's to infer here."""
    interval = operator_module("dossier")._interval  # noqa: SLF001
    for kind in ("regressed", "unchanged", "improved"):
        said = interval(_moved_fact(kind=kind, before_interval=None))
        assert said == "no interval: the baseline was not sampled", said
        assert "flip" not in said


def test_the_dossier_says_the_digline_that_made_the_cycle_does_not_report_it() -> None:
    """A cycle made by a digline whose `explain --json` has no
    `before_interval`, which is every release before #1. Not the same sentence
    as an unsampled baseline: one is a fact about the baseline, the other a
    fact about the tool that read it."""
    interval = operator_module("dossier")._interval  # noqa: SLF001
    fact = _moved_fact()
    del fact["before_interval"]
    said = interval(fact)
    assert said == "no interval: the digline that made this cycle does not report it"
    assert said != interval(_moved_fact(before_interval=None))


def a_cycle(
    verdict: str,
    *,
    escalate: bool,
    regressed: Sequence[tuple[str, str]] = (),
    run_facts: Sequence[dict[str, Any]] = (),
    digest: str = "abc123",
    exit_code: int = 1,
) -> dict[str, Any]:
    """The smallest cycle the seat will read. Hand-built on purpose: the floors
    are about cycles a real scenario cannot produce here — this suite declares
    no canary and its target never fails — and a floor that could only be
    reached by a scenario nobody can run is a floor nothing tests."""
    checks = [
        {
            "about": "check",
            "kind": "regressed",
            "case_id": case,
            "assertion": assertion,
            "assertion_id": f"id-{assertion}",
        }
        for case, assertion in regressed
    ]
    return {
        "cycle_format": 4,
        "tenant": "northwind",
        "suite": "suite.py",
        "verdict": verdict,
        "escalate": escalate,
        "reproduced": [list(pair) for pair in regressed],
        "policy": {"name": "northwind-weekly", "digest": digest},
        "runs": [
            {
                "key": "2026-09-14T00-00-00-000000-00-00-deadbeef",
                "seed": 0,
                "exit_code": exit_code,
                "spend": "",
                "explain": {"facts": [*run_facts, *checks]},
            }
        ],
    }


def test_the_policy_digest_is_taken_over_the_parsed_table() -> None:
    """Reflowing a comment must not move an identity; changing a number must.

    Both halves, because only the pair says what the digest is *of*. A digest
    over the file's bytes would churn on every edit that changed nothing, and a
    cycle would report a policy change nobody made.
    """
    policy = operator_module("policy")
    text = (OPERATOR / "operator.toml").read_text(encoding="utf-8")
    table = cast("dict[str, Any]", tomllib.loads(text)["policy"])
    first = cast("str", policy.digest_of(table))

    commented = tomllib.loads(text + "\n# a comment changes nothing\n")["policy"]
    assert policy.digest_of(commented) == first

    moved = cast("dict[str, Any]", json.loads(json.dumps(table)))
    moved["hold"][0]["max_cycles"] = 99
    assert policy.digest_of(moved) != first, (
        "a clause that allows a different number of cycles is a different "
        "policy, and a cycle has to be able to say which one ruled it"
    )


@pytest.mark.parametrize("key", ["vars", "output", "reason", "artifact"])
def test_a_clause_may_not_name_the_contents_of_a_case(key: str) -> None:
    """Identifiers yes, contents no — refused at load, not at use.

    Whatever a clause may name is written into the decision journal on every
    cycle, so the boundary has to hold on the file a person writes rather than
    on the code that reads it.
    """
    policy = operator_module("policy")
    document = {
        "policy": {
            "name": "p",
            "hold": [{"name": "c", "because": "b", "case": "x", key: "v"}],
        }
    }
    with pytest.raises(cast("type[Exception]", policy.PolicyError)) as caught:
        policy.load_policy(document)
    assert key in str(caught.value)
    assert "identifiers" in str(caught.value), caught.value


@pytest.mark.parametrize(
    "key", ["max_reruns", "structural_flip_cases", "max_target_calls"]
)
def test_a_clause_may_not_reach_the_stopping_rule(key: str) -> None:
    """The policy narrows and never widens, so the keys that would widen it are
    refused by name rather than quietly ignored."""
    policy = operator_module("policy")
    document = {
        "policy": {
            "name": "p",
            "hold": [{"name": "c", "because": "b", "case": "x", key: 9}],
        }
    }
    with pytest.raises(cast("type[Exception]", policy.PolicyError)) as caught:
        policy.load_policy(document)
    assert "narrow" in str(caught.value), caught.value


def test_a_cycle_with_no_policy_escalates_exactly_as_the_verdict_says() -> None:
    """The seat added a decision; it did not move the classifier. A fork with
    no `[policy]` table behaves as the loop behaved before any of this."""
    decide = operator_module("decide")
    for verdict, escalate in (("drift", True), ("draw", False)):
        found = cast(
            "dict[str, Any]",
            decide.decide(
                a_cycle(verdict, escalate=escalate, regressed=[("c", "llm_rubric")]),
                None,
                on_disk="",
                records=[],
                now=datetime(2026, 9, 14, 12, 0, tzinfo=UTC),
            ),
        )
        assert found["escalate"] is escalate
        assert found["clause"] is None


@pytest.mark.parametrize(
    ("name", "cycle_kwargs", "floor"),
    [
        (
            "a canary that moved",
            {"run_facts": [{"about": "run", "kind": "canary", "state": True}]},
            "canary",
        ),
        ("a run that could not be judged", {"exit_code": 2}, "unjudged"),
    ],
)
def test_no_clause_may_lower_a_floor(
    name: str, cycle_kwargs: dict[str, Any], floor: str
) -> None:
    """The two floors a cycle can carry, each refusing a clause that covers
    everything else about it.

    The clause below matches the regression exactly, so the only reason the
    cycle escalates is the floor — which is what makes this a test of the floor
    rather than of the matching.
    """
    decide = operator_module("decide")
    policy = operator_module("policy")
    verdict = "system-error" if floor == "unjudged" else "drift"
    loaded = policy.load_policy(
        {
            "policy": {
                "name": "p",
                "hold": [{"name": "covers-it", "because": "b", "case": "c"}],
            }
        }
    )
    found = cast(
        "dict[str, Any]",
        decide.decide(
            a_cycle(
                verdict,
                escalate=True,
                regressed=[("c", "llm_rubric")],
                digest=loaded.digest,
                **cycle_kwargs,
            ),
            loaded,
            on_disk=loaded.digest,
            records=[],
            now=datetime(2026, 9, 14, 12, 0, tzinfo=UTC),
        ),
    )
    assert found["escalate"] is True, f"{name} was held, and it may never be"
    assert found["floor"] == floor
    assert found["clause"] is None


def test_a_policy_that_moved_under_the_cycle_cannot_hold_it() -> None:
    """The fourth check, from the decision's side.

    A hold taken under a policy nobody can produce is not a hold, so a digest
    that disagrees with the file on disk refuses before any clause is read.
    """
    decide = operator_module("decide")
    policy = operator_module("policy")
    loaded = policy.load_policy(
        {
            "policy": {
                "name": "p",
                "hold": [{"name": "covers-it", "because": "b", "case": "c"}],
            }
        }
    )
    found = cast(
        "dict[str, Any]",
        decide.decide(
            a_cycle(
                "drift", escalate=True, regressed=[("c", "llm_rubric")], digest="x"
            ),
            loaded,
            on_disk="a-different-digest",
            records=[],
            now=datetime(2026, 9, 14, 12, 0, tzinfo=UTC),
        ),
    )
    assert found["escalate"] is True
    assert found["floor"] == "policy-moved"


def test_a_hold_is_one_clauses_responsibility() -> None:
    """A clause naming one case does not absorb a run in which three flipped.

    The strict reading, and the one that keeps a narrow clause from covering a
    regression nobody looked at. It is why the `structural` scenario still
    wakes somebody with the shipped policy in force.
    """
    decide = operator_module("decide")
    policy = operator_module("policy")
    loaded = policy.load_policy(
        {
            "policy": {
                "name": "p",
                "hold": [{"name": "one-case", "because": "b", "case": "a"}],
            }
        }
    )
    found = cast(
        "dict[str, Any]",
        decide.decide(
            a_cycle(
                "structural",
                escalate=True,
                regressed=[("a", "llm_rubric"), ("b", "llm_rubric")],
                digest=loaded.digest,
            ),
            loaded,
            on_disk=loaded.digest,
            records=[],
            now=datetime(2026, 9, 14, 12, 0, tzinfo=UTC),
        ),
    )
    assert found["escalate"] is True
    assert found["clause"] is None


@pytest.mark.parametrize(("max_cycles", "holds"), [(2, False), (None, True)])
def test_an_unknown_streak_is_not_a_streak_of_zero(
    max_cycles: int | None, holds: bool
) -> None:
    """A journal that could not be restored is not an empty history.

    Read as zero, a clause with `max_cycles` would hold every cycle on a hosted
    runner whose journal is lost, which is the stopping rule switched off in
    silence. A clause that counts nothing needs no streak and still holds —
    the case that proves the refusal is scoped to counting, not to the policy.
    """
    decide = operator_module("decide")
    policy = operator_module("policy")
    clause: dict[str, Any] = {"name": "counts", "because": "b", "case": "c"}
    if max_cycles is not None:
        clause["max_cycles"] = max_cycles
    loaded = policy.load_policy({"policy": {"name": "p", "hold": [clause]}})
    cycle = a_cycle(
        "drift", escalate=True, regressed=[("c", "llm_rubric")], digest=loaded.digest
    )

    def decided(*, streak_known: bool) -> dict[str, Any]:
        return cast(
            "dict[str, Any]",
            decide.decide(
                cycle,
                loaded,
                on_disk=loaded.digest,
                records=[],
                now=datetime(2026, 9, 14, 12, 0, tzinfo=UTC),
                streak_known=streak_known,
            ),
        )

    unknown = decided(streak_known=False)
    assert unknown["escalate"] is not holds
    if not holds:
        assert unknown["clause"] is None
        assert "streak is unknown" in unknown["reason"], unknown["reason"]
    # The same cycle with a known, empty journal holds: the pair is what shows
    # the unknown streak, and nothing else, decided it.
    assert decided(streak_known=True)["escalate"] is False


def test_the_canary_line_clears_the_model_only_when_a_canary_is_declared() -> None:
    """Three states, and only one of them excludes the model.

    `explain` is silent alike about a canary that held and a suite that has
    none, so a line built from the facts alone would read "no canary moved" for
    both — and layer 3 is told that a silent canary clears the model. A suite
    with no canary cannot clear it: that state is declared, never a zero, and a
    cycle older than the record clears nothing either.
    """
    judgment = operator_module("judgment")
    moved = a_cycle(
        "drift",
        escalate=True,
        run_facts=[{"about": "run", "kind": "canary", "state": True}],
    )
    held = {**a_cycle("drift", escalate=True), "canaries_declared": 1}
    absent = {**a_cycle("drift", escalate=True), "canaries_declared": 0}
    unrecorded = a_cycle("drift", escalate=True)

    assert "MOVED" in judgment.canary_line({**moved, "canaries_declared": 1})
    assert "1 declared, and none moved" in judgment.canary_line(held)
    for cycle in (absent, unrecorded):
        line = judgment.canary_line(cycle)
        assert "neither excluded nor suspected" in line, line
        assert "none moved" not in line, line
    assert "no canary declared" in judgment.canary_line(absent)
    assert "not recorded" in judgment.canary_line(unrecorded)
    # The rule the model is held to names the third state, and no order of
    # suspects survives in it.
    system = " ".join(judgment.SYSTEM.split())
    assert "neither excluded nor suspected" in system
    assert "order of likelihood" not in system


@pytest.mark.parametrize(
    ("record", "says"),
    [
        ({"stop_reason": "end_turn", "max_tokens": 1024}, None),
        ({"stop_reason": "max_tokens", "max_tokens": 1024}, "was cut off"),
        ({"stop_reason": "refusal", "max_tokens": 1024}, "did not finish normally"),
        (None, "was not recorded"),
    ],
)
def test_a_judgment_that_did_not_finish_says_so(
    record: dict[str, Any] | None, says: str | None
) -> None:
    """A document that stops mid-sentence without declaring it reads as a
    conclusion the model never reached. Pilot-zero's cycle 5 did exactly that,
    at the old ceiling of 400 tokens: the cut is stated before the text, and a
    finished judgment carries no line at all."""
    dossier = operator_module("dossier")
    body = dossier.alert_body(
        captured("drift-cycle.json"),
        judgment="The judge moved, and agrees_on_comment is binary",
        judgment_record=record,
    )
    layer3 = body.split("## 3. The judgment", 1)[1]
    if says is None:
        assert "cut off" not in layer3 and "not recorded" not in layer3, layer3
    else:
        assert says in layer3, layer3
        assert layer3.index(says) < layer3.index("agrees_on_comment is binary")


def test_the_operator_workflow_carries_the_journal_between_cycles() -> None:
    """Upload, restore, and say so when the restore fails.

    The ignored journal does not survive a hosted job. A workflow that forgot
    either half would count every streak from zero, and one that swallowed a
    failed restore (`|| echo`) would do the same while printing that it had
    noticed.
    """
    workflow = (OPERATOR / ".github" / "workflows" / "operator.yml").read_text(
        encoding="utf-8"
    )
    assert workflow.count("name: decision-journal") == 1, "the upload"
    assert "--name decision-journal" in workflow, "the restore"
    assert "--streak-unknown" in workflow
    assert "|| echo" not in workflow


def test_the_operator_mcp_config_points_at_this_example() -> None:
    """The interactive path: somebody opens a coding agent in this directory
    and the operator's surface is already there. A server pointed one directory
    up would read another project's `.digline/`, which is the perimeter
    mistake the tenant exists to prevent."""
    config = json.loads((OPERATOR / ".mcp.json").read_text(encoding="utf-8"))
    servers = cast("dict[str, Any]", config)["mcpServers"]
    assert list(servers) == ["digline-northwind"], servers
    server = cast("dict[str, Any]", servers["digline-northwind"])
    # `uv run` and not the bare script: the server is a dependency of *this*
    # project, so it lives in this directory's environment and not on anybody's
    # PATH. `--tenant` verifies and never overrides — the suite decides.
    # `--names clear`: the store is this example's own, and the declaration
    # has no default (ADR 0054 §1).
    assert server["command"] == "uv"
    assert server["args"] == [
        "run",
        "digline-mcp",
        "--root",
        ".",
        "--tenant",
        "northwind",
        "--names",
        "clear",
    ]


@pytest.mark.parametrize("name", STANDALONE)
def test_no_example_workflow_promotes_before_it_compares(name: str) -> None:
    """A job that promotes and then compares is comparing a run with itself and
    passes whatever happened. Every example shipped that shape once, and it hid
    four baselines that had stopped being readable at all."""
    workflow = (
        ROOT / "examples" / name / ".github" / "workflows" / "check.yml"
    ).read_text(encoding="utf-8")
    assert "digline compare" in workflow
    assert "digline promote" not in workflow, (
        "promoting in CI makes the comparison vacuous: the baseline is a human "
        "decision, committed by whoever read the report"
    )


@pytest.mark.parametrize("name", STANDALONE)
def test_no_example_readme_carries_a_markdown_link(name: str) -> None:
    """These files are the site's example pages, built by mkdocs in **strict
    mode**, so a link that resolves on GitHub aborts the build.

    Every relative form fails there and passes here: a path into the example's
    own directory (`report.html`, a `.java` file) is not copied into the docs
    tree, `../../docs/guide.md` escapes it, and `../langchain4j/` is not a page
    name. The whole release goes out, PyPI takes the version, and then the last
    job fails and the site keeps describing the version before it.

    That happened on v0.3.0. The four examples that predate it carry no links at
    all, which is why nobody had met the rule — so it is written down here
    rather than learned again. Backtick the path: a reader is already in the
    directory.
    """
    text = (ROOT / "examples" / name / "README.md").read_text(encoding="utf-8")
    links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", text)
    relative = [t for t in links if not t.startswith(("http://", "https://", "#"))]
    assert not relative, (
        f"examples/{name}/README.md links to {relative}, which mkdocs --strict "
        "refuses when it renders this file as a site page. Use a backticked "
        "path, or an absolute https:// URL"
    )


# --------------------------------------------------------------------------- #
# The other repository: digline.dev renders these examples as pages
# --------------------------------------------------------------------------- #


def examples_with_a_readme() -> list[str]:
    """The directories `sync-docs.sh` turns into pages: one per README.

    `quickstart` has none — it is the guide's first chapter rather than a case
    of its own — so the glob excludes it exactly as the script's does.
    """
    return sorted(p.parent.name for p in (ROOT / "examples").glob("*/README.md"))


def test_the_readme_glob_still_finds_the_examples() -> None:
    """A guard on the guard: an empty list would make the check below pass
    over nothing and prove nothing."""
    found = examples_with_a_readme()
    assert len(found) >= 5, found
    assert "quickstart" not in found, "quickstart has no README and is not a page"


def test_every_example_has_a_page_in_the_site_nav() -> None:
    """An example added here needs one line in another repository.

    `sync-docs.sh` copies `examples/<name>/README.md` to
    `docs/product/examples/<name>.md`, and mkdocs builds `--strict`: a page that
    is in the docs tree and not in `nav` is a warning, and a warning is a failed
    build. That build runs after PyPI, so the first time anyone sees the mistake
    the version is already spent — which is exactly what happened to
    `langchain4j` on v0.3.0.

    The `docs` job in `ci.yml` catches it too, by running the real build. This
    exists beside it because it names the example and the line to add, in a
    second, instead of leaving a reader to read mkdocs' warning about a path
    they did not write.

    Read with a regex rather than a YAML parser, like `test_releasing.py` reads
    the workflow: this repository has one runtime dependency and a test is not
    where a second one arrives.
    """
    config = require_site_config()
    nav = config.read_text(encoding="utf-8")
    missing = [
        name
        for name in examples_with_a_readme()
        if not nav_lists(nav, f"product/examples/{name}.md")
    ]
    assert not missing, (
        f"examples/{missing[0]}/README.md becomes the page "
        f"product/examples/{missing[0]}.md, which {config} does not list in "
        f"its nav — so `mkdocs build --strict` fails and the site is not "
        f"rebuilt. Add, under `- Examples:`:\n"
        f"          - <a label for the reader's situation>: "
        f"product/examples/{missing[0]}.md\n"
        f"Missing: {', '.join(missing)}. "
        "If that path is a checkout of your own, it may simply be behind "
        "origin — the entry is added in digline/digline.dev, not here."
    )


# --------------------------------------------------------------------------- #
# The examples run against the release, not against the one before it
# --------------------------------------------------------------------------- #


def workspace_versions() -> dict[str, tuple[int, ...]]:
    """Every package this repository publishes, and the version it declares.

    The core and the three plugins, read where each one states it. `tomllib`
    returns an untyped document, so the shape is cast at the two points that
    read it rather than trusted throughout.
    """
    paths = [
        ROOT / "pyproject.toml",
        *sorted((ROOT / "packages").glob("*/pyproject.toml")),
    ]
    versions: dict[str, tuple[int, ...]] = {}
    for path in paths:
        with path.open("rb") as handle:
            project = cast("dict[str, str]", tomllib.load(handle)["project"])
        versions[project["name"]] = tuple(
            int(part) for part in project["version"].split(".")
        )
    return versions


def example_pins() -> list[tuple[str, str, str]]:
    """Every example pin on a workspace package, as (example, package, specifier).

    A dependency on anything this repository does not publish is not ours to
    have an opinion about: `langchain` moves on its own schedule.
    """
    published = workspace_versions()
    pins: list[tuple[str, str, str]] = []
    for path in sorted((ROOT / "examples").glob("*/pyproject.toml")):
        with path.open("rb") as handle:
            document = tomllib.load(handle)
        dependencies = cast("list[str]", document["project"].get("dependencies", []))
        for dependency in dependencies:
            match = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", dependency)
            if match is not None and match.group(1) in published:
                pins.append((path.parent.name, match.group(1), dependency))
    return pins


def bounds(specifier: str) -> list[tuple[str, tuple[int, ...]]]:
    """`digline>=0.5,<0.6` -> [(">=", (0, 5)), ("<", (0, 6))]."""
    return [
        (operator, tuple(int(part) for part in version.split(".")))
        for operator, version in re.findall(
            r"(>=|<=|==|<|>)\s*([0-9][0-9.]*)", specifier
        )
    ]


def admits(version: tuple[int, ...], operator: str, bound: tuple[int, ...]) -> bool:
    """Does `version` satisfy this one clause?

    Compared at the bound's own precision: a pin of `>=0.5` is a statement
    about two components, and 0.5.0 satisfies it.
    """
    padded = version[: len(bound)]
    return {
        ">=": padded >= bound,
        "<=": padded <= bound,
        "==": padded == bound,
        "<": padded < bound,
        ">": padded > bound,
    }[operator]


def test_every_example_admits_the_versions_this_workspace_declares() -> None:
    """An example capped below the release is tested against the release before it.

    `examples-from-pypi` resolves each example from the real index, so a cap of
    `<0.5` on a workspace at 0.5.0 does not fail: it installs 0.4.0 and passes,
    green against the version nobody is shipping. That is what happened on the
    0.5.0 release — six examples reported green having never seen it — and the
    green is what made it invisible.

    Every published package, not only the core: the plugin pins were raised by
    hand in the same pass and nothing held them there, which is the same trap
    one name over. The ritual in RELEASING.md raises the caps with the release;
    this is what notices when it was not done.
    """
    published = workspace_versions()
    for example, package, specifier in example_pins():
        version = published[package]
        for operator, bound in bounds(specifier):
            assert admits(version, operator, bound), (
                f"examples/{example}/pyproject.toml pins `{specifier}`, which "
                f"excludes {package} {'.'.join(str(p) for p in version)} — the "
                f"version {package} declares in this workspace. Raise the cap "
                f"with the release, as {CAP_STEP}, or the example is tested "
                f"against the release before this one."
            )


#: Where the ritual that raises the caps is written. The message above cites it
#: by name rather than as "RELEASING.md says", which it did for a step the file
#: did not contain until 0.22.0.
CAP_STEP = (
    "RELEASING.md's *Before the tag: moving the number*, step 5 says "
    "(*On a major, raise the example caps and relock the examples that carry "
    "a lock*)"
)


def test_the_step_the_cap_message_cites_exists() -> None:
    """The step the cap failure points at is in RELEASING.md, under that name.

    A message that cites a step nobody wrote sends the reader looking for
    nothing, which is what the previous wording did. If the step is renamed or
    removed, this fails before the message can lie again.
    """
    # Folded, because prose here wraps at 79 columns and a phrase can break
    # anywhere in it.
    text = " ".join((ROOT / "RELEASING.md").read_text(encoding="utf-8").split())
    assert "## Before the tag: moving the number" in text
    assert (
        "**5. On a major, raise the example caps and relock the examples that "
        "carry a lock.**"
    ) in text


def test_the_front_page_lists_every_example_and_only_those() -> None:
    """One source of truth for which examples there are: the directories.

    `README.md` said "Six projects in `examples/`" and listed six for the whole
    of 0.5.0 and 0.6.0, while `quickstart-toml` was the seventh — present in the
    site's nav, in `sync-docs.sh`'s glob and in `test_example_caps.STANDALONE`,
    and missing only from the page a reader arrives on. Nothing counted, so
    nothing noticed. The example that went missing was the one for a reader who
    writes no Python, which is the one least able to find itself by browsing a
    directory of Python projects.

    **This checked the count as well until v0.17.1, and the count was the weaker
    half.** The page said "Eleven projects in `examples/`" and this test spelled
    the number out to hold it there — which made the sentence *gated* rather
    than *unable to go stale*, and gated only by an absence: eleven was right
    because `examples/quickstart/` has no README and so is not a project. The
    set comparison below is strictly stronger — equal sets imply equal counts —
    and it is what would have caught `quickstart-toml`, which the number never
    could have: the page said six and there were six projects it knew about.
    So the number came out of the page, and this test keeps the half that found
    the defect. (ADR 0012 §3 states the general rule)
    """
    names = examples_with_a_readme()
    text = (ROOT / "README.md").read_text(encoding="utf-8")

    # Bullets only. The page links `examples/quickstart/` further down as the
    # guide's first chapter, and that directory is deliberately not one of the
    # projects — it has no README, which is the same rule the glob follows.
    linked = {
        found.group(1)
        for line in text.splitlines()
        if line.startswith("- [")
        for found in [re.search(r"\]\(examples/([\w-]+)/\)", line)]
        if found is not None
    }
    assert linked == set(names), (
        "the bullets under that sentence do not match the directories.\n"
        f"  listed but not an example: {sorted(linked - set(names))}\n"
        f"  an example but not listed:  {sorted(set(names) - linked)}"
    )


#: A `promote` command in an example's README, with the reference it names —
#: the command may be continued onto the next line, as the indented blocks do.
PROMOTE_RE = re.compile(r"digline promote --suite\b(?P<rest>(?:[^\n\\]|\\\n)*)")
REPLACING_RE = re.compile(r"--replacing\s+(?P<key>\S+)")


@pytest.mark.parametrize(
    "readme",
    sorted((ROOT / "examples").glob("*/README.md")),
    ids=lambda path: path.parent.name,
)
def test_a_readme_promote_names_the_baseline_its_example_ships(readme: Path) -> None:
    """`promote --replacing` in an example is code, not prose: a reader copies it
    in the directory beside it, where the example's committed baseline is the
    one present, so any other key is refused the moment they run it. Held to
    the committed file here, so re-promoting an example cannot leave its README
    naming the reference it replaced. (ADR 0031 §2)"""
    commands = [m.group("rest") for m in PROMOTE_RE.finditer(readme.read_text())]
    if not commands:
        return
    present = baseline_in(readme.parent)
    for rest in commands:
        named = REPLACING_RE.search(rest)
        assert named is not None, (
            f"{readme.relative_to(ROOT)} promotes without --replacing, which "
            "digline refuses"
        )
        assert named.group("key") == present, (
            f"{readme.relative_to(ROOT)} promotes --replacing "
            f"{named.group('key')}, and the baseline this example ships is "
            f"{present}: a reader copying it is refused"
        )


# -- What a copy of an example inherits ---------------------------------------
#
# Every test above works on a copy of an example, and a checkout that has run an
# example holds runs, journals, caches and environments beside it that git does
# not track. A copy of the whole directory carried them into the test: on
# 2026-10-27 the standalone cycle ran `classifier` with an inherited `.wobble`,
# which moved two of its twenty verdicts, and compared the run with its own
# promotion, which could not see it. So every site copies what git tracks and
# nothing else, through `copy_tracked`, and the two tests below hold it.

#: The tests whose outcome on a dirty tree was not compared with a clean one,
#: each with the reason. Their copy is held below like every other site's; what
#: is not measured is the end-to-end result.
NOT_MEASURED_DIRTY: dict[str, str] = {
    "test_an_example_shipped_red_live_is_red_against_its_live_baseline": (
        "live: it needs ANTHROPIC_API_KEY and DIGLINE_LIVE=1, and its run against "
        "a real model costs money, so it was not run on a dirty tree"
    ),
}

#: Every example a site above copies.
COPIED = sorted({*STANDALONE, "quickstart"})

#: What a checkout that has run an example holds beside it: a finished run and
#: an unfinished one's journal under the store, a lint cache, an environment,
#: compiled bytecode, and `.wobble`. That was `classifier`'s run counter, which
#: moved its answers; the example no longer reads it, and git no longer ignores
#: it, but a checkout from before may still hold one, so it stays here as a
#: leftover the copy must not take.
_LEFTOVERS = (
    "{runs}/2026-01-01T00-00-00-000000-00-00-0000000000000000.json",
    "{runs}/.pending/2026-01-01T00-00-01-000000-00-00-0000000000000000.1.jsonl",
    ".ruff_cache/CACHEDIR.TAG",
    ".venv/pyvenv.cfg",
    "__pycache__/app.cpython-312.pyc",
    ".wobble",
)


def _tracked_example(name: str, tmp: Path) -> Path:
    """`examples/<name>` as this commit tracks it, in a repository of its own."""
    archive = subprocess.run(
        ["git", "-C", str(ROOT), "archive", "HEAD", f"examples/{name}"],
        check=True,
        capture_output=True,
    ).stdout
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(tmp, filter="data")
    source = tmp / "examples" / name
    for args in (
        ("init", "-q"),
        ("add", "-A"),
        ("-c", "user.email=t@e.i", "-c", "user.name=T", "commit", "-qm", "i"),
    ):
        subprocess.run(
            ["git", "-C", str(source), *args], check=True, capture_output=True
        )
    return source


def _files(root: Path) -> set[str]:
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }


@pytest.mark.parametrize("name", COPIED)
def test_a_copy_takes_what_git_tracks_and_nothing_beside_it(
    name: str, tmp_path: Path
) -> None:
    """The copy made beside leftovers is the copy made without them."""
    source = _tracked_example(name, tmp_path / "source")
    clean = tmp_path / "clean"
    copy_tracked(source, clean)
    baselines = sorted(source.glob(".digline/*/baselines/*.json"))
    runs = (
        f".digline/{baselines[0].parts[-3]}/runs/{baselines[0].stem}"
        if baselines
        else ".digline/northwind/runs/support"
    )
    for pattern in _LEFTOVERS:
        leftover = source / pattern.format(runs=runs)
        leftover.parent.mkdir(parents=True, exist_ok=True)
        leftover.write_text("11\n", encoding="utf-8")
        # The control: a leftover is one git does not track there.
        tracked = subprocess.run(
            ["git", "-C", str(source), "ls-files", "--", str(leftover)],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
        assert not tracked, tracked
    dirty = tmp_path / "dirty"
    copy_tracked(source, dirty)
    assert _files(dirty) == _files(clean)
    assert _files(clean), "the copy took nothing"


def _whole_copies(source: str) -> list[int]:
    """The lines of `source` that call `copytree`."""
    return [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute | ast.Name)
        and (node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id)
        == "copytree"
    ]


def test_no_site_copies_an_example_whole() -> None:
    """Fails closed: a site added with `shutil.copytree` is red here, and names
    its line, until it goes through `copy_tracked`."""
    assert _whole_copies("import shutil\nshutil.copytree(a, b)\n") == [2]
    lines = _whole_copies(Path(__file__).read_text(encoding="utf-8"))
    assert not lines, f"tests/test_examples.py copies an example whole at {lines}"


def test_the_tests_not_measured_dirty_are_exactly_the_live_ones() -> None:
    """A test this module marks `live` is one whose run costs money, so its
    outcome on a dirty tree is declared unmeasured above, with its reason; and
    the table names nothing that is not such a test."""
    live = {
        name
        for name, value in globals().items()
        if name.startswith("test_")
        and any(mark.name == "live" for mark in getattr(value, "pytestmark", []))
    }
    assert live, "no test here is marked live: the control found nothing"
    assert live == set(NOT_MEASURED_DIRTY), (live, sorted(NOT_MEASURED_DIRTY))


# -- A fresh copy reproduces the baseline it ships ------------------------------
#
# A committed baseline is a claim: this example, run, gives these verdicts. On
# 2026-10-27 `classifier`'s did not: its baseline had been promoted from a tree
# whose ignored run counter stood at 9, and a fresh copy differed on
# `hotel_over`. So every example with a committed baseline is run here from
# `git archive HEAD`, nothing git ignores beside it, and must reproduce its
# baseline verdict for verdict.

#: The examples a fresh copy does not reproduce as shipped, each with the
#: reason. Where a tracked line is the reason, the file, the line as shipped and
#: the line under which the baseline is reproduced; `None` where no run here can
#: measure it.
BASELINE_EXCEPTIONS: dict[str, tuple[str, tuple[str, str, str] | None]] = {
    "rag": (
        "shipped red on purpose: the baseline is measured with app.EMBELLISH off "
        "and the example ships it on, as its README says",
        ("app.py", "EMBELLISH = True", "EMBELLISH = False"),
    ),
    "prompt-first": (
        "live: its baseline was measured against a real model, and a run here "
        "would need ANTHROPIC_API_KEY and cost money",
        None,
    ),
}

#: Every example that commits a baseline.
WITH_BASELINE = sorted(
    {
        path.parts[-5]
        for path in (ROOT / "examples").glob("*/.digline/*/baselines/*.json")
    }
)


def _verdicts(document: dict[str, Any]) -> dict[tuple[str, str], tuple[Any, Any]]:
    """Every verdict of a run document, case and aggregate, by where it is."""
    found = {
        (str(case["case_id"]), str(verdict["assertion"])): (
            verdict["status"],
            verdict["score"],
        )
        for case in document["results"]
        for verdict in case["verdicts"]
    }
    for verdict in document.get("aggregate", []):
        found[("(aggregate)", str(verdict["assertion"]))] = (
            verdict["status"],
            verdict["score"],
        )
    return found


@pytest.mark.parametrize(
    "name",
    [n for n in WITH_BASELINE if BASELINE_EXCEPTIONS.get(n, ("", ("", "", "")))[1]],
)
def test_a_fresh_copy_reproduces_the_baseline_it_ships(
    name: str, tmp_path: Path
) -> None:
    source = _tracked_example(name, tmp_path)
    switch = BASELINE_EXCEPTIONS.get(name, ("", None))[1]
    if switch is not None:
        file, shipped, measured = switch
        text = (source / file).read_text(encoding="utf-8")
        (source / file).write_text(text.replace(shipped, measured), encoding="utf-8")
    baseline = json.loads(
        next(source.glob(".digline/*/baselines/*.json")).read_text(encoding="utf-8")
    )
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.endswith("_API_KEY") and k != "DIGLINE_LIVE"
    }
    with application(source, name):
        ran = cli(source, "run", "--suite", suite_file(source), env=env)
    key = ran.stdout.strip()
    assert key, ran.stderr
    run = json.loads(
        next(source.glob(f".digline/*/runs/*/{key}.json")).read_text(encoding="utf-8")
    )
    fresh, committed = _verdicts(run), _verdicts(baseline)
    differ = {
        where: (fresh.get(where), committed.get(where))
        for where in sorted(fresh.keys() | committed.keys())
        if fresh.get(where) != committed.get(where)
    }
    assert not differ, (
        f"examples/{name} run fresh does not reproduce its committed baseline "
        f"(fresh, committed): {differ}"
    )


def test_the_baseline_exceptions_are_declared_and_hold() -> None:
    """Each exception names an example that commits a baseline. A tracked line
    named as the reason occurs exactly once in its file, as shipped; an example
    declared unmeasurable is one whose baseline records a real model."""
    assert BASELINE_EXCEPTIONS, "the table is empty: the control found nothing"
    for name, (reason, switch) in BASELINE_EXCEPTIONS.items():
        assert name in WITH_BASELINE, name
        assert reason, name
        if switch is not None:
            file, shipped, _ = switch
            text = (ROOT / "examples" / name / file).read_text(encoding="utf-8")
            assert text.count(shipped) == 1, (name, shipped)
        else:
            baseline = json.loads(
                next(
                    (ROOT / "examples" / name).glob(".digline/*/baselines/*.json")
                ).read_text(encoding="utf-8")
            )
            assert baseline["target_config"]["values"].get("resolved_model"), name


_DIRTY = re.compile(r"\b[0-9a-f]{40}-dirty\b")


def _dirty_reports(root: Path) -> list[str]:
    """The reports under `root/examples` whose recorded commit says `-dirty`."""
    return sorted(
        path.relative_to(root).as_posix()
        for path in root.glob("examples/*/report.html")
        if _DIRTY.search(path.read_text(encoding="utf-8"))
    )


def test_no_committed_report_carries_the_dirty_signature(tmp_path: Path) -> None:
    """`RELEASING.md`, step 5, says no report carries the `-dirty` signature
    today. This holds that sentence: a report rendered from a tree with changes
    nobody committed is red here, by name, until it is rendered again from a
    clean one or the sentence is rewritten."""
    copy = tmp_path / "examples" / "rag" / "report.html"
    copy.parent.mkdir(parents=True)
    text = (ROOT / "examples" / "rag" / "report.html").read_text(encoding="utf-8")
    recorded = re.search(r"\b[0-9a-f]{40}\b", text)
    assert recorded, "the control's report records no commit"
    copy.write_text(
        text.replace(recorded.group(0), recorded.group(0) + "-dirty"), encoding="utf-8"
    )
    assert _dirty_reports(tmp_path) == ["examples/rag/report.html"]
    dirty = _dirty_reports(ROOT)
    assert not dirty, (
        f"these committed reports record a -dirty commit, and RELEASING.md step 5 "
        f"says none does: {dirty}"
    )
