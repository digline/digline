"""Every document `digline.wire` builds, held to the table in `contract.py`.

Until #312 one builder of twenty-three had its key set pinned, `compare --json`
through `COMPARE_KEYS`. Measured on 2026-10-02: 31 of the 297 literal keys in
the builders were quoted in no test, and of sixteen changes made to them —
eight renamed keys and eight keys added to eight builders — fifteen left the
whole suite green. A rename or a type change is what `OUTPUT_VERSION` exists to
announce, and nothing asked for it.

So the contract is a table a test reads (`_BASE`, `_ADDED`, `_SHAPES`), and this
module holds three things to it:

- **every document matches it**, at every level: no key it does not name, no
  required key missing, and no value of a type it does not allow, `bool` and
  `int` told apart;
- **every shape and every key in it was reached** by some fixture here, so a
  pin cannot go vacuous by belonging to a branch nobody builds;
- **`_BASE` has not moved under this `OUTPUT_VERSION`**, by its digest: an added
  key goes in `_ADDED`, a word added to a map's key vocabulary goes in
  `_ADDED_WORDS`, and anything else is a bump.

The fixtures are built from the dataclasses the builders read, directly, where
that reaches a branch more cheaply than a store would. Where a builder reads a
real comparison or a real reading, they are computed for real, because those
are what decide which branches a document takes.
"""

from __future__ import annotations

import dataclasses
import importlib.util
import re
import subprocess
import sys
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any, cast

import pytest
from tests._tags import tags_absent

from digline.core import (
    AcceptedContradiction,
    Accuracy,
    Artifact,
    CalibrationBand,
    CaseResult,
    Composite,
    Contains,
    Disclosure,
    Exclusion,
    Instability,
    PairedCheck,
    RegisterEntry,
    Reviewed,
    RubricComparison,
    Run,
    RunUsage,
    Score,
    SourceSuite,
    Stability,
    SystemConfig,
    UnpairedCheck,
    Usage,
    Verdict,
    VerdictChange,
    compare,
    diff,
    key_of,
)
from digline.core.declared import Declared, NotPassing
from digline.core.register import RecordedOutcome
from digline.core.run import CallTotals, Partial, ProposalMeasured
from digline.report import facts, headline
from digline.report.log import (
    SPREAD_ABSENCES,
    AggregateSpread,
    IdentityLog,
    IdentitySpan,
    Reference,
    Replay,
    Roll,
    Sighting,
)
from digline.run import CallPlan, Case, Response, Suite, execute
from digline.store import Listing, RunRef
from digline.store.promotion import ConditionAsked
from digline.wire import (
    OUTPUT_VERSION,
    compare_json,
    diff_json,
    explain_json,
    log_json,
    run_document,
    run_json,
    runs_json,
)
from digline.wire.contract import (  # pyright: ignore[reportPrivateUsage]
    _ADDED,  # pyright: ignore[reportPrivateUsage]
    _ADDED_WORDS,  # pyright: ignore[reportPrivateUsage]
    _BASE,  # pyright: ignore[reportPrivateUsage]
    _BASE_DIGEST,  # pyright: ignore[reportPrivateUsage]
    _SHAPES,  # pyright: ignore[reportPrivateUsage]
    _Arr,  # pyright: ignore[reportPrivateUsage]
    _digest,  # pyright: ignore[reportPrivateUsage]
    _Key,  # pyright: ignore[reportPrivateUsage]
    _lines,  # pyright: ignore[reportPrivateUsage]
    _Map,  # pyright: ignore[reportPrivateUsage]
    _Obj,  # pyright: ignore[reportPrivateUsage]
    _OneOf,  # pyright: ignore[reportPrivateUsage]
    _Type,  # pyright: ignore[reportPrivateUsage]
)
from digline.wire.launch import (
    RunCheck,
    RunCheckEstimate,
    RunStopped,
    run_check_json,
    run_stopped_json,
)
from digline.wire.promotion import PromotionCheck, promotion_check_json
from digline.wire.record_compare import (
    ComparedAnswer,
    ComparedCase,
    ComparedSetup,
    RecordComparison,
    SetupKey,
    SetupValue,
    record_compare_json,
)
from digline.wire.recorder import (
    SuiteRecordings,
    TenantRecorder,
    recorder_status_json,
)
from digline.wire.recordings import Listed, ListedGroup, Shape, import_listing_json
from digline.wire.reference import ReferenceCheck, Unasked, reference_check_json
from digline.wire.series import Series
from digline.wire.suggest import (
    ProposedCheck,
    SuggestGroup,
    Suggestion,
    suggest_json,
)
from digline.wire.where import SuiteState, Where, where_json, where_roots_json

CREATED = "2026-01-01T00:00:00+00:00"
LATER = "2026-01-02T00:00:00+00:00"


# --------------------------------------------------------------------------- #
# The walk
# --------------------------------------------------------------------------- #


