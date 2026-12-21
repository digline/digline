"""Schema 27 and journal format 5, the train of ADR 0085, held whole.

What the bump owes before any passenger lands: the step from 26 on documents
digline 1.10.1 itself wrote, an archive at 26 refused until it is migrated,
the old readers refusing the new formats on their version, and a journal at 4
refused with what to do. Each passenger's own behaviour is held in its own file.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from tests._helpers import cli
from tests._reporting_endpoint import reporting_endpoint
from tests._tags import archived_source

from digline.cli.main import EXIT_OK, EXIT_UNJUDGED, EXIT_USAGE
from digline.core.run import SCHEMA_VERSION, run_from_dict
from digline.store import JOURNAL_VERSION, FileResultStore
from digline.store.migrate import migrate_file, upgrade_document

#: The last release that writes 26 and journal format 4.
LAST_AT_26 = "v1.10.1"

#: A suite every digline here can load. `DIE_AT` kills the process at that call,
#: which is how a journal is left behind. Its answers depend on `WORSE`, so a
#: comparison has something to say.
SUITE = """\
import os
from digline.core import Contains, Precision
from digline.run import Case, Response, Suite

calls = 0

def target(case):
    global calls
    calls += 1
    if str(calls) == os.environ.get("DIE_AT"):
        os._exit(9)
    worse = os.environ.get("WORSE") and case.id == "two"
    return Response(output="no" if worse else "ok", cost_usd=0.01)

suite = Suite(
    tenant="acme",
    environment="dev",
    name="qa",
    assertions=[Contains(needle="ok"), Contains(needle="o", name="has_o")],
    run_assertions=[Precision(over="contains", threshold=0.5, tolerance=0.0)],
    cases=[
        Case(id="one", label="positive"),
        Case(id="two", label="negative"),
        Case(id="three", label="positive"),
    ],
)
"""


def digline_of(
    source: Path, root: Path, *args: str, **env: str
) -> subprocess.CompletedProcess[str]:
    """The command line of the digline whose `src` is `source`, run in `root`.

    The file it was imported from is printed on standard error and checked, so
    this checkout's editable install cannot answer in its place."""
    done = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            "import sys, digline; print(digline.__file__, file=sys.stderr); "
            "from digline.cli import main; sys.exit(main(sys.argv[1:]))",
            *args,
        ],
        cwd=root,
        env={**os.environ, "PYTHONPATH": str(source), **env},
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.stderr.startswith(str(source)), done.stdout + done.stderr
    return done


def documents(root: Path) -> list[Path]:
    """Every run and reference under `root`'s store."""
    store = root / ".digline" / "acme"
    found = [*store.glob("runs/qa/*.json"), *store.glob("baselines/*.json")]
    assert found, f"no document under {store}"
    return sorted(found)


#: A subject case and a reviewed answer, whose judge agrees with the person.
ROUND = """\
from digline.core import JudgeReply, LlmRubric
from digline.run import Case, Response, ReviewedAnswer, Suite


def judge(prompt):
    return JudgeReply(score=1.0, reason="r")


def target(case):
    return Response(output="yes", input="How long?")


suite = Suite(
    tenant="acme",
    environment="dev",
    name="qa",
    assertions=[LlmRubric(rubric="r", judge=judge, threshold=0.7, tolerance=0.05)],
    cases=[
        Case(id="by-hand"),
        Case(id="said", reviewed_answer=ReviewedAnswer(
            output="fourteen days", check="llm_rubric", good=True, input="How long?")),
    ],
    samples=2,
    min_agreement="2/2",
)
"""


@pytest.fixture
def old(tmp_path: Path) -> Path:
    return archived_source(LAST_AT_26, tmp_path / "old")


