"""An example may not cap digline below a version that can read its baseline.

Each example is a project meant to leave: it depends on the *published*
package, with a floor and a ceiling — `digline>=0.4,<0.5`. The ceiling is there
on purpose, because an example is a fixed artifact and a major-version change
could break it. What the ceiling also does, silently, is decide **which digline
a reader ends up with**: `uv sync` in `examples/rag` installs the newest release
the cap admits, and that release then has to read the baseline committed in the
same directory.

`run_from_json` refuses any `schema_version` that is not the one it knows —
exactly, in both directions, because a document from another schema is not a
document this code can be trusted to interpret. So a cap whose highest admitted
release is a digline at schema 8, over a baseline committed at schema 9, is an
example that cannot be run by the only person it exists for. It has happened:
four example baselines had stopped being readable at all, and nothing said so
until somebody tried.

Today the rule holds by luck. Schema 9 arrived in 0.4.0, so the `<0.5` caps
admit 0.4.0 and 0.4.0 is at 9. Had schema 9 landed one release later, every one
of those examples would have been broken on the day it was written. This file
makes it hold by construction instead.

The check needs a fact the working tree does not carry: **which schema each
released version wrote**. That is in the tags, and `RELEASED` below is it,
pinned — read once with `git show vX.Y.Z:src/digline/core/run.py`, not
remembered. Pinned rather than read at test time because the caps below are
checked in `ci.yml`'s `gates` job, which checks out shallow and without tags,
and a gate that cannot run there is not a gate.

The pin itself is checked against the tags by
`test_the_table_agrees_with_the_tags`, and CI runs it: the `readers` job
fetches every `v0.*` tag and sets `DIGLINE_TAGS_REQUIRED`, so there a missing
tag is a failure and not a skip. The one exception is the row of the version
`pyproject.toml` names, before its tag exists, and it is warned rather than
passed in silence. It also runs on any clone that has the tags.
So the table stays in the file for the gate that reads it, and the tags it was
read from still check it on every run of `ci.yml`.

The `INTRODUCED` discipline from `test_plugin_floors.py`, in the same shape: the
current release must have a row, and its row must agree with the
`SCHEMA_VERSION` this workspace writes. So a release cannot be cut without
someone recording what it writes, and the newest row — the one that matters —
is never taken on trust.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import tomllib
import warnings
from collections.abc import Mapping
from pathlib import Path
from typing import cast

import pytest
from tests._tags import TAGS_REQUIRED, tags_absent

from digline.core.run import SCHEMA_VERSION

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"

#: The schema each released version writes and reads, from the tag that
#: released it:
#:
#:     git show vX.Y.Z:src/digline/core/run.py | grep '^SCHEMA_VERSION'
#:
#: A row can be wrong only in a way nothing else notices, which is why it is
#: read from the history rather than recalled, and why the newest row is
#: checked against the live constant below.
RELEASED: dict[str, int] = {
    # 7 — the first published schema.
    "0.1.0": 7,
    "0.1.1": 7,
    "0.1.2": 7,
    "0.1.3": 7,
    # 8 — the configuration of the system under test (ADR 0005).
    "0.2.0": 8,
    "0.3.0": 8,
    # 9 — repeated samples and the noise floor (ADR 0006).
    "0.4.0": 9,
    "0.5.0": 9,
    "0.6.0": 9,
    "0.7.0": 9,
    "0.7.1": 9,
    "0.7.2": 9,
    "0.8.0": 9,
    "0.8.1": 9,
    "0.9.0": 9,
    # 10 — the release-schema: the document says what wrote it (ADR 0014), the
    # target's answers are recorded where the suite asks (ADR 0015), and a case
    # can watch the model instead of measuring it (ADR 0016).
    "0.10.0": 10,
    "0.10.1": 10,
    # Schema 10 still: the journal and the resumed run add no field to the
    # document, which is ADR 0017 §10's own condition rather than a happy
    # accident. What the release does cost the examples is the cap — a lock
    # regenerated against 0.11.0 cannot resolve under `<0.11`.
    "0.11.0": 10,
    # 11 — the recorded trajectory (ADR 0018): the tool calls beside the answer
    # they belong to, so a trajectory assertion is re-judged instead of errored,
    # and `resumed_at`, pre-vetted by ADR 0017 §11 and boarding the bump that
    # something else forced.
    "0.12.0": 11,
    # Schema 11 still. 0.12.1 is the delta-pass patch: `tool_calls` gains a
    # `None` that `[]` never occupied, which is additive on read — absent still
    # means *not reported* in every document 0.12.0 wrote.
    "0.12.1": 11,
    # Schema 11 still: `not_reported` and `result_absence` are a value and a
    # field no 0.12 document carries, so every one of those reads as it did —
    # and 0.12.x refuses a document that carries them, by name. The declared
    # price and the register add nothing to the run document's schema. What the
    # release costs the examples is the cap, as 0.11.0's did.
    "0.13.0": 11,
    # Schema 11 still. 0.13.1 is the delta-pass patch, and the register it
    # hardens is its own format beside the run document, not a field in it:
    # a register line is refused where 0.13.0 misread it, and no run file moves.
    "0.13.1": 11,
    # Schema 11 still, and nothing under src/ moved at all: 0.13.2 is the
    # documentation release — the log and register pages, two ADRs amended
    # where the shipped code said otherwise, and the home capture. A run
    # document written by 0.13.1 is the same document.
    "0.13.2": 11,
    # Schema 11 still: 0.13.3 adds `CheckKind` and a `KIND` class variable on
    # every shipped check, neither of them a field, so no document, identity
    # or config_hash moves. A run document written by 0.13.2 is the same one.
    "0.13.3": 11,
    # 12 — the calibration case (ADR 0024 §4): the check a case calibrates and
    # the band its score has to land in, written where a case carries one. Its
    # first passenger, and deliberately not its last: `Verdict.scale` and
    # `Run.judge_samples` are ruled onto the same bump, so no 0.14.0 is tagged
    # until they have boarded (ADR 0014 §1 — a bump is paid once).
    "0.14.0": 12,
    # Schema 12 still: 0.14.1 is the delta-pass patch. It corrects what 0.14.0
    # promised about the calibration answer and states a limit of the shape
    # reading; the only code it adds is a test. No document moves.
    "0.14.1": 12,
    # 13 — two passengers, and the train is full. The tool call nobody named
    # (ADR 0018 §1, amended 2026-09-17): `tool` omitted and `tool_absence`
    # written where the reporter gave no name. And the fold stamp (ADR 0024
    # §6.5): `"sample_means": true` on a verdict whose samples are means of
    # judgements.
    "0.15.0": 13,
    "0.15.1": 13,
    # The delta-pass patch over 0.15.1: a reading, its counts and two
    # sentences. No stored document changes, so the schema does not move.
    "0.15.2": 13,
    # The delta-pass patch over 0.15.2: the same reading, on the flip the rule
    # had exempted. A count and a sentence, and no stored document changes.
    "0.15.3": 13,
    # 14 — what the run consumed (ADR 0025): two lines of one bill on every run,
    # and the four counts of a call beside the answer where the suite records
    # one. The train is open — the first passenger is here and what else may
    # ride is judged against ADR 0014 §1, not against convenience.
    "0.16.0": 14,
    # 15 — the thinking a model charged for (ADR 0026): the output tokens spent
    # thinking, where the provider reports the split, as a third state beside
    # the count and the zero. One passenger, and the consumers were ready
    # before the field was.
    "0.17.0": 15,
    # A patch that moves no schema still gets a row: what the row is for is
    # checking the example caps against a release rather than against a number
    # in the air. 0.17.1 writes 15 exactly as 0.17.0 did — it fixes four
    # readings and a listing, and touches no document.
    "0.17.1": 15,
    # Schema 15 for a third release, and a minor rather than a patch because
    # `suite_deltas` is a feature: what moved on the suite side when
    # `config_hash` changed, named and given a direction. It is *derived* from
    # two stored documents out of fields every verdict has always carried, so
    # it records nothing, migrates nothing and re-promotes nothing — a minor
    # version is not a schema train, and this one is the proof.
    "0.18.0": 15,
    # 16 — the artifact that must not drift (ADR 0029). `Run.pinned` names
    # which declared files the suite said must not change, which is what lets
    # a comparison lift a `changed` on a named path into exit 2.
    "0.19.0": 16,
    # A patch that moves no schema: the HTTP target's three paths and the
    # Claude Code plugin add surface and store nothing new.
    "0.19.1": 16,
    "0.19.2": 16,
    "0.20.0": 16,
    "0.20.1": 16,
    # 17 — a calibration band binds by identity (ADR 0024 §4.7, amended
    # 2026-09-26). One passenger, alone, because its step writes a value and a
    # run that exited 0 can read as exit 2 after migrating.
    "0.21.0": 17,
    "0.21.1": 17,
    "0.21.2": 17,
    "0.22.0": 17,
    "0.23.0": 17,
    "0.24.0": 17,
    "0.24.1": 17,
    # 18 — `projected`, beside `redacted` (ADR 0034 §8). One passenger, alone,
    # because a reader that ignored it would read a projection as a document
    # that names things.
    "0.25.0": 18,
    "0.25.1": 18,
    "0.25.2": 18,
    "0.25.3": 18,
    "0.26.0": 18,
    "0.27.0": 18,
    "0.28.0": 18,
    "0.29.0": 18,
    "0.30.0": 18,
    "0.31.0": 18,
    # 19 — `modules_unchecked`, additive (ADR 0052).
    "0.32.0": 19,
    "0.32.1": 19,
    # 20 — `floor_standard_errors` on a verdict, additive (ADR 0050).
    "0.33.0": 20,
    # 21 — `every_call_seen` and `every_cost_known` on a line of the bill
    # (#563), and `error_kind` on a case (#425), additive.
    "0.34.0": 21,
    # 22 — `origin` on a verdict and `named` on a configuration, additive
    # (ADR 0034 §17; #323, #711).
    "0.35.0": 22,
    # Schema 22 still. 1.0.0 moves the number, not the document: schema 23 is
    # not in this release, and
    # `test_the_schema_this_workspace_writes_belongs_to_a_release` holds this
    # row equal to the `SCHEMA_VERSION` the tree writes. From 1.0.0 a minor
    # does not break a public Python signature, and the schema keeps moving in
    # a minor as before (RELEASING.md, *Choosing the version*).
    "1.0.0": 22,
    "1.0.1": 22,
    "1.0.2": 22,
    "1.0.3": 22,
    # Schema 23: `finish` and `tools` on a recorded response (ADR 0057).
    # 1.1.0 is tagged and on TestPyPI, and never reached PyPI: publish run
    # 42639021156 stopped it before the gate (CHANGELOG, 1.1.1). Kept, because
    # the tag names it; 1.1.1 is the release of the same schema.
    "1.1.0": 23,
    "1.1.1": 23,
    "1.2.0": 23,
    # Schema 24: `excluded_at_promotion` on a reference (ADR 0065), additive.
    "1.3.0": 24,
    # Schema 25: a reviewed answer's record in its new shape, awaiting, about
    # the whole answer, revised, held out (ADR 0067), additive.
    "1.4.0": 25,
    # No schema step: 1.5.0 writes schema 25.
    "1.5.0": 25,
    # No schema step: 1.5.1 writes schema 25.
    "1.5.1": 25,
    # No schema step: 1.5.2 writes schema 25.
    "1.5.2": 25,
    # No schema step: 1.5.3 writes schema 25.
    "1.5.3": 25,
    # No schema step: 1.6.0 writes schema 25.
    "1.6.0": 25,
    # No schema step: 1.6.1 writes schema 25.
    "1.6.1": 25,
    # The schema train of ADR 0080: 26, and the journal at 4.
    "1.7.0": 26,
    # No schema step: 1.7.1 writes schema 26.
    "1.7.1": 26,
    # No schema step: 1.8.0 writes schema 26.
    "1.8.0": 26,
    "1.9.0": 26,
    # No schema step: 1.10.0 writes schema 26.
    "1.10.0": 26,
    # No schema step: 1.10.1 writes schema 26.
    "1.10.1": 26,
    # The schema train of ADR 0085: 27, and the journal at 5.
    "1.11.0": 27,
    # No schema step: 1.12.0 writes schema 27, and the journal stays at 5.
    "1.12.0": 27,
}

#: `digline>=0.4,<0.5` → the `0.5`. Only the upper bound: the floor is a
#: different promise and `test_plugin_floors.py` is where floors are judged.
CAP = re.compile(r"^digline>=[\d.]+,<([\d.]+)$")


def examples_with_a_baseline(root: Path) -> tuple[str, ...] | None:
    """Every example that ships a committed baseline, in a fixed order, or
    `None` where `root` is not a git checkout and nothing can be called
    committed.

    Derived rather than written, as `pinned_examples` in
    `.github/release_followup.py` derives the examples that carry a lock, so a
    new example joins the gates below by committing its baseline rather than by
    somebody remembering. And read from git, as `committed_documents` below
    reads an example's documents, for its reason: a baseline created locally
    and never committed is not *committed*, no reader receives it, and the list
    has to come in by the same door as the check it feeds.
    """
    listed = subprocess.run(  # noqa: S603
        ["git", "ls-files", "-z", "--", "examples"],  # noqa: S607
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode != 0:
        return None
    names: set[str] = set()
    for entry in listed.stdout.split("\0"):
        # `examples/<name>/.digline/<tenant>/baselines/<file>.json`, exactly.
        parts = entry.split("/")
        if (
            len(parts) == 6
            and parts[2] == ".digline"
            and parts[4] == "baselines"
            and parts[5].endswith(".json")
        ):
            names.add(parts[1])
    return tuple(sorted(names))


#: Examples with a baseline that are deliberately outside the gates below, each
#: with the reason it is out. **Absent by decision has to be distinguishable
#: from absent by oversight**, as `PYPI_EXCLUDED` in `test_examples.py` says of
#: its own job: an entry here is a sentence somebody wrote.
#:
#: Empty today, and that is a fact rather than a placeholder: every example
#: that ships a baseline declares a cap and is held to it.
CAPS_EXCLUDED: dict[str, str] = {}

#: This was the third hand-written list of the examples, and it went stale the
#: way the other two did. It was written on 2026-09-09 with seven names and
#: extended by hand three times, to ten, by 2026-09-13; `mcp-tools`, which
#: arrived on 2026-09-20 with its own baseline and its own cap, was never
#: added, and the three gates below ran on ten of eleven, green because they
#: were not looking that way. The `examples-from-pypi` matrix
#: missed the same example (`test_examples.py`, `PYPI_JOB`), and so did the
#: hand-written tuple `release_followup` once read its locks from
#: (`test_release_followup.py`). Now it is derived: an example is checked
#: because its baseline is committed, and an exclusion is a reason written in
#: `CAPS_EXCLUDED`, not a name nobody typed.
STANDALONE = tuple(
    name for name in examples_with_a_baseline(ROOT) or () if name not in CAPS_EXCLUDED
)


def as_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def workspace_version() -> str:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        version = tomllib.load(handle)["project"]["version"]
    assert isinstance(version, str)
    return version


def declared_cap(name: str) -> str:
    """The `<X.Y` an example writes, as it writes it."""
    with (EXAMPLES / name / "pyproject.toml").open("rb") as handle:
        project = tomllib.load(handle)["project"]
    for dependency in project["dependencies"]:
        found = CAP.match(str(dependency).replace(" ", ""))
        if found:
            return found.group(1)
    pytest.fail(
        f"examples/{name} declares no upper bound on digline. An example is a "
        "fixed artifact and an uncapped one silently follows the core "
        "wherever it goes — write `digline>=X.Y,<X.Z` like the others."
    )


def admitted_by(cap: str) -> str:
    """The newest release a `<cap>` would actually install."""
    ceiling = as_tuple(cap)
    below = [v for v in RELEASED if as_tuple(v) < ceiling]
    assert below, f"no released version is below {cap}"
    return max(below, key=as_tuple)


def committed_documents(name: str) -> list[Path]:
    """The `.digline` documents git actually holds for an example.

    `rglob` answers a different question — *what is on this disk* — and the two
    diverge exactly where it matters: each example's `.digline/.gitignore`
    excludes `*/runs/`, so every local run of an example leaves artifacts behind
    that no reader will ever receive. Asking the filesystem turned this gate red
    for anyone who had run the examples — which is what the examples are for —
    and told them to `digline migrate` and commit the result, when the files are
    ignored by construction and there was nothing to commit, so the red would
    not clear. A gate that is red for doing the right thing is one people learn
    to skip.

    Git is the authority for the word *committed*, and `git ls-files` reads the
    index rather than the history, so it answers on the shallow clone CI checks
    out as well as on a full one. (0.15.1, from the release delta-pass.)
    """
    listed = subprocess.run(  # noqa: S603
        ["git", "ls-files", "-z", "--", f"examples/{name}"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if listed.returncode != 0:
        pytest.skip("not a git checkout, so nothing here can be called committed")
    return sorted(
        ROOT / entry
        for entry in listed.stdout.split("\0")
        if entry.endswith(".json") and "/.digline/" in entry
    )


def committed_schemas(name: str) -> dict[Path, int]:
    """Every run document the example ships, by the schema it was written at."""
    found: dict[Path, int] = {}
    for path in committed_documents(name):
        document: object = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(document, dict):
            # Read as `object` and narrowed here: a run file is written by
            # whoever holds it, and this is the one place that decides what
            # `schema_version` in it means.
            schema = cast("Mapping[str, object]", document).get("schema_version")
            if isinstance(schema, int):
                found[path] = schema
    return found


# --------------------------------------------------------------------------- #
# The table, and what keeps it honest
# --------------------------------------------------------------------------- #


def test_the_schema_this_workspace_writes_belongs_to_a_release() -> None:
    """The half that makes a release add its row — and that catches the window
    where the examples are unrunnable.

    `pyproject.toml` is bumped at release time, so through ordinary development
    it names the last release and this tree writes exactly what that release
    wrote. The two ways out of that state are the two failures below, and they
    want opposite things done.
    """
    version = workspace_version()
    recorded = RELEASED.get(version)
    if recorded == SCHEMA_VERSION:
        return

    assert recorded is not None, (
        f"this workspace is at {version} and RELEASED has no row for it. Add "
        f'`"{version}": {SCHEMA_VERSION},` — the schema it writes — so the caps '
        "below can be checked against it."
    )
    pytest.fail(
        f"digline {version} shipped writing schema {recorded}, and this tree "
        f"writes {SCHEMA_VERSION}: the schema has moved since the last "
        "release.\n\n"
        f"**Do not edit the {version} row.** It is what that release put on "
        "PyPI, and the examples' caps are checked against it. What the schema "
        "bump costs is a release: bump `pyproject.toml` to the version that "
        f"will carry schema {SCHEMA_VERSION}, give it a row here, and raise "
        "every example cap to admit it. Until that version is on the index a "
        "reader cannot resolve these examples at all — their committed "
        f"baselines are at schema {SCHEMA_VERSION} and every release they "
        "admit refuses it — which is what the cap gate is about to say, "
        "correctly, once per example."
    )


def test_the_table_agrees_with_the_tags() -> None:
    """The pin, verified against the history it was taken from.

    Skipped where the tags are absent — the `gates` job checks out shallow —
    and an error in `ci.yml`'s `readers` job, which fetches every `v0.*` tag
    and sets `DIGLINE_TAGS_REQUIRED`.

    Every row is asked, and a missing tag does not stop the rows after it. It
    used to: the loop skipped at the first tag it could not show, so one tag
    missing from a fetch left every later row unchecked and named only that
    one. A fetch that brought some of the tags is fixed by learning all the
    ones it missed.

    One row is excused its tag: the row of the version `pyproject.toml` names,
    when that tag does not exist yet. The release pull request bumps the
    version and adds the row, and the tag can only go on its merge commit, so
    without the excuse the release could never land. The excuse is warned, not
    silent, and it covers that row alone: a missing tag on any other row fails
    here as before.
    """
    missing: list[str] = []
    wrong: list[str] = []
    for version, schema in sorted(RELEASED.items(), key=lambda row: as_tuple(row[0])):
        tag = f"v{version}"
        shown = subprocess.run(  # noqa: S603
            ["git", "show", f"{tag}:src/digline/core/run.py"],  # noqa: S607
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        if shown.returncode != 0:
            missing.append(tag)
            continue
        found = re.search(r"^SCHEMA_VERSION = (\d+)$", shown.stdout, re.M)
        if found is None:
            wrong.append(f"{tag} has no SCHEMA_VERSION in core/run.py")
        elif int(found.group(1)) != schema:
            wrong.append(
                f"RELEASED says {version} writes schema {schema}, and {tag} "
                f"declares {found.group(1)}"
            )
    assert not wrong, "The tag is the record:\n  " + "\n  ".join(wrong)
    being_cut = f"v{workspace_version()}"
    if being_cut in missing:
        missing.remove(being_cut)
        warnings.warn(
            f"{being_cut} is the version pyproject.toml names and has no tag "
            "yet, so its row was not read from one. That is the window between "
            "the bump and the tag, declared (ADR 0014 §6, point 6): the tag "
            "goes on the release pull request's merge commit, and from then on "
            "this row is checked like every other.",
            stacklevel=1,
        )
    if missing:
        tags_absent(missing)


#: Versions no tag will ever carry, for the tests of the window below.
UNTAGGED = ("97.0.0", "98.0.0", "99.0.0")


def table_against_tags(
    monkeypatch: pytest.MonkeyPatch, rows: tuple[str, ...], workspace: str
) -> None:
    """Run the table check over `rows`, as a workspace at `workspace`, where
    the check may not skip."""
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "RELEASED", dict.fromkeys(rows, SCHEMA_VERSION))
    monkeypatch.setattr(module, "workspace_version", lambda: workspace)
    monkeypatch.setenv(TAGS_REQUIRED, "1")
    test_the_table_agrees_with_the_tags()


def test_the_release_being_cut_may_lack_its_tag_and_says_so(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The release pull request bumps `pyproject.toml` and adds the row, and
    the tag goes on its merge commit: until then that one row has no tag to be
    read from. The window is declared (ADR 0014 §6, point 6), not hidden."""
    with pytest.warns(UserWarning, match=r"v99\.0\.0"):
        table_against_tags(monkeypatch, ("99.0.0",), workspace="99.0.0")


