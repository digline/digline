"""`migrate_suite`: a suite's stored documents, moved from the two names the
store files them under. No suite is imported, and the command calls it."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from tests._helpers import cli

from digline.cli import EXIT_OK, EXIT_USAGE
from digline.core.run import SCHEMA_VERSION
from digline.host import REFUSALS
from digline.store import (
    FileResultStore,
    MigrationReport,
    PathRefusedError,
    migrate_suite,
)

SUITE = """
from digline.core import Contains
from digline.run import Case, Response, Suite

suite = Suite(tenant="acme", environment="staging", name="support",
              assertions=[Contains(needle="yes")], cases=[Case(id="c1")])


def target(case):
    return Response(output="yes")
"""

OLDER = SCHEMA_VERSION - 1


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Two runs and a reference one schema back, and no suite file left."""
    (tmp_path / "suite.py").write_text(SUITE, encoding="utf-8")
    for _ in range(2):
        done = cli(tmp_path, "run", "--suite", "suite.py")
        assert done.returncode == EXIT_OK, done.stderr
    kept = cli(
        tmp_path,
        *["promote", "--suite", "suite.py", "--run", "latest", "--replacing", "none"],
    )
    assert kept.returncode == EXIT_OK, kept.stderr
    for path in documents(tmp_path):
        rewrite(path, schema_version=OLDER)
    (tmp_path / "suite.py").unlink()
    return tmp_path


def documents(root: Path) -> list[Path]:
    kept = root / ".digline" / "acme"
    return [
        *sorted((kept / "runs" / "support").glob("*.json")),
        kept / "baselines" / "support.json",
    ]


def rewrite(path: Path, **fields: object) -> None:
    document = {**json.loads(path.read_text(encoding="utf-8")), **fields}
    path.write_text(json.dumps(document), encoding="utf-8")


def everything(root: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(root)): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_the_runs_and_the_reference_move_and_no_suite_is_imported(root: Path) -> None:
    store = FileResultStore(root)
    before = set(sys.modules)
    report = migrate_suite(store, "acme", "support")
    assert not {name for name in set(sys.modules) - before if "suite" in name}
    assert [path for path, _ in report.migrated] == [str(p) for p in documents(root)]
    assert {came for _, came in report.migrated} == {OLDER}
    assert report.ok and report.already_current == 0
    # Read back by the store, as any reader does.
    assert len(store.list_runs("acme", "support")) == 2
    assert store.read_baseline("acme", "support") is not None
    again = migrate_suite(store, "acme", "support")
    assert (again.migrated, again.already_current) == ((), 3)


def test_a_dry_run_says_the_same_and_writes_nothing(root: Path) -> None:
    store = FileResultStore(root)
    before = everything(root)
    planned = migrate_suite(store, "acme", "support", dry_run=True)
    assert everything(root) == before
    assert planned == migrate_suite(store, "acme", "support")
    assert everything(root) != before


@pytest.mark.parametrize("text", ["{", "[]", "[" * 200_000, '{"schema_version": 1}'])
def test_one_that_cannot_move_is_named_and_the_others_move(
    root: Path, text: str
) -> None:
    first, second, reference = documents(root)
    first.write_text(text, encoding="utf-8")
    report = migrate_suite(FileResultStore(root), "acme", "support")
    assert [path for path, _ in report.refused] == [str(first)]
    assert not report.ok
    assert [path for path, _ in report.migrated] == [str(second), str(reference)]
    assert first.read_text(encoding="utf-8") == text


def test_only_the_suite_named_moves(root: Path) -> None:
    kept = root / ".digline" / "acme" / "baselines"
    other = kept / "refunds.json"
    other.write_bytes((kept / "support.json").read_bytes())
    before = other.read_bytes()
    migrate_suite(FileResultStore(root), "acme", "support")
    assert other.read_bytes() == before


def test_a_name_nothing_is_stored_under_is_not_a_success(root: Path) -> None:
    before = everything(root)
    for tenant, suite in (("acme", "suport"), ("globex", "support")):
        for dry_run in (True, False):
            report = migrate_suite(
                FileResultStore(root), tenant, suite, dry_run=dry_run
            )
            assert report == MigrationReport(absent=True)
            assert not report.ok
    # And no directory is made for it.
    assert everything(root) == before
    assert not (root / ".digline" / "globex").exists()


