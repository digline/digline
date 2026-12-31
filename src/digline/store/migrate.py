"""Bringing stored documents up to the current schema.

A software house keeps years of history for a dozen customers. If a release
that adds a field costs them their baselines, the release does not happen — so
the schema bump has to come with the way through it.

**Only additive bumps migrate.** A version that added a field with an obvious
empty value — `aggregate` became `[]`, `suspended` became `false` — can be
upgraded without inventing anything. A version that added a field with no
answer in the old document cannot: there is no `tenant` to derive for a file
written before perimeters existed, and no `environment` for one written before
staging and production were told apart. Guessing there would place a run in a
perimeter it may not belong to, which is the one mistake this project exists to
prevent. Those refuse, and the message names the missing field.

**Rewriting happens last.** Each document is upgraded in memory, then parsed
with the *current* reader, and only a document that parses is written back. A
migration that wrote first and validated afterwards would turn one unreadable
file into one corrupted file.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from digline.core.refused import Written
from digline.core.run import (
    SCHEMA_VERSION,
    DocumentRefusedError,
    declared_version,
    run_from_dict,
    run_to_json,
)
from digline.store.file_store import FileResultStore, write_atomic

__all__ = [
    "Adds",
    "MigrationReport",
    "NonAdditiveError",
    "Removes",
    "Renames",
    "SchemaPath",
    "Step",
    "Transforms",
    "WritesNothing",
    "document_version",
    "migrate_file",
    "migrate_paths",
    "migrate_suite",
    "upgrade_document",
]


class NonAdditiveError(Exception):
    """Raised when a document cannot be upgraded without inventing a value."""


@dataclass(frozen=True, slots=True)
class SchemaPath:
    """A position in the stored document, never a name (ADR 0055 §1).

    Written as keys separated by `.`, with `[]` after a key for every element
    of the list it holds and `*` for every value of a map:
    `results[].responses[].withheld` is one position, and `target_config.withheld`
    is another, spelt with the same last key.
    """

    segments: tuple[str, ...]

    @classmethod
    def of(cls, text: str) -> SchemaPath:
        segments: list[str] = []
        for part in text.split("."):
            # `results[]` is the key `results` and then every element under it.
            key, brackets, rest = part.partition("[]")
            if not key or rest:
                raise ValueError(f"{text!r} is not a path in the schema")
            segments.append(key)
            if brackets:
                segments.append("[]")
        return cls(tuple(segments))

    def __str__(self) -> str:
        return ".".join(self.segments).replace(".[]", "[]")


def _paths(*texts: str) -> tuple[SchemaPath, ...]:
    return tuple(SchemaPath.of(text) for text in texts)


@dataclass(frozen=True, slots=True)
class WritesNothing:
    """The document comes out identical but for `schema_version`."""


@dataclass(frozen=True, slots=True)
class Adds:
    """Writes at `writes` and nowhere else; nothing already there changes."""

    writes: tuple[SchemaPath, ...]


@dataclass(frozen=True, slots=True)
class Renames:
    """Each pair is the old position and the new one, as paths. The value is
    carried unchanged, an absent key stays absent, and a document with both
    names is refused (ADR 0055).

    Paths and nothing else: no condition beside them, so the gate reads what a
    step renames from the declaration and never has to trust a function.

    **A verdict's metadata is never renamed.** At
    `results[].verdicts[].metadata.*.withheld` the key may be digline's mark,
    the `{"withheld": true}` a projection writes in place of a foreign value, or
    a field a third-party assertion wrote as its own value, and the path alone
    does not tell them apart. Renaming there would sometimes rename somebody
    else's data, so a pair whose old path is under a verdict's `metadata` is
    refused by the gate.
    """

    pairs: tuple[tuple[SchemaPath, SchemaPath], ...]


@dataclass(frozen=True, slots=True)
class Transforms:
    """Reads `reads` at every position of `domain`, writes `writes`, which is
    one of them, and removes the rest. An input absent inside the domain, or
    inputs that do not determine the new value, are refused with one of
    `refusals`; outside the domain nothing is touched (ADR 0056)."""

    domain: SchemaPath
    reads: tuple[SchemaPath, ...]
    writes: SchemaPath
    removes: tuple[SchemaPath, ...]
    refusals: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Removes:
    """Removes the key at `path` wherever it holds exactly `value`, and touches
    nothing else: a key holding any other number is kept as written, and a
    position where the key is absent, or holds something that is not a number,
    is refused with one of `refusals` (ADR 0080 §5).

    **A removal is not a transformation**, by Alessandro Prandini's ruling of
    2026-12-09 (P-1830; ADR 0056 §6, noted that day). A transformation writes a
    value of a new shape at every position of its domain, and its gate holds
    it to that; a removal writes nothing where it takes away. Loosening the
    transformation's gate for this case would loosen it for every
    transformation, so the removal is a nature of its own, with a gate of its
    own in `tests/test_migration_steps.py`.
    """

    path: SchemaPath
    value: float
    refusals: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Step:
    """One entry of `_STEPS`: what it does, and what it declares it does."""

    apply: Callable[[dict[str, Any]], dict[str, Any]]
    nature: WritesNothing | Adds | Renames | Transforms | Removes


def _add_suspended(raw: dict[str, Any]) -> dict[str, Any]:
    """4 -> 5. Every case predates the idea of being set aside, so none was."""
    results = cast(list[dict[str, Any]], raw.get("results") or [])
    for case in results:
        case.setdefault("suspended", False)
    raw["results"] = results
    return raw


def _add_aggregate(raw: dict[str, Any]) -> dict[str, Any]:
    """5 -> 6. A run written before aggregates existed declared none."""
    raw.setdefault("aggregate", [])
    return raw


def _add_artifacts(raw: dict[str, Any]) -> dict[str, Any]:
    """6 -> 7. A run written before artifacts existed declared none.

    `{}` is not a guess: a suite that never named a file under examination had
    none, which is exactly what an empty map says. Nothing is reconstructed —
    the prompt of a run from last month is not recoverable and must not be
    invented.
    """
    raw.setdefault("artifacts", {})
    return raw


def _add_configs(raw: dict[str, Any]) -> dict[str, Any]:
    """7 -> 8. A run written before ADR 0005 recorded no configuration.

    `{}` is not a guess: nobody asked the target what it was configured to do,
    so nothing is known — and `compare()` reads that as `unknown` for every
    field rather than as a change. Which is what keeps a baseline promoted last
    month from needing to be promoted again.

    The model that answered is **not** reconstructed from anywhere. It is not in
    the document, and putting a plausible one there would be the invention this
    module exists to refuse.
    """
    raw.setdefault("target_config", {})
    raw.setdefault("judge_config", {})
    return raw


def _add_sample_interval(raw: dict[str, Any]) -> dict[str, Any]:
    """8 -> 9. A sampled verdict already carries its raw scores; read them.

    This is the step that decides whether the noise floor works on the day of
    the release or only after everybody re-promotes. `metadata["scores"]` has
    been written by `combine_samples` since sampling existed, so `samples`,
    `sample_min` and `sample_max` are **derived from a list that is already in
    the document** — reading what is there is not the guessing this module
    refuses.

    A verdict with no `scores` is an unsampled one and gains nothing: at one
    sample there is no interval, and inventing `[score, score]` would hand a
    check a noise floor of zero width dressed as a measurement.

    The aggregates gain nothing either, and that absence is honest. A
    `RunAssertion` has no samples of its own in an old document — ADR 0006 §7
    computes its interval from the per-case samples, which needs the labels and
    the suite, neither of which is in a run file. So a migrated baseline sizes
    the noise of its cases and reports the noise of its aggregates as not known,
    which is the third branch of §5 and is what it says.
    """
    verdicts: list[dict[str, Any]] = []
    for case in cast(list[dict[str, Any]], raw.get("results") or []):
        verdicts.extend(cast(list[dict[str, Any]], case.get("verdicts") or []))
    verdicts.extend(cast(list[dict[str, Any]], raw.get("aggregate") or []))

    for verdict in verdicts:
        metadata = cast(dict[str, Any], verdict.get("metadata") or {})
        scores = metadata.get("scores")
        if not isinstance(scores, list) or not scores:
            continue
        values = [float(value) for value in cast(list[Any], scores)]
        verdict["samples"] = values
        verdict["sample_min"] = min(values)
        verdict["sample_max"] = max(values)
    return raw


def _add_schema_ten(raw: dict[str, Any]) -> dict[str, Any]:
    """9 -> 10. Three passengers, three absences the old document justifies.

    Named for the version rather than for a field, because it is the first bump
    no single field can name (ADR 0014 §2). And it is the first step that
    **writes nothing**, which is not laziness but the shape of the three
    defaults:

    `digline_version` is left absent, and absent is the only honest value: a
    document rewritten by this release was not *produced* by it, and stamping it
    would be the invention `_add_configs` already refuses about the model that
    answered — a plausible fact nothing established.

    `responses` is left absent because a run from last month recorded no answers
    and none are recoverable. `canary` is left absent because the document omits
    it when false, and a case written before the idea existed was not one.

    So every key this version would add means exactly what its absence already
    means, and adding them would churn every committed baseline in the world to
    say nothing. The step exists to be *present* — a version with no entry in
    `_STEPS` is one whose bump was not additive, and that statement about 9 would
    be false.
    """
    return raw


def _add_schema_eleven(raw: dict[str, Any]) -> dict[str, Any]:
    """10 -> 11. Two passengers, two absences the old document already justifies.

    The second step that **writes nothing**, and for the same reason the first
    one did (ADR 0014 §2): every key it could add would mean exactly what its
    absence already means.

    `tool_calls` is left absent because a run recorded before this field kept no
    trajectory and none is recoverable — the same sentence `responses` earned at
    the previous bump. Writing `[]` would say *the target reported no calls*,
    which is a measurement nobody made.

    `resumed_at` is left absent because a run that predates the field was not
    resumed as far as any document can say, and the one thing a migration must
    not do is put a plausible time on a leg nobody recorded.

    The step still has to **exist**: a version with no entry in `_STEPS` is one
    whose bump was not additive, and that statement about 10 would be false.
    """
    return raw


def _add_schema_twelve(raw: dict[str, Any]) -> dict[str, Any]:
    """11 -> 12. Two passengers so far, and absences the old document justifies.

    `calibration` is left absent because a case written before the idea existed
    was not a calibration case, which is exactly what the absence says — the
    sentence `canary` earned at 10. Nothing is derived from a check's name or a
    score's position: that would be the guess ADR 0014 §2 refuses. (ADR 0024 §9)

    `judge_samples` is left absent for the same kind of reason: a run written
    before it did not ask any judge more than once per answer, which is what
    the absence says.

    The step writes nothing and still has to **exist**, for the reason the two
    before it give.
    """
    return raw


def _add_schema_thirteen(raw: dict[str, Any]) -> dict[str, Any]:
    """12 -> 13. Two passengers, and the step writes nothing for either.

    `tool_absence` is left absent on every recorded call, because a schema-12
    writer could not omit `tool` — `RecordedToolCall` refused a call without a
    name — so every call in such a document is named, which is what the absence
    says. (ADR 0018 §1, amended 2026-09-17)

    **What this step cannot reach, and does not try to.** A schema-12 document
    may hold `"tool": "None"` that was really a call nobody named: digline-
    anthropic 0.5.0 or earlier behind an endpoint that omitted the name, or a
    plain-function target that reported `"tool": None`. It cannot be told apart
    from a tool really named `None`, so rewriting it would be a guess and
    refusing the document would refuse a legitimate name. It is left as written.

    `sample_means` is left absent too, and here the absence does **not** mean
    what it means in a document written at 13. Every 0.14.x run of a `Repeated`
    check in a sampled suite stored means of judgements unstamped, and nothing in
    the document can tell them apart: the metadata keys are identical, `Run` does
    not record the suite's `samples`, and a `Repeated`'s identity is a hash. So
    absent means *not stamped*, never *these are judgements*, and the shape
    reading carries that difference by pairing a reference verdict with the
    run's by identity. Writing the stamp would be a guess, and refusing every
    schema-12 document would cost most of them a fact they do not involve.
    (ADR 0024 §6.5)

    The step still has to **exist**, for the reason the steps before it give.
    """
    return raw


def _add_schema_fourteen(raw: dict[str, Any]) -> dict[str, Any]:
    """13 -> 14. One passenger, and the only honest value for it is absence.

    `usage` is left absent on the run and on every recorded response, and here
    the absence is not a default that happens to be right — it is the only
    thing that is true. A run measured before this field **consumed tokens**:
    somebody paid for them, and nothing in the document says how many. Writing
    `0` would state that a paid run consumed nothing, which is an invention in
    the good-news direction; deriving a count from `cost_usd` would be worse,
    since it would need the price list that priced it and would put four
    fabricated numbers where one real one exists.

    So absent means **not recorded**, the way `digline_version = ""` does, and
    never *nothing was consumed*. In a document written at 14 the distinction is
    visible in the document itself: a run that recorded its bill and counted
    nothing writes `counted: 0`, which is a measurement; a migrated run writes
    no `usage` key at all. (ADR 0025 §7)

    The step writes nothing and still has to **exist**, for the reason every
    step since 9 gives: a version with no entry in `_STEPS` is one whose bump
    was not additive, and that statement about 13 would be false.
    """
    return raw


def _add_schema_fifteen(raw: dict[str, Any]) -> dict[str, Any]:
    """14 -> 15. One passenger, and absence is the only honest value again.

    `thinking_tokens` is left absent on every recorded response and in every
    total, and absent means exactly what it means in a document written at 15:
    **not reported**. A call measured before this release may well have spent
    output tokens thinking — the provider reported the split or did not, and
    nothing in the stored document says which. Writing `0` would state that a
    reasoning model did none, which is the invention ADR 0014 §1's second
    condition refuses; deriving one from `output_tokens` would be worse, since
    it would put a fabricated breakdown beside a real total.

    So the step writes nothing and still has to **exist**, for the reason every
    step since 9 gives: a version with no entry in `_STEPS` is one whose bump
    was not additive, and that statement about 14 would be false. (ADR 0026 §6)
    """
    return raw


def _add_schema_sixteen(raw: dict[str, Any]) -> dict[str, Any]:
    """15 -> 16. One passenger, and absence is the only honest value once more.

    `Run.pinned` names the declared files that must not drift. A run written
    before schema 16 pinned nothing — the idea did not exist — and an absent key
    is already read as exactly that, the way `canary` is written only when true.

    Inventing here would be worse than usual, because the field is a **control**.
    Deriving a pin from the artifacts a run happens to have recorded would turn
    every prompt anybody ever declared into a file that must not change, and the
    first comparison after the migration would go red on the experiment the
    prompt was declared for. So the step writes nothing, and still has to exist,
    for the reason every step since 9 gives. (ADR 0029 §3, and ADR 0014 §1's
    second condition)
    """
    return raw


def _add_schema_seventeen(raw: dict[str, Any]) -> dict[str, Any]:
    """16 -> 17. One passenger, and the first step since 9 that writes a value.

    `CaseResult.calibration.assertion_id` binds a band to its verdict. Until
    16 the band was bound by `score.name`, which a third-party assertion may set
    to something other than its declared name — and then the band matched no
    verdict and `scale_lost` read it as a band that held.

    **Derived from structure, never from the name.** A calibration case is
    asked exactly one check (ADR 0024 §4.3), so every verdict the driver
    recorded on it carries that check's identity — except a surplus the
    reconcile pass marked, which keeps its own (ADR 0027 §3). So: one identity
    among the case's verdicts is the answer; with more than one, the verdicts
    whose name is the band's decide, and only if they agree. Anything else — no
    verdict at all, or no agreement — is a document the driver did not write,
    and it is refused by name rather than bound to a guess.

    **This can change what a stored run reads as.** A band that bound nothing
    under 16 read as held; bound now, its score is read, and a run that exited
    0 can read as exit 2. The migration does not change what happened: it
    corrects what the document said about it. (ADR 0024 §4.7, amended
    2026-09-26)
    """
    for case in cast(list[dict[str, Any]], raw.get("results") or []):
        band = case.get("calibration")
        if not isinstance(band, dict):
            continue
        band = cast(dict[str, Any], band)
        verdicts = cast(list[dict[str, Any]], case.get("verdicts") or [])
        identities = {str(v.get("assertion_id")) for v in verdicts}
        if len(identities) > 1:
            identities = {
                str(v.get("assertion_id"))
                for v in verdicts
                if v.get("assertion") == band.get("check")
            }
        if len(identities) != 1:
            raise NonAdditiveError(
                f"case {case.get('case_id')!r} carries the calibration band of "
                f"{band.get('check')!r}, and its verdicts do not say which check "
                "that is. Schema 17 binds a band by identity, and a calibration "
                "case written by digline names exactly one; this one holds "
                f"{len(verdicts)} verdict(s) that do not, so the document was not "
                "written as it stands, and binding it to a guess would state a "
                "verdict nobody measured"
            )
        band["assertion_id"] = identities.pop()
    return raw


def _add_schema_eighteen(raw: dict[str, Any]) -> dict[str, Any]:
    """17 -> 18. One passenger: `projected`, beside `redacted`.

    Every document written before 18 is not a projection, because nothing
    before 18 could write one. So the value is `false`, and it is derived from
    the version alone. (ADR 0034 §8)
    """
    raw["projected"] = False
    return raw


def _add_schema_nineteen(raw: dict[str, Any]) -> dict[str, Any]:
    """18 -> 19. One passenger: `modules_unchecked`, and the step writes
    nothing. A document before 19 recorded nothing about which modules were
    read from source, and the absent key is how *not recorded* is written. A
    `[]` here would say every module was read, which nobody measured.
    (ADR 0052, the field on the run)
    """
    return raw


def _add_schema_twenty(raw: dict[str, Any]) -> dict[str, Any]:
    """19 -> 20. One passenger: `floor_standard_errors` on a verdict, and the
    step writes nothing. A document before 20 could not have declared a width,
    and the absent key is how *declared none* is written. Inventing one would
    hand a check a floor nobody chose. (ADR 0050)
    """
    return raw


def _add_schema_twenty_one(raw: dict[str, Any]) -> dict[str, Any]:
    """20 -> 21. Three passengers, and the step writes nothing for any of them.

    - `every_call_seen` on each line of the bill: a document before 21
      recorded no completeness of its calls. Absent is how not recorded is
      written: `true` would claim every call was seen, which nothing
      established, and `false` would claim one was missed, which nothing
      established either. (#563)
    - `every_cost_known` on each line of the bill: a document before 21 could
      not say whether its spend covered every call it saw, and a reply digline
      could not price either errored its case or counted as zero. Absent is
      not recorded, for the same reason. (#563)
    - `error_kind` on a case: a document before 21 says where an errored case
      failed and not of what kind. Reading the kind back out of its reason
      would be the guess ADR 0014 §1's second condition refuses, so absent is
      not recorded. (#425)
    """
    return raw


def _add_schema_twenty_two(raw: dict[str, Any]) -> dict[str, Any]:
    """21 -> 22. Two passengers, and the step writes nothing for either: the
    provenance a projection reads (ADR 0034 §17).

    - `origin` on a verdict: a document before 22 does not say who wrote a
      verdict's metadata. Absent is *not recorded*, and a projection reads it
      as not digline's: `builtin` would let a suite's keys cross in clear on a
      guess. (#711)
    - `named` on a configuration: a document before 22 does not say which of
      its keys are digline's words. Absent is *not recorded*, and a projection
      tokenises every key, which is what every projection did before. (#323)
    """
    return raw


def _add_schema_twenty_three(raw: dict[str, Any]) -> dict[str, Any]:
    """22 -> 23. Four passengers, and the step writes nothing for any of them:
    on a recorded response, what `ToolsCalled` reads live (ADR 0057) and the
    steps the checks on a trajectory read live (ADR 0060 §5); on a case, what a
    person said of a reviewed answer (ADR 0059 §1).

    - `finish` on a recorded response: a document before 23 does not say why a
      reply ended. Absent is *not recorded*, and the replay hands no `finish`
      back, which is what every replay did before.
    - `tools` on a recorded response: a document before 23 does not keep the
      names the target reported. Absent is *not recorded*, and the replay
      derives the names from `tool_calls`, which is what every replay did
      before. Writing them from `tool_calls` here would claim the target
      reported two lists that agreed, which nobody measured.
    - `steps` on a recorded response: a document before 23 holds no steps.
      Absent is *not recorded*, never `[]`, and a check that counts steps
      cannot be re-judged from it. Building steps from `tool_calls` here
      would invent the model's turns, which `tool_calls` does not record.
    - `reviewed` on a case: a document before 23 holds no reviewed answer,
      because no digline before 23 ran one, so every case it holds is of
      another kind, which is what absent says. Nothing is written.
    """
    return raw


def _add_schema_twenty_four(raw: dict[str, Any]) -> dict[str, Any]:
    """23 -> 24. One passenger, and the step writes nothing for it: the cases
    a person left out of a reference at its promotion (ADR 0065 §1).

    - `excluded_at_promotion` on a reference: no digline before 24 could leave
      a case out of one, so every reference it wrote holds every case its run
      carried, which is what absent says. Nothing is written.
    """
    return raw


def _add_schema_twenty_five(raw: dict[str, Any]) -> dict[str, Any]:
    """24 -> 25. One passenger, and the step writes nothing for it: a reviewed
    answer's record in its new shape (ADR 0067 §1, §2, §4).

    It **invents nothing**. A record before 25 carries `check`,
    `assertion_id` and `good`, and nothing else, because no digline before 25
    could write anything else: it is an answer about its check, given a verdict
    by the person, which was blind because nothing showed her the judge's, never
    revised and held in. Absent `revised`, `held_out`, `judged` and `failing`
    say exactly that. A reference before 25 accepted no contradiction, because
    none could be. Nothing is written.
    """
    return raw


#: The sentences `_add_schema_twenty_six` refuses with, declared on its
#: nature so the gate can hold a refusal to one of them (ADR 0080 §5).
_TOLERANCE_ABSENT = (
    "a per-case verdict with no `tolerance`, which no digline before 26 wrote"
)
_TOLERANCE_NOT_A_NUMBER = "a per-case verdict whose `tolerance` is not a number"


def _add_schema_twenty_six(raw: dict[str, Any]) -> dict[str, Any]:
    """25 -> 26. Removes `"tolerance": 0` from each per-case verdict, and
    writes nothing for any key the train adds (ADR 0080 §2, §5).

    **The removal.** Before 26 every verdict wrote its tolerance, declared or
    not, so a `0` did not say whether the author declared one: a tolerance of
    `0` and one never written could not be told apart (#1062). At 26 the key
    is absent where none was declared. Kept, the `0` would read at 26 as
    *declared 0*, and `uncertain` would stop applying its margin to every old
    run. Removed, the verdict reads as it read before the bump, *none
    declared*. Every other number is kept as written: it was declared. An
    aggregate's verdict is outside `results[].verdicts[]` and is kept: its
    tolerance is mandatory, and never absent at 26 either.

    **The keys it does not write.** `partial` (ADR 0076), `timings` on a
    recorded response, a run and a case's record (ADR 0077), `label` and
    `group` on a case and `over` on an aggregate (ADR 0078), the word `one_of`
    for `check_type` (ADR 0069 §2, noted 2026-12-06) and `errored_at` on a
    folded score (#1062). Absent is *not recorded*, and a document before 26
    recorded none of them. Nothing is written.

    A verdict with no tolerance, or one that is not a number, is refused by
    name, and the document is left as it was: no digline before 26 wrote
    either, and removing or keeping such a key would be a guess.
    """
    for case in cast(list[dict[str, Any]], raw.get("results") or []):
        for verdict in cast(list[dict[str, Any]], case.get("verdicts") or []):
            if "tolerance" not in verdict:
                raise NonAdditiveError(
                    f"schema 25 cannot be migrated to 26: {_TOLERANCE_ABSENT}"
                )
            tolerance = verdict["tolerance"]
            if isinstance(tolerance, bool) or not isinstance(tolerance, int | float):
                raise NonAdditiveError(
                    f"schema 25 cannot be migrated to 26: {_TOLERANCE_NOT_A_NUMBER}"
                )
    # Checked whole before anything is removed: a refusal leaves the document
    # as it was given, which `upgrade_document`'s copy also guarantees.
    for case in cast(list[dict[str, Any]], raw.get("results") or []):
        for verdict in cast(list[dict[str, Any]], case.get("verdicts") or []):
            if verdict["tolerance"] == 0:
                del verdict["tolerance"]
    return raw


def _add_schema_twenty_seven(raw: dict[str, Any]) -> dict[str, Any]:
    """26 -> 27. The train of ADR 0085, and the step writes nothing for any of
    its passengers (ADR 0085 §5).

    Every key the train adds is one whose absence says *not recorded*, or *not
    this case*, and a document before 27 carries none of them. Nothing is
    written, because a value here would be invented: who reported a
    configuration, how long a run took, which proposal was measured.
    """
    return raw


#: from-version -> how to reach the next one, and what the step declares it
#: does. A version absent from this table is one whose bump was not additive,
#: and the absence is the whole statement. Every entry declares its nature, and
#: `tests/test_migration_steps.py` holds each to it (ADR 0055 §7, ADR 0056 §6).
_STEPS: Mapping[int, Step] = {
    4: Step(_add_suspended, Adds(_paths("results[].suspended"))),
    5: Step(_add_aggregate, Adds(_paths("aggregate"))),
    6: Step(_add_artifacts, Adds(_paths("artifacts"))),
    7: Step(_add_configs, Adds(_paths("target_config", "judge_config"))),
    8: Step(
        _add_sample_interval,
        Adds(
            _paths(
                "results[].verdicts[].samples",
                "results[].verdicts[].sample_min",
                "results[].verdicts[].sample_max",
                "aggregate[].samples",
                "aggregate[].sample_min",
                "aggregate[].sample_max",
            )
        ),
    ),
    9: Step(_add_schema_ten, WritesNothing()),
    10: Step(_add_schema_eleven, WritesNothing()),
    11: Step(_add_schema_twelve, WritesNothing()),
    12: Step(_add_schema_thirteen, WritesNothing()),
    13: Step(_add_schema_fourteen, WritesNothing()),
    14: Step(_add_schema_fifteen, WritesNothing()),
    15: Step(_add_schema_sixteen, WritesNothing()),
    16: Step(_add_schema_seventeen, Adds(_paths("results[].calibration.assertion_id"))),
    17: Step(_add_schema_eighteen, Adds(_paths("projected"))),
    18: Step(_add_schema_nineteen, WritesNothing()),
    19: Step(_add_schema_twenty, WritesNothing()),
    20: Step(_add_schema_twenty_one, WritesNothing()),
    21: Step(_add_schema_twenty_two, WritesNothing()),
    22: Step(_add_schema_twenty_three, WritesNothing()),
    23: Step(_add_schema_twenty_four, WritesNothing()),
    24: Step(_add_schema_twenty_five, WritesNothing()),
    25: Step(
        _add_schema_twenty_six,
        Removes(
            SchemaPath.of("results[].verdicts[].tolerance"),
            0.0,
            (_TOLERANCE_ABSENT, _TOLERANCE_NOT_A_NUMBER),
        ),
    ),
    26: Step(_add_schema_twenty_seven, WritesNothing()),
}

#: The steps whose default states something that was not true of the run, by
#: from-version: ADR 0056 §2's declared violations. The count is fixed at two,
#: and a step added later that the rule forbids is refused, not listed here.
_DECLARED_VIOLATIONS: Mapping[int, str] = {
    6: "`artifacts: {}` states no file under test; the run had a prompt",
    7: "`{}` configurations state the target declared nothing; it had a configuration",
}

#: What each non-additive bump introduced, for the refusal message. Kept beside
#: the steps so the two are read together and neither is updated alone.
_NON_ADDITIVE: Mapping[int, str] = {
    0: "'schema_version' itself, which this document does not declare — it is "
    "damaged, or it is not a run",
    1: "'assertion_id' on every verdict, which pairs a verdict with its "
    "counterpart — deriving it would pair verdicts that were never the same "
    "check",
    2: "'tenant' and 'redacted' on the run — a tenant is a perimeter and "
    "cannot be guessed, and a document whose redaction is unknown must not be "
    "declared complete",
    3: "'environment' on the run — a comparison that cannot say whether it "
    "read staging or production is one nobody should act on",
}


def document_version(raw: Mapping[str, Any]) -> int:
    """The schema a document declares. `0` when it declares none, and a
    `DocumentRefusedError` when what it declares is not an integer — never the
    integer `int()` would make of it (#350)."""
    return declared_version(raw)


def upgrade_document(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Apply every additive step up to `SCHEMA_VERSION`.

    Raises `NonAdditiveError` at the first version that has no step, naming
    what that version introduced. The input is not modified.
    """
    document = cast(dict[str, Any], json.loads(json.dumps(raw)))
    version = document_version(document)
    if version > SCHEMA_VERSION:
        raise NonAdditiveError(
            f"the document declares schema {version}, which is newer than this "
            f"version understands ({SCHEMA_VERSION}). Upgrade digline "
            "instead: a newer file cannot be rewritten backwards without "
            "discarding whatever the newer schema added."
        )
    while version < SCHEMA_VERSION:
        step = _STEPS.get(version)
        if step is None:
            introduced = _NON_ADDITIVE.get(
                version, "a field with no answer in the older document"
            )
            raise NonAdditiveError(
                f"schema {version} cannot be migrated to {version + 1}: that "
                f"version introduced {introduced}. Nothing here can supply it, "
                "and supplying it wrongly is worse than not reading the file."
            )
        document = step.apply(document)
        version += 1
        document["schema_version"] = version
    return document


def migrate_file(path: Path, *, dry_run: bool = False) -> int | None:
    """Upgrade one stored document in place.

    Returns the version it came from, or `None` if it was already current.
    Raises `NonAdditiveError` when it cannot be upgraded, and `ValueError` when
    the upgraded document does not parse — which is the check that makes
    rewriting safe.
    """
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
    except RecursionError:
        # Named and left as it was, like any other: one such file must not stop
        # the documents after it.
        raise DocumentRefusedError(
            "the document nests its values too deep to be read"
        ) from None
    # The reader's rule, one step earlier: a malformed document is refused by
    # name and joins `migrate_paths`' list, rather than crashing the whole
    # migration with a traceback before `run_from_dict` is ever reached.
    # (Security pass of 2026-09-23, finding 6.)
    if not isinstance(loaded, dict):
        raise DocumentRefusedError(
            f"the document is a JSON {type(loaded).__name__}, not an object"
        )
    raw = cast(Mapping[str, Any], loaded)
    try:
        version = document_version(raw)
        if version == SCHEMA_VERSION:
            return None
        upgraded = upgrade_document(raw)
    except (TypeError, AttributeError) as exc:
        raise DocumentRefusedError(
            Written.of(exc, "the document does not have the shape of a run (", ")")
        ) from exc
    # Parsed with the current reader *before* anything is written. If the
    # upgrade produced something this version cannot read, the file on disk is
    # still the old one — recoverable — rather than a new one that is not.
    run = run_from_dict(upgraded)
    if not dry_run:
        # Replaced, never overwritten: `write_text` truncates at open, and a
        # run has no other copy (`*/runs/` is gitignored). (#668)
        write_atomic(path, run_to_json(run))
    return version


@dataclass(frozen=True, slots=True)
class MigrationReport:
    """What a migration did, in the terms a reader needs to check it."""

    #: path -> the version it came from.
    migrated: tuple[tuple[str, int], ...] = ()
    already_current: int = 0
    #: path -> why it was refused. Never a silent skip.
    refused: tuple[tuple[str, str], ...] = ()
    #: No document is stored under the tenant and the suite asked for, so there
    #: was nothing to look at: a mistyped name, or a suite never run here. Not
    #: the same as a store already current, where `already_current` counts them.
    absent: bool = False

    @property
    def ok(self) -> bool:
        """Every document found was moved or needed nothing, and one was found."""
        return not self.refused and not self.absent


def migrate_paths(paths: tuple[Path, ...], *, dry_run: bool = False) -> MigrationReport:
    """Migrate every path, collecting refusals instead of stopping at the first.

    One unmigratable file out of two hundred must not leave the other hundred
    and ninety-nine unmigrated: the report names what was refused, and the
    caller decides.
    """
    migrated: list[tuple[str, int]] = []
    refused: list[tuple[str, str]] = []
    current = 0
    for path in paths:
        try:
            came_from = migrate_file(path, dry_run=dry_run)
        except (NonAdditiveError, ValueError) as exc:
            refused.append((str(path), str(exc)))
            continue
        if came_from is None:
            current += 1
        else:
            migrated.append((str(path), came_from))
    return MigrationReport(
        migrated=tuple(migrated),
        already_current=current,
        refused=tuple(refused),
    )


def migrate_suite(
    store: FileResultStore, tenant: str, suite: str, *, dry_run: bool = False
) -> MigrationReport:
    """Bring what `store` holds for `suite` of `tenant` to the schema this
    digline reads: its runs, then its reference. What `digline migrate` calls.

    **No suite is loaded.** The two names are what the store files a suite
    under, so a program that never imports one passes them, and the command
    reads them from the file it was given. The reference moves with the runs: one
    left behind would be refused by every command that compares.

    With `dry_run` the report is the one the migration would return, and nothing
    is written. A name that is not one safe path segment, and a link that leads
    out of the store, are `PathRefusedError` before any document is read. A
    document that cannot be moved is in `refused`, left as it was, and the others
    are moved. Where no document is stored for this tenant and this suite,
    `absent` is true and `ok` is not.
    """
    paths = store.stored_paths(tenant, suite)
    if not paths:
        return MigrationReport(absent=True)
    return migrate_paths(paths, dry_run=dry_run)
