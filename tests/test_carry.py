"""`digline record import --carry`: the reviewed answers given under an
earlier setup, carried to the setup in force as questions, never as verdicts.
(ADR 0074 §3)

Proposed by a judged suite on a Java application whose prompt changed: the
answers it held as reviewed were the earlier setup's, and the person wrote
them again by hand. Here the suite reviews three questions:

- `refund?` under S1, held out, with a yes; under S2 it was answered twice,
  so the newer answer is carried, held out, awaiting a verdict;
- `hours?` under S1, held in, with a no; S2 never answered it, so it is
  named and not carried, and its S1 answer is not imported (ADR 0059);
- `address?` under S2 already: counted as in force.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from tests._helpers import cli
from tests.test_recorder_import import S1, S2, case, recording, suite_file

from digline.cli.recorder_pages import review_page
from digline.host import import_listing, load_suite
from digline.host.importing import answer_id
from digline.store.file_store import FileResultStore, RecordingWriter

A, B, C = case("refund?"), case("hours?"), case("address?")
A_OLD, A_NEWER, A_NEWEST = "fourteen days", "two weeks", "within 14 days"
B_OLD, C_NEW = "nine to five", "Via Roma 1"
ID_A_OLD, ID_B_OLD, ID_C = answer_id(A, A_OLD), answer_id(B, B_OLD), answer_id(C, C_NEW)
ID_A_NEWER, ID_A_NEWEST = answer_id(A, A_NEWER), answer_id(A, A_NEWEST)


def write(root: Path, *recordings: Any) -> None:
    writer = RecordingWriter(FileResultStore(root))
    for item in recordings:
        writer.write(item)


def imported(root: Path, *extra: str) -> Any:
    return cli(
        root,
        *("record", "import", "--tenant", "acme", "--suite", "suite.py"),
        *extra,
    )


def cases_file(root: Path) -> Path:
    return root / "captured.json"


def entries(root: Path) -> dict[str, dict[str, Any]]:
    return {
        entry["id"]: entry
        for entry in json.loads(cases_file(root).read_text(encoding="utf-8"))
    }


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """Reviewed under S1, then the setup changed to S2."""
    suite_file(tmp_path)
    write(tmp_path, recording(A, S1, A_OLD, "01"), recording(B, S1, B_OLD, "02"))
    for extra in (
        ("--good", ID_A_OLD, "--held-out", "--by", "ann"),
        ("--bad", ID_B_OLD, "--by", "ann"),
    ):
        done = imported(tmp_path, *extra)
        assert done.returncode == 0, done.stderr
    write(
        tmp_path,
        recording(A, S2, A_NEWER, "03"),
        recording(C, S2, C_NEW, "04"),
        recording(A, S2, A_NEWEST, "05"),
    )
    done = imported(tmp_path, "--good", ID_C, "--by", "ann")
    assert done.returncode == 0, done.stderr
    return tmp_path


def carried(root: Path) -> Any:
    done = imported(root, "--carry")
    assert done.returncode == 0, done.stderr
    return done


def test_a_reviewed_answer_is_carried_awaiting_and_held_out(root: Path) -> None:
    done = carried(root)
    new = entries(root)[ID_A_NEWEST]
    assert new["reviewed_answer"]["held_out"] is True
    assert new["metadata"]["carried_from"] == ID_A_OLD
    assert new["metadata"]["setup_digest"] == S2
    assert (
        f"  carried {ID_A_OLD} to {ID_A_NEWEST}, awaiting a verdict, held out, "
        "the newest of 2 answers to it\n"
    ) in done.stderr


def test_no_verdict_reaches_the_new_case(root: Path) -> None:
    carried(root)
    new = entries(root)[ID_A_NEWEST]
    assert "good" not in new["reviewed_answer"]
    assert "revised" not in new["reviewed_answer"]
    assert "reviewed_by" not in new["metadata"]


def test_of_several_answers_the_newest_is_carried(root: Path) -> None:
    carried(root)
    assert ID_A_NEWER not in entries(root)


def test_a_question_with_no_answer_in_force_is_named_and_not_carried(
    root: Path,
) -> None:
    """The earlier setup's answer to it is recorded, and still not imported:
    only an answer the setup in force gave is (ADR 0059, not amended)."""
    before = entries(root)
    done = carried(root)
    after = entries(root)
    assert set(after) - set(before) == {ID_A_NEWEST}
    assert not any(
        entry["metadata"].get("carried_from") == ID_B_OLD for entry in after.values()
    )
    assert (
        f"  {ID_B_OLD}: no answer under the setup in force {S2[:8]}: record it, "
        "then carry again\n"
    ) in done.stderr


def test_the_counts_are_said(root: Path) -> None:
    done = carried(root)
    assert (
        "1 question carried, 1 with no answer under the setup in force, 1 "
        "already reviewed under it. No verdict was carried"
    ) in done.stderr


def test_the_earlier_file_is_left_as_it_was(root: Path) -> None:
    before = cases_file(root).read_text(encoding="utf-8")
    carried(root)
    after = cases_file(root).read_text(encoding="utf-8")
    head = before.rstrip().removesuffix("]").rstrip()
    assert after.startswith(head)
    old = json.loads(before)
    assert [e for e in json.loads(after) if e["id"] in {o["id"] for o in old}] == old


def test_the_review_page_shows_the_new_answer_alone(root: Path) -> None:
    carried(root)
    suite, how = load_suite(str(root / "suite.py"), root=root)
    found = import_listing(root, suite, how.module, "acme")
    [answer] = [a for a in found.answers if a.id == ID_A_NEWEST]
    page = review_page(found, answer, locale="en", writes=None, by="")
    assert A_NEWEST in page
    for earlier in (A_OLD, ID_A_OLD, "carried_from"):
        assert earlier not in page


def test_carrying_again_writes_nothing_and_names_what_is_left(root: Path) -> None:
    carried(root)
    before = cases_file(root).read_text(encoding="utf-8")
    done = carried(root)
    assert "0 questions carried, 1 with no answer" in done.stderr
    assert "2 already reviewed under it" in done.stderr
    assert cases_file(root).read_text(encoding="utf-8") == before


def test_nothing_under_an_earlier_setup_is_refused(tmp_path: Path) -> None:
    suite_file(tmp_path)
    write(tmp_path, recording(C, S2, C_NEW, "04"))
    assert imported(tmp_path, "--good", ID_C, "--by", "ann").returncode == 0
    before = cases_file(tmp_path).read_text(encoding="utf-8")
    done = imported(tmp_path, "--carry")
    assert done.returncode == 64
    assert "nothing to carry in captured.json" in done.stderr
    assert cases_file(tmp_path).read_text(encoding="utf-8") == before


@pytest.mark.parametrize(
    "extra", [("--by", "ann"), ("--held-out",), ("--json",), ("--choose", "x")]
)
def test_carry_takes_nothing_that_says_how_or_what(
    root: Path, extra: tuple[str, ...]
) -> None:
    before = cases_file(root).read_text(encoding="utf-8")
    done = imported(root, "--carry", *extra)
    assert done.returncode == 64
    assert "--carry writes" in done.stderr
    assert cases_file(root).read_text(encoding="utf-8") == before
