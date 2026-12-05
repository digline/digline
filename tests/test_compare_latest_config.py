"""`compare --run latest` on a run made under another configuration says so.

`latest` is the newest run, whatever it was made under. One made before the
suite's checks moved was compared without a word, and its figures read as the
suite's in force. A line on standard error now names the two configuration
hashes; the comparison itself, and its exit code, do not move. (P-1790)
"""

from __future__ import annotations

from pathlib import Path

from tests._helpers import cli

SUITE_PY = """\
from digline.core import Contains
from digline.run import Case, Response, Suite


def target(case):
    return Response(output="Northwind", cost_usd=0.0)


suite = Suite(
    tenant="acme", environment="dev", name="support",
    assertions=[Contains(needle={needle!r})],
    cases=[Case(id="one")],
)
"""


def write(root: Path, needle: str) -> None:
    (root / "suite.py").write_text(SUITE_PY.format(needle=needle), encoding="utf-8")


def promoted(root: Path) -> str:
    write(root, "North")
    done = cli(root, "run", "--suite", "suite.py")
    assert done.returncode == 0, done.stderr
    key = done.stdout.strip()
    kept = cli(
        root, "promote", "--suite", "suite.py", "--run", key, "--replacing", "none"
    )
    assert kept.returncode == 0, kept.stderr
    return key


def test_latest_under_another_configuration_is_named(tmp_path: Path) -> None:
    key = promoted(tmp_path)
    write(tmp_path, "wind")
    compared = cli(tmp_path, "compare", "--suite", "suite.py", "--run", "latest")
    assert compared.returncode == 0, compared.stderr
    [line] = [line for line in compared.stderr.splitlines() if "made under" in line]
    assert line.startswith(
        f"digline: latest is {key}, made under configuration {key.rsplit('-', 1)[1]}"
        "; the suite in force here, with its own target, is "
    )
    assert line.endswith(
        "Its figures were measured under other checks, judge or prices than "
        "these: digline run measures under these."
    )
    italian = cli(
        tmp_path, "compare", "--suite", "suite.py", "--run", "latest", "--locale", "it"
    )
    assert f"digline: latest è {key}, fatta sotto la configurazione" in (italian.stderr)


def test_latest_under_the_configuration_in_force_says_nothing(tmp_path: Path) -> None:
    """The control: the suite unchanged, and no line."""
    promoted(tmp_path)
    compared = cli(tmp_path, "compare", "--suite", "suite.py", "--run", "latest")
    assert compared.returncode == 0, compared.stderr
    assert "made under" not in compared.stderr


def test_a_named_run_is_not_warned_about(tmp_path: Path) -> None:
    """Only `latest`, the run nobody named: a key typed out is a choice."""
    key = promoted(tmp_path)
    write(tmp_path, "wind")
    compared = cli(tmp_path, "compare", "--suite", "suite.py", "--run", key)
    assert compared.returncode == 0, compared.stderr
    assert "made under" not in compared.stderr