def _kind(value: object) -> str:
    """The JSON type of a value as a parser reads it. `bool` first, because
    Python counts it as an `int`."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _fits(kind: str, allowed: _Type) -> bool:
    match allowed:
        case "any":
            return True
        case "number":
            return kind in ("number", "integer")
        case str():
            return kind == allowed
        case _Arr():
            return kind == "array"
        case _Obj() | _Map() | _OneOf():
            return kind == "object"


@dataclasses.dataclass
class Walk:
    """What one or more documents were found to be, against the table."""

    errors: list[str] = dataclasses.field(default_factory=list[str])
    reached: set[tuple[str, str]] = dataclasses.field(
        default_factory=set[tuple[str, str]]
    )
    shapes: set[str] = dataclasses.field(default_factory=set[str])
    absent: set[tuple[str, str]] = dataclasses.field(
        default_factory=set[tuple[str, str]]
    )

    def shape(self, document: object, name: str, at: str) -> None:
        if not isinstance(document, dict):
            self.errors.append(f"{at}: <{name}> is a {_kind(document)}, not an object")
            return
        found = cast(dict[str, object], document)
        table = _SHAPES[name]
        self.shapes.add(name)
        for key in sorted(set(found) - set(table)):
            self.errors.append(f"{at}.{key}: a key <{name}> does not name")
        for key, spec in sorted(table.items()):
            if key not in found:
                if not spec.optional:
                    self.errors.append(f"{at}.{key}: a key <{name}> requires")
                else:
                    self.absent.add((name, key))
                continue
            self.reached.add((name, key))
            self.value(found[key], spec.types, f"{at}.{key}")

    def value(self, value: object, types: frozenset[_Type], at: str) -> None:
        kind = _kind(value)
        matching = [t for t in types if _fits(kind, t)]
        if not matching:
            allowed = sorted(
                t if isinstance(t, str) else type(t).__name__ for t in types
            )
            self.errors.append(f"{at}: a {kind}, where the table allows {allowed}")
            return
        match matching[0]:
            case _Obj(shape):
                self.shape(value, shape, at)
            case _Arr(of):
                for index, item in enumerate(cast(list[object], value)):
                    self.value(item, of, f"{at}[{index}]")
            case _Map(of, keys):
                for key, item in cast(dict[str, object], value).items():
                    if keys is not None and key not in keys:
                        self.errors.append(f"{at}: {key!r} is not in its vocabulary")
                    self.value(item, of, f"{at}[{key!r}]")
            case _OneOf(shapes):
                self.one_of(cast(dict[str, object], value), shapes, at)
            case _:
                pass

    def one_of(
        self, found: dict[str, object], shapes: tuple[str, ...], at: str
    ) -> None:
        def admits(name: str) -> bool:
            table = _SHAPES[name]
            required = {k for k, spec in table.items() if not spec.optional}
            return required <= set(found) <= set(table)

        fitting = [name for name in shapes if admits(name)]
        if len(fitting) != 1:
            self.errors.append(
                f"{at}: keys {sorted(found)} fit {fitting or 'none'} of {list(shapes)}"
            )
            return
        self.shape(found, fitting[0], at)


# --------------------------------------------------------------------------- #
# The fixtures: every branch of every builder
# --------------------------------------------------------------------------- #


def _verdict(
    name: str,
    score: float | None,
    *,
    threshold: float = 0.5,
    tolerance: float = 0.05,
    samples: tuple[float, ...] = (),
    judged: bool = False,
    metadata: Mapping[str, object] | None = None,
) -> Verdict:
    status = "error" if score is None else ("pass" if score >= threshold else "fail")
    return Verdict(
        score=Score(
            name=name,
            score=score,
            metadata=metadata or {},
            samples=samples,
            sample_min=min(samples) if samples else None,
            sample_max=max(samples) if samples else None,
        ),
        threshold=threshold,
        status=status,
        reason="the reply names the account" if score is not None else "",
        tolerance=tolerance,
        judged=judged,
        assertion_id=f"id-{name}",
    )


def _run(
    *,
    created_at: str,
    score: float,
    threshold: float,
    temperature: float,
    judge_model: str,
    config_hash: str,
    groups: tuple[str, ...] = (),
) -> Run:
    """One side of a comparison that takes every branch `compare_json` has: a
    judged check with samples, a deterministic one, a canary, a calibration
    case, a run-level aggregate, and a configuration on both sides."""
    judged = _verdict(
        "llm_rubric",
        score,
        threshold=threshold,
        samples=(score, 1.0, 0.0),
        judged=True,
        metadata={"judge_min": 0.0},
    )
    return Run(
        tenant="acme",
        environment="staging",
        suite="qa",
        config_hash=config_hash,
        created_at=created_at,
        git_commit="abc1234",
        results=(
            CaseResult("c1", (judged, _verdict("contains", 1.0))),
            CaseResult("c2", (_verdict("contains", 0.0),), canary=True),
            CaseResult(
                "c3",
                # Sampled and the same on both sides, so it does not flip:
                # `diff` measures an interval only on a row that did not.
                (
                    _verdict(
                        "llm_rubric",
                        0.6,
                        threshold=threshold,
                        samples=(0.5, 0.6, 0.7),
                        judged=True,
                    ),
                ),
                calibration=CalibrationBand(
                    check="llm_rubric", low=0.4, high=0.8, assertion_id="id-llm_rubric"
                ),
            ),
            CaseResult("c4", (), suspended="parked"),
            CaseResult(
                "c5",
                (_verdict("llm_rubric", 1.0, threshold=threshold, judged=True),),
                reviewed=Reviewed(
                    check="llm_rubric", assertion_id="id-llm_rubric", good=True
                ),
            ),
        ),
        aggregate=(
            _verdict("pass_rate", score),
            *(_verdict(f"pass_rate[group={group}]", score) for group in groups),
        ),
        metadata={"model": "m", "customer_balance": 1499.0},
        artifacts={
            "prompt.md": Artifact(sha="a" * 64, text="Answer briefly."),
        },
        pinned=("prompt.md",),
        target_config=SystemConfig(
            values={"provider": "acme", "model": "m-1", "temperature": temperature},
        ),
        judge_config=SystemConfig(
            values={"provider": "acme", "model": judge_model},
            identities=(f"acme/{judge_model}",),
        ),
        digline_version="0.27.0",
        promoted_at=LATER,
        rejudged_from="2025-12-31T00-00-00-00-00-0123456789abcdef",
        rejudged_from_suite=SourceSuite("another", ("artifacts",)),
        answers="captured",
        usage=RunUsage(
            target=CallTotals(
                calls=3,
                counted=2,
                tokens=Usage(input_tokens=10, output_tokens=5, thinking_tokens=2),
                spent_usd=0.01,
            ),
            judge=CallTotals(calls=1, counted=1, tokens=Usage(1, 1), spent_usd=0.002),
        ),
    )


def _pair() -> tuple[Run, Run]:
    before = _run(
        created_at=CREATED,
        score=0.9,
        threshold=0.5,
        temperature=0.3,
        judge_model="judge-1",
        config_hash="0" * 16,
    )
    now = _run(
        created_at=LATER,
        score=0.2,
        threshold=0.7,
        temperature=0.7,
        judge_model="judge-2",
        config_hash="1" * 16,
        # A gate per group where the reference had one whole: the rule fact
        # that says so carries an `expansion`. (ADR 0028 §6)
        groups=("eu",),
    )
    return now, before


def _sighting(provider: str) -> Sighting:
    return Sighting(
        provider=provider, sent=("m-1",), reported=None, absence="not_reported"
    )


def _register_entry() -> RegisterEntry:
    return RegisterEntry(
        recorded_at=LATER,
        digline_version="0.27.0",
        disposition="accepted",
        run_key="2026-01-02T00-00-00-00-00-1111111111111111",
        run_created_at=LATER,
        run_config_hash="1" * 16,
        run_environment="staging",
        run_digline_version="0.27.0",
        run_rejudged=False,
        baseline_key="2026-01-01T00-00-00-00-00-0000000000000000",
        baseline_config_hash="0" * 16,
        baseline_promoted_at="",
        outcome=RecordedOutcome(
            regressed=1,
            improved=0,
            unchanged=2,
            new=0,
            missing=0,
            errored=0,
            unjudged=0,
            suspended=1,
            within_noise=0,
            on_the_line=0,
            worse=True,
            canary_moved=False,
            config_changed=True,
            artifacts_changed=False,
            target_config_changed=True,
            judge_config_changed=False,
            rejudged=False,
        ),
        exit_code=1,
    )


def _log() -> IdentityLog:
    """Built directly: every list holds one item, and every optional object is
    present, so each shape `log --json` can carry is reached once."""
    return IdentityLog(
        tenant="acme",
        suite="qa",
        since=CREATED,
        until="",
        runs=2,
        first=CREATED,
        last=LATER,
        spans=(
            IdentitySpan(
                side="target",
                provider="acme",
                sent=("m-1",),
                reported="m-1-0915",
                absence=None,
                first_seen=CREATED,
                last_seen=LATER,
                runs=2,
                environments=("staging",),
                unread_on_record=0,
            ),
        ),
        rolls=(
            Roll(
                side="judge",
                provider="acme",
                sent="judge-1",
                before="judge-1-a",
                after="judge-1-b",
                last_before=CREATED,
                first_after=LATER,
                silent_between=0,
                unread_on_record=1,
            ),
        ),
        replays=(
            Replay(key="k", created_at=LATER, source="k0"),
            Replay(key="k2", created_at=LATER, source="k0", source_suite="another"),
        ),
        skipped={7: 2},
        unreadable=1,
        refused=1,
        reference=Reference(
            key="k0",
            created_at=CREATED,
            promoted_at="",
            target=_sighting("acme"),
            judge=_sighting("acme"),
        ),
        register=(_register_entry(),),
        register_torn=False,
        register_unreadable=False,
        spread=(
            AggregateSpread(
                name="pass_rate",
                latest=0.2,
                reference=0.9,
                low=0.2,
                high=0.9,
                runs=2,
                excluded={"unjudged": 1},
                unidentified=0,
                commits=2,
                versions=("0.27.0",),
                within_low=None,
                within_high=None,
            ),
        ),
        spread_absence={"scoreless": 1},
        on_record_not_read=(CREATED,),
    )


def _grown() -> tuple[Run, Run]:
    """A run whose suite grew past its reference's, so its accuracy counted
    different cases and is recounted on the ones both judged: the pair that
    reaches `common`. (ADR 0078 §4)"""

    def suite(*ids: str) -> Suite:
        return Suite(
            tenant="acme",
            environment="dev",
            name="qa",
            assertions=[Contains(needle="ok")],
            run_assertions=[Accuracy(over="contains", threshold=0.5, tolerance=0)],
            cases=[Case(id=i, label="positive") for i in ids],
        )

    def answering(case: Case) -> Response:
        return Response(output="ok" if case.id != "c" else "no")

    reference = execute(suite("a", "b"), answering, created_at=CREATED)
    grown = execute(suite("a", "b", "c"), answering, created_at=LATER)
    return grown, reference


def _timed() -> tuple[Run, Run]:
    """A run that declares two timings against a reference that declared one:
    the pair that reaches every timing shape, a line with both sides and one
    with the reference's side `null`. (ADR 0077 §5)"""

    def suite(*names: str) -> Suite:
        return Suite(
            tenant="acme",
            environment="dev",
            name="qa",
            assertions=[Contains(needle="ok")],
            cases=[Case(id="a"), Case(id="b")],
            timings=names,
        )

    def answering(case: Case) -> Response:
        return Response(
            output="ok", metadata={"timings": {"decision": 800.0, "think": 40.0}}
        )

    reference = execute(suite("decision"), answering, created_at=CREATED)
    timed = execute(suite("decision", "think"), answering, created_at=LATER)
    return timed, reference


