"""A file digline replaces is written through `write_whole`, and only there.

`digline.store.atomic.write_whole` creates its temporary exclusively, under a
fresh name of its own, and so one way of writing holds everywhere. The writes
are found by reading the source, and **every one that does not go through
`write_whole` is here with why**: a write added, moved or taken away turns
this red until its line is written.

A write is a call of `os.replace`, `os.rename`, `os.link`, `os.open`,
`os.fdopen` or anything in `tempfile`; a `.write_text` or `.write_bytes`; and
an `open` or `.open` given a mode that writes. *What this does not find:* a
mode held in a variable, a write through a library (`json.dump` to a handle
it did not open is found where the handle was opened), and a `Path.replace`
or `Path.rename`, which read like `str.replace` to a parser.
"""

from __future__ import annotations

import ast
import os
import threading
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

from digline.store.atomic import write_whole

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    ROOT / "src" / "digline",
    ROOT / "packages" / "pytest-digline" / "src",
    ROOT / "packages" / "digline-mcp" / "src" / "digline_mcp",
)
THE_WAY = "store/atomic.py"

_OS = frozenset({"replace", "rename", "link", "open", "fdopen"})
_METHODS = frozenset({"write_text", "write_bytes"})

#: `file`, then the function: how many writes it holds that do not go through
#: `write_whole`, and why each is not a file replaced.
DECLARED: dict[str, dict[str, tuple[int, str]]] = {
    "cli/main.py": {
        "cmd_report": (
            2,
            "`--out`, the path the person named, truncated in place so a device "
            "still takes it, and `O_NOFOLLOW`: a link at the name is refused",
        ),
    },
    "cli/output.py": {
        "own_stdout": (1, "a duplicate of standard output's descriptor, no file"),
    },
    "host/suggest.py": {
        "_propose": (
            1,
            "mode `x`, `O_CREAT | O_EXCL`: created only where nothing stands, a "
            "link included, and never over a proposal a person wrote",
        ),
    },
    "store/file_store.py": {
        "FileResultStore.append_register": (
            2,
            "a line appended to the register, which is refused where it is a "
            "link and opened with `O_NOFOLLOW`",
        ),
        "_ensure_file": (
            2,
            "the store's `.gitignore` and `.gitattributes`, created once with "
            "`O_CREAT | O_EXCL` where nothing stands, a link refused by name, "
            "and never by a hard link, which a filesystem may not have",
        ),
        "FileJournal.__init__": (
            2,
            "a journal leg, `O_CREAT | O_EXCL`: created, never replaced, and "
            "never where anything stands, a link included",
        ),
    },
}


def _writes_mode(call: ast.Call, at: int) -> bool:
    """Whether the call's mode, positional at `at` or `mode=`, writes."""
    given: ast.expr | None = call.args[at] if len(call.args) > at else None
    for keyword in call.keywords:
        if keyword.arg == "mode":
            given = keyword.value
    return (
        isinstance(given, ast.Constant)
        and isinstance(given.value, str)
        and any(letter in given.value for letter in "wax+")
    )


def _is_write(call: ast.Call) -> bool:
    func = call.func
    if isinstance(func, ast.Attribute):
        owner = func.value
        if isinstance(owner, ast.Name) and owner.id == "os" and func.attr in _OS:
            # `os.fdopen` and `os.open` write by their flags or mode; both are
            # counted, since a descriptor opened to read is no reason to use them.
            return True
        if isinstance(owner, ast.Name) and owner.id == "tempfile":
            return True
        if func.attr in _METHODS:
            return True
        if func.attr == "open":
            return _writes_mode(call, 0)
    if isinstance(func, ast.Name) and func.id == "open":
        return _writes_mode(call, 1)
    return False


def _found() -> Counter[tuple[str, str]]:
    found: Counter[tuple[str, str]] = Counter()
    for base in SOURCES:
        for path in sorted(base.rglob("*.py")):
            name = path.relative_to(base).as_posix()
            if name == THE_WAY:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"))

            def visit(
                node: ast.AST, scope: tuple[str, ...], inside: bool, file: str
            ) -> None:
                # Named as the table names them: a module's function, or a
                # class's method, and a function nested in either is counted
                # in it.
                if isinstance(node, ast.ClassDef) and not inside and not scope:
                    scope = (node.name,)
                elif (
                    isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
                    and not inside
                ):
                    scope, inside = (*scope, node.name), True
                if isinstance(node, ast.Call) and _is_write(node):
                    found[(file, ".".join(scope) or "<module>")] += 1
                for child in ast.iter_child_nodes(node):
                    visit(child, scope, inside, file)

            visit(tree, (), False, name)
    return found


