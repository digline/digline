"""`digline promote --check`, from the command line: what a promotion would
write, or the refusal it would give by name, and the store the same before
and after.

Exit 0 where it would write and 1 where it would refuse; a question that
could not be asked — no such run, `--json` without `--check` — is a refusal of
the command, 64, as `promote` gives it. Every condition by name is in
`tests/test_promotion_check.py`, against the store; this file holds what the
command adds to it.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from tests._helpers import cli, run_key, write_suite

from digline.cli import EXIT_OK, EXIT_USAGE, EXIT_WORSE

KEYS = {
    "output_version",
    "tenant",
    "suite",
    "run",
    "replacing",
    "cases",
    "checks",
    "config_hash",
    "run_config_hash",
    "excluding",
    "accepting_pins",
    "accepting_contradictions",
    "would_write",
    "refusal",
    # What the reference would not pass, `null` where it would refuse.
    # (ADR 0072 §2)
    "failing",
}


def digest(root: Path) -> str:
    """Every entry under `.digline/`, by path, and every file's bytes."""
    h = hashlib.sha256()
    base = root / ".digline"
    for path in sorted(base.rglob("*")):
        h.update(path.relative_to(base).as_posix().encode())
        h.update(b"/" if path.is_dir() else hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def check(
    repo: Path, key: str, replacing: str, *extra: str
) -> subprocess.CompletedProcess[str]:
    return cli(
        repo,
        "promote",
        "--check",
        "--suite",
        "suite_qa.py",
        "--run",
        key,
        "--replacing",
        replacing,
        *extra,
    )


def test_a_check_that_would_write_says_what_and_writes_nothing(repo: Path) -> None:
    key = run_key(repo)
    before = digest(repo)

    done = check(repo, key, "none")

    assert done.returncode == EXIT_OK, done.stderr
    assert digest(repo) == before
    assert not list((repo / ".digline").glob("*/baselines/*.json"))
    lines = done.stdout.splitlines()
    assert lines[0] == (
        f"tenant 'acme-bank' · qa: promote would set the baseline to {key}, "
        "replacing none"
    )
    assert lines[1] == "it would write 2 cases and 3 checks"
    assert lines[-1] == "nothing was written: this was promote --check"

    # And the promotion it described is the one that then happens.
    promoted = cli(
        repo, "promote", "--suite", "suite_qa.py", "--run", key, "--replacing", "none"
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr
    [written] = (repo / ".digline").glob("*/baselines/*.json")
    reference = json.loads(written.read_text(encoding="utf-8"))
    assert len(reference["results"]) == 2


def test_the_json_carries_promotes_keys_and_would_write(repo: Path) -> None:
    key = run_key(repo)
    before = digest(repo)

    done = check(repo, key, "none", "--json")

    assert done.returncode == EXIT_OK, done.stderr
    assert digest(repo) == before
    document = json.loads(done.stdout)
    assert set(document) == KEYS
    assert document["would_write"] is True
    assert document["refusal"] is None
    assert document["run"] == key
    assert document["replacing"] == "none"
    assert (document["cases"], document["checks"]) == (2, 3)
    assert document["config_hash"] == document["run_config_hash"]


def test_a_configuration_that_moved_is_refused_by_name_and_writes_nothing(
    repo: Path,
) -> None:
    key = run_key(repo)
    # A check added after the run: the configuration in force moved.
    source = (repo / "suite_qa.py").read_text(encoding="utf-8")
    (repo / "suite_qa.py").write_text(
        source.replace(
            'Contains(needle="Rome"),',
            'Contains(needle="Rome"), Contains(needle="capital"),',
        ),
        encoding="utf-8",
    )
    before = digest(repo)

    done = check(repo, key, "none", "--json")

    assert done.returncode == EXIT_WORSE, done.stderr
    assert digest(repo) == before
    document = json.loads(done.stdout)
    assert document["would_write"] is False
    assert document["refusal"]["name"] == "ConfigMismatchError"
    assert document["config_hash"] != document["run_config_hash"]
    assert (document["cases"], document["checks"]) == (None, None)

    text = check(repo, key, "none")
    assert text.returncode == EXIT_WORSE
    first = text.stdout.splitlines()[0]
    assert first.endswith(
        f"promote would refuse {key}, replacing none: ConfigMismatchError"
    ), first


def test_a_reference_that_is_not_the_one_typed_is_condition_8(repo: Path) -> None:
    first = run_key(repo)
    assert (
        cli(
            repo,
            "promote",
            "--suite",
            "suite_qa.py",
            "--run",
            first,
            "--replacing",
            "none",
        ).returncode
        == EXIT_OK
    )
    second = run_key(repo)
    before = digest(repo)

    stale = check(repo, second, "none", "--json")
    current = check(repo, second, first, "--json")

    assert stale.returncode == EXIT_WORSE, stale.stderr
    assert json.loads(stale.stdout)["refusal"]["name"] == "BaselineMovedError"
    assert current.returncode == EXIT_OK, current.stderr
    assert digest(repo) == before


def test_json_without_check_is_refused_and_promotes_nothing(repo: Path) -> None:
    key = run_key(repo)
    done = cli(
        repo,
        "promote",
        "--json",
        "--suite",
        "suite_qa.py",
        "--run",
        key,
        "--replacing",
        "none",
    )
    assert done.returncode == EXIT_USAGE
    assert "--json is for promote --check" in done.stderr
    assert not list((repo / ".digline").glob("*/baselines/*.json"))


def test_a_run_that_is_not_there_is_not_a_question_it_answers(repo: Path) -> None:
    run_key(repo)
    done = check(repo, "20260101T000000Z-0000000000000000", "none")
    assert done.returncode == EXIT_USAGE, done.stdout


def test_a_suite_with_no_target_loads_none(tmp_path: Path) -> None:
    """The page says the target is loaded as `promote` loads it: a `suite.py`
    with no `target` loads none, and the check still answers."""
    write_suite(tmp_path)
    key = run_key(tmp_path)
    source = (tmp_path / "suite_qa.py").read_text(encoding="utf-8")
    (tmp_path / "suite_qa.py").write_text(
        source.split("\n\ndef target(case):")[0] + "\n", encoding="utf-8"
    )
    done = check(tmp_path, key, "none")
    assert done.returncode == EXIT_OK, done.stderr
