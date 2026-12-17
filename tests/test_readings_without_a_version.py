"""Readings for a program that reads a store, none of which moves a version.

- `Suite.case_kinds()` and `CaseKinds`: the declared cases by kind, subject,
  canary, calibration case and reviewed answer, beside `Declared`.
- `digline.host.baseline_key`: which stored run the reference was promoted
  from, read from the reference alone.
- `digline.host.read_toml_declaration`: a `suite.toml`'s tenant, name and
  cases by kind, with no plugin imported and no target or judge built.
- `digline.host.read_cases`: the cases in a file, without the suite that names
  it, its modules or its provider.
- `digline.targets.installed`: the providers this environment declares,
  without importing one.

The runs are written by a real `digline run`, with a target and a judge that
are functions, and the reference by a real `digline promote`. No provider and
no model is called.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from digline.core import CaseKinds, Declared, Written
from digline.host import (
    TomlDeclaration,
    baseline_key,
    load_suite,
    read_cases,
    read_toml_declaration,
    run_keys,
    suite_runs,
    to_withhold,
)
from digline.host.errors import UsageError
from digline.store import FileResultStore, RunRef
from digline.targets import GROUP

REPO = Path(__file__).resolve().parent.parent

#: One case of each kind. Two samples, because a canary needs them; a judge
#: that answers 0.5, inside the calibration band.
SUITE_PY = """\
from digline.core import JudgeReply, LlmRubric
from digline.run import Calibration, Case, Response, ReviewedAnswer, Suite


def judge(prompt):
    return JudgeReply(score=0.5, reason="r")


suite = Suite(
    tenant="acme",
    environment="staging",
    name="kinds",
    samples=2,
    min_agreement="2/2",
    assertions=[LlmRubric(rubric="right?", judge=judge, threshold=0.4,
                          tolerance=0.05)],
    cases=[
        Case(id="asks"),
        Case(id="also-asks"),
        Case(id="canary", canary=True),
        Case(id="band", calibration=Calibration(
            output="half", check="llm_rubric", low=0.3, high=0.7, input="q")),
        Case(id="seen", reviewed_answer=ReviewedAnswer(
            output="yes", check="llm_rubric", good=True, input="q")),
    ],
)


def target(case):
    return Response(output="yes", cost_usd=0.01)
"""

#: The same five cases, as data: the cases file `suite.toml` names.
CASES = [
    {"id": "asks"},
    {"id": "also-asks"},
    {"id": "canary", "canary": True},
    {
        "id": "band",
        "calibration": {
            "output": "half",
            "check": "llm_rubric",
            "low": 0.3,
            "high": 0.7,
            "input": "q",
        },
    },
    {
        "id": "seen",
        "reviewed_answer": {
            "output": "yes",
            "check": "llm_rubric",
            "good": True,
            "input": "q",
        },
    },
]

#: A suite whose judge is Bedrock's, so loading it imports `digline_bedrock`
#: and `boto3`; reading its declaration must import neither.
SUITE_TOML = """\
[suite]
tenant = "acme"
environment = "staging"
name = "kinds"
cases = "cases.json"
samples = 2
min_agreement = "2/2"

[target]
type = "http"
url = "http://127.0.0.1:9/answer"
output_path = "answer"

  [target.body]
  question = "case.vars.question"

