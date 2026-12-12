"""`digline reference`, from the command line, in a clone without `runs/`:
exit 0 where every condition asked holds, 1 where one does not, 64 where there
is no reference or it cannot be read; `--json` with `not_asked` never empty;
nothing written. The conditions one by one are in
`tests/test_reference_check.py`. (ADR 0086)
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from tests._helpers import cli, git, run_key, write_suite
from tests.test_host_promote import PRICED_TARGET

from digline.cli import EXIT_OK, EXIT_USAGE, EXIT_WORSE
from digline.core.run import SCHEMA_VERSION

SUITE = "suite_qa.py"


def digest(root: Path) -> str:
    """Every entry under `.digline/`, by path, and every file's bytes."""
    h = hashlib.sha256()
    base = root / ".digline"
    for path in sorted(base.rglob("*")):
        h.update(path.relative_to(base).as_posix().encode())
        h.update(b"/" if path.is_dir() else hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def cloned(repo: Path, tmp_path: Path) -> tuple[Path, str]:
    """Run and promote in `repo`, commit, and clone it: the clone holds the
    committed reference and, `runs/` being ignored by git, no run."""
    key = run_key(repo)
    done = cli(repo, "promote", "--suite", SUITE, "--run", key, "--replacing", "none")
    assert done.returncode == EXIT_OK, done.stderr
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "promote")
    clone = tmp_path / "clone"
    git(tmp_path, "clone", "-q", str(repo), str(clone))
    assert list((clone / ".digline").glob("*/baselines/*.json"))
    assert not list((clone / ".digline").glob("*/runs"))
    return clone, key


def test_a_clone_without_runs_holds_and_exits_0(repo: Path, tmp_path: Path) -> None:
    clone, key = cloned(repo, tmp_path)
    before = digest(clone)

    done = cli(clone, "reference", "--suite", SUITE)

    assert done.returncode == EXIT_OK, done.stderr
    assert digest(clone) == before
    lines = done.stdout.splitlines()
    assert lines[0] == (
        f"tenant 'acme-bank' · qa: reference {key}, read from its document alone: "
        "no run was read"
    )
    assert [line.split(" · ")[0] for line in lines[1:-1]] == [
        *("holds", "holds", "holds", "holds"),
        *("not asked", "not asked", "not asked"),
        "not applicable",
    ]
    assert lines[-1].startswith("asked 4 of 7:")

    # Where promote --check, asked the same question of the same clone, could
    # not: the run is not there.
    check = cli(
        clone, "promote", "--check", "--suite", SUITE, "--run", key, "--replacing", key
    )
    assert check.returncode == EXIT_USAGE
    assert "RunNotFoundError" in check.stderr


def test_a_configuration_that_moved_exits_1_and_says_the_next_step(
    repo: Path, tmp_path: Path
) -> None:
    clone, key = cloned(repo, tmp_path)
    source = (clone / SUITE).read_text(encoding="utf-8")
    (clone / SUITE).write_text(
        source.replace(
            'Contains(needle="Rome"),',
            'Contains(needle="Rome"), Contains(needle="capital"),',
        ),
        encoding="utf-8",
    )
    before = digest(clone)

    done = cli(clone, "reference", "--suite", SUITE)

    assert done.returncode == EXIT_WORSE, done.stderr
    assert digest(clone) == before
    [line] = [
        line for line in done.stdout.splitlines() if line.startswith("does not hold")
    ]
    assert line.startswith(
        f"does not hold · config_hash: run {key} was produced with config_hash "
    )
    assert line.endswith(
        "Measure again and promote: digline run, then digline promote --run "
        f"latest --replacing {key}"
    )


def test_the_json_never_has_an_empty_not_asked(repo: Path, tmp_path: Path) -> None:
    clone, key = cloned(repo, tmp_path)

    done = cli(clone, "reference", "--suite", SUITE, "--json")

    assert done.returncode == EXIT_OK, done.stderr
    document = json.loads(done.stdout)
    assert document["reference"] == key
    assert document["every_asked_holds"] is True
    assert "holds" not in document
    assert [item["condition"] for item in document["asked"]] == [
        "config_hash",
        "cases",
        "pins",
        "document",
    ]
    assert [item["condition"] for item in document["not_asked"]] == [
        "cases_text",
        "target_answers",
        "target_config",
    ]


