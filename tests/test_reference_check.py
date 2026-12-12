"""A reference held against the suite in force from its document alone, with
no run in the store: what `digline reference` asks, and what it says of what
it did not ask. (ADR 0086)

Every repository here is the one a fresh clone is: a run was made and
promoted, then `runs/` went, as it does where `runs/` is ignored by git. The
command line is in `tests/test_reference_check_cli.py`; this file holds the
host, the store's conditions, the pins and the wire.
"""

from __future__ import annotations

import dataclasses
import json
import secrets
import shutil
from pathlib import Path
from typing import cast

import pytest
from tests._helpers import cli, run_key, write_suite
from tests.test_host_promote import PRICED_TARGET
from tests.test_stability import (  # pyright: ignore[reportPrivateUsage]
    _promote as promote_accepting,  # pyright: ignore[reportPrivateUsage]
)
from tests.test_stability import (  # pyright: ignore[reportPrivateUsage]
    _run as run_stability,  # pyright: ignore[reportPrivateUsage]
)
from tests.test_stability import (  # pyright: ignore[reportPrivateUsage]
    _write as write_stability,  # pyright: ignore[reportPrivateUsage]
)

from digline.cli import EXIT_OK
from digline.core import Artifact, project, redact
from digline.core.pins import pins_held
from digline.core.run import Partial, Run, key_of
from digline.host import check_reference, load_suite
from digline.host.resolve import need_baseline
from digline.store import FileResultStore
from digline.store.promotion import reference_conditions
from digline.wire.reference import (
    ReferenceCheck,
    reference_check,
    reference_check_json,
    reference_check_lines,
)

SUITE = "suite_qa.py"
#: A suite that declares a prompt and pins it: what `pinned` adds to the
#: standard one.
PINNED = 'disclosure=Disclosure(run_metadata=frozenset({"model"})),\n    ' + (
    'artifacts=["prompt.txt"], pinned=["prompt.txt"],'
)
NEVER_ASKED = ["cases_text", "target_answers", "target_config"]


def edit(repo: Path, old: str, new: str) -> None:
    source = (repo / SUITE).read_text(encoding="utf-8")
    assert source.count(old) == 1, old
    (repo / SUITE).write_text(source.replace(old, new), encoding="utf-8")


def pin(repo: Path, *, text: str = "Answer in one sentence.") -> None:
    (repo / "prompt.txt").write_text(text, encoding="utf-8")
    edit(repo, 'disclosure=Disclosure(run_metadata=frozenset({"model"})),', PINNED)


def promoted(repo: Path, *promote: str) -> str:
    """Run and promote, then take `runs/` away: the fresh clone. The key."""
    key = run_key(repo)
    done = cli(
        repo, "promote", "--suite", SUITE, "--run", key, "--replacing", "none", *promote
    )
    assert done.returncode == EXIT_OK, done.stderr
    shutil.rmtree(repo / ".digline" / "acme-bank" / "runs")
    assert not (repo / ".digline" / "acme-bank" / "runs").exists()
    return key


def reference_of(repo: Path) -> Run:
    suite, _ = load_suite(str(repo / SUITE), root=repo)
    return need_baseline(FileResultStore(repo), suite)


def checked(repo: Path, reference: Run | None = None) -> ReferenceCheck:
    suite, loaded = load_suite(str(repo / SUITE), root=repo)
    return check_reference(
        loaded,
        reference or need_baseline(FileResultStore(repo), suite),
        target=None,
        suite_spec=SUITE,
        base=repo,
        root=repo,
    )


def by_condition(check: ReferenceCheck) -> dict[str, list[tuple[bool, str]]]:
    found: dict[str, list[tuple[bool, str]]] = {}
    for item in check.asked:
        found.setdefault(item.condition, []).append((item.holds, item.message))
    return found