@pytest.fixture
def archive(old: Path, tmp_path: Path) -> Path:
    """A store digline 1.10.1 wrote: a run promoted as the reference, and a
    later one that got worse."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    first = digline_of(old, root, "run", "--suite", "suite.py")
    assert first.returncode == EXIT_OK, first.stderr
    promoted = digline_of(
        old,
        root,
        *("promote", "--suite", "suite.py", "--run", first.stdout.strip()),
        *("--replacing", "none"),
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr
    second = digline_of(old, root, "run", "--suite", "suite.py", WORSE="1")
    assert second.stdout.strip(), second.stderr
    assert [json.loads(p.read_text())["schema_version"] for p in documents(root)] == [
        26
    ] * 3
    return root


READINGS = (
    ("log", "--suite", "suite.py"),
    ("compare", "--suite", "suite.py", "--run", "latest"),
    ("explain", "--suite", "suite.py", "--run", "latest"),
)


# --------------------------------------------------------------------------- #
# The step from 26
# --------------------------------------------------------------------------- #


def test_the_step_writes_the_version_and_nothing_else(archive: Path) -> None:
    """On real documents of 1.10.1, a run and a reference: no key is added,
    removed or changed, so each reads as what it was (ADR 0085 §5)."""
    for path in documents(archive):
        before: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        assert upgrade_document(before) == {**before, "schema_version": SCHEMA_VERSION}
        # Read by this reader: what the step leaves is a whole document.
        assert run_from_dict(upgrade_document(before)).suite == "qa"


def test_migrating_twice_writes_once(archive: Path) -> None:
    for path in documents(archive):
        assert migrate_file(path) == 26
        first = path.read_bytes()
        assert migrate_file(path) is None
        assert path.read_bytes() == first


def test_a_re_judge_of_1_10_1_is_one_of_its_own_suite(
    old: Path, tmp_path: Path
) -> None:
    """The field is missing from the migrated document, and every reading takes
    the run as a replay of this suite's own: none names another suite, and
    deleting the run it came from still removes it. (ADR 0083 §4)"""
    root = tmp_path / "replayed"
    root.mkdir()
    (root / "suite.py").write_text(
        SUITE.replace('name="qa",', 'name="qa", record_responses=True,'),
        encoding="utf-8",
    )
    made = [
        digline_of(old, root, "run", "--suite", "suite.py"),
        digline_of(old, root, "rejudge", "--suite", "suite.py", "--run", "latest"),
    ]
    assert [done.returncode for done in made] == [EXIT_OK] * 2, made[1].stderr
    source, key = (done.stdout.strip() for done in made)
    assert cli(root, "migrate", "--suite", "suite.py").returncode == EXIT_OK

    path = root / ".digline/acme/runs/qa" / f"{key}.json"
    migrated = json.loads(path.read_text(encoding="utf-8"))
    assert migrated["schema_version"] == SCHEMA_VERSION
    assert migrated["rejudged_from"] == source
    assert "rejudged_from_suite" not in migrated
    assert run_from_dict(migrated).rejudged_from_suite is None

    explained = cli(root, "explain", "--suite", "suite.py", "--run", key)
    assert "replayed from a stored run" in explained.stdout, explained.stderr
    logged = cli(root, "log", "--suite", "suite.py", "--json")
    (replay,) = json.loads(logged.stdout)["replays"]
    assert (replay["source"], replay["source_suite"]) == (source, None)
    for said in (explained.stdout, cli(root, "log", "--suite", "suite.py").stdout):
        assert "of suite" not in said

    deleted = cli(root, "delete", "--suite", "suite.py", "--run", source)
    assert f"removed replay {key}" in deleted.stdout, deleted.stderr


def test_a_round_and_a_suite_with_no_target_of_1_10_1(
    old: Path, tmp_path: Path
) -> None:
    """Neither key is in a migrated document, and neither is written into it.

    A round on the reviewed answers made by 1.10.1 reads as any re-judge: the
    document does not say what it is, so `explain` exits 2 over the subject case
    it lacks, as 1.10.1 did. That no case of it asked the target is read all the
    same, from its cases, so `compare` refuses it for its kind.
    (ADR 0067 §1 (d); ADR 0089 §5)"""
    root = tmp_path / "rounds"
    root.mkdir()
    (root / "suite.py").write_text(ROUND, encoding="utf-8")
    at = ("--suite", "suite.py")
    first = digline_of(old, root, "run", *at)
    assert first.returncode == EXIT_OK, first.stderr
    promoted = digline_of(
        old, root, "promote", *at, "--run", first.stdout.strip(), "--replacing", "none"
    )
    assert promoted.returncode == EXIT_OK, promoted.stderr
    again = digline_of(old, root, "rejudge", *at, "--run", "latest", "--reviewed")
    assert again.returncode == EXIT_OK, again.stderr
    key = again.stdout.strip()
    assert cli(root, "migrate", *at).returncode == EXIT_OK

    runs = root / ".digline/acme/runs/qa"
    migrated = json.loads((runs / f"{key}.json").read_text(encoding="utf-8"))
    assert migrated["rejudged_from"] == first.stdout.strip()
    assert not {"rejudged_only", "answers"} & set(migrated)
    # It holds no case that asked the target, which its cases say: so it is of
    # the other kind, and is refused for that and not as a round.
    refused = cli(root, "compare", *at, "--run", key)
    assert refused.returncode == EXIT_USAGE, refused.stdout
    assert "was given before the run" in refused.stderr
    assert "is a round of" not in refused.stderr
    explained = cli(root, "explain", *at, "--run", key)
    assert explained.returncode == EXIT_UNJUDGED, explained.stderr
    assert "This run asked the system nothing" in explained.stdout
    # The run it came from did ask, on its subject case.
    source = cli(root, "explain", *at, "--run", first.stdout.strip())
    assert "asked the system nothing" not in source.stdout


def test_how_long_a_run_of_1_10_1_took_is_not_recorded(archive: Path) -> None:
    """Migrated, neither a run nor its reference holds a time, and nothing writes
    one: every reading says *not recorded*, never a zero. Held against the old
    reference, a run of now says which side recorded none. (ADR 0088 §2, §5)"""
    at = ("--suite", "suite.py")
    assert cli(archive, "migrate", *at).returncode == EXIT_OK
    for path in documents(archive):
        document = json.loads(path.read_text(encoding="utf-8"))
        assert not {"duration", "resumed_at"} & set(document)
        assert all("judge_time" not in case for case in document["results"])
    old_one = cli(archive, "explain", *at, "--run", "latest")
    assert "Not recorded: this document carries no duration." in old_one.stdout
    assert "Not recorded: this document carries no judges' time." in old_one.stdout
    assert (
        "the run took" not in cli(archive, "compare", *at, "--run", "latest").stdout
    )  # neither side has one
    found = json.loads(cli(archive, "explain", *at, "--run", "latest", "--json").stdout)
    assert (found["duration"], found["resumed_at"]) == (None, [])
    assert [case["judges"] for case in found["judge_time"]] == [None] * 3

    ran = cli(archive, "run", *at)
    assert ran.returncode == EXIT_OK, ran.stderr
    compared = cli(archive, "compare", *at, "--run", ran.stdout.strip())
    assert "; the reference records no duration" in compared.stdout
    sides = json.loads(cli(archive, "compare", *at, "--run", "latest", "--json").stdout)
    assert sides["duration"]["now"]["wall_ms"] > 0
    assert sides["duration"]["before"] is None
    assert {one["judges"] is None for one in sides["judge_time"]["now"]} == {False}
    assert {one["judges"] is None for one in sides["judge_time"]["before"]} == {True}


def test_a_partial_measurement_of_1_10_1_asked_the_suites_checks(
    old: Path, archive: Path
) -> None:
    """No digline before 27 measured a proposal, so the key is absent after the
    step and every reader says the suite's sentence. (ADR 0081 §10)"""
    wrote = digline_of(old, archive, "run", "--suite", "suite.py", "--case", "one")
    key = wrote.stdout.strip()
    assert key, wrote.stderr
    assert cli(archive, "migrate", "--suite", "suite.py").returncode == EXIT_OK
    path = archive / ".digline" / "acme" / "runs" / "qa" / f"{key}.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    assert set(document["partial"]) == {
        "cases",
        "samples",
        "suite_samples",
        "suite_config_hash",
    }
    run = run_from_dict(document)
    assert run.partial is not None and run.partial.proposal is None
    read = cli(archive, "explain", "--suite", "suite.py", "--run", key)
    assert "A partial measurement: 1 of 3 cases" in read.stdout, read.stderr
    assert "proposal" not in read.stdout