def test_a_row_of_another_version_without_its_tag_still_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.warns(UserWarning), pytest.raises(pytest.fail.Exception) as failed:
        table_against_tags(monkeypatch, ("98.0.0", "99.0.0"), workspace="99.0.0")
    assert "v98.0.0" in str(failed.value)
    assert "v99.0.0" not in str(failed.value)


def test_every_row_without_its_tag_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(pytest.fail.Exception) as failed:
        table_against_tags(monkeypatch, UNTAGGED, workspace="1.0.0")
    for version in UNTAGGED:
        assert f"v{version}" in str(failed.value)


# --------------------------------------------------------------------------- #
# The gate
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("name", STANDALONE)
def test_every_cap_admits_a_digline_that_can_read_the_baseline(name: str) -> None:
    """The whole point of the file.

    Not "the cap is the current version" — an example is allowed to be pinned
    to an older line, and several are. What it may not be is pinned below the
    schema its own committed baseline is written at, because then the reader's
    resolver hands them a digline that refuses the file in the next directory.
    """
    cap = declared_cap(name)
    newest = admitted_by(cap)
    schema = RELEASED[newest]
    assert schema >= SCHEMA_VERSION, (
        f"examples/{name} caps digline at <{cap}, so a reader gets {newest}, "
        f"which reads schema {schema}. This workspace writes schema "
        f"{SCHEMA_VERSION}, and the baseline committed in that example is at "
        f"{SCHEMA_VERSION} too — `digline compare` would refuse it before "
        "reading a single verdict. Raise the cap to admit a release at "
        f"schema {SCHEMA_VERSION} or higher."
    )