def test_a_reference_that_holds_says_so_and_what_it_did_not_ask(repo: Path) -> None:
    key = promoted(repo)
    reference = reference_of(repo)

    check = checked(repo)

    assert check.every_asked_holds
    assert check.reference == key
    assert not check.projected
    assert by_condition(check) == {
        "config_hash": [
            (
                True,
                f"the reference was promoted under {reference.config_hash}, the "
                "configuration in force",
            )
        ],
        "cases": [(True, "the suite declares the 2 case(s) the reference carries")],
        "pins": [
            (
                True,
                "neither the suite nor the reference declares a file not to change",
            )
        ],
        "document": [(True, "none refuses it")],
    }
    assert [item.condition for item in check.not_asked] == NEVER_ASKED
    assert reference_check_lines(check) == [
        f"tenant 'acme-bank' · qa: reference {key}, read from its document alone: "
        "no run was read",
        f"holds · config_hash: the reference was promoted under "
        f"{reference.config_hash}, the configuration in force",
        "holds · cases: the suite declares the 2 case(s) the reference carries",
        "holds · pins: neither the suite nor the reference declares a file not to "
        "change",
        "holds · the conditions a promotion asks of a document today: none refuses it",
        "not asked · the cases' text: a run document carries case ids, never their "
        "text, and config_hash never covers cases",
        "not asked · whether the target answers as it did: only a run asks the "
        "target. digline run, then digline compare",
        "not asked · the target's configuration: the reference records it, and "
        "nothing here reads the target's again",
        "not applicable · a moved reference, a pin accepted against it, a "
        "contradiction's stability: each is a relation between a run and the "
        "reference",
        'asked 4 of 7: what was not asked is listed above, and "holds" is said of '
        "none of it",
    ]


def test_a_configuration_that_moved_does_not_hold_with_the_promotions_sentence(
    repo: Path,
) -> None:
    key = promoted(repo)
    edit(
        repo,
        'Contains(needle="Rome"),',
        'Contains(needle="Rome"), Contains(needle="capital"),',
    )

    check = checked(repo)

    assert not check.every_asked_holds
    [(holds, message)] = by_condition(check)["config_hash"]
    assert not holds
    assert message.startswith(f"run {key} was produced with config_hash ")
    assert message.endswith(
        "promoting it would record scores obtained under a configuration other "
        "than the one in force. Measure again and promote: digline run, then "
        f"digline promote --run latest --replacing {key}"
    )
    assert by_condition(check)["cases"][0][0]
    assert by_condition(check)["document"] == [(True, "none refuses it")]
    assert f"does not hold · config_hash: {message}" in reference_check_lines(check)


def test_a_case_added_and_a_case_removed_do_not_hold(repo: Path) -> None:
    key = promoted(repo)
    edit(repo, 'Case(id="capital-fr")', 'Case(id="capital-de")')

    [(holds, message)] = by_condition(checked(repo))["cases"]

    assert not holds
    assert message.startswith(
        f"run {key} was made with other cases than the suite declares now: it "
        "carries 1 case(s) the suite no longer declares (capital-fr)"
    )
    assert "the suite declares 1 case(s) the run never ran (capital-de)" in message
    assert message.endswith(
        "Measure again and promote: digline run, then digline promote --run "
        f"latest --replacing {key}"
    )


def test_a_case_left_out_at_promotion_and_still_declared_holds(repo: Path) -> None:
    promoted(repo, "--exclude", "capital-fr", "--by", "alice")

    check = checked(repo)

    assert check.every_asked_holds
    assert by_condition(check)["cases"] == [
        (
            True,
            "the suite declares the 1 case(s) the reference carries, 1 left out "
            "at promotion",
        )
    ]


def test_pinned_files_with_the_recorded_digest_hold(repo: Path) -> None:
    pin(repo)
    promoted(repo)

    check = checked(repo)

    assert check.every_asked_holds
    assert by_condition(check)["pins"] == [
        (
            True,
            "the 1 file(s) declared not to change have the digest the "
            "reference recorded",
        )
    ]


def test_a_pinned_file_that_moved_does_not_hold_and_names_the_promotion(
    repo: Path,
) -> None:
    pin(repo)
    key = promoted(repo)
    (repo / "prompt.txt").write_text("Answer in two sentences.", encoding="utf-8")

    check = checked(repo)

    assert not check.every_asked_holds
    assert by_condition(check)["pins"] == [
        (
            False,
            f"prompt.txt declared not to change moved since baseline {key}. Run, "
            "then promote accepting the pin: digline run, then digline promote "
            f"--run latest --replacing {key} --accepting-pin prompt.txt",
        )
    ]
    assert by_condition(check)["config_hash"][0][0]


def test_a_pin_lost_does_not_hold(repo: Path) -> None:
    pin(repo)
    key = promoted(repo)
    # The pinned file renamed: the reference's pin is gone, and the suite's
    # has no reference. Nothing says whether one became the other.
    (repo / "prompt.txt").rename(repo / "prompt-v2.txt")
    edit(
        repo,
        'artifacts=["prompt.txt"], pinned=["prompt.txt"],',
        'artifacts=["prompt-v2.txt"], pinned=["prompt-v2.txt"],',
    )

    [(holds, message)] = by_condition(checked(repo))["pins"]

    assert not holds
    assert message == (
        f"prompt.txt declared not to change in baseline {key} is gone, and "
        "prompt-v2.txt declared not to change here has no reference, so whether "
        "one became the other was not judged. Run, then promote accepting the "
        f"pin: digline run, then digline promote --run latest --replacing {key} "
        "--accepting-pin prompt-v2.txt --accepting-pin prompt.txt"
    )