def test_a_journal_of_1_10_1_is_finished_by_it_or_started_again(
    old: Path, tmp_path: Path
) -> None:
    """Format 4 holds no judges' bill, no time and no series, so this digline
    does not resume it. It names the digline that can, offers no `--resume` of
    its own, and leaves the paid cases on disk. What that run spent is in no
    series' sum, and the sentence says so. (ADR 0085 §3; #1208)"""
    root = tmp_path / "project"
    root.mkdir()
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    at = ("--suite", "suite.py")
    stopped = digline_of(old, root, "run", *at, "--series", "s", "--max-cost", "0.015")
    assert stopped.returncode == EXIT_UNJUDGED, stopped.stderr
    [leg] = (root / ".digline/acme/runs/qa/.pending").glob("*.jsonl")
    before = leg.read_bytes()
    assert json.loads(before.splitlines()[0])["journal_version"] == 4

    plain = cli(root, "run", *at, "--series", "s", "--max-cost-series", "1")
    assert plain.returncode == EXIT_OK, plain.stderr
    # The version is the one the old source read of the installed package, so
    # only the sentence is held. (`digline_of`)
    assert ", which wrote it, or start it again" in plain.stderr
    assert "--resume" not in plain.stderr
    assert (
        "1 run of this suite that did not finish left a journal this digline "
        "cannot read, and is not counted"
    ) in plain.stderr
    refused = cli(root, "run", *at, "--resume")
    assert refused.returncode == EXIT_USAGE, refused.stderr
    assert leg.read_bytes() == before
    finished = digline_of(old, root, "run", *at, "--resume")
    assert finished.returncode == EXIT_OK, finished.stderr