[[assertions]]
type = "llm_rubric"
rubric = "right?"
threshold = 0.4
tolerance = 0.05
judge = "bedrock/anthropic.claude-haiku-4-5"
"""

KINDS = CaseKinds(
    subject=frozenset({"asks", "also-asks"}),
    canaries=frozenset({"canary"}),
    calibration=frozenset({"band"}),
    reviewed=frozenset({"seen"}),
)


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


@pytest.fixture
def runs(tmp_path: Path) -> Path:
    """Two runs of the suite, the first promoted, by the command line."""
    (tmp_path / "suite_kinds.py").write_text(SUITE_PY, encoding="utf-8")
    for _ in range(2):
        done = digline(tmp_path, "run", "--suite", "suite_kinds.py")
        assert done.returncode == 0, done.stderr
    return tmp_path


# -- CaseKinds ---------------------------------------------------------------- #


def test_the_kinds_are_the_suite_s_and_the_run_s(runs: Path) -> None:
    """The kinds read from the suite are the ones the run recorded on each
    case, and together they are the declaration the exit code reads."""
    suite, _ = load_suite(str(runs / "suite_kinds.py"), root=runs)
    kinds = suite.case_kinds()
    assert kinds == KINDS
    assert kinds.counts() == {
        "subject": 2,
        "canaries": 1,
        "calibration": 1,
        "reviewed": 1,
    }
    assert kinds.declared == suite.declared()
    assert kinds.declared.every == frozenset(c.id for c in suite.cases)

    store = FileResultStore(runs)
    key = run_keys(store, "acme", "kinds").keys[0].key
    run = store.read_run(RunRef(tenant="acme", suite="kinds", key=key))
    assert frozenset(r.case_id for r in run.results if r.canary) == kinds.canaries
    assert (
        frozenset(r.case_id for r in run.results if r.calibration is not None)
        == kinds.calibration
    )
    assert (
        frozenset(r.case_id for r in run.results if r.reviewed is not None)
        == kinds.reviewed
    )


def test_a_hand_built_declaration_is_not_given_kinds() -> None:
    """The reason the kinds sit beside `Declared`: a program builds one from
    the ids it knows, and it carries no count that nobody gave it."""
    hand = Declared(subject=frozenset({"a"}), watching=frozenset({"b"}))
    assert not hasattr(hand, "calibration")


# -- baseline_key ------------------------------------------------------------- #


def test_the_reference_is_named_by_the_key_of_its_run(runs: Path) -> None:
    store = FileResultStore(runs)
    assert baseline_key(store, "acme", "kinds") is None
    first, second = (k.key for k in run_keys(store, "acme", "kinds").keys)
    promoted = digline(
        runs,
        "promote",
        "--suite",
        "suite_kinds.py",
        "--run",
        first,
        "--replacing",
        "none",
    )
    assert promoted.returncode == 0, promoted.stderr

    assert baseline_key(store, "acme", "kinds") == first
    assert suite_runs(store, "acme", "kinds", mint=None).baseline_key == first
    assert first != second


def test_a_reference_that_cannot_be_read_is_not_no_reference(runs: Path) -> None:
    store = FileResultStore(runs)
    first = run_keys(store, "acme", "kinds").keys[0].key
    promoted = digline(
        runs, "promote", "--suite", "suite_kinds.py", "--run", first,
        "--replacing", "none",
    )  # fmt: skip
    assert promoted.returncode == 0, promoted.stderr
    (reference,) = (runs / ".digline" / "acme" / "baselines").glob("kinds*.json")
    reference.write_text("{", encoding="utf-8")
    listed = suite_runs(store, "acme", "kinds", mint=None)
    assert listed.baseline_key is None and listed.baseline_refused
    with pytest.raises(Exception) as refused:
        baseline_key(store, "acme", "kinds")
    assert type(refused.value).__name__ == "DocumentRefusedError"


# -- read_toml_declaration ---------------------------------------------------- #


@pytest.fixture
def toml_suite(tmp_path: Path) -> Path:
    (tmp_path / "suite.toml").write_text(SUITE_TOML, encoding="utf-8")
    (tmp_path / "cases.json").write_text(json.dumps(CASES), encoding="utf-8")
    return tmp_path / "suite.toml"


def test_the_declaration_is_the_loaded_suite_s(
    toml_suite: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The control: loading the suite builds Bedrock's judge, and the
    declaration read without building it says the same cases by kind. The
    judge needs a region to be built, and no credential."""
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-1")
    declared = read_toml_declaration(toml_suite)
    suite, _ = load_suite(str(toml_suite), root=toml_suite.parent)
    assert declared == TomlDeclaration(
        tenant="acme", environment="staging", name="kinds", kinds=KINDS
    )
    assert declared.kinds == suite.case_kinds()
    assert (declared.tenant, declared.environment, declared.name) == (
        suite.tenant,
        suite.environment,
        suite.name,
    )
    assert "config_hash" in declared.not_read