@pytest.mark.parametrize("name", STANDALONE)
def test_every_committed_document_is_the_schema_this_workspace_writes(
    name: str,
) -> None:
    """The other half of the same invariant, and the one that actually rotted.

    The gate above compares a cap with `SCHEMA_VERSION`; that is only the right
    comparison while the files in `.digline/` are at `SCHEMA_VERSION` too. A
    baseline left behind by a schema bump is the original failure — four of
    them, unreadable, found by hand.
    """
    stale = {
        path.relative_to(ROOT).as_posix(): schema
        for path, schema in committed_schemas(name).items()
        if schema != SCHEMA_VERSION
    }
    assert not stale, (
        f"examples/{name} commits documents at a schema this workspace does "
        f"not write ({SCHEMA_VERSION}):\n  "
        + "\n  ".join(f"{path}: schema {schema}" for path, schema in stale.items())
        + "\nRun `digline migrate` in the example and commit the result: "
        "`run_from_json` refuses any schema but its own, so these are files "
        "nobody can read."
    )


@pytest.mark.parametrize("name", STANDALONE)
def test_every_example_commits_something_for_the_gate_to_check(name: str) -> None:
    """An example with no committed run makes both tests above vacuous — they
    would pass on an empty directory. What each one ships is a baseline, which
    is what `compare` reads.

    The list is now derived from the committed baselines, so every name here
    has one, and what this still checks is narrower: that the baseline is a
    run document `committed_schemas` can read a schema from, a JSON object with
    an integer `schema_version`. A committed baseline without one passes the
    schema gate above, which only judges the documents that declare a schema,
    and is refused by `run_from_json` all the same; this is the test that
    names it."""
    assert committed_schemas(name), (
        f"examples/{name} commits no run document at all, so the schema gates "
        "have nothing to judge. Every example ships the baseline its README "
        "compares against."
    )