def test_an_archive_at_26_is_refused_until_it_is_migrated(archive: Path) -> None:
    """Every reading stops and names `digline migrate`, nothing is called and
    nothing is written; once migrated the same commands answer."""
    before = {path: path.read_bytes() for path in documents(archive)}
    listed = cli(archive, "list", "--suite", "suite.py")
    assert "at schema 26" in listed.stdout + listed.stderr
    assert "run `digline migrate`" in listed.stdout + listed.stderr

    run = cli(archive, "run", "--suite", "suite.py")
    assert run.returncode == EXIT_USAGE, run.stderr
    assert f"is at schema 26, and this digline reads schema {SCHEMA_VERSION}" in (
        run.stderr
    ), run.stderr
    assert "Run `digline migrate` to bring it up to date" in run.stderr

    key = next((archive / ".digline/acme/runs/qa").glob("*.json")).stem
    compared = cli(archive, "compare", "--suite", "suite.py", "--run", key)
    assert compared.returncode == EXIT_USAGE, compared.stderr
    assert "Run `digline migrate` to bring it up to date" in compared.stderr
    assert {path: path.read_bytes() for path in documents(archive)} == before

    migrated = cli(archive, "migrate", "--suite", "suite.py")
    assert migrated.returncode == EXIT_OK, migrated.stderr
    assert "3 migrated, 0 already current, 0 refused" in migrated.stdout
    for command in READINGS:
        read = cli(archive, *command)
        assert read.returncode in (0, 1), read.stderr
        assert "schema" not in read.stderr, read.stderr


# --------------------------------------------------------------------------- #
# A pass 1.10.1 recorded where an `EachStep`'s rule applied to no step
# --------------------------------------------------------------------------- #