def test_every_write_that_is_not_write_whole_is_declared() -> None:
    found = _found()
    declared = Counter(
        {
            (file, function): count
            for file, functions in DECLARED.items()
            for function, (count, _why) in functions.items()
        }
    )
    assert found == declared, (
        "a write that does not go through digline.store.atomic.write_whole was "
        f"added or taken away: found {dict(found - declared)}, declared and not "
        f"found {dict(declared - found)}. Write through `write_whole`, or "
        "declare it in DECLARED with why it is no file replaced."
    )


def test_each_declared_write_says_why() -> None:
    assert all(
        why.strip() for functions in DECLARED.values() for _n, why in functions.values()
    )


# -- the function itself -------------------------------------------------------- #


def test_the_temporary_is_never_one_that_stood_there(tmp_path: Path) -> None:
    """Whatever stands beside the file, links to elsewhere among them, the
    bytes land in a file this call made, and the file a link names stays."""
    outside = tmp_path / "outside.txt"
    outside.write_text("kept\n", encoding="utf-8")
    target = tmp_path / "file.json"
    for name in (
        f".{target.name}.{os.getpid()}",
        f".{target.name}.{os.getpid()}.tmp",
        f"{target.name}.{os.getpid()}.tmp",
        f".{target.name}.{os.getpid()}.partial",
    ):
        (tmp_path / name).symlink_to(outside)
    write_whole(target, "new\n")
    assert target.read_text(encoding="utf-8") == "new\n"
    assert not target.is_symlink()
    assert outside.read_text(encoding="utf-8") == "kept\n"
    assert sorted(p.name for p in tmp_path.iterdir() if not p.is_symlink()) == [
        "file.json",
        "outside.txt",
    ]


def test_the_mode_is_kept_where_asked_and_set_where_not(tmp_path: Path) -> None:
    target = tmp_path / "file.toml"
    target.write_text("a\n", encoding="utf-8")
    target.chmod(0o640)
    write_whole(target, "b\n", keep_mode=True)
    assert target.stat().st_mode & 0o777 == 0o640
    write_whole(target, "c\n", mode=0o600)
    assert target.stat().st_mode & 0o777 == 0o600