def test_a_pin_the_reference_never_recorded_holds_and_is_counted(repo: Path) -> None:
    promoted(repo)
    pin(repo)

    check = checked(repo)

    assert check.every_asked_holds
    assert by_condition(check)["pins"] == [
        (
            True,
            "the 0 file(s) declared not to change have the digest the reference "
            "recorded, 1 declared now that the reference does not record, so not "
            "compared",
        )
    ]


def test_every_refusal_the_document_carries_is_named(repo: Path) -> None:
    promoted(repo)
    reference = reference_of(repo)
    # A reference no promotion of this digline would write: two conditions a
    # document carries, each refused, and both said.
    refused = dataclasses.replace(
        reference,
        rejudged_from="2026-01-01T00-00-00-000000-00-00-0000000000000000",
        partial=Partial(
            cases=("capital-it",),
            samples=1,
            suite_samples=1,
            suite_config_hash=reference.config_hash,
        ),
    )

    check = checked(repo, refused)

    document = by_condition(check)["document"]
    assert [holds for holds, _ in document] == [False, False]
    key = key_of(reference.created_at, reference.config_hash)
    assert document[0][1].startswith(f"run {key} is a partial measurement")
    assert document[1][1].startswith(
        f"run {key} was judged from the recorded answers of "
    )
    assert document[1][1].endswith("Promote a run that measured")
    lines = reference_check_lines(check)
    said = "does not hold · the conditions a promotion asks of a document today: "
    assert [line for line in lines if line.startswith(said)] == [
        said + document[0][1],
        said + document[1][1],
    ]


def test_a_projection_asks_neither_its_cases_nor_its_pins(repo: Path) -> None:
    pin(repo)
    promoted(repo)
    rows: dict[tuple[str, str], str] = {}

    def mint(kind: str, text: str) -> str:
        return rows.setdefault((kind, text), secrets.token_urlsafe(16))

    projected = project(reference_of(repo), mint)
    # A file that moved is not found: a projection has no digest to hold it to.
    (repo / "prompt.txt").write_text("Answer in two sentences.", encoding="utf-8")

    check = checked(repo, projected)

    assert check.projected
    assert check.every_asked_holds
    assert list(by_condition(check)) == ["config_hash", "document"]
    assert [item.condition for item in check.not_asked] == [
        "cases",
        "pins",
        *NEVER_ASKED,
    ]
    lines = reference_check_lines(check)
    assert lines[2:4] == [
        "not asked · cases: the reference's case ids are tokens, resolved only "
        "where the store is",
        "not asked · pins: a projection carries no digest of a file",
    ]
    assert lines[-1].startswith("asked 2 of 7:")


def test_a_redacted_reference_does_not_ask_its_pins(repo: Path) -> None:
    pin(repo)
    promoted(repo)

    check = checked(repo, redact(reference_of(repo)))

    assert "pins" not in by_condition(check)
    assert "cases" in by_condition(check)
    assert check.not_asked[0].condition == "pins"
    assert check.not_asked[0].why == "a redacted reference carries no digest of a file"


def test_the_json_never_has_an_empty_not_asked(repo: Path) -> None:
    key = promoted(repo)
    edit(
        repo,
        'Contains(needle="Rome"),',
        'Contains(needle="Rome"), Contains(needle="capital"),',
    )

    document = reference_check_json(checked(repo))

    assert set(document) == {
        "output_version",
        "tenant",
        "suite",
        "reference",
        "projected",
        "every_asked_holds",
        "asked",
        "not_asked",
        "not_applicable",
    }
    assert document["reference"] == key
    assert document["every_asked_holds"] is False
    assert document["not_asked"]
    applicable = cast(list[dict[str, str]], document["not_applicable"])
    assert [item["condition"] for item in applicable] == [
        "moved_reference",
        "pin_accepted",
        "contradiction_stability",
    ]
    json.dumps(document)


def test_the_conditions_without_a_declaration_ask_no_cases(repo: Path) -> None:
    promoted(repo)
    reference = reference_of(repo)

    asked = reference_conditions(
        reference, reference.config_hash, declared=None, pins=None
    )

    assert [item.condition for item in asked] == ["config_hash", "document"]
    assert reference_check(reference, asked).every_asked_holds