def documents() -> Iterator[tuple[str, str, dict[str, object]]]:
    """Every top-level document, with the shape it must be, by the builder that
    makes it. The nested builders are reached through these."""
    now, before = _pair()
    comparison = compare(now, before)
    head = headline(comparison, now, before, locale="en", declared=None)
    yield (
        "compare_json",
        "compare",
        compare_json(comparison, head, baseline=before, full=False, run=now),
    )
    yield (
        "compare_json full",
        "compare.full",
        compare_json(comparison, head, baseline=before, full=True, run=now),
    )
    # A suite that grew: its aggregate's delta carries `common`. (ADR 0078 §4)
    grown, reference = _grown()
    recounted = compare(grown, reference)
    yield (
        "compare_json full of a suite that grew",
        "compare.full",
        compare_json(
            recounted,
            headline(recounted, grown, reference, locale="en", declared=None),
            baseline=reference,
            full=True,
            run=grown,
        ),
    )
    # A run with declared timings, against a reference with fewer: every
    # timing shape, on compare and on explain. (ADR 0077 §5)
    timed, untimed = _timed()
    measured = compare(timed, untimed)
    yield (
        "compare_json full with timings",
        "compare.full",
        compare_json(
            measured,
            headline(measured, timed, untimed, locale="en", declared=None),
            baseline=untimed,
            full=True,
            run=timed,
        ),
    )
    yield (
        "explain_json of a run with timings",
        "explain",
        explain_json(facts(timed), reading="run", exit_code=0, run=timed),
    )
    # A caller written before `run_key`, which passes no run: the optional key
    # absent, and nothing else missing. (#448)
    yield (
        "compare_json without a run",
        "compare",
        compare_json(comparison, head, baseline=before, full=False),
    )
    yield (
        "compare_json full without a run",
        "compare.full",
        compare_json(comparison, head, baseline=before, full=True),
    )
    # A reference a person left a case out of, by name: the exclusion's shape
    # reached on `compare.full` and on the run document. (ADR 0065)
    excluding = dataclasses.replace(
        before,
        promoted_at=CREATED,
        excluded_at_promotion=(Exclusion(case_id="gone", by="Ada", at=CREATED),),
        # And a contradiction accepted at the same promotion, so its shape is
        # reached on both documents too. (ADR 0067 §6)
        accepted_contradictions=(
            AcceptedContradiction(
                case_id="c1",
                check="tone",
                direction="passed_no",
                against=2,
                judgements=3,
                by="Ada",
                at=CREATED,
            ),
        ),
    )
    against = compare(now, excluding)
    yield (
        "compare_json full against a reference with an exclusion",
        "compare.full",
        compare_json(
            against,
            headline(against, now, excluding, locale="en", declared=None),
            baseline=excluding,
            full=True,
            run=now,
        ),
    )
    yield (
        "run_document of a reference with an exclusion",
        "run_document",
        run_document(excluding, Disclosure()),
    )

    # A diff refuses two suites, so its right side is `before`'s suite with
    # `now`'s scores and configuration.
    other = _run(
        created_at=LATER,
        score=0.2,
        threshold=0.5,
        temperature=0.7,
        judge_model="judge-1",
        config_hash=before.config_hash,
    )
    difference = diff(before, other)
    keys = (
        key_of(before.created_at, before.config_hash),
        key_of(other.created_at, other.config_hash),
    )
    for full in (False, True):
        yield (
            f"diff_json full={full}",
            "diff.full" if full else "diff",
            diff_json(
                difference,
                before,
                other,
                keys=keys,
                labels=("baseline", "latest"),
                sentence="Two runs.",
                full=full,
            ),
        )

    yield (
        "explain_json comparison",
        "explain",
        explain_json(
            # A declared case the run does not carry: the `absent` fact and
            # its `absent_cases`. (P-1915) Read off a run measured by the
            # target, since a re-judge, which these fixtures declare, names no
            # case absent. (ADR 0012 §3, as amended 2026-12-16)
            facts(
                dataclasses.replace(now, rejudged_from=None, rejudged_from_suite=None),
                comparison,
                declared=Declared(
                    subject=frozenset(
                        {*(case.case_id for case in now.results), "not-run"}
                    ),
                    watching=frozenset(),
                ),
            ),
            reading="comparison",
            exit_code=1,
            run=now,
            baseline=before,
        ),
    )
    yield (
        "explain_json run",
        "explain",
        explain_json(
            facts(now),
            reading="run",
            exit_code=0,
            run=now,
            # The series the run names: every call priced. (ADR 0073 §3)
            series=Series("v3", 3, 0.72, True, 0),
        ),
    )
    # A run whose calibration case left its band: the reading names it.
    lost = dataclasses.replace(
        now,
        results=tuple(
            dataclasses.replace(
                case,
                verdicts=tuple(
                    _verdict(
                        "llm_rubric",
                        0.95,
                        samples=(0.95, 0.95, 0.95),
                        judged=True,
                    )
                    for _ in case.verdicts
                ),
            )
            if case.calibration is not None
            # And a reviewed answer the judge contradicted: the reading names
            # it too. (ADR 0059 §1)
            else dataclasses.replace(
                case, reviewed=dataclasses.replace(case.reviewed, good=False)
            )
            if case.reviewed is not None
            else case
            for case in now.results
        ),
    )
    yield (
        "explain_json a band left",
        "explain",
        explain_json(
            facts(lost),
            reading="run",
            exit_code=1,
            run=lost,
            # Why it is 1, absent everywhere a caller passes none. (ADR 0012
            # §2, as amended 2026-12-17)
            exit_one_causes=("reviewed_failed_yes",),
        ),
    )
    # A run whose judged verdicts are not firm: one split and at its threshold,
    # one at its threshold with no samples, so `agreement` is reached as a
    # number and as null. (P-1685)
    unsure = dataclasses.replace(
        now,
        results=tuple(
            case
            if case.calibration is not None
            or case.reviewed is not None
            or not case.verdicts
            else dataclasses.replace(
                case,
                verdicts=(
                    _verdict(
                        "llm_rubric",
                        0.52,
                        samples=(0.52, 0.52, 0.52),
                        judged=True,
                        metadata={
                            "samples": 3,
                            "agreement": 0.67,
                            "errored_samples": 1,
                        },
                    ),
                    _verdict("llm_tone", 0.53, tolerance=0.0, judged=True),
                ),
            )
            for case in now.results
        ),
    )
    yield (
        "explain_json uncertain verdicts",
        "explain",
        explain_json(facts(unsure), reading="run", exit_code=0, run=unsure),
    )
    # A reviewed answer about the whole answer on which a composite passed
    # and its criterion failed: the agreement reading names it. (ADR 0067 §5)
    whole = dataclasses.replace(
        now,
        results=(
            CaseResult(
                "c6",
                (
                    _verdict("overall", 1.0, judged=True),
                    _verdict("accurate", 0.0, judged=True),
                ),
                reviewed=Reviewed(
                    check=None,
                    assertion_id=None,
                    good=False,
                    judged=("id-overall", "id-accurate"),
                    failing=("id-accurate",),
                ),
            ),
        ),
    )
    yield (
        "explain_json a composite against its criteria",
        "explain",
        explain_json(
            facts(
                whole,
                composites=(Composite("id-overall", ("id-accurate",)),),
            ),
            reading="run",
            exit_code=1,
            run=whole,
        ),
    )
    # A re-judge against the run it was made from: a check paired, one not
    # paired with a type on one side alone, and two changes, one toward the
    # person and one toward neither, so `toward` is reached as a boolean and
    # as null. (ADR 0067 §1 (d))
    rubrics = RubricComparison(
        source=keys[0],
        answers=2,
        paired=(PairedCheck("tone", "llm_rubric", "id-tone-1", "id-tone-2"),),
        unpaired=(UnpairedCheck("addressee", "type_not_recorded", None, "contains"),),
        changes=(
            VerdictChange("c1", "tone", False, "fail", "pass", True),
            VerdictChange("c2", "tone", False, "error", "pass", None),
        ),
        held_out_changes=1,
    )
    yield (
        "explain_json a re-judge against its source",
        "explain",
        explain_json(facts(now, rubrics=rubrics), reading="run", exit_code=0, run=now),
    )
    # Held-out answers named on request: one the judge disagreed with, one
    # unstable, so the agreement's lists reach their entries. (ADR 0067 §3,
    # §1 (e))
    held = dataclasses.replace(
        now,
        results=(
            CaseResult(
                "c7",
                (_verdict("tone", 1.0, judged=True),),
                reviewed=Reviewed(
                    check="tone", assertion_id="id-tone", good=False, held_out=True
                ),
            ),
            CaseResult(
                "c8",
                (_verdict("tone", 1.0, judged=True),),
                reviewed=Reviewed(
                    check="tone", assertion_id="id-tone", good=True, held_out=True
                ),
            ),
        ),
    )
    steady = Stability(
        runs_read=2,
        unstable=(Instability("c8", "tone", "id-tone", True, "runs"),),
    )
    yield (
        "explain_json held-out answers shown on request",
        "explain",
        explain_json(
            facts(held, stability=steady),
            reading="run",
            exit_code=1,
            run=held,
            show_held_out=True,
        ),
    )
    yield (
        "explain_json without its documents",
        "explain",
        explain_json(facts(now), reading="run", exit_code=0),
    )

    yield "log_json", "log", log_json(_log())

    ref = RunRef(tenant="acme", suite="qa", key=keys[1])
    plan = CallPlan(cases=4, samples=1, tenant="acme", reused=1)
    yield "run_json", "run", run_json(ref, plan, errored_checks=0)
    # A round on the reviewed answers says so beside the key of its source.
    yield (
        "run_document_json of a round on the reviewed answers",
        "run_document",
        run_document(dataclasses.replace(now, rejudged_only="reviewed"), Disclosure()),
    )
    # A run whose target declared nothing of its answers carries no key for it.
    yield (
        "run_document_json of a target that declares nothing",
        "run_document",
        run_document(dataclasses.replace(now, answers=None), Disclosure()),
    )
    # A re-judge of this suite's own run: the key that names another is absent.
    yield (
        "run_document_json re-judged from its own suite",
        "run_document",
        run_document(dataclasses.replace(now, rejudged_from_suite=None), Disclosure()),
    )
    yield (
        "run_json judged",
        "run",
        run_json(
            ref,
            plan,
            resumed=True,
            judge_reading="The judge ranged 0.0 to 1.0.",
            usage=now.usage,
            notes=("no_kind declares no KIND",),
            errored_checks=2,
            unpriced=("model 'm' ran in a geography with no rate",),
        ),
    )
    # The run passed in clear: each case's target time, from its recorded
    # answers, `null` for a case that recorded none.
    yield (
        "run_json with each case's time",
        "run",
        run_json(ref, plan, errored_checks=0, run=_timed()[0]),
    )
    yield (
        "run_json of a target that replays captured answers",
        "run",
        run_json(
            ref,
            plan,
            errored_checks=0,
            run=dataclasses.replace(_timed()[0], answers="captured"),
        ),
    )
    # Under projection the sentences are withheld one by one, and the key keeps
    # its shape: a list of strings. (ADR 0004 §8.0, item 2)
    yield (
        "run_json withheld",
        "run",
        run_json(
            ref,
            plan,
            errored_checks=0,
            unpriced=("model 'm' ran in a geography with no rate",),
            mint=lambda kind, text: "tok",
        ),
    )

    # A partial measurement: `partial` on what `run` wrote and on its row in
    # the listing. (ADR 0076 §2)
    chosen = Partial(
        cases=("a",), samples=10, suite_samples=3, suite_config_hash="f" * 16
    )
    yield (
        "run_json of a partial measurement",
        "run",
        run_json(ref, plan, errored_checks=0, partial=chosen),
    )
    # And one whose checks were a proposal's. (ADR 0081 §10)
    yield (
        "run_json of a proposal's checks measured",
        "run",
        run_json(
            ref,
            plan,
            errored_checks=0,
            partial=dataclasses.replace(
                chosen, proposal=ProposalMeasured("a" * 16, ("b" * 16,))
            ),
        ),
    )
    yield (
        "runs_json with a partial measurement",
        "runs",
        runs_json(
            [(keys[1], dataclasses.replace(now, partial=chosen))],
            tenant="acme",
            suite="qa",
            baseline_key=None,
            listing=Listing(runs=(ref,)),
        ),
    )

    yield (
        "runs_json",
        "runs",
        runs_json(
            [(keys[0], before), (keys[1], now)],
            tenant="acme",
            suite="qa",
            baseline_key=keys[0],
            listing=Listing(runs=(ref,), skipped={7: 1}, unreadable=("x.json",)),
            refused=1,
            baseline_unreadable=False,
        ),
    )

    yield "run_document", "run_document", run_document(now, Disclosure())
    # `get_run`'s: the optional key present, as a run resolved by name brings it.
    yield (
        "run_document resolved",
        "run_document",
        run_document(now, Disclosure(), note="ignored: 1 run(s) at schema 7"),
    )
    yield (
        "run_document disclosed",
        "run_document",
        run_document(
            dataclasses.replace(now, usage=None),
            Disclosure(
                score_metadata=frozenset({"judge_min"}),
                run_metadata=frozenset({"model"}),
                artifact_body=True,
            ),
        ),
    )

    # `record compare`: every filter given and two setups side by side, then
    # none, which is where `pair` and `setup_keys` are `null`.
    answer = ComparedAnswer(
        digest="9f8e7d6c", text="text", first_at=CREATED, last_at=LATER, times=2
    )
    compared = RecordComparison(
        tenant="acme",
        suite="qa",
        case="cap-0123456789abcdef",
        since=CREATED,
        setups=("a" * 64, "b" * 64),
        pair=("a" * 64, "b" * 64),
        setup_keys=(
            SetupKey("system", SetupValue("x", 1, False), SetupValue("y", 1, False)),
        ),
        same_keys=1,
        cases=(
            ComparedCase(
                id="cap-0123456789abcdef",
                vars={"q": "x"},
                kind="call",
                setups=(
                    ComparedSetup(
                        setup="a" * 64, answers=(answer,), calls=(2,), models=("m",)
                    ),
                    ComparedSetup(
                        setup="b" * 64,
                        answers=(
                            dataclasses.replace(answer, first_at=None, last_at=None),
                        ),
                    ),
                ),
            ),
        ),
        recordings=3,
        orphans=0,
        detached=0,
        interrupted=0,
        oversize=0,
        unreadable=0,
        undated=1,
    )
    yield "record_compare_json", "record_compare", record_compare_json(compared)
    yield (
        "record_compare_json unfiltered",
        "record_compare",
        record_compare_json(
            dataclasses.replace(
                compared, case=None, since=None, pair=None, setup_keys=None
            )
        ),
    )

    # `record status`: a tenant whose switch is valid, with a suite asked
    # about, and one with no switch file, where the values are `null`.
    recording = TenantRecorder(
        tenant="acme",
        switch_path=".digline/acme/recorder.toml",
        switch="valid",
        on=True,
        sample=0.5,
        redact="none",
        ceiling=1000,
        interval=2.0,
        declared=("sample",),
        refusal=None,
        production_refusal="production declares sample, redact and ceiling",
        recordings_path=".digline/acme/recordings",
        suites=(
            SuiteRecordings(
                suite="qa",
                calls=3,
                episodes=1,
                orphans=0,
                inside_episodes=1,
                interrupted=0,
                not_recorded={"sampled out": 2},
                noted={"usage not reported": 1},
                imported=True,
                since_last_import=1,
            ),
        ),
        unreadable=0,
        size=512,
        stopped_at_ceiling=False,
    )
    absent = dataclasses.replace(
        recording,
        tenant="globex",
        switch="absent",
        on=False,
        sample=None,
        redact=None,
        ceiling=None,
        interval=None,
        declared=(),
        production_refusal=None,
        suites=(SuiteRecordings(suite="qa", calls=1, episodes=0, orphans=1),),
    )
    yield (
        "recorder_status_json",
        "record_status",
        recorder_status_json([recording, absent]),
    )

    # The first verbs. `where` in a state that reads shapes and one that
    # reads a run; the listing of a suite with both forms in force; and the
    # facts of a proposal for a suite that exists and one that does not.
    episode = Shape(episode=True, kind="text", actors=("model",), finish="end_turn")
    yield (
        "where_json",
        "where",
        where_json(
            Where(
                "no_suite_yet",
                "acme",
                count=2,
                suite="qa",
                shapes=((episode, 2),),
                capture=False,
            ),
            suite_arg="suite.py",
            root=[],
        ),
    )
    yield (
        "where_json cases",
        "where",
        where_json(
            Where(
                "cases_changed",
                "acme",
                count=2,
                suite="qa",
                run_key="k",
                exit_code=0,
                added=("new",),
                removed=("old",),
            ),
            suite_arg="suite.py",
            root=[],
        ),
    )
    yield (
        "where_json run",
        "where",
        where_json(
            Where(
                "nothing_to_do",
                "acme",
                count=3,
                suite="qa",
                run_key="k",
                exit_code=0,
                last_import=CREATED,
                compared_exit_code=0,
                # A series whose sum is low, with a run that did not finish.
                # (ADR 0073 §3)
                series=Series("v3", 3, 0.72, None, 1),
            ),
            suite_arg=None,
            root=["--root", "x"],
        ),
    )
    # The suites with runs, where no suite was given and nothing was
    # recorded: one with a reference, one without. (#1063)
    yield (
        "where_json suites",
        "where",
        where_json(
            Where(
                "suites_ran",
                "acme",
                count=2,
                suites=(
                    SuiteState("qa", 3, "k", 0, True, 1),
                    SuiteState("triage", 1, "j", 0, False, None),
                ),
            ),
            suite_arg=None,
            root=[],
        ),
    )
    # A committed reference with no run under it, dated and undated. (#1175)
    for promoted_at in ("2026-12-01T09:00:00+00:00", None):
        yield (
            "where_json reference",
            "where",
            where_json(
                Where(
                    "reference_only",
                    "acme",
                    suite="triage",
                    reference=("k", promoted_at),
                ),
                suite_arg="suite.py",
                root=[],
            ),
        )
    # `where` once per root `digline.toml` declares. (ADR 0070 §2)
    yield (
        "where_roots_json",
        "where_roots",
        where_roots_json(
            "digline.toml",
            [
                (
                    "instances/a",
                    where_json(
                        Where("nothing_recorded", "acme"),
                        suite_arg=None,
                        root=["--root", "instances/a"],
                    ),
                ),
            ],
        ),
    )
    listed = Listed(
        tenant="acme",
        suite="qa",
        cases_file="captured.json",
        repository="private",
        check="llm_rubric",
        taken_from=None,
        setups={False: "a" * 64, True: None},
        samples=2,
        deterministic_output=False,
        groups=(
            ListedGroup(
                shape=episode,
                setup="a" * 64,
                answers=2,
                recordings=3,
                waiting=1,
                good=1,
                bad=0,
                refused={"already_in_the_file": 1},
            ),
        ),
        recordings=3,
        orphans=0,
        detached=0,
        interrupted=0,
        oversize=0,
        unreadable=0,
        examined_through=CREATED,
    )
    yield (
        "import_listing_json",
        "import_listing",
        import_listing_json(listed, review=["digline", "view", "--suite", "s.py"]),
    )
    proposal = Suggestion(
        tenant="acme",
        suite="qa",
        repository="private",
        form="suite.toml",
        proposal="suite.proposed.toml",
        written=False,
        setups={False: ("aaaaaaaa",), True: ("bbbbbbbb", "cccccccc")},
        judged="llm_rubric",
        judge_declared=False,
        plugins=("anthropic",),
        checks=(
            ProposedCheck(
                number=1, type="length", name="length", why="w", placeholders=1
            ),
        ),
        already=("is_json",),
        runs=1,
        unread=0,
        empty=1,
        placeholders=1,
        suite_file="suite.toml",
        adopted=(12,),
        noes=1,
        cases_file="captured.json",
        groups=(SuggestGroup(shape=episode, answers=2, recordings=3, waiting=1),),
        unassigned=2,
    )
    yield (
        "suggest_json",
        "suggest",
        suggest_json(proposal, command="digline suggest", with_model="m"),
    )
    yield (
        "suggest_json nothing",
        "suggest",
        suggest_json(
            Suggestion(
                tenant="acme",
                suite="qa",
                repository="private",
                form=None,
                proposal="suite.proposed.toml",
                written=False,
                nothing=True,
                recorder_on=True,
                recorded_suites=("other",),
            ),
            command="digline suggest",
            with_model="m",
        ),
    )

    # `promote --check`: one that would write, and one that would refuse
    # with the run unread, where the counts and the run's hash are `null`.
    would = PromotionCheck(
        tenant="acme",
        suite="qa",
        run="k",
        replacing="none",
        config_hash="h",
        run_config_hash="h",
        excluding=("old",),
        accepting_pins=("p.txt",),
        accepting_contradictions=("c",),
        cases=2,
        checks=1,
        refusal=None,
        # What the reference would not pass. (ADR 0072 §2)
        failing=NotPassing(cases=(("bad", ("agrees",)),), run_level=("accuracy",)),
    )
    yield ("promotion_check_json", "promote_check", promotion_check_json(would))
    yield (
        "promotion_check_json refused",
        "promote_check",
        promotion_check_json(
            dataclasses.replace(
                would,
                run_config_hash=None,
                cases=None,
                checks=None,
                refusal=("TenantMismatchError", "the run is another tenant's"),
                failing=None,
            )
        ),
    )

    # `digline reference`: a reference that holds, and a projection where one
    # condition does not. `not_asked` is never empty. (ADR 0086)
    held = ReferenceCheck(
        tenant="acme",
        suite="qa",
        reference="k",
        projected=False,
        asked=(
            ConditionAsked("config_hash", True, "the reference was promoted under h"),
            ConditionAsked("document", True, "none refuses it"),
        ),
        not_asked=(Unasked("cases_text", "a run document carries case ids"),),
    )
    yield ("reference_check_json", "reference", reference_check_json(held))
    yield (
        "reference_check_json projected",
        "reference",
        reference_check_json(
            dataclasses.replace(
                held,
                projected=True,
                asked=(ConditionAsked("config_hash", False, "run k was produced"),),
            )
        ),
    )

    # `run --check --json`: a plan with an estimate and a partial measurement,
    # and one with neither. (ADR 0087 §4)
    planned = RunCheck(
        tenant="acme",
        suite="qa",
        cases=2,
        samples=3,
        target_calls=6,
        reused=0,
        calibration_calls=0,
        reviewed_calls=0,
        judge_calls_at_least=False,
        sentence="tenant 'acme' · 2 cases × 3 samples = 6 calls to the target",
        partial=Partial(
            cases=("c1",), samples=3, suite_samples=3, suite_config_hash="h"
        ),
        max_cost=0.5,
        estimate=RunCheckEstimate(
            from_run="k", usd=0.06, every_cost_known=None, same_config=True
        ),
        no_estimate=None,
    )
    yield ("run_check_json", "run_check", run_check_json(planned))
    yield (
        "run_check_json no estimate",
        "run_check",
        run_check_json(
            dataclasses.replace(
                planned,
                partial=None,
                max_cost=None,
                estimate=None,
                no_estimate="this suite has no stored run to read one from",
            )
        ),
    )

    # A run that stopped before it was written: a ceiling with its figures,
    # and a refusal that left no journal. (ADR 0087 §5)
    yield (
        "run_stopped_json ceiling",
        "run_stopped",
        run_stopped_json(
            RunStopped(
                tenant="acme",
                suite="qa",
                run="k",
                reason="series_ceiling",
                journal="k",
                cases_journalled=1,
                spent_usd=0.03,
                ceiling_usd=0.02,
                series="s",
            )
        ),
    )
    yield (
        "run_stopped_json refused",
        "run_stopped",
        run_stopped_json(
            RunStopped(
                tenant="acme",
                suite="qa",
                run="k",
                reason="refused",
                journal=None,
                cases_journalled=None,
                refusal="RefusedError",
            )
        ),
    )


