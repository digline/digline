"""The files a root shares: declared in `digline.toml`, recorded as artifacts.

An agent's instances share its instructions, kept once above them, and the
instructions are the thing under test. A root's entry names them in
`shared`; a run of that root records each under `repo:/<path from the top>`,
a key that never climbs with `..` and that no file under the root takes. A
shared file under a declared root, outside the repository or absent is
refused by name. Promotion takes the key, and `diff` names the file when it
changes. (ADR 0070 §2, with the notes of 2026-12-02; ADR 0042 §2, as noted)
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from tests._helpers import cli, git

from digline.cli import EXIT_OK
from digline.core import barred_from_crossing
from digline.host.artifacts import read_artifacts, read_pinned
from digline.host.errors import UsageError
from digline.host.layout import SHARED_KEY_PREFIX, read_layout, shared_files
from digline.host.toml_suite import load_toml_suite
from digline.wire.contract import EXIT_USAGE

KEY = "repo:/agent/instructions.md"

LAYOUT = """\
[[root]]
path = "instances/a"
shared = ["agent/instructions.md"]

[[root]]
path = "instances/b"
"""

SUITE = """\
from pathlib import Path

from digline.core import Contains, Disclosure
from digline.run import Case, Response, Suite

suite = Suite(
    tenant="acme",
    environment="staging",
    name="qa",
    assertions=[Contains(needle="Rome")],
    cases=[Case(id="capital-it")],
    artifacts=[%s],
    disclosure=Disclosure(artifact_body=True),
)


def target(case):
    return Response(output="Rome", cost_usd=0.01)
"""

SHARED = 'Path("../../agent/instructions.md")'


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Two instances, the agent's instructions once above them, and instance
    a sharing them."""
    top = tmp_path / "repo"
    top.mkdir()
    git(top, "init", "-q")
    (top / "agent").mkdir()
    (top / "agent" / "instructions.md").write_text("Answer.\n", encoding="utf-8")
    for name in ("a", "b"):
        (top / "instances" / name).mkdir(parents=True)
    (top / "digline.toml").write_text(LAYOUT, encoding="utf-8")
    (top / "instances" / "a" / "suite.py").write_text(SUITE % SHARED, "utf-8")
    return top


def _recorded(root: Path) -> dict[str, dict[str, str]]:
    (run,) = sorted((root / ".digline").rglob("runs/qa/*.json"))[-1:]
    return json.loads(run.read_text(encoding="utf-8"))["artifacts"]


def _run(root: Path, *extra: str) -> str:
    done = cli(root, "run", "--suite", "suite.py", *extra)
    assert done.returncode == EXIT_OK, done.stderr
    return done.stdout.strip()


# Declared, and read as an artifact ---------------------------------------- #


def test_the_layout_reads_each_roots_shared_files(repo: Path) -> None:
    layout = read_layout(repo / "digline.toml")
    (shared,) = layout.roots[0].shared
    assert shared.key == KEY
    assert shared.path == (repo / "agent" / "instructions.md").resolve()
    assert layout.roots[1].shared == ()


def test_a_shared_file_is_recorded_as_an_artifact_under_its_own_key(
    repo: Path,
) -> None:
    instance = repo / "instances" / "a"
    _run(instance)
    recorded = _recorded(instance)
    assert list(recorded) == [KEY]
    assert recorded[KEY]["text"] == "Answer.\n"


def test_root_given_still_reads_the_shared_files_of_that_root(repo: Path) -> None:
    """`--root` names the store's root, and the climb runs from there for the
    shared files alone."""
    # Started outside the repository, where no climb finds the file: only a
    # climb from the root does.
    instance = repo / "instances" / "a"
    done = cli(
        repo.parent,
        "run",
        "--suite",
        str(instance / "suite.py"),
        "--root",
        str(instance),
    )
    assert done.returncode == EXIT_OK, done.stderr
    assert list(_recorded(instance)) == [KEY]


def test_the_root_that_does_not_share_it_is_refused_as_before(repo: Path) -> None:
    """Instance b's entry names nothing, so the file is outside its
    perimeter, as ADR 0042 §2 has it."""
    instance = repo / "instances" / "b"
    (instance / "suite.py").write_text(SUITE % SHARED, "utf-8")
    done = cli(instance, "run", "--suite", "suite.py")
    assert done.returncode == EXIT_USAGE
    assert "outside the perimeter" in done.stderr
    assert "(ADR 0042 §2)" in done.stderr