def test_not_over_refuses_a_file_that_is_there_and_leaves_nothing(
    tmp_path: Path,
) -> None:
    target = tmp_path / "one.json"
    target.write_text("first\n", encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_whole(target, "second\n", over=False)
    assert target.read_text(encoding="utf-8") == "first\n"
    assert [p.name for p in tmp_path.iterdir()] == ["one.json"]


def test_a_failed_write_leaves_no_temporary(tmp_path: Path) -> None:
    directory = tmp_path / "a-directory"
    directory.mkdir()
    with pytest.raises(OSError):
        write_whole(directory, "x")
    assert [p.name for p in tmp_path.iterdir()] == ["a-directory"]


# -- each writer, with something already beside its file --------------------- #
#
# For each, a name beside the file is already taken, by an entry that names a
# file elsewhere: the write happens, and that file is the same afterwards.


def _planted(directory: Path, name: str, outside: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).symlink_to(outside)


@pytest.fixture
def outside(tmp_path: Path) -> Path:
    place = tmp_path / "elsewhere"
    place.mkdir()
    victim = place / "victim.txt"
    victim.write_text("the victim's own text\n", encoding="utf-8")
    return victim


def _kept(victim: Path) -> None:
    assert victim.read_text(encoding="utf-8") == "the victim's own text\n"


def test_a_proposals_numbers(tmp_path: Path, outside: Path) -> None:
    from tests.test_proposal_bench import PROPOSAL

    from digline.host import change_numbers, read_proposal

    at = tmp_path / "suite.proposed.toml"
    at.write_text(PROPOSAL, encoding="utf-8")
    _planted(tmp_path, f".{at.name}.{os.getpid()}", outside)
    change_numbers(at, check=1, values={"maximum": "4"}, drawn=read_proposal(at).digest)
    _kept(outside)
    assert not at.is_symlink() and "maximum = 4" in at.read_text(encoding="utf-8")


def test_the_recorders_switch(tmp_path: Path, outside: Path) -> None:
    from digline.host import switch_off

    directory = tmp_path / ".digline" / "acme"
    _planted(directory, f".recorder.toml.{os.getpid()}", outside)
    switch_off(tmp_path, "acme")
    _kept(outside)
    assert "on = false" in (directory / "recorder.toml").read_text(encoding="utf-8")


def test_the_gates_marker(tmp_path: Path, outside: Path) -> None:
    from digline.host.gate import directory_of, marking

    run_id = "2026-12-21T00-00-00Z-0123456789abcdef"
    place = directory_of(tmp_path, "acme")
    _planted(place, f".{os.getpid()}-{run_id}.json.partial", outside)
    with marking(
        tmp_path, "acme", run_id=run_id, started_at="2026-12-21T00:00:00Z", suite="qa"
    ):
        assert (place / f"{os.getpid()}-{run_id}.json").is_file()
    _kept(outside)


def test_the_recorders_counts(tmp_path: Path, outside: Path) -> None:
    from digline import recorder
    from digline.store.file_store import (
        COUNTS_FILENAME,
        FileResultStore,
        RecordingWriter,
    )

    shared = recorder._Shared(tmp_path)  # pyright: ignore[reportPrivateUsage]
    shared.writer = RecordingWriter(FileResultStore(tmp_path))
    place = shared.writer.place("acme")
    _planted(place, f"{COUNTS_FILENAME}.{os.getpid()}.tmp", outside)
    recorder._write_counts(shared, "acme", {"qa": 1})  # pyright: ignore[reportPrivateUsage]
    _kept(outside)
    assert '"qa": 1' in (place / COUNTS_FILENAME).read_text(encoding="utf-8")


def test_the_recorders_ceiling_marker(tmp_path: Path, outside: Path) -> None:
    from digline import recorder

    directory = tmp_path / ".digline" / "acme" / "recordings"
    marker = recorder._CEILING_MARKER  # pyright: ignore[reportPrivateUsage]
    _planted(directory, f".{marker}.{os.getpid()}", outside)
    recorder._mark_ceiling(tmp_path, "acme", 10, 11)  # pyright: ignore[reportPrivateUsage]
    _kept(outside)
    assert '"ceiling": 10' in (directory / marker).read_text(encoding="utf-8")


def _cases_writers() -> list[tuple[str, Callable[[Path], None]]]:
    from digline.host import importing

    def appended(path: Path) -> None:
        importing._append(path, [{"id": "c2"}])  # pyright: ignore[reportPrivateUsage]

    def rewritten(path: Path) -> None:
        importing._replace_entry(path, "c1", {"id": "c1", "vars": {"q": "x"}})  # pyright: ignore[reportPrivateUsage]

    return [("appended", appended), ("rewritten", rewritten)]


@pytest.mark.parametrize("how", [name for name, _ in _cases_writers()])
def test_a_cases_file(tmp_path: Path, outside: Path, how: str) -> None:
    write = dict(_cases_writers())[how]
    path = tmp_path / "captured.json"
    path.write_text('[\n{"id": "c1"}\n]\n', encoding="utf-8")
    _planted(tmp_path, f".{path.name}.{os.getpid()}", outside)
    write(path)
    _kept(outside)
    assert not path.is_symlink()


def test_two_writers_on_two_threads_never_share_a_temporary(tmp_path: Path) -> None:
    """Each call has a temporary of its own, so two threads of one process
    writing one file leave one of the two writes whole."""
    target = tmp_path / "file.txt"
    errors: list[BaseException] = []

    def write(n: int) -> None:
        try:
            for _ in range(50):
                write_whole(target, f"{n}\n" * 1000)
        except BaseException as exc:  # noqa: BLE001 - collected, then asserted
            errors.append(exc)

    threads = [threading.Thread(target=write, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert not errors
    assert len(set(target.read_text(encoding="utf-8").splitlines())) == 1


# -- a link where digline keeps a file of its own ------------------------------ #
#
# A checkout carries a link like any file. Where one stands at a name digline
# writes, digline refuses by name and writes nothing, rather than write where
# it points.


def _committed_link(repo: Path, at: Path, to: Path) -> None:
    from tests._helpers import git

    at.parent.mkdir(parents=True, exist_ok=True)
    at.symlink_to(to)
    git(repo, "add", "-A", "-f")
    git(repo, "commit", "-qm", "a link")


@pytest.mark.parametrize("name", [".gitignore", ".gitattributes"])
@pytest.mark.parametrize("dangling", [True, False], ids=["dangling", "to-a-file"])
def test_a_link_at_the_stores_own_files_is_refused_and_nothing_is_created(
    repo: Path, tmp_path: Path, name: str, dangling: bool
) -> None:
    import subprocess

    from tests._helpers import cli

    victim = tmp_path / "elsewhere" / "victim.txt"
    victim.parent.mkdir()
    if not dangling:
        victim.write_text("its own text\n", encoding="utf-8")
    _committed_link(repo, repo / ".digline" / name, victim)
    listed = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "-s", "--", ".digline"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert listed.startswith("120000"), listed

    done = cli(repo, "run", "--suite", "suite_qa.py")
    assert done.returncode != 0, done.stdout
    assert f"{name} is a link" in done.stderr, done.stderr
    assert "Nothing was written" in done.stderr, done.stderr
    assert "Traceback" not in done.stderr, done.stderr
    if dangling:
        assert not victim.exists()
    else:
        assert victim.read_text(encoding="utf-8") == "its own text\n"


def test_the_stores_own_files_are_still_written_where_nothing_stands(
    tmp_path: Path,
) -> None:
    from digline.store import FileResultStore

    store = FileResultStore(tmp_path)
    store.ensure_layout("acme")
    gitignore = tmp_path / ".digline" / ".gitignore"
    assert "*/runs/" in gitignore.read_text(encoding="utf-8")
    gitignore.write_text("mine\n", encoding="utf-8")
    store.ensure_layout("acme")
    assert gitignore.read_text(encoding="utf-8") == "mine\n"


def test_the_store_is_laid_out_on_a_filesystem_without_hard_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from digline.store import FileResultStore

    def refused(*_args: object, **_kwargs: object) -> None:
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(os, "link", refused)
    FileResultStore(tmp_path).ensure_layout("acme")
    assert (tmp_path / ".digline" / ".gitignore").is_file()
    assert (tmp_path / ".digline" / ".gitattributes").is_file()


def test_a_link_at_the_register_is_refused_even_inside_the_store(
    tmp_path: Path,
) -> None:
    """Inside the store the containment check passes, and an appended line
    would land in another of the store's files: one that reads as an empty
    register, here, so that the read before the write does not refuse it."""
    from dataclasses import fields

    from digline.core.register import RecordedOutcome, RegisterEntry
    from digline.store import FileResultStore, RegisterRefusedError

    store = FileResultStore(tmp_path)
    store.ensure_layout("acme")
    other = store.baselines_dir("acme") / "kept.jsonl"
    other.write_bytes(b"")
    register = store.register_path("acme", "qa")
    register.parent.mkdir(parents=True, exist_ok=True)
    register.symlink_to(other)
    counts = {
        f.name: (False if f.type.startswith("bool") else 0)
        for f in fields(RecordedOutcome)
    }
    entry = RegisterEntry(
        recorded_at="2026-01-03T09:00:00+00:00",
        digline_version="test",
        disposition="accepted",
        run_key="2026-01-03T09-00-00Z-0123456789abcdef",
        run_created_at="2026-01-03T09:00:00+00:00",
        run_config_hash="0123456789abcdef",
        run_environment="dev",
        run_digline_version="test",
        run_rejudged=False,
        baseline_key="none",
        baseline_config_hash="",
        baseline_promoted_at="",
        outcome=RecordedOutcome(**counts),  # pyright: ignore[reportArgumentType]
        exit_code=0,
    )
    with pytest.raises(RegisterRefusedError, match="is a link"):
        store.append_register("acme", "qa", entry)
    assert other.read_bytes() == b""


def test_a_link_at_out_is_refused_and_the_file_it_names_is_kept(
    repo: Path, tmp_path: Path
) -> None:
    from tests._helpers import cli, run_key

    key = run_key(repo)
    victim = tmp_path / "elsewhere" / "victim.txt"
    victim.parent.mkdir()
    victim.write_text("its own text\n", encoding="utf-8")
    _committed_link(repo, repo / "report.html", victim)
    done = cli(
        repo,
        "report",
        "--suite",
        "suite_qa.py",
        "--run",
        key,
        "--locale",
        "en",
        "--out",
        "report.html",
    )
    assert done.returncode != 0, done.stdout
    assert "--out report.html: is a link" in done.stderr, done.stderr
    assert victim.read_text(encoding="utf-8") == "its own text\n"
    # The control: a file at that name is written.
    (repo / "report.html").unlink()
    written = cli(
        repo,
        "report",
        "--suite",
        "suite_qa.py",
        "--run",
        key,
        "--locale",
        "en",
        "--out",
        "report.html",
    )
    assert written.returncode == 0, written.stderr
    assert (repo / "report.html").read_text(encoding="utf-8").startswith("<!")