DOCUMENTS = list(documents())


@pytest.mark.parametrize(
    ("builder", "shape", "document"), DOCUMENTS, ids=[d[0] for d in DOCUMENTS]
)
def test_every_document_is_the_shape_the_table_names(
    builder: str, shape: str, document: dict[str, object]
) -> None:
    walk = Walk()
    walk.shape(document, shape, builder)
    assert not walk.errors, (
        "The document is not the shape `digline.wire.contract` names. An added "
        "key is an entry in `_ADDED`; a renamed or removed key, or a value of "
        "another type, is a bump of `OUTPUT_VERSION`.\n" + "\n".join(walk.errors)
    )


def test_every_shape_and_every_key_in_the_table_is_reached() -> None:
    """A pin no fixture reaches is a pin that can never fail. Each shape, and
    each key including the optional ones, has to be produced by a builder here
    at least once."""
    walk = Walk()
    for builder, shape, document in DOCUMENTS:
        walk.shape(document, shape, builder)
    unreached_shapes = sorted(set(_SHAPES) - walk.shapes)
    unreached_keys = sorted(
        f"{name}.{key}"
        for name, table in _SHAPES.items()
        if name in walk.shapes
        for key in table
        if (name, key) not in walk.reached
    )
    assert not unreached_shapes, unreached_shapes
    assert not unreached_keys, unreached_keys


