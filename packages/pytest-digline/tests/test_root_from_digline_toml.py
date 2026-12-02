"""pytest-digline chooses its root as the CLI does, from `digline.toml`.

The same climb from where pytest was started, the same rules, and
`--digline-root` winning and saying so. A real pytest in a subprocess,
started from a subdirectory of a declared root: `pytester` would start it
from its own directory, and the directory is what is under test. The run is
not promoted, so it ends on "no baseline" after its run file is written, and
what is read is where that file went. (ADR 0070 §2)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

LAYOUT = """\
[[root]]
path = "instances/a"
shared = ["agent/instructions.md"]

[[root]]
path = "instances/b"
"""

SUITE = """\
from pathlib import Path

from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="qa",
    assertions=[Contains(needle="Rome")],
    cases=[Case(id="capital-it")],
    artifacts=[Path("../../agent/instructions.md")],
)


def target(case):
    return Response(output="Rome", cost_usd=0.01)
"""


def _repo(tmp_path: Path) -> Path:
    top = tmp_path / "repo"
    (top / ".git").mkdir(parents=True)
    (top / "agent").mkdir()
    (top / "agent" / "instructions.md").write_text("Answer.\n", encoding="utf-8")
    (top / "instances" / "a" / "deep").mkdir(parents=True)
    (top / "instances" / "b").mkdir(parents=True)
    (top / "digline.toml").write_text(LAYOUT, encoding="utf-8")
    (top / "instances" / "a" / "suite.py").write_text(SUITE, encoding="utf-8")
    return top


def _pytest(cwd: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "no:cacheprovider",
            "-c",
            os.devnull,
            "--rootdir",
            str(cwd),
            "--digline-run",
            *extra,
        ],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_from_a_subdirectory_the_run_is_filed_under_the_declared_root(
    tmp_path: Path,
) -> None:
    top = _repo(tmp_path)
    deep = top / "instances" / "a" / "deep"
    done = _pytest(deep, "--digline-suite", "../suite.py")
    out = done.stdout + done.stderr
    assert "no baseline" in out, out
    # Under the root the file declares, not under pytest's rootdir.
    assert not (deep / ".digline").exists()
    (run,) = (top / "instances" / "a" / ".digline").rglob("runs/qa/*.json")
    recorded = json.loads(run.read_text(encoding="utf-8"))["artifacts"]
    assert list(recorded) == ["repo:/agent/instructions.md"]


def test_digline_root_wins_and_says_so(tmp_path: Path) -> None:
    top = _repo(tmp_path)
    deep = top / "instances" / "a" / "deep"
    (deep / "suite.py").write_text(
        SUITE.replace("../../agent", "../../../agent"), encoding="utf-8"
    )
    done = _pytest(deep, "--digline-suite", "suite.py", "--digline-root", ".")
    out = done.stdout + done.stderr
    assert "--root . is used: " in out, out
    assert "and --root wins" in out
    # The root named is not a declared one, so it shares nothing.
    assert "outside the perimeter" in out
    assert not (top / "instances" / "a" / ".digline").exists()


def test_several_roots_and_none_chosen_stop_the_session(tmp_path: Path) -> None:
    top = _repo(tmp_path)
    done = _pytest(top, "--digline-suite", "instances/a/suite.py")
    out = done.stdout + done.stderr
    assert done.returncode == 4, out
    assert "declares 2 roots and this command needs one" in out