#: Prints which provider modules a reading imported, in a process of its own.
PROBE = """\
import sys
from pathlib import Path

from digline.host import load_suite, read_toml_declaration

path = Path(sys.argv[1])
if sys.argv[2] == "declaration":
    read_toml_declaration(path)
else:
    load_suite(str(path), root=path.parent)
print(sorted(m for m in ("digline_bedrock", "boto3") if m in sys.modules))
"""


@pytest.mark.parametrize(
    ("reading", "imported"),
    [("declaration", "[]"), ("load", "['boto3', 'digline_bedrock']")],
)
def test_the_declaration_imports_no_plugin(
    toml_suite: Path, reading: str, imported: str
) -> None:
    """`load` is the control that the probe sees an import: the same file,
    loaded, imports the plugin and its SDK."""
    env = {
        **os.environ,
        "AWS_DEFAULT_REGION": "eu-west-1",
        "AWS_ACCESS_KEY_ID": "",
        "AWS_SECRET_ACCESS_KEY": "",
    }
    done = subprocess.run(
        [sys.executable, "-c", PROBE, str(toml_suite), reading],
        capture_output=True,
        text=True,
        check=False,
        env=env,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == imported


def test_the_declaration_refuses_a_cases_file_outside_the_perimeter(
    toml_suite: Path,
) -> None:
    """The cases are read by `load_toml_suite`'s own function, held to the
    same perimeter."""
    toml_suite.write_text(
        SUITE_TOML.replace('cases = "cases.json"', 'cases = "../cases.json"'),
        encoding="utf-8",
    )
    with pytest.raises(UsageError, match="cases"):
        read_toml_declaration(toml_suite)


def test_the_declaration_needs_the_suite_s_three_words(toml_suite: Path) -> None:
    toml_suite.write_text(SUITE_TOML.replace('tenant = "acme"\n', ""), encoding="utf-8")
    with pytest.raises(UsageError, match="`tenant`"):
        read_toml_declaration(toml_suite)


# -- read_cases --------------------------------------------------------------- #

#: A suite whose import is seen: it leaves a file behind.
MARKED_PY = """\
from pathlib import Path

Path(__file__).with_name("imported").touch()
raise RuntimeError("the suite was imported")
"""

#: Reads the cases with every socket refused, and prints what the reading, and
#: not `digline.host`'s own import, brought in. `suite` is the control.
CASES_PROBE = """\
import socket
import sys
from pathlib import Path

from digline.host import load_suite, read_cases


def refused(*args, **kwargs):
    raise AssertionError("a socket was opened")


socket.socket = refused
here = Path(sys.argv[1])
before = set(sys.modules)
if sys.argv[2] == "cases":
    print(len(read_cases(here / "cases.json")))
else:
    try:
        load_suite(str(here / "suite.py"), root=here)
    except Exception:
        print("refused")
print(sorted(m for m in set(sys.modules) - before if m.startswith("digline_")))
"""


@pytest.mark.parametrize(
    ("reading", "said", "imported"), [("cases", "5", False), ("suite", "refused", True)]
)
def test_the_cases_are_read_without_importing_the_suite(
    tmp_path: Path, reading: str, said: str, imported: bool
) -> None:
    """`suite` is the control that the mark sees an import."""
    (tmp_path / "suite.py").write_text(MARKED_PY, encoding="utf-8")
    (tmp_path / "cases.json").write_text(json.dumps(CASES), encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-c", CASES_PROBE, str(tmp_path), reading],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.split("\n")[:2] == [said, "[]"]
    assert (tmp_path / "imported").exists() is imported


def test_the_cases_are_read_beside_a_provider_that_is_not_installed(
    toml_suite: Path,
) -> None:
    """The control is the same suite, which does not load."""
    named = SUITE_TOML.replace("bedrock/", "nowhere/")
    assert named != SUITE_TOML
    toml_suite.write_text(named, encoding="utf-8")
    with pytest.raises(Exception, match="nowhere"):
        load_suite(str(toml_suite), root=toml_suite.parent)
    read = read_cases(toml_suite.parent / "cases.json")
    assert [case.id for case in read] == [case["id"] for case in CASES]
    (reviewed,) = [c.reviewed_answer for c in read if c.reviewed_answer is not None]
    assert (reviewed.output, reviewed.input, reviewed.good) == ("yes", "q", True)


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ('[{"id": "a"}, ', "cases.json is not valid JSON at line 1"),
        ('{"id": "a"}', "cases.json holds a dict"),
        ('[{"id": "a"}, 3]', "cases.json #2: this entry is not an object"),
        ('[{"id": "a"}, {"id": "b", "var": {}}]', "cases.json #2"),
        ('[{"id": "a"}, {"id": ""}]', "cases.json #2"),
    ],
    ids=["not JSON", "not an array", "not an object", "unknown field", "not a case"],
)
def test_a_malformed_cases_file_is_refused_whole(
    tmp_path: Path, text: str, said: str
) -> None:
    path = tmp_path / "cases.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(UsageError, match=said):
        read_cases(path)