def test_every_optional_key_is_left_absent_somewhere() -> None:
    """The other half of the test above. An optional key every fixture carries
    has a flag no fixture exercises: declared optional by mistake, it would
    pass here for ever, and a reader trusting the table would branch on an
    absence that never comes. Each optional key has to be left out by a builder
    here at least once. (#654)"""
    walk = Walk()
    for builder, shape, document in DOCUMENTS:
        walk.shape(document, shape, builder)
    never_absent = sorted(
        f"{name}.{key}"
        for name, table in _SHAPES.items()
        if name in walk.shapes
        for key, spec in table.items()
        if spec.optional and (name, key) not in walk.absent
    )
    assert not never_absent, never_absent


def test_the_base_has_not_moved_under_this_output_version() -> None:
    """`_BASE` is the shape every consumer of this `OUTPUT_VERSION` parses. It
    changes by a bump and by nothing else: an added key goes in `_ADDED`.

    **The digest a red suggests is the folded one**, `_SHAPES`' digest: what
    `_BASE` holds once `_ADDED` and `_ADDED_WORDS` are folded into it, which is
    what the rule beside `_BASE` asks of a bump (#669). Until 2026-10-29 the
    red suggested `_BASE`'s own digest as it stood, the pin of a bump that did
    not fold. Both pins pass here, so this test does not choose between them:
    `test_a_bump_since_the_last_release_leaves_added_empty` does, and refuses
    the unfolded one."""
    version, pinned = _BASE_DIGEST
    found = _digest(_BASE)
    folded = _digest(_SHAPES)
    fold = (
        "fold `_ADDED` into `_BASE` and `_ADDED_WORDS` into its vocabulary, "
        "empty both (the rule beside `_BASE`, #669), and pin"
    )
    assert version == OUTPUT_VERSION, (
        f"`_BASE_DIGEST` belongs to OUTPUT_VERSION {version}, and it is "
        f"{OUTPUT_VERSION}. After a bump, {fold} ({OUTPUT_VERSION}, {folded!r}): "
        "the digest of the folded base."
    )
    assert found == pinned, (
        "`_BASE` moved under the same `OUTPUT_VERSION`. If a key was added, "
        "take it out of `_BASE` and put it in `_ADDED`. If a key was renamed or "
        "removed, or a value may now take another type, a consumer parsing the "
        f"old shape breaks: bump `OUTPUT_VERSION` to {OUTPUT_VERSION + 1}, unless "
        "this tree is that bump, record why in `contract.py`, "
        f"{fold} the new version beside {folded!r}: the digest of the folded "
        "base.\n" + "\n".join(_lines(_SHAPES))
    )


ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "contract_diff", ROOT / "tools" / "contract_diff.py"
)
assert _spec is not None and _spec.loader is not None
contract_diff = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = contract_diff
_spec.loader.exec_module(contract_diff)


