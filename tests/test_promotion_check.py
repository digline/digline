"""`ResultStore.check_promotion`: what `promote_baseline` would do, and nothing
written.

Each condition a promotion names is set up against a store that really
writes, because condition 8 is not asserted through a fake
(`ResultStore.promote_baseline`). For each, the check must raise the type the
promotion raises with the same arguments, and the store's folder must be the
same, byte for byte and entry for entry, before the check and after it. A
check that would write returns the reference `promote_baseline` then writes,
less its signature's time. (`promote --check`)
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Collection
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from tests.test_contradiction_per_answer import ran as contradicted_run
from tests.test_promotion_refusals import JUDGED, a_gap, out_of_band, run, verdict

from digline.core import Artifact, CaseResult, CrossingRefusedError, Declared, Run
from digline.store import (
    AcceptanceRefusedError,
    BaselineMovedError,
    CasesChangedError,
    ConfigMismatchError,
    ContradictedRunError,
    ErroredRunError,
    ExclusionRefusedError,
    FileResultStore,
    NothingJudgedError,
    ReplayedRunError,
    RunRef,
    SuiteMismatchError,
    TenantMismatchError,
    UnacceptedPinsError,
    UncalibratedRunError,
)

CFG = "hash-a"


def digest(root: Path) -> str:
    """Every directory and every file under `root`, by relative path, and
    every file's bytes: a check that created an empty directory, or touched a
    file's contents, moves it."""
    h = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        h.update(path.relative_to(root).as_posix().encode())
        h.update(b"/" if path.is_dir() else hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


@dataclass(frozen=True)
class Setup:
    """What a promotion is asked with: the run filed, the arguments, and what
    to do to the store before asking."""

    stored: Run
    expected_config_hash: str = CFG
    expected_baseline: str | None = None
    declared: Declared | None = None
    accepting_pins: Collection[str] = frozenset()
    excluding: Collection[str] = frozenset()
    excluded_by: str = ""
    accepting_contradictions: Collection[str] = frozenset()
    before: Callable[[FileResultStore, RunRef], RunRef] | None = None


def _forged_tenant(store: FileResultStore, ref: RunRef) -> RunRef:
    # The acme document placed under globex by hand, as a mistaken copy would.
    forged = RunRef(tenant="globex", suite=ref.suite, key=ref.key)
    target = store.run_path(forged)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(store.run_path(ref).read_text(encoding="utf-8"), encoding="utf-8")
    return forged


def _other_suite(store: FileResultStore, ref: RunRef) -> RunRef:
    # A document filed under qa that declares another suite.
    path = store.run_path(ref)
    document = json.loads(path.read_text(encoding="utf-8"))
    document["suite"] = "other"
    path.write_text(json.dumps(document), encoding="utf-8")
    return ref


def _contradicted() -> Run:
    # The story of a reviewed answer contradicted on its steps, less the case
    # that errored beside it, so condition 3 does not answer first.
    found = contradicted_run()
    return replace(
        found, results=tuple(c for c in found.results if c.case_id != "by-hand")
    )


SUBJECT = Declared(subject=frozenset({"case-0"}), watching=frozenset())

#: One entry per refusal a promotion names, the condition's number first.
REFUSED: dict[str, tuple[type[Exception], Setup]] = {
    "1-tenant": (TenantMismatchError, Setup(run(JUDGED), before=_forged_tenant)),
    "7-suite": (SuiteMismatchError, Setup(run(JUDGED), before=_other_suite)),
    "2-config": (
        ConfigMismatchError,
        Setup(run(JUDGED), expected_config_hash="hash-b"),
    ),
    "3-errored": (
        ErroredRunError,
        Setup(
            run(
                JUDGED,
                CaseResult("case-1", (verdict(score=None, status="error"),)),
            )
        ),
    ),
    "4-replayed": (ReplayedRunError, Setup(run(JUDGED, rejudged_from="k"))),
    "5-uncalibrated": (UncalibratedRunError, Setup(run(JUDGED, out_of_band()))),
    "6-unreconciled": (ErroredRunError, Setup(run(JUDGED, a_gap()))),
    "8-moved": (
        BaselineMovedError,
        Setup(run(JUDGED), expected_baseline="20260101T000000Z-0000000000000000"),
    ),
    "9-crossing": (
        CrossingRefusedError,
        Setup(
            replace(
                run(JUDGED),
                artifacts={".digline/acme/x": Artifact(sha="0" * 64, text="S")},
            )
        ),
    ),
    "10-nothing-judged": (
        NothingJudgedError,
        Setup(run(CaseResult("case-0", (), suspended="ticket 1")), declared=SUBJECT),
    ),
    "11-pins": (UnacceptedPinsError, Setup(run(JUDGED), accepting_pins={"p.txt"})),
    "12-contradicted": (ContradictedRunError, Setup(_contradicted())),
    "13-cases-changed": (
        CasesChangedError,
        Setup(
            run(JUDGED),
            declared=Declared(
                subject=frozenset({"case-0", "case-9"}), watching=frozenset()
            ),
        ),
    ),
    "14-acceptance": (
        AcceptanceRefusedError,
        Setup(run(JUDGED), accepting_contradictions={"case-0"}),
    ),
    "exclusion": (ExclusionRefusedError, Setup(run(JUDGED), excluding={"case-0"})),
}


def _filed(tmp_path: Path, setup: Setup) -> tuple[FileResultStore, RunRef, str]:
    store = FileResultStore(tmp_path)
    ref = store.write_run(setup.stored)
    if setup.before is not None:
        ref = setup.before(store, ref)
    expected = (
        setup.stored.config_hash
        if setup.stored.config_hash != CFG
        else setup.expected_config_hash
    )
    return store, ref, expected


def _ask(
    store: FileResultStore, ref: RunRef, expected: str, setup: Setup, *, write: bool
) -> Run:
    if write:
        return store.promote_baseline(
            ref,
            expected,
            expected_baseline=setup.expected_baseline,
            declared=setup.declared,
            promoted_at="2026-12-01T00:00:00+00:00",
            accepting_pins=setup.accepting_pins,
            excluding=setup.excluding,
            excluded_by=setup.excluded_by,
            accepting_contradictions=setup.accepting_contradictions,
        )
    return store.check_promotion(
        ref,
        expected,
        expected_baseline=setup.expected_baseline,
        declared=setup.declared,
        accepting_pins=setup.accepting_pins,
        excluding=setup.excluding,
        excluded_by=setup.excluded_by,
        accepting_contradictions=setup.accepting_contradictions,
    )


@pytest.mark.parametrize("name", sorted(REFUSED))
def test_a_check_refuses_as_the_promotion_does_and_writes_nothing(
    tmp_path: Path, name: str
) -> None:
    kind, setup = REFUSED[name]
    store, ref, expected = _filed(tmp_path, setup)
    before = digest(tmp_path)

    with pytest.raises(kind) as checked:
        _ask(store, ref, expected, setup, write=False)
    assert digest(tmp_path) == before, f"{name}: the check changed the store"

    # The promotion, asked the same, refuses with the same type and sentence.
    with pytest.raises(kind) as promoted:
        _ask(store, ref, expected, setup, write=True)
    assert type(checked.value) is type(promoted.value)
    assert str(checked.value) == str(promoted.value)
    assert digest(tmp_path) == before


def test_a_check_that_would_write_returns_the_reference_and_writes_nothing(
    tmp_path: Path,
) -> None:
    setup = Setup(run(JUDGED, CaseResult("case-1", (verdict(),))))
    store, ref, expected = _filed(tmp_path, setup)
    before = digest(tmp_path)

    reference = _ask(store, ref, expected, setup, write=False)

    assert digest(tmp_path) == before
    assert store.read_baseline("acme", "qa") is None
    written = _ask(store, ref, expected, setup, write=True)
    assert reference == replace(written, promoted_at="")
    assert [c.case_id for c in reference.results] == ["case-0", "case-1"]


def test_a_check_over_a_baseline_asks_condition_8_against_the_one_present(
    tmp_path: Path,
) -> None:
    """The reference typed is the one present: the check would write, and the
    baseline file is the same bytes after it."""
    first = run(JUDGED)
    store = FileResultStore(tmp_path)
    first_ref = store.write_run(first)
    store.promote_baseline(
        first_ref, CFG, expected_baseline=None, declared=None, promoted_at="t"
    )
    second = store.write_run(run(JUDGED, created_at="2026-01-02T10:00:00+00:00"))
    before = digest(tmp_path)

    store.check_promotion(second, CFG, expected_baseline=first_ref.key, declared=None)
    assert digest(tmp_path) == before
    with pytest.raises(BaselineMovedError):
        store.check_promotion(second, CFG, expected_baseline=None, declared=None)
    assert digest(tmp_path) == before