def test_the_configuration_in_force_is_over_the_targets_declared_price(
    repo: Path,
) -> None:
    """Measured and promoted with a priced target: held against the suite with
    that target, it holds; with the suite's own, unpriced, it does not."""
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
    suite, loaded = load_suite(str(repo / SUITE), root=repo)
    reference = need_baseline(FileResultStore(repo), suite)

    def held(target: str | None) -> bool:
        return (
            check_reference(
                loaded,
                reference,
                target=target,
                suite_spec=SUITE,
                base=repo,
                root=repo,
            )
            .asked[0]
            .holds
        )

    assert held(f"{repo / SUITE}:other")
    assert not held(None)


def test_a_contradiction_accepted_at_promotion_is_read_as_accepted(
    tmp_path: Path,
) -> None:
    """The reference records the contradiction a person accepted, and the
    conditions are asked with it: without it, condition 12 would refuse the
    reference its own promotion accepted."""
    write_stability(tmp_path, '        answer("split-no", "Split.", False),')
    key = run_stability(tmp_path)
    taken = promote_accepting(tmp_path, key, "split-no")
    assert taken.returncode == EXIT_OK, taken.stderr
    shutil.rmtree(tmp_path / ".digline" / "acme" / "runs")
    suite, loaded = load_suite(str(tmp_path / "suite.py"), root=tmp_path)
    reference = need_baseline(FileResultStore(tmp_path), suite)
    assert reference.accepted_contradictions

    check = check_reference(
        loaded,
        reference,
        target=None,
        suite_spec="suite.py",
        base=tmp_path,
        root=tmp_path,
    )

    assert by_condition(check)["document"] == [(True, "none refuses it")]


# -- the pins, on their own --------------------------------------------------- #


def art(sha: str) -> Artifact:
    return Artifact(sha=sha, text="")


@pytest.mark.parametrize(
    ("recorded", "recorded_pinned", "now", "pinned", "expected"),
    [
        # Nothing declared on either side.
        ({}, (), {}, (), ((), (), (), (), True, False)),
        # Same digest.
        (
            {"a": art("1")},
            ("a",),
            {"a": art("1")},
            ("a",),
            (("a",), (), (), (), True, True),
        ),
        # Moved.
        (
            {"a": art("1")},
            ("a",),
            {"a": art("2")},
            ("a",),
            (("a",), ("a",), (), (), False, True),
        ),
        # Pinned now, recorded unpinned with another digest: moved, as compare reads it.
        (
            {"a": art("1")},
            (),
            {"a": art("2")},
            ("a",),
            (("a",), ("a",), (), (), False, True),
        ),
        # Pinned now, never recorded: no reference, and alone it holds.
        ({}, (), {"a": art("1")}, ("a",), ((), (), ("a",), (), True, True)),
        # Pinned then, gone now: alone it holds.
        ({"a": art("1")}, ("a",), {}, (), ((), (), (), ("a",), True, True)),
        # Pinned then, still a file now but no longer pinned: withdrawn, not gone.
        ({"a": art("1")}, ("a",), {"a": art("1")}, (), ((), (), (), (), True, True)),
        # Gone beside one with no reference: lost.
        (
            {"a": art("1")},
            ("a",),
            {"b": art("2")},
            ("b",),
            ((), (), ("b",), ("a",), False, True),
        ),
        # A digest withheld is not compared.
        (
            {"a": Artifact(withheld=True)},
            ("a",),
            {"a": art("2")},
            ("a",),
            ((), (), (), (), True, True),
        ),
    ],
)
def test_pins_held_reads_as_compare_reads(
    recorded: dict[str, Artifact],
    recorded_pinned: tuple[str, ...],
    now: dict[str, Artifact],
    pinned: tuple[str, ...],
    expected: tuple[
        tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...], bool, bool
    ],
) -> None:
    held = pins_held(recorded, recorded_pinned, now, pinned)
    assert (
        held.compared,
        held.moved,
        held.unreferenced,
        held.gone,
        held.holds,
        held.declared,
    ) == expected


def test_a_lost_pin_implicates_both_halves_and_a_moved_one_itself() -> None:
    lost = pins_held({"a": art("1")}, ("a",), {"b": art("2")}, ("b",))
    moved = pins_held({"a": art("1")}, ("a",), {"a": art("2")}, ("a",))
    assert lost.implicated == ("a", "b")
    assert moved.implicated == ("a",)


def test_the_standard_suite_writes_no_pin(tmp_path: Path) -> None:
    """The control the `pin` helper's edit relies on: the line it replaces is
    in the suite, once."""
    write_suite(tmp_path)
    source = (tmp_path / SUITE).read_text(encoding="utf-8")
    assert (
        source.count('disclosure=Disclosure(run_metadata=frozenset({"model"})),') == 1
    )
    assert "pinned=" not in source