def test_the_cases_are_read_as_the_file_is_now_and_absent_is_none(
    tmp_path: Path,
) -> None:
    path = tmp_path / "cases.json"
    assert read_cases(path) == []
    path.write_text('[{"id": "a"}, {"id": "a"}]', encoding="utf-8")
    assert [case.id for case in read_cases(path)] == ["a", "a"]
    path.write_text('[{"id": "b"}]', encoding="utf-8")
    assert [case.id for case in read_cases(str(path))] == ["b"]


def test_a_file_in_a_missing_directory_is_no_cases(tmp_path: Path) -> None:
    """The control for the tests below: the file is missing, and nothing hid it."""
    assert read_cases(tmp_path / "not-there" / "cases.json") == []


@pytest.mark.parametrize("linked", ["file", "directory"])
def test_a_link_to_nothing_is_refused_and_not_read_as_no_cases(
    tmp_path: Path, linked: str
) -> None:
    (tmp_path / "link").symlink_to(tmp_path / "not-there")
    path = tmp_path / "link"
    if linked == "directory":
        path = path / "cases.json"
    with pytest.raises(UsageError, match="could not be read"):
        read_cases(path)


@pytest.mark.skipif(
    not hasattr(os, "geteuid") or os.geteuid() == 0, reason="root reads every directory"
)
def test_a_file_behind_a_directory_not_readable_is_refused(tmp_path: Path) -> None:
    """`Path.exists()` raises here on 3.12 and answers `False` on 3.14."""
    locked = tmp_path / "locked"
    locked.mkdir()
    path = locked / "cases.json"
    path.write_text('[{"id": "a"}]', encoding="utf-8")
    locked.chmod(0)
    try:
        with pytest.raises(UsageError, match="could not be read"):
            read_cases(path)
    finally:
        locked.chmod(0o700)
    assert [case.id for case in read_cases(path)] == ["a"]


@pytest.mark.parametrize("name", ["a\x00b.json", "n" * 5000, "file/cases.json"])
def test_a_path_no_file_can_have_is_refused(tmp_path: Path, name: str) -> None:
    (tmp_path / "file").write_text("", encoding="utf-8")
    with pytest.raises(UsageError, match="could not be read"):
        read_cases(tmp_path / name)