#: Two of the four cases never reach the rule, and `mine` is a suite's own check
#: that writes the same key with the same 0.
STEPS = """\
import os
from dataclasses import dataclass

from digline.core import AssertionBase, EachStep, OutputKind, PassRate, TEXT_ONLY
from digline.run import Case, Response, Suite


@dataclass(frozen=True, slots=True)
class Mine(AssertionBase):
    name: str = "mine"
    threshold: float = 1.0
    tolerance: float | None = None
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __call__(self, inputs):
        return self._graded(1.0, "a count of its own", metadata={"steps_checked": 0})


def authorised(before):
    return any(step.tool == "ask" for step in before)


def refunds(step, state):
    return step.tool == "refund"


def holds(step, state):
    return state


ASK = {"actor": "tool", "tool": "ask", "result": "granted"}
REFUND = {"actor": "tool", "tool": "refund", "result": "done"}
PATHS = {"kept": [ASK, REFUND], "broken": [REFUND], "question": [ASK], "other": [ASK]}


def target(case):
    steps = [{"index": at, **step} for at, step in enumerate(PATHS[case.id])]
    return Response(output="done", metadata={"steps": steps})


SAMPLES = int(os.environ.get("SAMPLES", "1"))
suite = Suite(
    tenant="acme",
    environment="dev",
    name="qa",
    assertions=[
        EachStep("rule", authorised, refunds, holds),
        Mine(),
    ],
    run_assertions=[PassRate(over="rule", threshold=0.4, tolerance=0.0)],
    cases=[Case(id=key) for key in PATHS],
    samples=SAMPLES,
    min_agreement=None if SAMPLES == 1 else "2/3",
)
"""


def verdicts_on_disk(path: Path) -> Any:
    document = json.loads(path.read_text(encoding="utf-8"))
    return [case["verdicts"] for case in document["results"]]