# --------------------------------------------------------------------------- #
# The list, and what keeps it the same list
# --------------------------------------------------------------------------- #


def committed_baselines() -> set[str]:
    """`examples_with_a_baseline` for a test, skipping as `committed_documents`
    does where there is no git checkout to ask."""
    names = examples_with_a_baseline(ROOT)
    if names is None:
        pytest.skip("not a git checkout, so nothing here can be called committed")
    return set(names)


def projects_meant_to_leave() -> set[str]:
    """`STANDALONE` in `tests/test_examples.py`, read with `ast` and not
    imported: the two files each hold a list of the examples, and a comparison
    that imported one into the other would be one list compared with itself."""
    tree = ast.parse((ROOT / "tests" / "test_examples.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "STANDALONE"
                for target in node.targets
            )
            and isinstance(node.value, ast.Tuple)
        ):
            return {
                element.value
                for element in node.value.elts
                if isinstance(element, ast.Constant) and isinstance(element.value, str)
            }
    raise AssertionError("tests/test_examples.py lost STANDALONE")


def test_the_examples_with_a_baseline_are_the_projects_meant_to_leave() -> None:
    """Two lists of the examples that have to be one list.

    `test_examples.py` names the projects meant to leave by hand, and holds its
    `examples-from-pypi` matrix to that tuple. This file derives its own from
    the committed baselines. Each example that leaves ships the baseline its
    README compares against, so the two are the same set, and the day they
    are not, one of them is wrong: a new example that only one list knows, or
    a name left behind by a directory that moved.
    """
    derived, named = committed_baselines(), projects_meant_to_leave()
    assert derived == named, (
        "the examples with a committed baseline and the projects "
        "`tests/test_examples.py` names as meant to leave are not the same set.\n"
        f"  with a baseline only: {sorted(derived - named) or '-'}\n"
        f"  named only: {sorted(named - derived) or '-'}"
    )


def test_every_declared_exclusion_is_an_example_with_a_baseline() -> None:
    """A declaration nobody checks decays into a comment: an entry naming an
    example that is gone excludes nothing and still reads as a decision."""
    unknown = sorted(set(CAPS_EXCLUDED) - committed_baselines())
    assert not unknown, (
        f"CAPS_EXCLUDED names {', '.join(unknown)}, which ships no baseline."
    )