@pytest.mark.parametrize("kind", ["pipe", "directory"])
def test_what_is_not_a_regular_file_is_refused_without_being_opened(
    tmp_path: Path, kind: str
) -> None:
    """In a process of its own with a limit: opening a pipe with no writer
    waits, and this would then wait with it."""
    path = tmp_path / "cases.json"
    if kind == "pipe":
        os.mkfifo(path)
    else:
        path.mkdir()
    done = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; from digline.host import read_cases; read_cases(sys.argv[1])",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert done.returncode == 1
    assert "UsageError" in done.stderr and "it is not a regular file" in done.stderr


@pytest.mark.parametrize(
    ("text", "said"),
    [
        ("[" * 200_000 + "]" * 200_000, "cases.json nests its values too deep"),
        (
            '[{"id": "a", "vars": {"n": ' + "9" * 5000 + "}}]",
            "cases.json holds a whole number too long",
        ),
    ],
    ids=["nested", "integer"],
)
def test_json_python_cannot_hold_is_refused(
    tmp_path: Path, text: str, said: str
) -> None:
    path = tmp_path / "cases.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(UsageError, match=said):
        read_cases(path)


@pytest.mark.parametrize(
    "content",
    [
        b'[{"id": "a", "expected": "KEPT-BACK"}, ',
        b'[{"id": "a", "expected": "KEPT-BACK \xff"}]',
        b'[{"id": "KEPT-BACK", "vars": {"n": ' + b"9" * 5000 + b"}}]",
    ],
    ids=["not JSON", "not UTF-8", "integer"],
)
def test_a_refused_file_is_not_chained_to_the_refusal(
    tmp_path: Path, content: bytes
) -> None:
    """Nothing the refusal is chained to holds the file, `__context__` included:
    `raise ... from None` hides that one and keeps it."""
    path = tmp_path / "cases.json"
    path.write_bytes(content)
    with pytest.raises(UsageError) as raised:
        read_cases(path)
    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None
    assert "KEPT-BACK" not in str(raised.value)
    # And what the sentence quotes: `Written` keeps that exception in a field.
    said = raised.value.args[0]
    if isinstance(said, Written):
        assert isinstance(said.cause, json.JSONDecodeError)
        assert (said.cause.doc, said.cause.__traceback__) == ("", None)
        # Still a decoder's words, so still kept from a front end's reader.
        assert to_withhold(raised.value)
        assert "Expecting" in str(raised.value)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", ["a"]),
        ("vars", "text"),
        ("context", "text"),
        ("metadata", "text"),
        ("suspended", ["why"]),
        ("label", "text"),
        ("group", ["g"]),
        ("canary", "text"),
    ],
)
def test_the_fields_whose_type_is_not_checked_are_the_ones_the_page_names(
    tmp_path: Path, field: str, value: object
) -> None:
    """`docs/api.md` lists them. One that gains a check leaves that list."""
    path = tmp_path / "cases.json"
    path.write_text(json.dumps([{"id": "a", field: value}]), encoding="utf-8")
    [case] = read_cases(path)
    assert getattr(case, field) == value
    page = (REPO / "docs" / "api.md").read_text(encoding="utf-8")
    start = page.index("- **Not checked: the type of")
    assert f"`{field}`" in page[start : page.index("**", start + 4)]


# -- installed ---------------------------------------------------------------- #


INSTALLED_PROBE = """\
import sys

from digline.targets import installed

names = installed()
print(",".join(names))
print(sorted(m for m in sys.modules if m.startswith("digline_")))
"""


def test_installed_names_the_providers_without_importing_one() -> None:
    done = subprocess.run(
        [sys.executable, "-c", INSTALLED_PROBE],
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    names, imported = done.stdout.splitlines()
    assert {"anthropic", "bedrock", "openai"} <= set(names.split(","))
    assert imported == "[]"


@pytest.mark.parametrize(
    "plugin", ["digline-anthropic", "digline-bedrock", "digline-openai"]
)
def test_the_group_is_the_one_each_plugin_declares(plugin: str) -> None:
    project = tomllib.loads(
        (REPO / "packages" / plugin / "pyproject.toml").read_text(encoding="utf-8")
    )
    assert GROUP in project["project"]["entry-points"]