def _output_version_at(tag: str) -> int | None:
    """The `OUTPUT_VERSION` `tag`'s contract declares, or `None` where the tag
    has no `contract.py` to say it."""
    shown = subprocess.run(  # noqa: S603
        ["git", "-C", str(ROOT), "show", f"{tag}:src/digline/wire/contract.py"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    found = re.search(r"^OUTPUT_VERSION = (\d+)$", shown.stdout, re.MULTILINE)
    return int(found.group(1)) if shown.returncode == 0 and found else None


def _release_tags() -> list[str]:
    """This repository's core release tags, `v0.*` and `v1.*`, newest first;
    a skip, or a failure in the `readers` job, where the checkout has none.

    It was `v0.*`, the pattern the `readers` job's fetch had until 1.0.1, and
    it could not see `v1.0.0`: the newest release it read was 0.35.0, under
    `OUTPUT_VERSION = 4`, so under 5, which 1.0.0 shipped, every key added in
    `_ADDED` read as a bump that did not fold. A plugin's tag begins with its
    package's name and is not matched."""
    listed = subprocess.run(  # noqa: S603
        ["git", "-C", str(ROOT), "tag", "-l", "v[0-9]*", "--sort=-v:refname"],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    if not listed:
        tags_absent(["v0.1.0"])
    return listed


def test_a_bump_since_the_last_release_leaves_added_empty() -> None:
    """The fold, read where it can be read without a tag holding the keys.
    Where this tree's `OUTPUT_VERSION` differs from the one the last release
    declares, this tree is a bump that release did not ship, and a bump folds
    `_ADDED` and `_ADDED_WORDS` into `_BASE` and empties them (#669). So both
    are empty, or the bump did not fold.

    This is the check that sees `run.unpriced`, which no tag holds: left in
    `_ADDED` at the bump to 5, with `_BASE` pinned at `d83e9d77…`, this test is
    red and the one below is green.

    **What it costs**, stated here: from a bump until the release that writes
    it, a key added under the new version cannot go in `_ADDED`, because this
    test cannot tell it from a key the bump forgot. Such a key ships first in
    that release, as `_BASE` does, so it goes in `_BASE` and the pin moves with
    it, under a version no release has written yet."""
    tag = _release_tags()[0]
    released = _output_version_at(tag)
    assert released is not None, f"{tag} declares no OUTPUT_VERSION"
    if released == OUTPUT_VERSION:
        return
    assert not _ADDED and not _ADDED_WORDS, (
        f"{tag} declares OUTPUT_VERSION {released} and this tree {OUTPUT_VERSION}, "
        "so this tree is a bump no release has written yet, and these are in "
        f"`_ADDED` or `_ADDED_WORDS`: {[f'{e.shape}.{e.key}' for e in _ADDED]} "
        f"{[f'{w.shape}.{w.key}: {w.word}' for w in _ADDED_WORDS]}. This test "
        "cannot tell two causes apart, so read which one is yours. (1) The bump "
        "did not fold: they were added under the old version. Fold them into "
        "`_BASE`, empty both, and pin the digest "
        "`test_the_base_has_not_moved_under_this_output_version` suggests. "
        "(2) You added them under the new version, before its first release. "
        "They ship first in that release, as `_BASE` does, so they go in "
        "`_BASE`, not in `_ADDED`: write them there with the comment an "
        "`_ADDED` entry would carry, and pin the new digest beside the same "
        "version, which no release has written. Either way `_ADDED` and "
        "`_ADDED_WORDS` stay empty until that release is tagged."
    )


def _last_release_under_an_older_version() -> str:
    """The newest release tag whose contract declares an `OUTPUT_VERSION` below
    this tree's: the last release a key added under this version cannot be in.
    """
    for tag in _release_tags():
        version = _output_version_at(tag)
        if version is not None and version < OUTPUT_VERSION:
            return tag
    raise AssertionError(f"no tag declares an OUTPUT_VERSION below {OUTPUT_VERSION}")


def test_no_added_key_was_shown_by_a_release_under_an_older_version() -> None:
    """The case the test above does not cover: after the release that wrote
    this `OUTPUT_VERSION`, `_ADDED` holds keys again. A key in `_ADDED` was added under
    this `OUTPUT_VERSION`, so no release written under an older one shows it:
    where one does, the bump left it in `_ADDED` instead of folding it into
    `_BASE`. The same for a word in `_ADDED_WORDS` and the vocabulary its map
    had. The release is read as `tools/contract_diff.py` reads one, by the
    contract `_lines(_SHAPES)` derives at its tag.

    **What it does not see**, stated here: a key added under the old version
    after its last release and before the bump. No tag holds it, so a bump that
    left it in `_ADDED` is green here. `run.unpriced` is one, added under 4
    after 0.35.0 and folded at the bump to 5; left in `_ADDED`, `_BASE` would
    digest to `d83e9d77…` and this test would pass. The test above is the one
    that refuses it."""
    tag = _last_release_under_an_older_version()
    shown = {
        line.split(": ", 1)[0].rstrip("?"): line.split(": ", 1)[1]
        for line in contract_diff.contract_at(tag, ROOT)
    }
    keys = [
        f"{entry.shape}.{entry.key}"
        for entry in _ADDED
        if f"{entry.shape}.{entry.key}" in shown
    ]
    words = [
        f"{word.shape}.{word.key}: {word.word}"
        for word in _ADDED_WORDS
        if any(
            word.word in vocabulary.split("|")
            for vocabulary in re.findall(
                r"map<([^>]*)>", shown.get(f"{word.shape}.{word.key}", "")
            )
        )
    ]
    assert not keys and not words, (
        f"{tag}, written under an older OUTPUT_VERSION, already shows "
        f"{keys + words}: the bump left them in `_ADDED` or `_ADDED_WORDS` "
        "instead of folding them into `_BASE`."
    )


def test_an_added_key_is_new_and_named_once() -> None:
    """An `_ADDED` entry over a key `_BASE` already has would be a change
    wearing an addition's name, which is the one thing the split exists to
    tell apart."""
    seen: set[tuple[str, str]] = set()
    for entry in _ADDED:
        where = (entry.shape, entry.key)
        assert entry.key not in _BASE.get(entry.shape, {}), where
        assert where not in seen, where
        assert entry.ref, where
        seen.add(where)


def _vocabulary(
    shapes: Mapping[str, Mapping[str, _Key]], shape: str, key: str
) -> frozenset[str]:
    (found,) = [t for t in shapes[shape][key].types if isinstance(t, _Map)]
    assert found.keys is not None, f"{shape}.{key} has an open vocabulary"
    return found.keys


def test_an_added_word_is_new_and_named_once() -> None:
    """`_ADDED_WORDS`' counterpart of the test above. A word `_BASE` already
    had would be a change wearing an addition's name. A word the derived table
    lacks would be an entry that added nothing. (#402)

    **With the table empty this passes by construction, and that is right.** A
    bump folds every added word back into `_BASE` (#669), so after each bump
    the table is empty until the first word is added under the new version. A
    guard that the table is not empty would fail after every bump, and nothing
    would be wrong.

    `test_every_acceptance_flag_has_its_rule_in_both_files` in
    `test_agents.py` looks like the opposite and is not. There the list is read
    off the command line, which always declares at least `--accepting-pin`, so
    an empty list means the reader is broken, and that test refuses one. Here
    an empty list is a state the procedure produces on purpose."""
    seen: set[tuple[str, str, str]] = set()
    for entry in _ADDED_WORDS:
        where = (entry.shape, entry.key, entry.word)
        assert entry.word not in _vocabulary(_BASE, entry.shape, entry.key), where
        assert entry.word in _vocabulary(_SHAPES, entry.shape, entry.key), where
        assert where not in seen, where
        assert entry.ref, where
        seen.add(where)


def test_an_added_word_is_a_word_its_owner_has() -> None:
    """`_BASE` reads the vocabulary from the module that owns it, minus the
    added words, and `_derive` puts them back. So the derived vocabulary is the
    owner's, exactly. An entry naming a word the owner never had would put it
    on the wire's table and in no document."""
    assert _vocabulary(_SHAPES, "log", "spread_absence") == frozenset(SPREAD_ABSENCES)


def test_no_value_may_be_two_kinds_of_object() -> None:
    """The walk picks the one alternative a value's JSON type fits. Two object
    alternatives in one set, or two list ones, would have it pick by order, and
    a document of the wrong one would be checked against the right one."""
    for line, spec in _all_specs():
        objects = [t for t in spec.types if isinstance(t, _Obj | _Map | _OneOf)]
        arrays = [t for t in spec.types if isinstance(t, _Arr)]
        assert len(objects) <= 1 and len(arrays) <= 1, line


def _all_specs() -> Iterator[tuple[str, _Key]]:
    for name, table in _SHAPES.items():
        for key, spec in table.items():
            yield f"{name}.{key}", spec


# --------------------------------------------------------------------------- #
# The walk can fail: one document, three edits a consumer would see
# --------------------------------------------------------------------------- #


def _errors(document: dict[str, object], shape: str) -> list[str]:
    walk = Walk()
    walk.shape(document, shape, "doc")
    return walk.errors


def _runs() -> dict[str, Any]:
    [(_, shape, document)] = [d for d in DOCUMENTS if d[0] == "runs_json"]
    assert not _errors(document, shape)
    return dict(document)


def test_a_key_added_without_an_entry_fails() -> None:
    document = _runs()
    document["zz_added"] = 0
    assert _errors(document, "runs") == ["doc.zz_added: a key <runs> does not name"]


def test_a_renamed_key_fails_twice() -> None:
    document = _runs()
    document["refused_runs"] = document.pop("refused")
    assert _errors(document, "runs") == [
        "doc.refused_runs: a key <runs> does not name",
        "doc.refused: a key <runs> requires",
    ]


def test_a_boolean_where_an_integer_was_fails() -> None:
    """`False == 0` in Python, so an assertion written `== 0` passes this
    change. The walk does not."""
    document = _runs()
    document["refused"] = False
    [error] = _errors(document, "runs")
    assert error.startswith("doc.refused: a boolean")


def test_an_integer_where_a_boolean_was_fails() -> None:
    document = _runs()
    document["baseline_unreadable"] = 0
    [error] = _errors(document, "runs")
    assert error.startswith("doc.baseline_unreadable: a integer")


def test_a_nested_key_fails_where_it_is() -> None:
    document = _runs()
    rows = [dict(row) for row in document["rows"]]
    rows[0]["aggregate"] = [dict(rows[0]["aggregate"][0], status=1)]
    document["rows"] = rows
    [error] = _errors(document, "runs")
    assert error.startswith("doc.rows[0].aggregate[0].status: a integer")