@pytest.mark.parametrize("samples", ["1", "3"])
def test_a_pass_that_checked_nothing_is_read_as_not_applicable_and_not_rewritten(
    old: Path, tmp_path: Path, samples: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR 0092 §9, on a run and a reference digline 1.10.1 wrote: read under
    the new outcome, and on disk the verdict it was, after `migrate` and after a
    promotion that writes the run again. The control is the same key on a check
    of the suite's own, which stays a pass."""
    monkeypatch.setenv("SAMPLES", samples)
    root = tmp_path / "project"
    root.mkdir()
    (root / "suite.py").write_text(STEPS, encoding="utf-8")
    wrote = digline_of(old, root, "run", "--suite", "suite.py")
    assert wrote.returncode == EXIT_OK, wrote.stderr
    at = ("--suite", "suite.py", "--run", wrote.stdout.strip())
    promoted = digline_of(old, root, "promote", *at, "--replacing", "none")
    assert promoted.returncode == EXIT_OK, promoted.stderr
    before = {path: verdicts_on_disk(path) for path in documents(root)}
    migrated = cli(root, "migrate", "--suite", "suite.py")
    assert migrated.returncode == EXIT_OK, migrated.stderr
    assert {path: verdicts_on_disk(path) for path in documents(root)} == before

    for path in documents(root):
        run = run_from_dict(json.loads(path.read_text(encoding="utf-8")))
        read = {
            (case.case_id, verdict.score.name): verdict.status
            for case in run.results
            for verdict in case.verdicts
        }
        assert {k[0]: v for k, v in read.items() if k[1] == "rule"} == {
            "kept": "pass",
            "broken": "fail",
            "question": "not_applicable",
            "other": "not_applicable",
        }
        assert {v for k, v in read.items() if k[1] == "mine"} == {"pass"}
    # Written again by this digline: the same verdicts.
    again = cli(root, "promote", *at, "--replacing", wrote.stdout.strip())
    assert again.returncode == EXIT_OK, again.stderr
    assert {path: verdicts_on_disk(path) for path in documents(root)} == before


def test_a_pass_rate_that_changes_value_says_why(old: Path, tmp_path: Path) -> None:
    """Nothing in the system moved: 3 of 4 read 0.75 and is 1 of 2. The
    comparison is made on the cases both judged, and names what moved the
    figure, in both locales."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "suite.py").write_text(STEPS, encoding="utf-8")
    wrote = digline_of(old, root, "run", "--suite", "suite.py")
    at = ("--suite", "suite.py", "--run", wrote.stdout.strip())
    promoted = digline_of(old, root, "promote", *at, "--replacing", "none")
    assert promoted.returncode == EXIT_OK, promoted.stderr
    assert cli(root, "migrate", "--suite", "suite.py").returncode == EXIT_OK
    assert cli(root, "run", "--suite", "suite.py").returncode == EXIT_OK
    said = {
        "en": (
            "On the 2 cases both runs judged: 0.500000 → 0.500000 (whole runs: "
            "0.750000 over 4 → 0.500000 over 2).",
            "The reference's figure counted as passed 2 cases the check did not "
            "apply to, as digline recorded them before 1.11.",
        ),
        "it": (
            "La cifra del riferimento contava come passati 2 casi a cui il "
            "controllo non si applica, come digline li registrava prima della 1.11.",
        ),
    }
    for locale, sentences in said.items():
        read = cli(
            root,
            *("compare", "--suite", "suite.py", "--run", "latest", "--locale", locale),
        )
        assert read.returncode == EXIT_OK, read.stdout + read.stderr
        for sentence in sentences:
            assert sentence in read.stdout, read.stdout


# --------------------------------------------------------------------------- #
# A configuration 1.10.1 recorded: who reported it was not
# --------------------------------------------------------------------------- #

#: An application that reports its configuration, with nobody's declaration of
#: it, and no judge.
REPORTS = """\
import os
from digline.core import Contains, PassRate
from digline.run import Case, Suite
from digline.targets import HttpTarget

target = HttpTarget(
    os.environ["ENDPOINT"],
    request=lambda case: {"id": case.id},
    output_path="data",
    config_path="config",
)
suite = Suite(
    tenant="acme",
    environment="dev",
    name="qa",
    assertions=[Contains(needle="ok")],
    run_assertions=[PassRate(over="contains", threshold=0.5, tolerance=0.0)],
    cases=[Case(id="one")],
)
"""


@pytest.fixture
def endpoint() -> Iterator[str]:
    with reporting_endpoint() as url:
        yield url


def test_a_migrated_configuration_is_not_recorded_and_never_empty(
    old: Path, tmp_path: Path, endpoint: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both keys are absent after `migrate`, on the run and on the reference,
    and absent is read as *not recorded*: nothing says *not reviewed*, which is
    what an empty `reviewed` says, or *no judge*. Beside it a run of this
    digline over the same suite, which says both. (ADR 0084 §3.3, §4)"""
    monkeypatch.setenv("ENDPOINT", endpoint)
    root = tmp_path / "project"
    root.mkdir()
    (root / "suite.py").write_text(REPORTS, encoding="utf-8")
    wrote = digline_of(old, root, "run", "--suite", "suite.py")
    assert wrote.returncode == EXIT_OK, wrote.stderr
    at = ("--suite", "suite.py", "--run", wrote.stdout.strip())
    assert digline_of(old, root, "promote", *at, "--replacing", "none").returncode == 0
    before = digline_of(old, root, "log", "--suite", "suite.py").stdout
    assert cli(root, "migrate", "--suite", "suite.py").returncode == EXIT_OK
    for path in documents(root):
        document = json.loads(path.read_text(encoding="utf-8"))
        assert document["judge_config"] == {}
        assert document["target_config"]["values"]["model"] == "gpt-4o-mini"
        assert not {"reported", "reviewed"} & set(document["target_config"])
        run = run_from_dict(document)
        for config in (run.target_config, run.judge_config):
            assert (config.reported, config.reviewed) == (None, None)
    # The same words 1.10.1 said of it.
    assert cli(root, "log", "--suite", "suite.py").stdout == before
    page = cli(root, "report", *at, "--locale", "en", "--out", "old.html")
    assert page.returncode == EXIT_OK, page.stderr
    assert "eported by the application" not in (root / "old.html").read_text()

    # The control: what each key says once it is written, an empty list first.
    ran = cli(root, "run", "--suite", "suite.py")
    assert ran.returncode == EXIT_OK, ran.stderr
    read = cli(root, "log", "--suite", "suite.py").stdout
    assert read.count("(reported by the application, not reviewed)") == 1, read
    assert "\n  no judge — " in read and "\n  declared no configuration — " in read
    # One system measured twice: the run from before is in the spread.
    assert "asking another system" not in read and "another instrument" not in read
    compared = cli(root, "compare", "--suite", "suite.py", "--run", "latest", "--json")
    document = json.loads(compared.stdout)
    assert document["target_config_changed"] is False
    assert document["judge_config_changed"] is False
    assert document["exit_code"] == EXIT_OK


# --------------------------------------------------------------------------- #
# The old readers, from their tags: refused on the version, never on a key
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("tag", ["v1.7.1", "v1.8.0", LAST_AT_26])
def test_an_old_reader_refuses_an_archive_at_27_on_its_version(
    tag: str, archive: Path, tmp_path: Path
) -> None:
    """The document carries a status no old reader knows, the word of the
    passenger that would otherwise be refused as damage (ADR 0092 §1): what is
    refused is still the version, and the advice is to upgrade."""
    for path in documents(archive):
        migrate_file(path)
        document = json.loads(path.read_text(encoding="utf-8"))
        assert document["schema_version"] == 27
        document["results"][0]["verdicts"][0]["status"] = "not_applicable"
        path.write_text(json.dumps(document), encoding="utf-8")
    source = archived_source(tag, tmp_path / tag)
    key = next((archive / ".digline/acme/runs/qa").glob("*.json")).stem
    read = digline_of(source, archive, "compare", "--suite", "suite.py", "--run", key)
    assert read.returncode == EXIT_USAGE, read.stdout + read.stderr
    assert "schema_version 27 is not supported (expected 26)" in read.stderr, (
        read.stderr
    )
    assert "Upgrade digline to one that reads it" in read.stderr, read.stderr
    assert "not_applicable" not in read.stderr, read.stderr


def interrupted(source: Path | None, root: Path) -> Path:
    """A project whose one run was killed at its second call: by the digline at
    `source`, or by this one. Returns the journal it left."""
    root.mkdir()
    (root / "suite.py").write_text(SUITE, encoding="utf-8")
    if source is None:
        source = Path(__file__).resolve().parents[1] / "src"
    killed = digline_of(source, root, "run", "--suite", "suite.py", DIE_AT="2")
    assert killed.returncode == 9, killed.stdout + killed.stderr
    (journal,) = FileResultStore(root).journal_dir("acme", "qa").glob("*.jsonl")
    return journal


@pytest.mark.parametrize("tag", ["v1.7.1", "v1.8.0", LAST_AT_26])
def test_an_old_reader_refuses_a_journal_at_5_on_its_version(
    tag: str, tmp_path: Path
) -> None:
    source = archived_source(tag, tmp_path / tag)
    journal = interrupted(None, tmp_path / "project")
    kept = journal.read_bytes()
    read = digline_of(
        source, tmp_path / "project", "run", "--suite", "suite.py", "--resume"
    )
    assert read.returncode == EXIT_USAGE, read.stdout + read.stderr
    assert "was written in journal format 5 and this digline reads 4" in read.stderr, (
        read.stderr
    )
    assert journal.read_bytes() == kept


def test_a_run_interrupted_at_4_is_not_resumed_and_is_told_what_to_do(
    old: Path, tmp_path: Path
) -> None:
    """Refused by name, with the digline that can finish it, and left on disk:
    the advice is then followed, and it works. It said *upgrade digline*, which
    nobody holding a newer one can do."""
    root = tmp_path / "project"
    journal = interrupted(old, root)
    kept = journal.read_bytes()
    wrote = json.loads(kept.splitlines()[0])["digline_version"]
    refused = cli(root, "run", "--suite", "suite.py", "--resume")
    assert refused.returncode == EXIT_USAGE, refused.stdout + refused.stderr
    assert (
        f"was written in journal format 4 and this digline reads {JOURNAL_VERSION}"
    ) in refused.stderr, refused.stderr
    assert (
        f"Finish this run with digline {wrote!r}, which wrote it, or start it again"
    ) in refused.stderr, refused.stderr
    assert "Upgrade" not in refused.stderr, refused.stderr
    assert journal.read_bytes() == kept

    finished = digline_of(old, root, "run", "--suite", "suite.py", "--resume")
    assert finished.returncode == EXIT_OK, finished.stderr
    (written,) = (root / ".digline/acme/runs/qa").glob("*.json")
    assert len(json.loads(written.read_text(encoding="utf-8"))["results"]) == 3


def test_the_two_formats_moved_together_and_for_their_own_reasons() -> None:
    """The pair this file is about. Read beside `JOURNAL_VERSION`'s comment in
    `src/digline/store/protocol.py`, which says why the journal moved."""
    assert (SCHEMA_VERSION, JOURNAL_VERSION) == (27, 5)