def test_nothing_to_move_is_a_success_and_not_an_absence(root: Path) -> None:
    store = FileResultStore(root)
    migrate_suite(store, "acme", "support")
    before = everything(root)
    assert migrate_suite(store, "acme", "support") == MigrationReport(already_current=3)
    assert migrate_suite(store, "acme", "support").ok
    assert everything(root) == before


def test_a_store_of_refused_documents_alone_is_not_an_absence(root: Path) -> None:
    first, second, reference = documents(root)
    second.unlink()
    reference.unlink()
    first.write_text("{", encoding="utf-8")
    report = migrate_suite(FileResultStore(root), "acme", "support")
    assert not report.absent and not report.ok


@pytest.mark.parametrize(
    "name", ["", ".", "..", "../acme", "a/b", "/etc", "acme\n", "acme\0", "a\\b"]
)
def test_a_name_that_is_not_one_segment_is_refused(root: Path, name: str) -> None:
    before = everything(root)
    for names in ((name, "support"), ("acme", name)):
        with pytest.raises(PathRefusedError) as refused:
            migrate_suite(FileResultStore(root), *names)
        assert isinstance(refused.value, REFUSALS)
    assert everything(root) == before


@pytest.mark.parametrize("at", ["run", "reference", "runs", "tenant"])
def test_a_link_out_of_the_store_is_refused_and_not_written(
    root: Path, tmp_path_factory: pytest.TempPathFactory, at: str
) -> None:
    outside = tmp_path_factory.mktemp("outside")
    kept = root / ".digline" / "acme"
    runs = kept / "runs" / "support"
    link = {
        "run": documents(root)[0],
        "reference": kept / "baselines" / "support.json",
        "runs": runs,
        "tenant": kept,
    }[at]
    moved = outside / link.name
    link.rename(moved)
    link.symlink_to(moved)
    before = everything(outside)
    with pytest.raises(PathRefusedError):
        migrate_suite(FileResultStore(root), "acme", "support")
    assert everything(outside) == before


def test_a_link_planted_at_the_temporary_is_not_followed(root: Path) -> None:
    """The write opens a new file and replaces the document with it."""
    victim = root / "victim.txt"
    victim.write_text("mine", encoding="utf-8")
    first, *_ = documents(root)
    for name in (f".{first.name}.{os.getpid()}.tmp", f"{first.name}.tmp"):
        (first.parent / name).symlink_to(victim)
    assert migrate_suite(FileResultStore(root), "acme", "support").ok
    assert victim.read_text(encoding="utf-8") == "mine"


def test_the_command_prints_what_the_function_reports(root: Path) -> None:
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    first, second, reference = documents(root)
    first.write_text("{", encoding="utf-8")
    planned = cli(root, "migrate", "--suite", "suite.py", "--dry-run")
    assert planned.returncode == EXIT_USAGE
    assert planned.stdout.splitlines() == [
        f"would migrate {second.name} from schema {OLDER}",
        f"would migrate {reference.name} from schema {OLDER}",
        "2 would migrate, 0 already current, 1 refused",
    ]
    assert f"refused {first.name}: " in planned.stderr
    first.unlink()
    done = cli(root, "migrate", "--suite", "suite.py")
    assert done.returncode == EXIT_OK, done.stderr
    assert done.stdout.splitlines()[-1] == "2 migrated, 0 already current, 0 refused"
    current = cli(root, "migrate", "--suite", "suite.py")
    assert current.returncode == EXIT_OK
    assert current.stdout == "0 migrated, 2 already current, 0 refused\n"
    second.unlink()
    reference.unlink()
    nothing = cli(root, "migrate", "--suite", "suite.py")
    assert nothing.returncode == EXIT_OK
    assert nothing.stdout == (
        "no document is stored for suite 'support' in tenant 'acme': "
        "nothing was migrated\n"
    )


def test_the_command_does_not_call_a_refused_document_nothing(root: Path) -> None:
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    first, second, reference = documents(root)
    second.unlink()
    reference.unlink()
    first.write_text("{", encoding="utf-8")
    done = cli(root, "migrate", "--suite", "suite.py")
    assert done.returncode == EXIT_USAGE
    assert done.stdout == "0 migrated, 0 already current, 1 refused\n"
    assert f"refused {first.name}: " in done.stderr