def test_no_reference_is_64(repo: Path) -> None:
    run_key(repo)
    shutil.rmtree(repo / ".digline" / "acme-bank" / "runs")

    done = cli(repo, "reference", "--suite", SUITE)

    assert done.returncode == EXIT_USAGE, done.stdout
    assert "has no baseline for tenant 'acme-bank' yet" in done.stderr
    assert done.stdout == ""


def test_a_reference_of_an_older_schema_is_64_and_names_migrate(
    repo: Path, tmp_path: Path
) -> None:
    clone, _ = cloned(repo, tmp_path)
    [path] = (clone / ".digline").glob("*/baselines/*.json")
    document = json.loads(path.read_text(encoding="utf-8"))
    document["schema_version"] = SCHEMA_VERSION - 1
    path.write_text(json.dumps(document), encoding="utf-8")

    done = cli(clone, "reference", "--suite", SUITE)

    assert done.returncode == EXIT_USAGE, done.stdout
    assert "Run `digline migrate` to bring it up to date" in done.stderr
    assert done.stdout == ""


def test_the_target_is_the_one_named(repo: Path, tmp_path: Path) -> None:
    """Promoted with a priced target: held with that target it holds, held
    with the suite's own, unpriced, the configuration does not."""
    write_suite(repo, preamble=PRICED_TARGET)
    key = run_key(repo, "--target", "suite_qa.py:other")
    done = cli(
        repo,
        "promote",
        *("--suite", SUITE, "--run", key, "--replacing", "none"),
        *("--target", "suite_qa.py:other"),
    )
    assert done.returncode == EXIT_OK, done.stderr
    shutil.rmtree(repo / ".digline" / "acme-bank" / "runs")

    named = cli(repo, "reference", "--suite", SUITE, "--target", "suite_qa.py:other")
    own = cli(repo, "reference", "--suite", SUITE)

    assert named.returncode == EXIT_OK, named.stdout + named.stderr
    assert own.returncode == EXIT_WORSE, own.stdout + own.stderr


def test_a_pin_resolves_against_the_suites_own_directory(tmp_path: Path) -> None:
    """The suite in a directory of its own, its prompt beside it: the pin is
    read where `digline run` read it, and a moved prompt does not hold."""
    project = tmp_path / "project"
    (project / "evals").mkdir(parents=True)
    git(project, "init", "-q")
    suite = write_suite(project / "evals")
    (project / "evals" / "prompt.txt").write_text("One sentence.", encoding="utf-8")
    source = suite.read_text(encoding="utf-8")
    suite.write_text(
        source.replace(
            'disclosure=Disclosure(run_metadata=frozenset({"model"})),',
            'disclosure=Disclosure(run_metadata=frozenset({"model"})),\n    '
            'artifacts=["prompt.txt"], pinned=["prompt.txt"],',
        ),
        encoding="utf-8",
    )
    ran = cli(project, "run", "--suite", "evals/suite_qa.py")
    assert ran.returncode == EXIT_OK, ran.stderr
    key = ran.stdout.strip()
    done = cli(
        project,
        "promote",
        "--suite",
        "evals/suite_qa.py",
        "--run",
        key,
        "--replacing",
        "none",
    )
    assert done.returncode == EXIT_OK, done.stderr
    shutil.rmtree(project / ".digline" / "acme-bank" / "runs")

    held = cli(project, "reference", "--suite", "evals/suite_qa.py")
    (project / "evals" / "prompt.txt").write_text("Two sentences.", encoding="utf-8")
    moved = cli(project, "reference", "--suite", "evals/suite_qa.py")

    assert held.returncode == EXIT_OK, held.stdout + held.stderr
    assert moved.returncode == EXIT_WORSE, moved.stdout + moved.stderr
    assert "does not hold · pins: evals/prompt.txt declared not to change" in (
        moved.stdout
    )


def test_a_reference_from_a_newer_digline_is_said_on_standard_error(
    repo: Path, tmp_path: Path
) -> None:
    clone, _ = cloned(repo, tmp_path)
    [path] = (clone / ".digline").glob("*/baselines/*.json")
    document = json.loads(path.read_text(encoding="utf-8"))
    document["digline_version"] = "99.0.0"
    path.write_text(json.dumps(document), encoding="utf-8")

    done = cli(clone, "reference", "--suite", SUITE)

    assert done.returncode == EXIT_OK, done.stderr
    assert "warning: " in done.stderr
    assert "99.0.0" in done.stderr
    assert "warning" not in done.stdout