def test_a_toml_suite_may_declare_and_pin_a_shared_file(repo: Path) -> None:
    """The TOML form checks its own read boundary at load (ADR 0007 §6), and
    admits the shared file there too, for `artifacts` and `pinned`."""
    instance = repo / "instances" / "a"
    (instance / "cases.json").write_text('[{"id": "c"}]', encoding="utf-8")
    suite_file = instance / "suite.toml"
    suite_file.write_text(
        '[suite]\ntenant = "acme"\nenvironment = "staging"\nname = "qa"\n'
        'cases = "cases.json"\n'
        'artifacts = ["../../agent/instructions.md"]\n'
        'pinned = ["../../agent/instructions.md"]\n'
        '[target]\ntype = "http"\nurl = "http://localhost:8080/answer"\n'
        'output_path = "data"\n'
        '[target.body]\nquestion = "case.vars.question"\n'
        '[[assertions]]\ntype = "contains"\nneedle = "Rome"\n',
        encoding="utf-8",
    )
    suite, target = load_toml_suite(suite_file, root=instance)
    artifacts = read_artifacts(suite, target, instance, root=instance)
    assert list(artifacts) == [KEY]
    pinned = read_pinned(suite, instance, root=instance, artifacts=artifacts)
    assert pinned == (KEY,)


# The key ------------------------------------------------------------------ #


def test_the_key_never_climbs_and_crosses(repo: Path) -> None:
    assert ".." not in KEY.split("/")
    assert KEY.startswith(SHARED_KEY_PREFIX)
    assert barred_from_crossing(KEY) is None


@pytest.mark.parametrize(
    "key", ["repo:/../agent/x.md", "repo:/.git/config", "repo:/x/.digline/t/a.json"]
)
def test_the_rules_of_the_exits_hold_inside_the_shared_form(key: str) -> None:
    assert barred_from_crossing(key) is not None, key


def test_a_file_under_the_root_never_takes_the_shared_form(repo: Path) -> None:
    """A directory named `repo:` under the root would key its files as a
    shared file is keyed: where a `digline.toml` is found, it is refused."""
    instance = repo / "instances" / "a"
    (instance / "repo:").mkdir()
    (instance / "repo:" / "x.md").write_text("x\n", encoding="utf-8")
    (instance / "suite.py").write_text(SUITE % 'Path("repo:/x.md")', "utf-8")
    done = cli(instance, "run", "--suite", "suite.py")
    assert done.returncode == EXIT_USAGE
    assert "under a directory named repo:" in done.stderr


# Refused by name ------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("shared", "said"),
    [
        ('["instances/b/notes.md"]', "which is under the root 'instances/b'"),
        ('["../elsewhere.md"]', "which is outside"),
        ('["agent/missing.md"]', "which is not a file"),
        ('["/etc/hosts"]', "an absolute path"),
        ('"agent/instructions.md"', "not a list of paths"),
    ],
    ids=["under-a-root", "outside", "absent", "absolute", "not-a-list"],
)
def test_a_shared_file_is_refused_by_what_is_wrong(
    repo: Path, shared: str, said: str
) -> None:
    (repo / "instances" / "b" / "notes.md").write_text("b's\n", encoding="utf-8")
    (repo.parent / "elsewhere.md").write_text("x\n", encoding="utf-8")
    (repo / "digline.toml").write_text(
        LAYOUT.replace('["agent/instructions.md"]', shared), encoding="utf-8"
    )
    with pytest.raises(UsageError, match=said):
        read_layout(repo / "digline.toml")
    done = cli(repo / "instances" / "a", "run", "--suite", "suite.py")
    assert done.returncode == EXIT_USAGE
    assert said in done.stderr


def test_a_root_spelled_in_another_case_is_still_the_root(repo: Path) -> None:
    """A shared path that names a root's directory in another case is under
    that root wherever the filesystem says the two spellings are one
    directory, as macOS's and Windows's do by default. The check compared the
    text alone, and `Instances/B/notes.md` passed beside the root
    `instances/b`. Where the filesystem tells the two apart, as Linux's does,
    the spelling names no file, and that is the refusal. (The delta-pass over
    1.5.0, F3)"""
    (repo / "instances" / "b" / "notes.md").write_text("b's\n", encoding="utf-8")
    (repo / "digline.toml").write_text(
        LAYOUT.replace('["agent/instructions.md"]', '["Instances/B/notes.md"]'),
        encoding="utf-8",
    )
    folds_case = (repo / "INSTANCES").exists()
    said = "which is under the root 'instances/b'" if folds_case else "not a file"
    with pytest.raises(UsageError, match=said):
        read_layout(repo / "digline.toml")


def test_no_file_found_shares_nothing(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    assert shared_files(tmp_path) is None


# Promotion, and diff ---------------------------------------------------------- #


def _promote(root: Path, run: str, replacing: str) -> None:
    done = cli(
        root, "promote", "--suite", "suite.py", "--run", run, "--replacing", replacing
    )
    assert done.returncode == EXIT_OK, done.stderr


def test_promotion_takes_the_shared_key_and_diff_names_it(repo: Path) -> None:
    instance = repo / "instances" / "a"
    first = _run(instance)
    _promote(instance, first, "none")
    (repo / "agent" / "instructions.md").write_text("Answer briefly.\n", "utf-8")
    second = _run(instance)
    done = cli(instance, "diff", "--suite", "suite.py", first, second)
    assert done.returncode == EXIT_OK, done.stderr
    assert KEY in done.stdout, done.stdout
    compared = cli(instance, "compare", "--suite", "suite.py", "--run", second)
    assert KEY in compared.stdout, compared.stdout
