"""Comparison between a run and the recorded baseline.

A pure function, no I/O, callable without a driver. A threshold check only
catches "below 0.7"; this catches "was 0.91, now 0.78, still above the
threshold". See `docs/adr/0001-verdict-not-score.md`.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from statistics import stdev
from typing import Literal

from digline.core.aggregate import (
    F1,
    Accuracy,
    CaseOutcome,
    PassRate,
    Precision,
    Recall,
    RunAssertion,
    split_grouped_name,
)
from digline.core.asked import refuse_unpairable
from digline.core.assertions import EXPECT_DIGEST
from digline.core.declared import CasesChanged, NotPassing, cases_changed, not_passing
from digline.core.reconcile import unreconciled
from digline.core.run import (
    AcceptedContradiction,
    Exclusion,
    Run,
    SystemConfig,
    TimingSummary,
)
from digline.core.signed_ranks import leans_above
from digline.core.student import upper_tail
from digline.core.types import (
    ConfigValue,
    Verdict,
    at_precision,
    meets,
    tolerance_or_zero,
    within,
)

__all__ = [
    "TimingLine",
    "timing_lines",
    "AGREEMENT_FIELD",
    "IDENTITY_FIELD",
    "ArtifactDelta",
    "ArtifactOutcome",
    "AssertionDelta",
    "CaseCount",
    "Causes",
    "Common",
    "Comparison",
    "ConfigDelta",
    "Denominator",
    "ConfigOutcome",
    "DifferentRegimesError",
    "DifferentTenantsError",
    "Direction",
    "Expansion",
    "ExpectedFalseWorse",
    "FalseWorse",
    "FloorAbsence",
    "Noise",
    "NoiseUnread",
    "Outcome",
    "RunNoise",
    "RunNoiseState",
    "Scope",
    "SuiteDelta",
    "artifact_deltas",
    "case_count",
    "checked_denominator",
    "compare",
    "considered_cases",
    "counted_cases",
    "recount_common",
    "config_deltas",
    "denominator",
    "expectation_changed",
    "started_applying",
    "stopped_applying",
    "unapplied_passes",
    "expectations_unread",
    "index_verdicts",
    "suite_deltas",
    "withhold_artifacts",
]

#: `not_compared` is the outcome of a delta whose two sides counted different
#: cases (`AssertionDelta.denominator_moved`), from 1.6 on: before, it read
#: `regressed` or `improved` and was counted under no word. (ADR 0012 §3, as
#: amended 2026-12-07)
type Outcome = Literal[
    "regressed", "improved", "unchanged", "new", "missing", "errored", "not_compared"
]

#: The outcomes in which a check's score moved: a canary that lands in one
#: has moved. (ADR 0016 §5; ADR 0012 §3, as amended 2026-12-07)
_MOVED: frozenset[Outcome] = frozenset({"regressed", "improved", "not_compared"})

type Scope = Literal["case", "run"]

type ArtifactOutcome = Literal["same", "changed", "new", "missing", "unknown"]

#: The `field` an identity row carries, in place of a parameter name. One row
#: per instrument rather than one row per parameter, because "which graded this"
#: is not a setting of anything — it is the thing the settings belong to.
IDENTITY_FIELD = "judge"

#: Deliberately the same five words as an artifact's. A parameter and a file are
#: two things under test, and a reader who has learnt what `unknown` means in
#: one place has learnt it in both.
#:
#: A **rule** wears them too, from ADR 0028 on. Three things under one
#: vocabulary rather than three vocabularies: the fourth would have been the one
#: that made a reader check which table they were looking at.
type ConfigOutcome = ArtifactOutcome

#: Which way a rule moved, where the movement has a way. A fact **beside** the
#: outcome and never a sixth word inside it — `AssertionDelta.within_noise`'s
#: shape, for `within_noise`'s reason: the five words are shared across
#: configurations, artifacts and rules, and a reader who has learnt them must
#: not have to learn a variant. (ADR 0028 §4)
type Direction = Literal["loosened", "tightened", ""]

#: Why a per-group gate is in the table, when it is new. `""` for every row that
#: is not one. See `_expansion`, and ADR 0028 §6 for why the *case* behind it is
#: not named here or anywhere.
type Expansion = Literal["new_group", "now_grouped", ""]

#: The `field` of the row that says the agreement floor cannot be compared. Not
#: an assertion and not a parameter: it is the one member of `config_hash` no
#: document holds, and the row exists to say exactly that. (ADR 0028 §5)
AGREEMENT_FIELD = "min_agreement"

#: The `field` of a row about a declared floor width. (ADR 0050)
WIDTH_FIELD = "floor_standard_errors"


class DifferentTenantsError(ValueError):
    """Raised when the two runs belong to different tenants: one end customer's
    numbers read as another's history. (Fixed decision 8)

    A `ValueError`, which is what the refusal was before it had a name, so a
    caller that caught the builtin keeps working; and a class of its own, in
    `host.REFUSALS`, so a front end that translates refusals by name translates
    this one. `compare()` and `diff()` both raise it. (Delta-pass over 0.25.0,
    beside F-2)
    """


class DifferentRegimesError(ValueError):
    """Raised when one of the two runs is projected and the other is not.

    A `ValueError`, like `DifferentSuitesError`, so the CLI's handler maps it to
    `EXIT_USAGE`; and a class of its own, in `host.REFUSALS`, so a front end
    that translates refusals by name translates this one. (Delta-pass over
    0.25.0, F-1)
    """


def _regime(run: Run) -> str:
    return "projected" if run.projected else "not projected"


type _Key = tuple[Scope, str, str, int]

type _RuleKey = tuple[Scope, str, int]


@dataclass(frozen=True, slots=True)
class ArtifactDelta:
    """What happened to one file under examination between two runs.

    `before` and `after` are the texts, and either may be `None` — because the
    file was not there, or because redaction withheld it. `withheld` says which,
    so a reader is never left to guess whether a prompt was absent or kept back.

    A withheld artifact carries no digest either, so the outcome is `unknown`:
    the comparison cannot say whether it moved, and saying `same` would be a
    guess dressed as a finding. That is the price of ADR 0003 §4 and it is
    stated rather than hidden.
    """

    path: str
    outcome: ArtifactOutcome
    before: str | None = None
    after: str | None = None
    before_sha: str = ""
    after_sha: str = ""
    withheld: bool = False
    #: Whether the suite declared that this path must not drift.
    #:
    #: On the **row of a comparison**, not on the `Artifact` it describes, and
    #: the difference is the whole mechanism: `redact()` replaces every artifact
    #: with a withheld one, so a flag living there would be dropped exactly for
    #: the reader who cannot check for themselves, while a row survives
    #: `withhold_artifacts` with its outcome intact. (ADR 0029 §3, §5)
    pinned: bool = False
    #: Whether the **reference** declared that this path must not drift.
    #:
    #: `pinned` is the judged run's declaration and governs (ADR 0029 §9); this
    #: is the other side's, read so that a pin the reference held and the judged
    #: run does not is reported rather than silent. On the row for `pinned`'s
    #: reason: a row survives `withhold_artifacts`, so the fact does too.
    #: (ADR 0051 §2)
    reference_pinned: bool = False


@dataclass(frozen=True, slots=True)
class ConfigDelta:
    """What happened to one configuration parameter between two runs.

    Named, by value, and that is the whole point of ADR 0005: "the configuration
    differs" sends a reader off to reconstruct what differed, while
    `temperature 0.3 -> 0.7` is a sentence they can act on.

    `unknown` covers the two absences that are not changes — the value was
    withheld at a boundary, or the other side recorded no configuration at all
    because it predates ADR 0005. Neither may be reported as a change: a
    baseline promoted last month must not need re-promoting.

    A row whose `field` is `IDENTITY_FIELD` names an **instrument** rather than
    a parameter: `before` and `after` hold the `provider/model` label, and the
    outcome is `new` for one that started judging and `missing` for one that
    stopped. A judge cannot be `changed` — a different model is a different
    instrument, added and removed, not a value that moved.
    """

    field: str
    outcome: ConfigOutcome
    before: ConfigValue = None
    after: ConfigValue = None
    withheld: bool = False


@dataclass(frozen=True, slots=True)
class SuiteDelta:
    """What happened to one of the **rules** between two runs.

    `ConfigDelta` names the system that answered; this names the bar it was
    held to. Together they are the two halves of *why these numbers may not
    compare*, and until ADR 0028 only one of them was ever said out loud: a
    moved `config_hash` printed one sentence, so a lowered threshold and an
    added test case read identically.

    `rule` is the readable name, `assertion_id` the identity it was paired on —
    the same split as `AssertionDelta`, and for the same reason: a name is for
    the sentence, an identity is for the pairing.

    `field` names the value that moved — `threshold`, `tolerance`, `samples`,
    `floor_standard_errors` — and is empty for a rule that arrived or left
    whole. One row per moved value rather than per rule, because a check whose
    threshold and tolerance both moved moved them in possibly opposite
    directions, and one row would have to choose a verb.

    `before` and `after` are floats or `None`, and `None` here means **not
    established** rather than zero: the sample count of a rule whose verdicts
    all errored before their fold is genuinely unknown, and the row says so.
    The one exception is `floor_standard_errors`, whose `None` is *declared
    none*: on a `changed` row it is a width added or withdrawn. (ADR 0050)
    """

    rule: str
    assertion_id: str
    scope: Scope
    outcome: ConfigOutcome
    #: Which way the bar moved, where moving it has a way. Beside the outcome,
    #: never inside it.
    #:
    #: A threshold lowered, a tolerance raised, a rule removed: **loosened** —
    #: the run is held to less than the reference was approved under. The
    #: inverses: **tightened**. `samples` on a case's check is a bar too: more
    #: samples steadies the score and, since the floor is the dispersion of the
    #: mean of the baseline's samples, narrows the floor in the same edit, so the
    #: two halves point the same way and more is **tightened**, fewer
    #: **loosened**. On a run-level aggregate it stays `""`: that floor is
    #: outside ADR 0050, and nothing says which way it moves. (ADR 0028 §4, as
    #: amended 2026-10-15) A declared width that rises or appears is
    #: **loosened**, one that falls or goes away **tightened**. (ADR 0050, the
    #: passenger rule, amended 2026-10-21)
    direction: Direction = ""
    field: str = ""
    before: float | None = None
    after: float | None = None
    #: Why a per-group gate appeared, for the one edit that adds a rule without
    #: anybody rewriting one. `""` everywhere else. (ADR 0028 §6)
    expansion: Expansion = ""

    @property
    def loosened(self) -> bool:
        """Derived, so nothing can claim a direction it was not given."""
        return self.direction == "loosened"


@dataclass(frozen=True, slots=True)
class _Rule:
    """One rule as the document remembers it: what it was called, and the three
    numbers that decide how it judged.

    `None` is *not established* in every one of them, never zero and never one.
    """

    name: str
    threshold: float | None
    tolerance: float | None
    samples: float | None
    #: The declared floor width. Here `None` is *declared none*, which is
    #: established, unlike the three above; `width_known` is false only where
    #: the run's own verdicts disagree about it. (ADR 0050)
    width: float | None = None
    width_known: bool = True


@dataclass(frozen=True, slots=True)
class Common:
    """An aggregate recounted on the cases both runs judged: how many, and the
    figure each side gives over them. Each side is recounted from its own
    document, through its verdict's `over` and its cases' `label`, by the
    formula its `check_type` names. (ADR 0078 §2, §4)"""

    cases: int
    score_now: float
    score_before: float


#: Why an aggregate whose count moved carries no `Common`: a side written
#: before schema 26 records no labels (`unlabelled_run`, `unlabelled_reference`),
#: or the check is the suite's own, whose code is not in a document (`own`).
#: (ADR 0078 §3)
Uncounted = Literal["unlabelled_run", "unlabelled_reference", "own"]


@dataclass(frozen=True, slots=True)
class Causes:
    """What moved an aggregate's count, read off the two documents: cases the
    run holds and the reference does not, the reverse, and the cases each side
    could not judge. For a grouped aggregate, its group's, where both sides
    record groups. Needs no key: it is said, never sent. (ADR 0078 §5)"""

    added: int
    removed: int
    errored_now: int
    errored_before: int
    #: The cases each side left out because its check did not apply to them.
    #: (ADR 0092 §2)
    not_applicable_now: int = 0
    not_applicable_before: int = 0
    #: The cases each side **counted** as passed that are read as not
    #: applicable: a run written before schema 27, whose figure is over them
    #: and whose verdicts are not. Where either is above zero the two whole-run
    #: figures count two different things, so they are compared on the common
    #: cases even where they counted as many. (ADR 0092 §9)
    unapplied_now: int = 0
    unapplied_before: int = 0


@dataclass(frozen=True, slots=True)
class AssertionDelta:
    """The comparison outcome for one assertion on one case.

    `within_noise` is a fact beside the verdict, not a sixth `Outcome`. A
    movement within noise **is** `unchanged`, which is what it is; the fact
    rides alongside so a reader who has learnt the vocabulary does not have to
    learn it again. `noise_min` and `noise_max` are the interval it was judged
    against — the baseline's, always, so a noisy new run cannot widen its own
    excuse. (ADR 0006 §5, §9)
    """

    case_id: str
    assertion: str
    outcome: Outcome
    #: `"run"` for a verdict about the whole run — precision, recall — which
    #: belongs to no case and carries an empty `case_id`.
    scope: Scope
    current: Verdict | None
    baseline: Verdict | None
    delta: float | None
    reason: str
    within_noise: bool = False
    noise_min: float | None = None
    noise_max: float | None = None
    #: How many samples the interval was measured over, for the sentence the
    #: report prints: "0.85–0.95 across 5 samples".
    noise_samples: int = 0
    #: How many samples the reference's suite asked for, where its record says
    #: so: more than `noise_samples` when a sample never voted. The report and
    #: `explain` name it beside the judged count; the wire does not carry it.
    #: (#656)
    noise_asked: int | None = None
    #: What a floor from the mean was computed from — the declared width, the
    #: standard deviation and the judged samples — so whatever prints it prints
    #: them. `None`, `None` and `()` on a range and where there is no floor.
    #: (ADR 0050, the fourth item)
    noise_width: float | None = None
    noise_sd: float | None = None
    noise_judged: tuple[float, ...] = ()
    #: This delta belongs to a case that watches the model rather than measuring
    #: it. A fact beside the outcome, like `within_noise` and for the same
    #: reason: `Outcome` gains no sixth member, and a reader who has learnt the
    #: five does not have to learn a sixth. What it changes is what the movement
    #: *means* — see `Comparison.canary_moved`. (ADR 0016 §5)
    canary: bool = False
    #: This delta belongs to a case that measures the **instrument**: the target
    #: was never asked, and the only gate on the case is its declared band. So
    #: the delta is computed and kept in `deltas`, where movement inside the
    #: band stays readable, and it is left out of `counts` and of every outcome
    #: selection — a calibration case that moved is not a check of the system
    #: that got better or worse. (ADR 0024 §4.4, amended 2026-09-17)
    calibration: bool = False
    #: This delta belongs to a reviewed answer, which measures the instrument
    #: too: a person's yes or no about an answer the application gave, the
    #: target never asked. Kept and left out of the counts for the calibration
    #: case's reason. Its gate is the person's verdict, read off the run alone
    #: (`contradicted`), never a movement against the reference. (ADR 0059 §1)
    reviewed: bool = False
    #: This delta sets two run-level aggregates side by side that were computed
    #: over **different numbers of cases**, so there is no movement to measure:
    #: the thing measured is not the same thing. A fact beside the outcome for
    #: the third time, and for the reason the first two give — but where
    #: `within_noise` says a movement *is* `unchanged`, this one says
    #: `unchanged` was never available.
    #:
    #: The predicate is `Matrix.considered`, never "a case errored": a case
    #: leaves the denominator for five reasons — errored, suspended, unlabelled,
    #: canary, calibration — and a rule keyed on the error would leave four doors
    #: open and need rewriting the first time somebody suspended a case.
    #:
    #: It is an **incomparability, not a regression**: it never makes `worse`
    #: true, never reclassifies a check, and moves no exit code. What it does is
    #: stop a comparison that was never valid from being reported as `unchanged`.
    #: `config_changed` is the precedent — the same shape, and the same answer:
    #: state the condition, convert nothing, and leave the reader to judge what
    #: the comparison is worth. (ADR 0012 §3, amended 2026-09-18)
    #:
    #: **That paragraph was a promise the code kept only half of**, and the half
    #: it kept was the half nobody could see. `outcome` still points wherever the
    #: arithmetic points, so a moved denominator whose score happened to *drop*
    #: was counted as `regressed`, which made `worse` true and exited 1 — the
    #: very conversion this says never happens. It is enforced now rather than
    #: described: `of` and `counts` leave these deltas out, exactly as they leave
    #: out a calibration delta, so `worse` cannot read one in either direction.
    #: The outcome is kept on the row because a reader who wants to know which
    #: way the arithmetic pointed is owed it; what it may no longer do is count.
    #: (the delta-pass over 0.15.1)
    #:
    #: **And from 1.6 the outcome says it too**: every delta that carries this
    #: flag reads `not_compared`, and `counts` counts it under that word, so
    #: the counts add up to the deltas about the system again. Which way the
    #: arithmetic pointed is still on the row, in `delta` and in the two
    #: verdicts. The flag stays, true on each of them, because the report,
    #: `compare` and `explain` select their block by it. (ADR 0012 §3, as
    #: amended 2026-12-07)
    #:
    #: It rides on a **flip from `fail` to `pass`** as well, which the release
    #: after that one had to add: `improved` is a claim about the pair, and a
    #: pair that counted different numbers of cases is not one. A flip the other
    #: way never carries it, and that is an asymmetry rather than a proof: a
    #: gate that fails over the cases it counted stays red because withdrawing
    #: it would make a run *greener*. Below a threshold of 1.0 it can be a false
    #: alarm — a case that passed leaves the count and takes the gate under its
    #: bar — and that is accepted. (the delta-pass over 0.15.2; ADR 0012 §3)
    denominator_moved: bool = False
    #: What this run's side of the pair counted, **checked against the run it
    #: came from** — or `None` where no aggregate stands behind it, or where the
    #: run disproves the number it claimed.
    #:
    #: Carried rather than re-derived, and that is the whole reason it exists:
    #: the report's per-delta sentence called `denominator(delta.current)`
    #: itself, and a delta does not hold its run, so it was the one surface that
    #: could not check the arithmetic. Reading the fact off the row puts the
    #: three places a denominator is stated — `compare`'s line, the report's
    #: cell and `explain`'s reading — back on one number, which is the property
    #: `denominator()`'s own docstring claims for them. (F-4, the second 0.17.0
    #: delta-pass)
    counted: Denominator | None = None
    #: The check read a value from the case's `expect` on both sides, and the
    #: two values differ: the case's expectation changed. A fact beside the
    #: outcome, like `within_noise`, because the check did not: its identity
    #: names the key and never the value, so the two verdicts pair as the same
    #: check. Read from the two documents' `expect_digest`, never from a value,
    #: and moves no exit code. False where either side carries no digest,
    #: which a redacted or projected document never does. (ADR 0069 §2)
    expectation_changed: bool = False
    #: On a case's row, the check was judged in the reference and does not
    #: apply in this run: `outcome` reads `unchanged`, whatever the reference
    #: held. A fact beside the outcome and moves no exit code. (ADR 0091 §5,
    #: read from the outcome since ADR 0092 §7)
    stopped_applying: bool = False
    #: Its inverse: the check did not apply in the reference and is judged in
    #: this run. `outcome` reads `unchanged` where it passes and `regressed`
    #: where it fails. (ADR 0092 §7)
    started_applying: bool = False
    #: The aggregate recounted on the cases both runs judged, where its two
    #: sides counted different cases and both documents let it be recounted.
    #: Where present it decides `outcome`, and the delta is compared again:
    #: `regressed` on the common cases exits 1. A flip from `pass` to `fail`
    #: over the whole runs keeps its rule, and carries this beside it. `None`
    #: where the count did not move, or where `uncounted` says why not.
    #: (ADR 0078 §4)
    common: Common | None = None
    #: Why a moved count carries no `common`, or `None`. (ADR 0078 §3)
    uncounted: Uncounted | None = None
    #: What moved the count, wherever it moved, for every aggregate. (ADR 0078
    #: §5)
    causes: Causes | None = None
    #: What this check's noise floor says about its own false alarms: the rate
    #: at which it is reported worse when nothing changed, and the smallest
    #: drop it reports, or why neither can be said. On a case's row where the
    #: reference's verdict was sampled and both sides are present, whatever
    #: the outcome: it is a fact about the check against this reference, not
    #: about what this run did. `None` on an aggregate's row, an unsampled
    #: check, and a row with one side. `None` too on a reviewed answer's row
    #: and a calibration case's: they measure the judge, no count of what got
    #: worse reads them, and a rate of being counted there has no meaning.
    #: (ADR 0090, and as noted 2026-12-17)
    false_worse: FalseWorse | None = None

    @property
    def incomparable(self) -> bool:
        """The two sides counted different cases and nothing compared them:
        `denominator_moved` with no `common`. A delta compared on the common
        cases is a comparison, and is selected by its outcome as any other.
        (ADR 0078 §4)"""
        return self.denominator_moved and self.common is None

    @property
    def instrument(self) -> bool:
        """Whether this delta belongs to a case that measures the judge rather
        than the system: a calibration case or a reviewed answer. What every
        count of the system leaves out. (ADR 0024 §4.4, ADR 0059 §1)"""
        return self.calibration or self.reviewed


@dataclass(frozen=True, slots=True)
class Comparison:
    """The full comparison. `deltas` is ordered by (case, assertion) so two
    equivalent comparisons read identically."""

    tenant: str
    suite: str
    config_changed: bool
    #: Where each side ran. Reported, never constrained: comparing staging
    #: against a production baseline is the pre-release check, not a mistake.
    #: A reader who needs to know they are looking across environments can; a
    #: caller who does not care is not stopped.
    environment: str = ""
    baseline_environment: str = ""
    deltas: Sequence[AssertionDelta] = ()
    #: What changed in the files that *are* the thing under test, before what it
    #: did to the scores. Rendered above the deltas for that reason. (ADR 0003)
    artifact_deltas: Sequence[ArtifactDelta] = ()
    #: What changed in the system that answered — model, temperature, token cap,
    #: region, endpoint host. Reported, never a refusal: two temperatures must
    #: stay comparable, which is the experiment. (ADR 0005 §5)
    target_config_deltas: Sequence[ConfigDelta] = ()
    #: What changed in the instrument that graded. Reported more strongly: a
    #: judge that moved makes the scores less comparable with the baseline
    #: whatever the target did. (ADR 0005 §4)
    judge_config_deltas: Sequence[ConfigDelta] = ()

    #: The `(case_id, check)` gaps the **reference** recorded, in its own order.
    #:
    #: On the comparison rather than read off the baseline by each renderer,
    #: because `facts()` is handed a run and a comparison and never the
    #: baseline: a fact only one of the two readers could see is how the report
    #: and the reading come to say different things. ADR 0027 §3 refuses to
    #: *promote* a run that does not reconcile, and that refusal runs once, on
    #: the machine that promoted; nothing asked the question again, so a
    #: reference admitting it did not know what it measured was compared against
    #: in silence. (F-10, the second 0.17.0 delta-pass)
    reference_unreconciled: tuple[tuple[str, str], ...] = ()

    #: What changed in the **rules** — the thresholds, tolerances, sample counts
    #: and gates `config_hash` fingerprints. The other half of the sentence
    #: `config_changed` has been saying alone since there was a comparison at
    #: all: it says *the rules moved*, and these say which ones and which way.
    #: Reported and never gated, because where the bar sits is a person's
    #: declaration and `promote_baseline` is where they sign it. (ADR 0028)
    suite_deltas: Sequence[SuiteDelta] = ()

    #: The case ids this run has and the reference has not (`added`), and the
    #: reverse (`removed`). Said as one fact, *cases changed*, beside the rows
    #: `new` and `missing` already list: the cases both sides share are compared
    #: as before, and the checks did not change, so this is never *the suite
    #: changed*. Reported, and it moves no exit code. (ADR 0065 §2)
    cases: CasesChanged = CasesChanged()
    #: The cases a person left out of the reference at its promotion, read off
    #: the reference, in its order. Said as a fact about the reference while it
    #: is in force, beside `promoted_at`: it is not a movement, and it moves no
    #: exit code. (ADR 0065 §1)
    excluded_at_promotion: tuple[Exclusion, ...] = ()
    #: The cases excluded at the reference's promotion that this run carries,
    #: sorted: the suite still declares them and the run measured them, and
    #: the reference does not hold them. Said in the exclusion's sentence and
    #: never counted among `cases.added`, which would repeat on every
    #: comparison about a case nobody added. (ADR 0072 §3)
    excluded_measured: tuple[str, ...] = ()
    #: What the reference itself does not pass: its cases that measure the
    #: system, each with its failed checks, and its run-level checks. A fact
    #: about the reference, said on every comparison against it, because a
    #: failure that stays a failure is no movement and `compare` would say
    #: nothing of it. It moves no exit code. (ADR 0072 §6)
    reference_failing: NotPassing = NotPassing()
    #: The cases this run has and the reference has not (`cases.added`) that
    #: this run fails, sorted: no reference holds a verdict for them, so no
    #: movement can be read, and they are said by name. Cases that measure the
    #: system only, as `reference_failing`. It moves no exit code. (ADR 0072 §6)
    added_failing: tuple[str, ...] = ()
    #: The contradictions a person accepted by name at the reference's
    #: promotion, read off the reference, in its order. Said while it is in
    #: force, as an exclusion is, and it moves no exit code: an acceptance
    #: holds for the run it was made on, never for this one. (ADR 0067 §6)
    accepted_contradictions: tuple[AcceptedContradiction, ...] = ()
    #: One side read values from its cases' `expect` and the other is redacted,
    #: so whether an expectation changed cannot be read from it: the digests
    #: are payload and a redacted document, a projected reference among them,
    #: carries none. Said rather than left silent, which would read as *no
    #: expectation changed*. (ADR 0069 §2, point 2)
    expectations_unread: bool = False
    #: The timings the two runs summarise, one line per name either side
    #: holds, in the order of the names. Read and printed, never an outcome
    #: and never an exit code: a timing gates only through a `LatencyBudget`.
    #: (ADR 0077 §5)
    timings: tuple[TimingLine, ...] = ()
    #: Whether the run records timings, and whether the reference does: a run
    #: with timings against a reference without them says *the reference
    #: records no timings*. (ADR 0077 §5)
    timings_recorded: bool = False
    reference_timings_recorded: bool = False

    @property
    def expectations_changed(self) -> tuple[AssertionDelta, ...]:
        """The rows whose case's expectation changed, in `deltas`' order.
        (ADR 0069 §2)"""
        return tuple(d for d in self.deltas if d.expectation_changed)

    @property
    def rules_stopped_applying(self) -> tuple[AssertionDelta, ...]:
        """The rows whose check was judged in the reference and does not apply
        in this run, in `deltas`' order. (ADR 0091 §5, ADR 0092 §7)"""
        return tuple(d for d in self.deltas if d.stopped_applying)

    @property
    def rules_started_applying(self) -> tuple[AssertionDelta, ...]:
        """The rows whose check did not apply in the reference and is judged in
        this run, in `deltas`' order. (ADR 0092 §7)"""
        return tuple(d for d in self.deltas if d.started_applying)

    @property
    def artifacts_changed(self) -> bool:
        """Whether a file under test is known to have moved.

        `unknown` is not a change: a redacted comparison has no digest to
        compare, and answering "changed" would report a fact nobody has.
        """
        return any(d.outcome not in ("same", "unknown") for d in self.artifact_deltas)

    @property
    def pinned_drifted(self) -> bool:
        """Whether a path the author declared must not drift is known to have
        moved. The fact `exit_code()` reads, and the only one that returns 2.

        **`changed` only.** `new` is a path the reference never had — commonly
        the comparison right after the pin was declared — and `missing` is one
        this run does not record. Neither is drift, by the rule every outcome in
        this module is read by: absent is not a change. `unknown` is the
        question a redacted comparison cannot answer, and it is counted rather
        than guessed. (ADR 0029 §7, §8)
        """
        return bool(self.pinned_changed)

    @property
    def pinned_changed(self) -> tuple[str, ...]:
        """The pinned paths known to have moved, by path: the rows that make
        `pinned_drifted` true, and nothing else.

        The one place the condition is written. `pinned_drifted` and the
        headline's clause read it here, so a second filter over
        `artifact_deltas` cannot drift from the fact the gate reads. (#483)
        """
        return tuple(
            d.path for d in self.artifact_deltas if d.pinned and d.outcome == "changed"
        )

    @property
    def pinned_changed_count(self) -> int:
        """How many, for `pinned_unchecked_count`'s reason: a renderer reaches
        for the count, and a path can describe a customer."""
        return len(self.pinned_changed)

    @property
    def pinned_unchecked(self) -> tuple[str, ...]:
        """The pinned paths this comparison could not answer for, by path.

        Never silent, and never a failure either. The author said *this must not
        drift*; redaction means nobody here can tell, and that is not *it did not
        drift*. A control that reported success when it could not run would
        produce the same green as one that ran, which is worse than no control —
        so the count travels and every surface prints it. The reader who *can*
        answer is the one holding both runs, and `withhold_artifacts` is how they
        answer it for the reader who cannot. (ADR 0029 §8)
        """
        return tuple(
            d.path for d in self.artifact_deltas if d.pinned and d.outcome == "unknown"
        )

    @property
    def pinned_unchecked_count(self) -> int:
        """How many, and **this is what a renderer should reach for.**

        `pinned_unchecked` returns paths, and a path is
        `prompts/acme-underwriting-rules.md` often enough that a list of them
        describes the customer. Every renderer today prints a count — and prints
        it by calling `len()` on the paths, which is a guard held by habit rather
        than by anything a reader of the next renderer would notice. A count with
        a name of its own is the affordance: reaching for the paths becomes a
        choice somebody made rather than the only thing available.

        `artifact_lines` has an explicit `withheld` guard for the same hazard;
        this is that guard's counterpart for the clause beside it. (the sharp edge
        from the 0.19.0 delta-pass)
        """
        return len(self.pinned_unchecked)

    @property
    def pinned_unreferenced(self) -> tuple[str, ...]:
        """The pinned paths with no reference value, by path.

        A pinned row whose outcome is `new`: the reference never recorded the
        path, so whether it changed was not checked. Its own fact and not
        `pinned_unchecked`, which counts what redaction withheld and whose
        sentence, *not included here*, is false for a row that is included and
        has nothing to be compared with. Reported, and moves no number: §7's
        reason against `new` was a reason against red, not against the
        sentence. (ADR 0051 §1)
        """
        return tuple(
            d.path for d in self.artifact_deltas if d.pinned and d.outcome == "new"
        )

    @property
    def pinned_unreferenced_count(self) -> int:
        """How many, for `pinned_unchecked_count`'s reason: a renderer reaches
        for the count, and a path can describe a customer."""
        return len(self.pinned_unreferenced)

    @property
    def pinned_withdrawn(self) -> tuple[str, ...]:
        """The paths the reference pinned and the judged run does not, by path.

        ADR 0029 §9 ruled that a withdrawn pin *"is not silent either: the
        comparison reports it"*, and nothing read the reference's pins until
        this. It covers a pinned path the judged run no longer records and one
        it still records but no longer pins. Reported, and moves no number: a
        withdrawal that needed a red would be a pin nobody could remove.
        (ADR 0051 §2)
        """
        return tuple(
            d.path for d in self.artifact_deltas if d.reference_pinned and not d.pinned
        )

    @property
    def pinned_withdrawn_count(self) -> int:
        """How many, for `pinned_unchecked_count`'s reason."""
        return len(self.pinned_withdrawn)

    @property
    def pinned_lost(self) -> bool:
        """A path the reference pinned is gone from the judged run, **and** a
        pinned path there has no reference value. The fact `exit_code()` reads
        beside `pinned_drifted`.

        From the two documents nothing says whether one became the other: a
        rename that changed the file and a removal beside a new pin read the
        same, and in one of the two a guarantee was lost. Where the readings
        cannot be told apart the gate says it could not judge, which is what 2
        means. Either half alone is reported and moves nothing. A withheld side
        answers `unknown` before `new` or `missing`, so a redacted comparison
        never reaches this. (ADR 0051 §3)
        """
        return bool(self.pinned_gone) and bool(self.pinned_unreferenced)

    @property
    def pinned_gone(self) -> tuple[str, ...]:
        """The paths the reference pinned that the judged run neither pins nor
        records, by path: the first half of `pinned_lost`.

        **Not `pinned_withdrawn`**, which is wider: it also holds a path the run
        still records and no longer pins, which ADR 0051 §2 reports and which
        moves nothing. This is the `missing` row alone, the one that can pair
        with an unreferenced pin and leave nobody able to say whether it was a
        rename. (ADR 0051 §3; #483)
        """
        return tuple(
            d.path
            for d in self.artifact_deltas
            if d.reference_pinned and not d.pinned and d.outcome == "missing"
        )

    @property
    def target_config_changed(self) -> bool:
        """Whether the system under test is known to have been configured
        differently. `unknown` is not a change, for the same reason as above."""
        return _changed(self.target_config_deltas)

    @property
    def judge_config_changed(self) -> bool:
        return _changed(self.judge_config_deltas)

    @property
    def canary_moved(self) -> bool:
        """Whether a case that watches the model moved at all.

        **Movement, not direction.** A canary that improved is a changed model
        just as loudly as one that got worse: its score is a fingerprint, not a
        quality. `errored` is not movement — that is a broken instrument, and it
        is already `unjudged`; `new` and `missing` are not movement either — a
        case was added or removed, which is an edit to the suite.

        It is deliberately **not** folded into `worse`. Folding it would make the
        headline say *one check got worse* about a check that got better, which
        is the report telling a reader something untrue in order to produce the
        right exit code. Two facts, one number: `exit_code()` returns 1 for
        either. (ADR 0016 §5)
        """
        # `not_compared` is a movement whose direction the arithmetic still
        # gives, and a canary that moved over it moved before 1.6 too: the
        # word is new, and what exits 1 is not. (ADR 0012 §3, as amended
        # 2026-12-07)
        return any(delta.canary and delta.outcome in _MOVED for delta in self.deltas)

    @property
    def moved_canaries(self) -> Sequence[AssertionDelta]:
        """The canary deltas that moved, for the sentence that names one."""
        return tuple(d for d in self.deltas if d.canary and d.outcome in _MOVED)

    @property
    def comparability_reduced(self) -> bool:
        """Whether the scores are less comparable than the numbers suggest.

        A judge change and nothing else. When the *target* moves, the thing
        being measured moved and the deltas are the finding; when the *judge*
        moves, the scale moved, and a delta measured on two scales is not a
        delta. The report says so instead of leaving a reader to notice.
        """
        return self.judge_config_changed

    @property
    def config_changes(self) -> Sequence[ConfigDelta]:
        """The target parameters that are known to have moved, by name.

        What the "this drop coincides with …" sentence is built from — only
        `changed`, never `new` or `unknown`: a parameter that appeared, or one
        nobody recorded, has no before-and-after to coincide with.
        """
        return tuple(d for d in self.target_config_deltas if d.outcome == "changed")

    @property
    def loosened_rules(self) -> Sequence[SuiteDelta]:
        """The rules this run is held to less strictly than the reference was.

        Named on their own rather than netted against the tightenings. There is
        no *tightened on balance*: the quantity does not exist, and computing
        one would let three cosmetic tightenings bury the edit that matters.
        (ADR 0028 §4) The headline does not name them: the terminal's rules
        line and the report's table put them first, each sorting on
        `SuiteDelta.loosened` itself.
        """
        return tuple(d for d in self.suite_deltas if d.loosened)

    def of(self, *outcomes: Outcome) -> Sequence[AssertionDelta]:
        """The deltas about the system with these outcomes.

        A calibration delta is never among them: its outcome is a relation
        between two gradings of an answer nobody generated, and selecting it as
        `regressed` is how "1 check got worse" would come to be said about a
        case the target was never asked. (ADR 0024 §4.4)

        Neither is an incomparable one, and for a reason one step stronger: a
        calibration delta measures something real that is not the system, while
        this measures nothing at all — two scores over different case sets are
        not a movement, so there is no direction to select on. Selecting it as
        `improved` is how "recall got better, 1.000000 to 1.000000" came to be
        printed under a line saying the two were not comparable.
        (ADR 0012 §3, amended by the delta-pass over 0.15.1)
        """
        wanted = frozenset(outcomes)
        # From 1.6 an incomparable delta reads `not_compared`, so the word
        # selects it and no other word can. (ADR 0012 §3, as amended
        # 2026-12-07)
        return tuple(d for d in self.deltas if d.outcome in wanted and not d.instrument)

    @property
    def regressed(self) -> Sequence[AssertionDelta]:
        return self.of("regressed")

    @property
    def errored(self) -> Sequence[AssertionDelta]:
        return self.of("errored")

    @property
    def has_regressions(self) -> bool:
        return bool(self.regressed)

    @property
    def counts(self) -> dict[Outcome, int]:
        """How many deltas about the system landed in each outcome.

        Without the calibration deltas, for `of`'s reason — and the headline's
        counts, the `worse` flag and the wire's `counts` are all read from here,
        so a machine consumer reading the number and a person reading the
        sentence cannot be told two different things. (ADR 0024 §4.4)

        Without the incomparable ones either, which is the single edit that
        makes the paragraph on `AssertionDelta.denominator_moved` true: this is
        the one place `worse` is computed from, so removing them here is what
        stops a moved denominator from exiting 1 when its arithmetic points down
        — and, at the same tally, what stops the document from counting one
        under `improved` when it points up. The count of what was withheld is
        `incomparable`, beside the six and never inside them.

        *From 1.6* they are counted, under a word of their own, `not_compared`,
        which is their outcome: the edit that kept them out of `regressed` and
        `improved` is now the outcome itself, and `worse` reads `regressed`
        alone, as before. (ADR 0012 §3, as amended 2026-12-07)
        """
        tally: Counter[Outcome] = Counter(
            d.outcome for d in self.deltas if not d.instrument
        )
        return dict(tally)

    @property
    def incomparable(self) -> Sequence[AssertionDelta]:
        """The deltas whose two sides were measured over different numbers of
        cases, which `counts` and `of` leave out.

        Beside `calibration_deltas` and read the same way: a reader or a
        renderer that wants them asks for them, and nothing has to know the
        predicate to find them.
        """
        return tuple(d for d in self.deltas if d.incomparable)

    @property
    def calibration_deltas(self) -> Sequence[AssertionDelta]:
        """The deltas of the calibration cases, which `counts` leaves out."""
        return tuple(d for d in self.deltas if d.calibration)

    @property
    def reviewed_deltas(self) -> Sequence[AssertionDelta]:
        """The deltas of the reviewed answers, which `counts` leaves out."""
        return tuple(d for d in self.deltas if d.reviewed)

    @property
    def expected_false_worse(self) -> ExpectedFalseWorse:
        """How many of the checks with a noise floor a run of an unchanged
        system is expected to report worse: the sum of their stated rates.

        A sum of expectations is the expectation of the sum whether or not the
        checks are independent, which they are not — they share cases, a judge
        and samples — so the count needs no independence. It is not the
        probability that at least one is reported, and no bound on it is
        stated. (ADR 0090, decision d)

        Over the rows `counts` counts, so a check left out of every count of
        the system is left out of this one: a calibration case and a reviewed
        answer measure the judge, and an incomparable row is no movement.
        """
        stated = [
            d.false_worse
            for d in self.deltas
            if not d.instrument
            and not d.incomparable
            and d.false_worse is not None
            and d.false_worse.rate is not None
        ]
        return ExpectedFalseWorse(
            # Of the rates as stated, at storage precision, so a reader who adds
            # up the rates printed beside each check gets this number.
            count=at_precision(sum(f.rate for f in stated if f.rate is not None)),
            of=len(stated),
            bounded=sum(1 for f in stated if f.bound),
            replayed=any(f.replayed for f in stated),
            noise=_run_noise(self.deltas),
        )


def _changed(deltas: Sequence[ConfigDelta]) -> bool:
    return any(d.outcome not in ("same", "unknown") for d in deltas)


def index_verdicts(run: Run) -> dict[_Key, Verdict]:
    """Index by (case, assertion identity, occurrence).

    Public, and it now serves two consumers: `compare()`, which pairs a run
    against an approved baseline, and `diff()`, which pairs two runs neither of
    which was approved by anybody (ADR 0008 §5). The pairing rule is the same
    for both and has to be, because **identity is identity whether or not one
    side was approved**: what makes two verdicts the same check is the
    assertion's fingerprint, and approval is a fact about a file rather than
    about a check. A second, subtly different pairing would mean two answers to
    "is this the same check", which is how a diff and a comparison of one pair
    of runs come to disagree about how many checks there are.

    Keying on `Verdict.assertion_id` rather than on the name is what keeps the
    pairing honest. Position is not identity: with two `contains` on one case,
    pairing by order would turn a reordering of the suite into a fabricated
    `regressed` plus a fabricated `improved`, and deleting the first of three
    would report the third as `missing` while silently comparing the second
    against the first's baseline.

    The occurrence counter survives, but only as a tiebreaker between verdicts
    that share an identity — the same assertion, identically configured, applied
    twice to the same case. There, order is the only thing left to pair on, and
    pairing by order is correct because the two are interchangeable.
    """
    out: dict[_Key, Verdict] = {}
    for case in run.results:
        seen: Counter[str] = Counter()
        for verdict in case.verdicts:
            key = verdict.assertion_id
            out[("case", case.case_id, key, seen[key])] = verdict
            seen[key] += 1

    # Aggregates belong to no case, so they carry an empty `case_id` and are
    # kept in a scope of their own rather than filed under a sentinel name that
    # would one day collide with a real one.
    seen_run: Counter[str] = Counter()
    for verdict in run.aggregate:
        key = verdict.assertion_id
        out[("run", "", key, seen_run[key])] = verdict
        seen_run[key] += 1
    return out


@dataclass(frozen=True, slots=True)
class Noise:
    """The interval a movement is judged against, or the absence of one.

    A value rather than three loose variables because the absence is a case in
    its own right and has to be handled everywhere the presence is: a baseline
    that predates ADR 0006, or a suite running at `samples=1`, has no interval,
    and there today's absolute rule holds unchanged. The report then says the
    noise of this check is not known, rather than implying there is none.
    """

    low: float | None = None
    high: float | None = None
    count: int = 0
    #: Where the floor is the dispersion of the mean (ADR 0050): the declared
    #: width in standard errors, the standard deviation of the judged samples,
    #: and those samples, which is what it was computed from and what whatever
    #: prints it prints beside it (the fourth item). `None`, `None` and `()` on
    #: the range an aggregate still carries.
    width: float | None = None
    sd: float | None = None
    judged: tuple[float, ...] = ()
    #: How many samples the suite asked for, as the reference's record says it
    #: (`metadata["samples"]`), or `None` where it does not say. Where it is
    #: more than `count`, a sample never voted and the floor rests on fewer than
    #: were asked for, and the sentence says so (#656).
    asked: int | None = None

    @property
    def known(self) -> bool:
        return self.low is not None and self.high is not None

    @property
    def from_the_mean(self) -> bool:
        return self.width is not None

    def standard_errors(self) -> tuple[float, float]:
        """The standard error of one mean, `s / sqrt(K)`, and of the movement
        between two, `sqrt(2)` times it: both printed, so a reader can rebuild
        the interval from the numbers beside it. (ADR 0050, decision 1 as
        amended 2026-10-21)"""
        assert self.sd is not None and self.count > 0
        mean = self.sd / math.sqrt(self.count)
        return at_precision(mean), at_precision(math.sqrt(2) * mean)

    def covers(self, score: float) -> bool:
        """Whether `score` is inside the interval the baseline observed.

        One test for both directions, and that is the asymmetry of §5 rather
        than an omission of it: noise is not mirrored onto the side that did not
        show any. A check whose baseline only ever dropped has `high` equal to
        its own score, so a rise is outside the interval and reported. And an
        interval of zero width covers nothing but its own point.

        A case's zero-width interval — five samples out of five agreeing, the
        ordinary case away from the boundary — no longer arrives here: its
        point is the baseline's own score, and `_noise` hands it over as no
        interval at all, because ADR 0006 §6 says it is not a floor (#602). The
        zero-width intervals that still do are an aggregate's, whose slices can
        tie on a value away from its recorded score, and there the one point
        covered is that value, not the score.
        """
        if self.low is None or self.high is None:
            return False
        return meets(score, self.low) and within(score, self.high)

    def rendered(self) -> str:
        assert self.low is not None and self.high is not None
        if self.width is not None and self.sd is not None:
            # Every input beside the interval, so a reader can recompute it:
            # what a dispersion with a declared width needs, and the one thing
            # ADR 0006 was right to refuse is a number taken on trust. (ADR
            # 0050, the fourth item)
            values = ", ".join(f"{value:g}" for value in self.judged)
            mean_se, movement_se = self.standard_errors()
            # Two forms: the count asked for only where it differs, so the
            # ordinary case reads as it always has. (#656)
            judged = f"{self.count} judged samples"
            if self.asked is not None and self.asked != self.count:
                judged += f" of the {self.asked} asked for"
            return (
                f"{self.low:.6f}-{self.high:.6f}, {self.width:g} standard errors "
                f"of the movement either side of the baseline's score: standard "
                f"deviation {self.sd:.6f} over {judged} "
                f"({values}), a standard error of the mean of {mean_se:.6f}, and "
                f"√2 times that, {movement_se:.6f}, for the movement"
            )
        return f"{self.low:.6f}-{self.high:.6f} across {self.count} samples"

    def beyond(self) -> str:
        """The clause added to a movement that left the interval. Nothing at all
        where there is no interval: silence is what "not known" sounds like, and
        a sentence about an absent measurement would read as a measurement."""
        if not self.known:
            return ""
        if self.from_the_mean:
            return f", outside the baseline's noise floor ({self.rendered()})"
        return (
            f", outside the range of the baseline's individual samples "
            f"({self.rendered()})"
        )

    def inside(self) -> str:
        """The clause for a movement this interval covers."""
        if self.from_the_mean:
            return f"inside the baseline's noise floor ({self.rendered()})"
        return (
            f"inside the range of the baseline's individual samples ({self.rendered()})"
        )


def considered_cases(verdict: Verdict) -> int | None:
    """How many cases the aggregate behind `verdict` was computed over, or `None`
    where the verdict is not an aggregate.

    Public since the delta-pass over 0.15.1, because two renderers now print the
    pair of numbers and the guard below is the part that is easy to get wrong:
    `True` is an `int` in Python, so a metadata key holding a boolean would read
    as an aggregate computed over one case. One definition, rather than that
    subtlety copied into `report/`.

    `Matrix.as_metadata()` writes `considered` on every run-level aggregate and
    nothing else writes it, so its presence is also what identifies one. Read
    rather than trusted: a run document is written by whoever holds it, and a
    `considered` that is not a whole number tells us nothing, so it is treated
    as *not an aggregate* rather than as a reason to raise — this is a reading,
    and a reading that refuses a document cannot report on it.

    `considered` is also **checked against its own parts.** `as_metadata()`
    writes the four cells beside it and `considered` is exactly their sum, so a
    document carries the total and the addition that produced it; nothing used
    to check that the two agree. Where all four are present and do not sum to
    it, the number is not read: a total contradicted by its own parts is not a
    denominator, and reading it would put a figure in a sentence that the same
    document disproves. Where they are absent it is read as before — the cells
    are not what identifies an aggregate, `considered` is. (F-4, the second
    0.17.0 delta-pass)
    """
    value = verdict.score.metadata.get("considered")
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    # A negative count is refused for the reason a `bool` is: it is arithmetic
    # that cannot have happened, and "-5 of 2 cases counted" is a sentence
    # nobody can act on.
    if value < 0:
        return None
    cells: list[int] = []
    for name in _CELLS:
        cell = verdict.score.metadata.get(name)
        if isinstance(cell, bool) or not isinstance(cell, int):
            # One cell missing or not a number and the addition cannot be done
            # at all, which is not the same as an addition that disagrees.
            break
        cells.append(cell)
    else:
        if sum(cells) != value:
            return None
    return value


#: The four cells of the confusion matrix, as `Matrix.as_metadata()` writes
#: them. Their sum is `considered` by construction, which makes them the one
#: check on it a single verdict can carry out on its own.
_CELLS = (
    "true_positive",
    "false_positive",
    "true_negative",
    "false_negative",
)


#: Every count `Matrix.as_metadata()` writes for a case it left out. Named in
#: full rather than derived, because the set is the rule: a case leaves the
#: denominator for exactly these reasons and each one moves the score.
#:
#: In the order a sentence names them, which is not the order the matrix writes
#: them: a case that could not be judged is the exclusion the denominator trap
#: is made of, so it is read first, and the two exclusions a suite declares on
#: purpose come last.
_EXCLUSIONS = (
    "errored_excluded",
    "suspended_excluded",
    "unlabelled_excluded",
    "canary_excluded",
    "calibration_excluded",
    "reviewed_excluded",
    "not_asked_excluded",
    "not_applicable_excluded",
)


#: Why a sampled check has no noise floor, and so no false-alarm rate: it
#: declares no `floor_standard_errors`; fewer than two of the reference's
#: samples were judged; the samples are all 0 or 1; or they are all equal. The
#: four reasons `_floor` gives for having none, in its order. (ADR 0050;
#: ADR 0090 §1.4)
type FloorAbsence = Literal["undeclared", "fewer_than_two", "binary", "tied"]

#: Which of the two terms sets the smallest drop a check reports.
type DropFrom = Literal["tolerance", "floor"]


@dataclass(frozen=True, slots=True)
class FalseWorse:
    """What a check's noise floor says about its own false alarms.

    `rate` is `P(T > w)` for a Student t with `degrees_of_freedom = K - 1`,
    where `K` is the number of the reference's samples that were judged and `w`
    the declared width: the rate at which a run of an unchanged system reports
    this check worse past its floor. It does not depend on the true
    dispersion, which nobody knows, and holds under assumptions every surface
    states beside it: the judged samples are independent and roughly normal,
    and a run is as noisy as the reference. It is an average over the
    references one could have promoted, not the rate of the one promoted.
    (ADR 0050, decision 1 as corrected 2026-10-21; ADR 0090 §1)

    `bound` is true where the tolerance is wider than the floor: the tolerance
    is tried first and can only report fewer movements, so `rate` is then an
    upper bound. No estimate of the rate with the tolerance is made.
    (ADR 0090, decision b)

    `replayed` is true where the reference's samples were judged again over
    stored answers (`rejudged_from`): they vary less than a live run's, so the
    floor is narrower than the live noise warrants and the true rate is higher
    than `rate`. (ADR 0050, the fifth item)

    `smallest_drop` is the smallest drop of the score this check reports,
    `max(tolerance, floor)`, read from the rule and exact; `drop_from` names
    which term set it. It is not what the check detects: a real worsening of
    about that size is reported about half the time. `flips_at` is the
    distance from the reference's score down to the threshold where that is
    nearer than `smallest_drop`: a drop past it is a failure, reported
    whatever its size. (ADR 0090 §2, decision c)

    Where `absent` names a reason, there is no floor and nothing above is
    stated: every number is `None`. (ADR 0090 §1.4)

    `reference_sd` is the standard deviation the floor is computed from, and
    `run_sd` the same of this run's judged samples, `None` where fewer than
    two were. The second enters no number here: the floor is the
    reference's, never the run's (ADR 0006 §5). One check's two deviations
    are too few samples to say which side is noisier; `RunNoise` says it
    for the run. (ADR 0090 §4, as amended 2026-12-17)
    """

    rate: float | None = None
    degrees_of_freedom: int | None = None
    bound: bool = False
    replayed: bool = False
    smallest_drop: float | None = None
    drop_from: DropFrom | None = None
    flips_at: float | None = None
    absent: FloorAbsence | None = None
    reference_sd: float | None = None
    run_sd: float | None = None


#: Whether the run varied more than its reference: it did, it was not
#: detected, or it cannot be assessed. `not_detected` is not *as noisy as*.
type RunNoiseState = Literal["noisier", "not_detected", "not_assessable"]

#: Why it cannot be: fewer than `signed_ranks.FEWEST_CASES` cases could be
#: read, once the checks that cannot be are left out.
type NoiseUnread = Literal["too_few_cases"]


@dataclass(frozen=True, slots=True)
class RunNoise:
    """Whether this run's samples varied more than the reference's, over the
    whole run. Every stated rate assumes they did not, so where `state` is
    `noisier` the rates and the expected count understate.

    One number per case, the sum over its checks of the log of the ratio of
    the two variances, and a one-sided signed-rank test on the cases
    (`signed_ranks.leans_above`). Where the two sides are equally noisy and
    the cases independent, it says `noisier` in at most 5% of runs, however
    the noise is shaped and however the checks of one case move together.
    Checks of one case make one number, so they never count as evidence
    twice. (ADR 0090 §4, as amended 2026-12-17)

    `cases` is how many cases gave a number other than zero. `reason` is set
    where `state` is `not_assessable`, and only there.

    A check whose samples are all equal on one side has no ratio and is left
    out of it. `only_in_run` counts those that varied in the run and not in
    the reference, `only_in_reference` the other way round: facts, with no
    probability, and chance alone gives a few of each.

    `unequal_samples` counts the checks left out because they were not judged
    the same number of times on the two sides: an unjudged sample on one of
    them is enough. Such a check is in neither count above, since more samples
    vary more often."""

    state: RunNoiseState = "not_assessable"
    reason: NoiseUnread | None = "too_few_cases"
    cases: int = 0
    only_in_run: int = 0
    only_in_reference: int = 0
    unequal_samples: int = 0


@dataclass(frozen=True, slots=True)
class ExpectedFalseWorse:
    """How many checks with a noise floor a run of an unchanged system is
    expected to report worse: `count` of `of`. `bounded` of them state an upper
    bound, so where it is not zero `count` is one too; `replayed` says some
    reference's samples came from a replay, and the true count is then higher.
    Flips and checks with no floor are not in it. (ADR 0090, decision d)

    `noise` is whether the run varied more than the reference, which the
    rates assume it did not. (ADR 0090 §4, as amended 2026-12-17)"""

    count: float = 0.0
    of: int = 0
    bounded: int = 0
    replayed: bool = False
    noise: RunNoise = RunNoise()


@dataclass(frozen=True, slots=True)
class Denominator:
    """The cases an aggregate counted, out of the cases it saw, and why the rest
    were left out.

    `excluded` holds only the non-zero counts, keyed by the metadata name, in
    `_EXCLUSIONS` order: a renderer that walks it names every exclusion there
    was and nothing that did not happen, which is what lets a run with none say
    nothing at all.
    """

    considered: int
    excluded: tuple[tuple[str, int], ...] = ()
    #: Cases counted although they could not be judged, each as not passed:
    #: a pass rate's, which keeps them in `considered` where a matrix leaves
    #: them out. `0` for every other aggregate. (`PassRate`)
    errored_counted: int = 0

    @property
    def seen(self) -> int:
        return self.considered + sum(count for _, count in self.excluded)


def denominator(verdict: Verdict) -> Denominator | None:
    """What the aggregate behind `verdict` was computed over, or `None` where
    the verdict is not an aggregate.

    One reading of the numbers `Matrix.as_metadata()` writes, for the renderers
    that state them in a sentence, so that "43 of 50" is one sum wherever it is
    printed. A count that
    is not a whole number is skipped rather than raised on, for the reason
    `considered_cases` gives.

    An exclusion that is **negative** takes the whole reading down rather than
    being skipped, and the asymmetry with a non-integer one is the point: a
    string tells us nothing and is ignorable, while `-7` is a number that makes
    `seen` smaller than `considered` and produced "43 of 36 cases counted; -7
    could not be judged." — two numbers that add up and cannot both be true.
    (F-4, the second 0.17.0 delta-pass)
    """
    considered = considered_cases(verdict)
    if considered is None:
        return None
    excluded: list[tuple[str, int]] = []
    for key in _EXCLUSIONS:
        value = verdict.score.metadata.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            continue
        if value < 0:
            return None
        if value:
            excluded.append((key, value))
    counted_errored = verdict.score.metadata.get("errored_counted", 0)
    if (
        isinstance(counted_errored, bool)
        or not isinstance(counted_errored, int)
        or not 0 <= counted_errored <= considered
    ):
        counted_errored = 0
    return Denominator(considered, tuple(excluded), counted_errored)


@dataclass(frozen=True, slots=True)
class CaseCount:
    """How many cases a run holds, and how many of them nobody judged.

    The two numbers an aggregate's own denominator can be checked against, read
    off the run rather than off the aggregate that is making the claim. A value
    rather than the `Run` itself so that `denominator` stays a function of
    numbers and the core keeps one direction of dependency. (F-4, the second
    0.17.0 delta-pass)
    """

    held: int
    suspended: int


def case_count(run: Run) -> CaseCount:
    """What `run` can be asked about any aggregate's denominator."""
    return CaseCount(
        held=len(run.results),
        suspended=sum(1 for case in run.results if case.suspended),
    )


def checked_denominator(verdict: Verdict, cases: CaseCount) -> Denominator | None:
    """`denominator(verdict)`, refused where the run it came from disproves it.

    Two checks, and both are arithmetic the run can settle on its own:

    1. a whole-run aggregate saw every case the run holds, so `seen` must equal
       `held`. A `considered` of 50 beside a 7-case exclusion, in a run of 50,
       was accepted and printed "50 of 57 cases counted" — a denominator larger
       than the suite it was measured on;
    2. a suspended case has no verdict, so no aggregate can have counted it:
       `considered` cannot exceed the cases that were not suspended. This is
       the one that caught the sentence worth catching — "All 20 cases
       counted." over a run where five were set aside.

    **The first check does not apply to a grouped aggregate**, and the exception
    is load-bearing rather than cautious: a `by_group` aggregate is computed
    over its own group's cases alone, so its `seen` is *meant* to be smaller
    than the run. A stored run records no group per case — which is why
    `split_grouped_name` exists at all — so the run cannot settle this one, and
    checking it anyway would strip the sentence from every grouped figure in
    every report. The second check still holds there, as an upper bound: a
    group's unsuspended cases cannot outnumber the run's.

    Refused means **not read**, never raised: a reading that refuses a document
    cannot report on it, which is `considered_cases`' rule and the reason the
    contradicted figure simply loses its clause rather than taking the report
    down with it. What it does not do is decide comparability — a denominator
    nobody can read is absent, and an absent one has always compared. That is
    the question this pass left open, not one it answers. (F-4, the second
    0.17.0 delta-pass)
    """
    counted = denominator(verdict)
    if counted is None:
        return None
    _, group = split_grouped_name(verdict.score.name)
    if group is None and counted.seen != cases.held:
        return None
    if counted.considered > cases.held - cases.suspended:
        return None
    return counted


def _denominator_moved(now: Verdict, before: Verdict) -> bool:
    """True where two aggregates **counted** different numbers of cases,
    whatever moved the count: a case that dropped out of being judged, or a
    case the suite added.

    Until 2026-11-30 it also asked that the two had *seen* the same number of
    cases, a guard against firing on a suite that grew, and a grown suite's
    aggregates were compared as a movement: 26 cases against 38 read as a
    regression and exited 1, on a hand-written agent with a suite of its own.
    Two scores over different case sets are not a movement (ADR 0012 §3, as
    amended that day), so the guard is withdrawn, and its cost is the one the
    amendment states. Both sides must be aggregates and both numbers known: a
    reference written before aggregates recorded their matrix has no
    `considered`, and an absence is not a difference.
    """
    here, there = considered_cases(now), considered_cases(before)
    return here is not None and there is not None and here != there


#: The aggregates `compare` recounts on the common cases, by the word their
#: verdict's `check_type` records: the five digline ships, whose code is this
#: package's. A check of the suite's own is said and not computed. The formula
#: is each class's own, called on the common cases, so it is written once.
#: (ADR 0078 §3)
_RECOUNTED: dict[str, Callable[[float], RunAssertion]] = {
    "precision": lambda bar: Precision(over="", threshold=bar, tolerance=0.0),
    "recall": lambda bar: Recall(over="", threshold=bar, tolerance=0.0),
    "accuracy": lambda bar: Accuracy(over="", threshold=bar, tolerance=0.0),
    "f1": lambda bar: F1(over="", threshold=bar, tolerance=0.0),
    "pass_rate": lambda bar: PassRate(over="", threshold=bar, tolerance=0.0),
}


def _judged_outcomes(
    run: Run, verdict: Verdict, group: str | None, *, labelled: bool
) -> dict[str, CaseOutcome]:
    """The cases `verdict`'s aggregate counted in `run` and judged, each as the
    aggregate saw it, by case id: held, set aside on no count (canary,
    calibration, reviewed, suspended, not asked), judged by the check `over`
    names, and marked where the formula needs a mark. For a grouped aggregate,
    its group's. Read from the document alone. (ADR 0078 §2)"""
    over = verdict.over
    counted: dict[str, CaseOutcome] = {}
    for case in run.results:
        if (
            case.canary
            or case.calibration is not None
            or case.reviewed is not None
            or case.suspended is not None
            or (group is not None and case.group != group)
            or (labelled and case.label is None)
        ):
            continue
        judged = next((v for v in case.verdicts if v.assertion_id == over), None)
        # Absent is a case not asked the check; in error, one not judged; not
        # applicable, one the aggregate leaves out. (ADR 0092 §2)
        if judged is None or judged.status not in ("pass", "fail"):
            continue
        counted[case.case_id] = CaseOutcome(case.case_id, case.label, judged)
    return counted


def _recount(
    run: Run, baseline: Run, now: Verdict, before: Verdict
) -> tuple[Common | None, Uncounted | None]:
    """The aggregate on the cases both runs judged, or why it is not computed.

    `None` and `None` where the two sides judged no case in common, or the
    common cases leave the formula an empty denominator: nothing to measure,
    and the delta stays as it was. (ADR 0078 §2, §3)"""
    if now.over is None:
        return None, "unlabelled_run"
    if before.over is None:
        return None, "unlabelled_reference"
    kind = now.check_type
    formula = _RECOUNTED.get(kind or "")
    if formula is None or before.check_type != kind:
        return None, "own"
    _, group = split_grouped_name(now.score.name)
    labelled = kind != "pass_rate"
    here = _judged_outcomes(run, now, group, labelled=labelled)
    there = _judged_outcomes(baseline, before, group, labelled=labelled)
    shared = sorted(here.keys() & there.keys())
    if not shared:
        return None, None
    aggregate = formula(now.threshold)
    recounted_now = aggregate([here[case] for case in shared])
    recounted_before = aggregate([there[case] for case in shared])
    if recounted_now.score.score is None or recounted_before.score.score is None:
        return None, None
    return (
        Common(len(shared), recounted_now.score.score, recounted_before.score.score),
        None,
    )


def unapplied_passes(run: Run, verdict: Verdict) -> int:
    """How many cases `verdict`'s aggregate counted as passed that are read as
    not applicable: those of a run written before schema 27, whose `EachStep`
    recorded a pass where its rule applied to no step. Zero for an aggregate a
    digline that knows the word computed. (ADR 0092 §9)"""
    if verdict.over is None or verdict.score.score is None:
        return 0
    _, group = split_grouped_name(verdict.score.name)
    return sum(
        1
        for case in run.results
        if not case.canary
        and case.calibration is None
        and case.reviewed is None
        and (group is None or case.group == group)
        and any(
            v.assertion_id == verdict.over and v.recorded_pass is not None
            for v in case.verdicts
        )
    )


def recount_common(
    run: Run, other: Run, now: Verdict, before: Verdict
) -> Common | None:
    """`now`, `run`'s aggregate, and `before`, `other`'s, recounted on the
    cases both runs judged, or `None` where it is not computed. What `diff`
    reads where one side is a partial measurement. (ADR 0078 §6)"""
    return _recount(run, other, now, before)[0]


def _on_common(common: Common, now: Verdict, before: Verdict) -> tuple[Outcome, str]:
    """The outcome on the common cases, read as any delta is: a flip on each
    side's own threshold, then the tolerance, then the sign. Its reason ends
    on both whole-run figures. (ADR 0078 §4)"""
    was, is_now = f"{common.score_before:.6f}", f"{common.score_now:.6f}"
    on = f"on the {common.cases} cases both runs judged"
    passes_now = meets(common.score_now, now.threshold)
    passed_before = meets(common.score_before, before.threshold)
    moved = at_precision(common.score_now - common.score_before)
    tolerance = tolerance_or_zero(now.tolerance)
    outcome: Outcome
    if passes_now != passed_before:
        outcome = "improved" if passes_now else "regressed"
        why = (
            f"{on}, outcome flipped from '{'pass' if passed_before else 'fail'}' "
            f"to '{'pass' if passes_now else 'fail'}', the score from {was} to "
            f"{is_now}"
        )
    elif within(abs(moved), tolerance):
        outcome = "unchanged"
        why = f"{on}, delta {moved:+.6f} within tolerance {tolerance:.6f}"
    elif moved < 0:
        outcome = "regressed"
        why = f"{on}, score dropped from {was} to {is_now}"
    else:
        outcome = "improved"
        why = f"{on}, score rose from {was} to {is_now}"
    return outcome, why + _whole_runs(now, before)


def _whole_runs(now: Verdict, before: Verdict) -> str:
    """Both whole-run figures, each with the cases it counted. (ADR 0078 §5)"""
    assert now.score.score is not None and before.score.score is not None
    return (
        f" (whole runs: {before.score.score:.6f} over {counted_cases(before)} "
        f"-> {now.score.score:.6f} over {counted_cases(now)})"
    )


def _causes(run: Run, baseline: Run, now: Verdict, before: Verdict) -> Causes:
    """What moved the count. Cases held by one run and not the other, of the
    aggregate's group where it has one and both runs record groups, and the
    cases each side's aggregate could not judge. (ADR 0078 §5)"""
    _, group = split_grouped_name(now.score.name)
    by_group = group is not None and all(
        any(c.group is not None for c in r.results) for r in (run, baseline)
    )

    def held(r: Run) -> set[str]:
        return {c.case_id for c in r.results if not by_group or c.group == group}

    here, there = held(run), held(baseline)
    return Causes(
        added=len(here - there),
        removed=len(there - here),
        errored_now=_errored_excluded(now),
        errored_before=_errored_excluded(before),
        not_applicable_now=_left_out(now, "not_applicable_excluded"),
        not_applicable_before=_left_out(before, "not_applicable_excluded"),
        unapplied_now=unapplied_passes(run, now),
        unapplied_before=unapplied_passes(baseline, before),
    )


def _errored_excluded(verdict: Verdict) -> int:
    return _left_out(verdict, "errored_excluded")


def _left_out(verdict: Verdict, key: str) -> int:
    value = verdict.score.metadata.get(key, 0)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return 0
    return value


def counted_cases(verdict: Verdict) -> int | None:
    """The cases an aggregate counted, with a label or without one, or `None`
    where the verdict is not an aggregate.

    Public beside `considered_cases`, for its reason: the report and `explain`
    print the pair of numbers an incomparability is stated in, and they print
    this one. `considered` is the matrix's four cells, and an aggregate over raw scores,
    which needs no label, files every case it counted under
    `unlabelled_excluded` instead: its `considered` is `0` whatever it counted.
    For an aggregate that counts a matrix the two are the same number, because
    `Suite` refuses a case with no label as soon as one does. A count that is
    not a whole number, or is negative, is read as none, as `denominator`
    reads one. (ADR 0012 §3, amended 2026-10-26)
    """
    considered = considered_cases(verdict)
    if considered is None:
        return None
    unlabelled = verdict.score.metadata.get("unlabelled_excluded", 0)
    if (
        isinstance(unlabelled, bool)
        or not isinstance(unlabelled, int)
        or unlabelled < 0
    ):
        unlabelled = 0
    return considered + unlabelled


def _counted_moved(now: Verdict, before: Verdict) -> bool:
    """`_denominator_moved`, read on the cases counted with or without a label.

    Asked only of a score that **rose**, never of one that fell: a moved
    denominator may withdraw a claim of improvement, never a claim of getting
    worse. For an aggregate that counts a matrix it answers what
    `_denominator_moved` answers, which is read in both directions as before.
    (ADR 0012 §3, amended 2026-10-26)
    """
    here, there = counted_cases(now), counted_cases(before)
    return here is not None and there is not None and here != there


def _incomparable_clause(now: Verdict, before: Verdict, unapplied: int = 0) -> str:
    """The clause a reason earns once `_denominator_moved` is true, appended to
    whatever said what the two scores did.

    A function because two branches say it — a score that moved, and a gate that
    flipped from `fail` to `pass` — and one fact said in two wordings is a fact
    the reader has to reconcile before believing either. `Noise.beyond` is the
    same shape for the same reason. (the delta-pass over 0.15.2)

    `unapplied` is how many of the cases the two figures counted are passes
    recorded before schema 27 where the check did not apply. The counts can
    then be equal and the measurements still two, so it says those instead.
    (ADR 0092 §9)
    """
    if unapplied and counted_cases(now) == counted_cases(before):
        return (
            f", but {unapplied} of the cases they counted as passed "
            f"{'is one' if unapplied == 1 else 'are ones'} the check did not "
            "apply to: the two are not the same measurement"
        )
    return (
        f", but it was measured over {counted_cases(now)} cases against "
        f"{counted_cases(before)} in the reference: the two are not the same "
        "measurement"
    )


def _noise(verdict: Verdict) -> Noise:
    score = verdict.score
    if not score.sampled:
        return Noise()
    # Tied samples on the score itself are not a floor (ADR 0006 §6): the one
    # point they cover is a delta of zero, which the tolerance answers first,
    # so the outcome is the same either way, and printing `x-x across 5
    # samples` would report as measured an interval the rule says is not there.
    # Only *on the score*: an aggregate's recorded score and its interval are
    # computed apart (ADR 0006), so its slices can tie away from that score,
    # and that interval excuses a movement, so it stays. All three
    # values are at storage precision — the interval rounded by `Score`, the
    # score by `Verdict` — so `==` is exact. (#602)
    if score.sample_min == score.sample_max == score.score:
        return Noise()
    return Noise(score.sample_min, score.sample_max, len(score.samples))


def asked_samples(verdict: Verdict) -> int | None:
    """How many samples the suite asked for, as the verdict's record says it.

    `metadata["samples"]`, which the fold writes as every sample asked for,
    judged or not, and never the judged values' count: that one is
    `len(score.samples)`, and reading it here would make a missing sample
    invisible in exactly the sentence that is meant to name it. `None` where
    the record says nothing, which is an unsampled check. (#656)
    """
    asked = verdict.score.metadata.get("samples")
    if isinstance(asked, int) and not isinstance(asked, bool):
        return asked
    return None


def _spread(judged: Sequence[float]) -> float:
    """The judged samples' standard deviation, at storage precision: the number
    printed beside the floor, so a reader who rebuilds the interval from the
    sentence gets the interval the sentence states, digit for digit. (ADR 0050,
    the fourth item)"""
    return at_precision(stdev(judged))


def _half_width(width: float, spread: float, count: int) -> float:
    """`width * sqrt(2) * s / sqrt(K)`: how far either side of the reference's
    score the floor reaches. (ADR 0050, decision 1 as amended 2026-10-21)"""
    return width * math.sqrt(2) * spread / math.sqrt(count)


def _floor_absence(before: Verdict) -> FloorAbsence | None:
    """Why the reference's samples give no floor, whatever width is declared,
    or `None` where they give one. The three reasons on the data, in the order
    `_floor` tries them; the fourth, a width not declared, is on the rule and
    read where the rule is. One place, so the floor and the reading of its
    false alarms cannot give a check two different reasons. (ADR 0090 §1.4)"""
    score = before.score
    judged = score.samples
    if len(judged) < 2:
        return "fewer_than_two"
    if not score.sample_means and all(value in (0.0, 1.0) for value in judged):
        return "binary"
    if _spread(judged) == 0:
        return "tied"
    return None


def false_worse(now: Verdict, before: Verdict, *, replayed: bool) -> FalseWorse | None:
    """What this check's noise floor says about its own false alarms, read from
    the reference's samples and the rule in force. `None` where the reference's
    verdict was not sampled or has no score: there is no question to answer.
    `replayed` is whether the reference's samples came from a replay.
    (ADR 0090)"""
    score = before.score
    if not score.sampled or score.score is None:
        return None
    width = now.floor_standard_errors
    absent: FloorAbsence | None = (
        "undeclared" if width is None else _floor_absence(before)
    )
    if absent is not None or width is None:
        return FalseWorse(absent=absent or "undeclared")
    judged = score.samples
    tolerance = tolerance_or_zero(now.tolerance)
    half = _half_width(width, _spread(judged), len(judged))
    # The tolerance is tried first, so where it is wider it decides every
    # same-side movement the floor would have, and more: the floor's rate is
    # then an upper bound, and the smallest drop reported is the tolerance.
    bound = tolerance > half
    smallest = at_precision(max(tolerance, half))
    # A drop through the threshold is a flip, reported whatever its size, so
    # where the reference passes nearer to its threshold than the smallest
    # drop, a smaller drop is reported too. (ADR 0090 §2)
    gap = at_precision(score.score - now.threshold) if before.status == "pass" else None
    return FalseWorse(
        rate=at_precision(upper_tail(width, len(judged) - 1)),
        degrees_of_freedom=len(judged) - 1,
        bound=bound,
        replayed=replayed,
        smallest_drop=smallest,
        drop_from="tolerance" if bound else "floor",
        flips_at=gap if gap is not None and 0 <= gap < smallest else None,
        reference_sd=_spread(judged),
        run_sd=_spread(now.score.samples) if len(now.score.samples) > 1 else None,
    )


def _run_noise(deltas: Sequence[AssertionDelta]) -> RunNoise:
    """Whether the run varied more than the reference, over the checks of the
    system that declare a noise floor and have two judged samples or more on
    both sides, and as many on one as on the other. (ADR 0090 §4, as amended
    2026-12-17)

    **Every way a check is left out reads the two sides alike.** The test
    rests on one property: with equal noise, swapping the run and the
    reference changes nothing. A check left out for what the reference alone
    shows would break it, and the run would look noisier by construction.
    So a check leaves where its samples give no floor **on either side**, by
    the reference's own rule: all equal, or all 0 or 1, where the variance
    is the mean's and says nothing of its own. And it leaves where the two
    sides were not judged the same number of times, whichever has fewer. The
    width is the rule's, not the samples'.
    """
    by_case: dict[str, list[float]] = {}
    only_in_run = only_in_reference = unequal = 0
    for delta in deltas:
        now, before = delta.current, delta.baseline
        if (
            delta.scope != "case"
            or delta.instrument
            or delta.incomparable
            or now is None
            or before is None
            or now.floor_standard_errors is None
            or now.score.score is None
            or before.score.score is None
        ):
            continue
        if len(now.score.samples) != len(before.score.samples):
            unequal += 1
            continue
        if len(now.score.samples) < 2:
            continue
        run, reference = _spread(now.score.samples), _spread(before.score.samples)
        only_in_run += run > 0 and reference == 0
        only_in_reference += reference > 0 and run == 0
        if _floor_absence(now) is not None or _floor_absence(before) is not None:
            continue
        # ln(s²_run / s²_ref), as a difference so that the two sides swapped
        # give the same number with the other sign, to the last bit.
        by_case.setdefault(delta.case_id, []).append(
            2 * (math.log(run) - math.log(reference))
        )
    # At storage precision, so a case whose checks cancel out reads as zero
    # and two cases that moved alike tie, whatever the last bits say.
    values = [at_precision(math.fsum(logs)) for logs in by_case.values()]
    leans = leans_above(values)
    state: RunNoiseState = (
        "not_assessable" if leans is None else "noisier" if leans else "not_detected"
    )
    return RunNoise(
        state=state,
        reason="too_few_cases" if leans is None else None,
        cases=sum(1 for value in values if value != 0),
        only_in_run=only_in_run,
        only_in_reference=only_in_reference,
        unequal_samples=unequal,
    )


def _floor(now: Verdict, before: Verdict) -> tuple[Noise, str]:
    """A case's floor, and the clause that says why there is none.

    The dispersion of the **movement** between two means, `sqrt(2) * s /
    sqrt(K)` with `s` and `K` from the baseline's judged samples, times the
    width the judged run's check declares, either side of the baseline's score
    (ADR 0050, the first decision, as amended 2026-10-21: what is judged is a
    difference of two means, whose dispersion is `sqrt(2)` times one mean's).
    The samples are the baseline's, never this run's (ADR 0006 §5); the width
    is the rule in force, so a width withdrawn takes the floor with it (the
    second decision).

    No floor, and the tolerance alone decides, where: the check declares no
    width; the verdict was not sampled; fewer than two samples were judged, so
    a standard deviation is not defined, which no ADR names; the samples are
    binary, read off the samples as ADR 0050's *Context* reads them, not off
    the check's kind, and `sample_means` is the exception it names; or they are
    all equal, so their dispersion is zero. The clause is for the reason of a
    movement that gets reported, and says the permanent fact that explains it:
    nothing about when the rule changed.
    """
    score = before.score
    width = now.floor_standard_errors
    if not score.sampled or score.score is None:
        return Noise(), ""
    if width is None:
        # The break, explained where it shows: a movement today's range would
        # have excused is reported, and the two facts that say why are on the
        # data and on the configuration. Silent where the range would not have
        # covered it either, because then nothing changed for this movement.
        reach = _noise(before)
        if (
            reach.known
            and now.score.score is not None
            and reach.covers(now.score.score)
        ):
            return Noise(), (
                f", {reach.inside()}, and this check declares no noise floor"
            )
        return Noise(), ""
    judged = score.samples
    absent = ", and no noise floor applies: "
    match _floor_absence(before):
        case "fewer_than_two":
            return Noise(), (
                absent + "fewer than two of the baseline's samples were judged, so "
                "their dispersion is not defined and the tolerance decides"
            )
        case "binary":
            return Noise(), (
                absent + "the baseline's samples are all 0 or 1, so the tolerance "
                "decides (ADR 0050: a binary check is the tolerance's business)"
            )
        case "tied":
            return Noise(), (
                absent + "the baseline's samples are all equal, so their dispersion "
                "is zero and the tolerance decides"
            )
        case None | "undeclared":
            pass
    spread = _spread(judged)
    half = _half_width(width, spread, len(judged))
    return (
        Noise(
            at_precision(score.score - half),
            at_precision(score.score + half),
            len(judged),
            width=width,
            sd=spread,
            judged=judged,
            asked=asked_samples(before),
        ),
        "",
    )


def compare(run: Run, baseline: Run, *, across_kinds: bool = False) -> Comparison:
    """Compare `run` against `baseline`.

    Rule order is deliberately non-commutative:

    1. present on one side only -> `new` / `missing`
    2. either side in error -> `errored`
    2a. either side not applicable -> `unchanged`, and `regressed` where the
       check did not apply in the baseline and fails here. An aggregate on one
       side only -> `not_compared` (ADR 0092 §7)
    3. the outcome flipped (pass <-> fail) -> `regressed` / `improved`,
       **regardless of tolerance**: a flipped outcome is never noise
    4. otherwise a numeric comparison against the tolerance

    Rule 2 upholds the constraint that `error` is neither green nor a
    regression: an error reported as a regression would fail a PR for the wrong
    reason, and one reported as `unchanged` would hide a suite that stopped
    working.

    The tolerance used is the current run's. Comparing two runs with different
    tolerances is legitimate and is in fact the interesting case — seeing the
    effect of a configuration change — but `promote_baseline` will refuse to
    promote the result until the configuration matches again.

    Comparing across tenants raises `DifferentTenantsError`. Two perimeters
    produce numbers on the same
    scale, so the mistake is arithmetically valid and factually nonsense — one
    end customer's results read as another's history.

    Comparing a projected document with one that is not raises too, as
    `DifferentRegimesError`. One side names its cases by token and the other by
    text, so every case would pair as `new` plus `missing`, which exits 0: a
    regression read against the projected reference disappeared. **It does not
    close the other shape of the same failure**: two projections minted from
    different tables both declare `projected`, and nothing in a document says
    which table minted it. That is ADR 0036's question, and it is open.
    (Delta-pass over 0.25.0, F-1)

    A round of `rejudge --reviewed` raises `UnpairableRunError`, and so do two
    runs of two kinds, one that asked the system and one whose answers were
    given before it. (ADR 0067 §1 (d), ADR 0089 §4) `across_kinds` is for a
    promotion, which reads the pins of the reference it replaces, and replaces
    one of the other kind as it replaces any: no verdict is read from it.

    Comparing across *environments* does not raise, and must not: running the
    staging suite against the production baseline is the pre-release check the
    whole product exists for. Both environments are reported on the
    `Comparison` so a reader can see what was held against what.

    A redacted run compares against a complete baseline: everything read here —
    score, status, threshold, tolerance, identity — survives redaction. The
    `Comparison` returned, however, holds the verdicts it was given, so it
    inherits the payload of its inputs.
    """
    if run.tenant != baseline.tenant:
        raise DifferentTenantsError(
            f"cannot compare across tenants: run is {run.tenant!r}, "
            f"baseline is {baseline.tenant!r}"
        )
    if run.projected != baseline.projected:
        raise DifferentRegimesError(
            "cannot compare a projected document with one that is not: "
            f"the run is {_regime(run)} and the baseline is {_regime(baseline)}. "
            "One names its cases by token and the other by text, so no case "
            "would meet its counterpart, and a regression would read as new "
            "plus missing"
        )
    if not across_kinds:
        refuse_unpairable(run, baseline)
    current, previous = index_verdicts(run), index_verdicts(baseline)
    # Which cases watch the model, as **this run** declares it. The baseline is
    # read only for a case that is no longer in the run at all, so that a flag
    # flipped between the two is read from the side being judged. (ADR 0016 §1)
    canaries = {case.case_id for case in run.results if case.canary}
    canaries |= {
        case.case_id
        for case in baseline.results
        if case.canary and case.case_id not in {c.case_id for c in run.results}
    }
    # The same reading for the calibration case, and for the same reason.
    calibrated = {case.case_id for case in run.results if case.calibration is not None}
    calibrated |= {
        case.case_id
        for case in baseline.results
        if case.calibration is not None
        and case.case_id not in {c.case_id for c in run.results}
    }
    # And for a reviewed answer, for the calibration case's reason.
    reviewed = {case.case_id for case in run.results if case.reviewed is not None}
    reviewed |= {
        case.case_id
        for case in baseline.results
        if case.reviewed is not None
        and case.case_id not in {c.case_id for c in run.results}
    }
    deltas: list[AssertionDelta] = []

    for key in sorted(current.keys() | previous.keys()):
        scope, case_id, _identity, _ = key
        now, before = current.get(key), previous.get(key)
        # The key carries identity; the delta carries the readable name.
        named = now if now is not None else before
        assert named is not None
        assertion = named.score.name

        if before is None:
            assert now is not None
            deltas.append(
                AssertionDelta(
                    case_id,
                    assertion,
                    "new",
                    scope,
                    now,
                    None,
                    None,
                    "absent from the baseline",
                    canary=case_id in canaries,
                    calibration=case_id in calibrated,
                    reviewed=case_id in reviewed,
                )
            )
            continue
        if now is None:
            deltas.append(
                AssertionDelta(
                    case_id,
                    assertion,
                    "missing",
                    scope,
                    None,
                    before,
                    None,
                    "present in the baseline but not in this run",
                    canary=case_id in canaries,
                    calibration=case_id in calibrated,
                    reviewed=case_id in reviewed,
                )
            )
            continue

        if now.status == "error" or before.status == "error":
            side = "in this run" if now.status == "error" else "in the baseline"
            culprit = now if now.status == "error" else before
            deltas.append(
                AssertionDelta(
                    case_id,
                    assertion,
                    "errored",
                    scope,
                    now,
                    before,
                    None,
                    f"assertion errored {side}: {culprit.reason}",
                    canary=case_id in canaries,
                    calibration=case_id in calibrated,
                    reviewed=case_id in reviewed,
                )
            )
            continue

        if "not_applicable" in (now.status, before.status):
            both = now.status == before.status
            outcome, why = _not_applicable(scope, now, before)
            deltas.append(
                AssertionDelta(
                    case_id,
                    assertion,
                    outcome,
                    scope,
                    now,
                    before,
                    None,
                    why,
                    # An aggregate with a figure on one side alone counted from
                    # nothing on the other: the two are not compared, and the
                    # row is in the block that says so. (ADR 0078)
                    denominator_moved=scope == "run" and not both,
                    stopped_applying=scope == "case" and _stopped(now, before),
                    started_applying=scope == "case" and _stopped(before, now),
                    canary=case_id in canaries,
                    calibration=case_id in calibrated,
                    reviewed=case_id in reviewed,
                )
            )
            continue

        # Past this point both statuses are pass or fail, so both scores are
        # numeric: Verdict.__post_init__ guarantees it.
        assert now.score.score is not None and before.score.score is not None
        # Cases one of the two figures counted as passed and that are read as
        # not applicable: the figures then count two different things, however
        # many each counted. (ADR 0092 §9)
        unapplied = (
            unapplied_passes(run, now) + unapplied_passes(baseline, before)
            if scope == "run"
            else 0
        )
        # Rounded where it is computed, not where it is tested (ADR 0009 §4).
        # `AssertionDelta.delta` is a public field: a delta that compared as
        # 0.047619 and serialized as 0.04761900000000008 would have moved the
        # inconsistency out of the verdict and into the JSON.
        delta = at_precision(now.score.score - before.score.score)
        was, is_now = f"{before.score.score:.6f}", f"{now.score.score:.6f}"

        if now.status != before.status:
            # **A flip is not a distance**, which is ADR 0006 §6's argument one
            # register over: a flip is each side measured against *its own
            # threshold*. That decides the two directions differently, and
            # 0.15.2 wrote it here as though it decided both the same way.
            #
            # *Downward* the run is red, exits 1, and says so with the
            # denominator unmentioned — by an asymmetry, not a proof. A gate
            # reading `fail 0.666667` over three cases is not failing whatever
            # the reference counted: below a threshold of 1.0 the case that left
            # the count may have been a pass, and with it counted the gate would
            # hold. The reading stays because withdrawing it would make a run
            # *greener*, and red is the side this product chooses to be wrong
            # on. The false alarm is the price, paid knowingly, and
            # `tests/test_denominator.py` pins it.
            #
            # *Upward* it settles nothing, and this is the sentence the advisory
            # is about. `fail` over four cases to `pass` over three is the shape
            # an endpoint can produce by erroring the case it was failing: the
            # flip is true of this run — `now.status` is `pass`, and nothing
            # here touches it — while `improved` is a claim about the pair, and
            # the pair was never a comparison. So the flag is computed on the
            # way up, the row stops counting, and `compare` says which two
            # numbers of cases it is holding side by side.
            # (ADR 0012 §3, amended by the delta-pass over 0.15.2)
            #
            # No interval rides along here, and its absence is the point. A
            # flipped outcome is never within noise (ADR 0006 §6), so it was
            # not judged against an interval — and attaching one would invite
            # a reader to check the score against it and find, quite often,
            # that the score is *inside* it. `0.8 -> 0.4` across a threshold of
            # 0.5, on a check whose baseline votes ran 0.0 to 1.0, is exactly
            # that shape: reported, and inside. The delta carries what decided
            # it, and nothing that did not. The wire puts the range of the
            # reference's samples beside it as `before_interval` (#1), read off
            # the reference's verdict: the scale of the movement, not this.
            outcome = "regressed" if before.status == "pass" else "improved"
            # Read in whichever direction the denominator moved: a reference
            # that counted *fewer* cases is the same incomparability as one that
            # counted more, because what is unequal is what the two sides
            # measured and inequality has no direction. Only the flip's own
            # direction is asked about, on the line above.
            # A flip up is a rise, so the cases counted without a label are
            # asked about too. (ADR 0012 §3, amended 2026-10-26)
            flipped_incomparably = before.status == "fail" and (
                _denominator_moved(now, before)
                or _counted_moved(now, before)
                or unapplied > 0
            )
            # A flip caused by a moved threshold reads exactly like a flip
            # caused by a worse model. Saying so is the difference between a
            # reviewer blaming the prompt and a reviewer checking the config.
            if now.threshold != before.threshold:
                why = (
                    f"outcome flipped from '{before.status}' to '{now.status}', "
                    f"but the threshold moved from {before.threshold:.6f} to "
                    f"{now.threshold:.6f} — the score went from {was} to {is_now}"
                )
            else:
                why = f"outcome flipped from '{before.status}' to '{now.status}'"
            # Recounted on the cases both runs judged wherever the count
            # moved, in either direction. Down, the flip keeps its rule and the
            # line says both figures; up, the common cases decide. (ADR 0078
            # §4)
            common: Common | None = None
            uncounted: Uncounted | None = None
            if scope == "run" and (
                _denominator_moved(now, before)
                or _counted_moved(now, before)
                or unapplied
            ):
                common, uncounted = _recount(run, baseline, now, before)
            if flipped_incomparably and common is not None:
                outcome, on_common = _on_common(common, now, before)
                why += f", but {on_common}"
            elif flipped_incomparably:
                why += _incomparable_clause(now, before, unapplied)
                # A claim of improvement about a pair that counted different
                # cases is no claim. (ADR 0012 §3, as amended 2026-12-07)
                outcome = "not_compared"
            elif common is not None:
                why += f"; {_on_common(common, now, before)[1]}"
            deltas.append(
                AssertionDelta(
                    case_id,
                    assertion,
                    outcome,
                    scope,
                    now,
                    before,
                    delta,
                    why,
                    canary=case_id in canaries,
                    calibration=case_id in calibrated,
                    reviewed=case_id in reviewed,
                    denominator_moved=flipped_incomparably,
                    common=common,
                    uncounted=uncounted if flipped_incomparably else None,
                )
            )
            continue

        # The interval is the **baseline's**, never this run's. The baseline is
        # the promoted, reviewed measurement; letting a noisy new run widen its
        # own excuse is how a regression hides inside a model that got less
        # stable. (ADR 0006 §5)
        # A case's floor is the mean's dispersion where its check declares a
        # width (ADR 0050); an aggregate keeps the range, which ADR 0050 leaves
        # outside its scope, held by the test of the slices that tie away from
        # the score.
        floor, absent = (_noise(before), "") if scope == "run" else _floor(now, before)
        within_noise = False

        # Before every branch below, because it decides whether `unchanged` is
        # an answer this comparison is allowed to give at all. Two aggregates
        # computed over different numbers of cases are not the same measurement,
        # so there is no movement for a tolerance or an interval to excuse.
        # (ADR 0012 §3, amended 2026-09-18)
        # The cases counted without a label are asked about for a rise only:
        # a moved denominator may withdraw a claim of improvement, never one
        # of getting worse. (ADR 0012 §3, amended 2026-10-26)
        denominator_moved = (
            _denominator_moved(now, before)
            or (delta > 0 and _counted_moved(now, before))
            or unapplied > 0
        )

        common = uncounted = None
        if denominator_moved:
            common, uncounted = _recount(run, baseline, now, before)
        if common is not None:
            # Two different case sets, compared on the cases they share: a
            # comparison, whose outcome counts and exits as any other.
            # (ADR 0078 §4)
            moved_to, why = _on_common(common, now, before)
        elif denominator_moved:
            # Not a regression and not an improvement: the delta between two
            # different measurements is not a number about the system, and the
            # reason says why rather than quoting a tolerance that never
            # applied. Until 1.6 the outcome stayed whichever direction the
            # arithmetic pointed; that direction is still in `delta`.
            # (ADR 0012 §3, as amended 2026-12-07)
            moved_to: Outcome = "not_compared"
            why = f"score moved from {was} to {is_now}" + _incomparable_clause(
                now, before, unapplied
            )
        elif within(abs(delta), tolerance_or_zero(now.tolerance)):
            # Declared before measured, and the reason says which one spoke. A
            # tolerance is what a reviewer decided is acceptable; the interval
            # is what the system does. A reader is never left to guess which of
            # the two called this unchanged.
            moved_to = "unchanged"
            declared = tolerance_or_zero(now.tolerance)
            why = f"delta {delta:+.6f} within tolerance {declared:.6f}"
        elif floor.covers(now.score.score):
            moved_to = "unchanged"
            within_noise = True
            why = f"score moved from {was} to {is_now}, {floor.inside()}"
        elif delta < 0:
            moved_to = "regressed"
            why = f"score dropped from {was} to {is_now}{floor.beyond()}{absent}"
        else:
            moved_to = "improved"
            why = f"score rose from {was} to {is_now}{floor.beyond()}{absent}"

        # The interval rides along whichever outcome won — a regression
        # included, because "outside the range of the reference's individual
        # samples (0.85-0.95 across 5 samples)" is the sentence ADR 0006 §10
        # asks the report to print (narrowed by its note of 2026-10-07, #496),
        # and it needs the interval the movement left.
        deltas.append(
            AssertionDelta(
                case_id,
                assertion,
                moved_to,
                scope,
                now,
                before,
                delta,
                why,
                denominator_moved=denominator_moved,
                common=common,
                uncounted=uncounted,
                within_noise=within_noise,
                noise_min=floor.low,
                noise_max=floor.high,
                noise_samples=floor.count,
                noise_width=floor.width,
                noise_sd=floor.sd,
                noise_judged=floor.judged,
                noise_asked=floor.asked,
                canary=case_id in canaries,
                calibration=case_id in calibrated,
                reviewed=case_id in reviewed,
            )
        )

    # Once, over every row, rather than at the five places a delta is built:
    # the check needs the run, every branch above has already decided what the
    # row says, and a fact attached in one place cannot be forgotten by the
    # sixth branch somebody adds. (F-4, the second 0.17.0 delta-pass)
    cases = case_count(run)
    deltas = [
        delta
        if delta.current is None
        else replace(delta, counted=checked_denominator(delta.current, cases))
        for delta in deltas
    ]
    # What moved a count, on every aggregate whose count moved, whichever
    # branch decided its row. (ADR 0078 §5)
    deltas = [
        replace(delta, causes=_causes(run, baseline, delta.current, delta.baseline))
        if delta.scope == "run"
        and delta.current is not None
        and delta.baseline is not None
        and counted_cases(delta.current) is not None
        and counted_cases(delta.baseline) is not None
        and (
            counted_cases(delta.current) != counted_cases(delta.baseline)
            or unapplied_passes(run, delta.current)
            or unapplied_passes(baseline, delta.baseline)
        )
        else delta
        for delta in deltas
    ]
    # Here too, for the same reason: a fact about the pair, whatever branch
    # decided the row. (ADR 0069 §2)
    deltas = [
        replace(delta, expectation_changed=True)
        if expectation_changed(delta.current, delta.baseline)
        else delta
        for delta in deltas
    ]
    # And what each check's floor says about its own false alarms, on every
    # case row with both sides, whatever branch decided it: the rate is a fact
    # about the check against this reference, so a flip carries it as well as a
    # row the floor excused. A reference re-judged over stored answers is a
    # replay, whose samples vary less than a live run's. Not on a row about
    # the judge, which no count of the system's reads. (ADR 0090, and as
    # noted 2026-12-17)
    replayed = baseline.rejudged_from is not None
    deltas = [
        replace(
            delta,
            false_worse=false_worse(delta.current, delta.baseline, replayed=replayed),
        )
        if delta.scope == "case"
        and not delta.instrument
        and delta.current is not None
        and delta.baseline is not None
        else delta
        for delta in deltas
    ]

    # The cases the reference left out by name that this run carries: the
    # suite still declares them, and they are said as excluded rather than as
    # added. (ADR 0072 §3)
    measured = frozenset(item.case_id for item in baseline.excluded_at_promotion) & {
        case.case_id for case in run.results
    }
    cases = cases_changed(
        frozenset(case.case_id for case in baseline.results) | measured,
        frozenset(case.case_id for case in run.results),
    )
    return Comparison(
        tenant=run.tenant,
        environment=run.environment,
        baseline_environment=baseline.environment,
        suite=run.suite,
        config_changed=run.config_hash != baseline.config_hash,
        deltas=tuple(deltas),
        artifact_deltas=artifact_deltas(run, baseline),
        target_config_deltas=config_deltas(run.target_config, baseline.target_config),
        judge_config_deltas=config_deltas(run.judge_config, baseline.judge_config),
        reference_unreconciled=unreconciled(baseline),
        cases=cases,
        excluded_at_promotion=baseline.excluded_at_promotion,
        excluded_measured=tuple(sorted(measured)),
        reference_failing=not_passing(baseline),
        added_failing=tuple(
            case_id
            for case_id, _checks in not_passing(run).cases
            if case_id in cases.added
        ),
        accepted_contradictions=baseline.accepted_contradictions,
        expectations_unread=expectations_unread(run, baseline),
        # Computed whatever `config_hash` says, rather than only when it moved.
        # Gating it on the flag would make the flag the source of truth for the
        # rows and the rows the explanation of the flag, which is two answers to
        # one question; and it is `()` on an unchanged suite anyway, because
        # there is nothing for it to find.
        suite_deltas=suite_deltas(run, baseline),
        timings=timing_lines(run, baseline),
        timings_recorded=run.timings is not None,
        reference_timings_recorded=baseline.timings is not None,
    )


@dataclass(frozen=True, slots=True)
class TimingLine:
    """One declared timing, on both sides of a reading: `now` the run's,
    `before` the other side's, `None` on a side that holds none of that name.
    Never an outcome. (ADR 0077 §5)"""

    name: str
    now: TimingSummary | None
    before: TimingSummary | None


def timing_lines(run: Run, other: Run) -> tuple[TimingLine, ...]:
    """A line per timing name either run summarises, sorted by name: what
    `compare` and `diff` print, from the two documents alone. (ADR 0077 §5)"""
    now, before = run.timings or {}, other.timings or {}
    return tuple(
        TimingLine(name=name, now=now.get(name), before=before.get(name))
        for name in sorted(set(now) | set(before))
    )


def _read_digest(verdict: Verdict | None) -> str | None:
    if verdict is None:
        return None
    digest = verdict.score.metadata.get(EXPECT_DIGEST)
    return digest if isinstance(digest, str) else None


def expectation_changed(one: Verdict | None, other: Verdict | None) -> bool:
    """Whether two verdicts of one check on one case read different values
    from the case's `expect`: both carry `expect_digest`, and the two differ.

    Symmetric, so `diff()` reads it as `compare()` does. False where either
    side carries no digest: a check that reads no key, a case it was not asked
    of, or a redacted document, which carries none. (ADR 0069 §2, point 2)
    """
    left, right = _read_digest(one), _read_digest(other)
    return left is not None and right is not None and left != right


def _not_applicable(scope: Scope, now: Verdict, before: Verdict) -> tuple[Outcome, str]:
    """The outcome and the reason of a row where the check does not apply on at
    least one side, and neither side is in error: the table of ADR 0092 §7.

    Never `improved`. A failure that is gone because the case no longer reaches
    the rule is not a check that got better, so the reason names the failure
    the baseline held.
    """
    if now.status == before.status:
        return "unchanged", "the check does not apply, here or in the baseline"
    if scope == "run":
        side = "in this run" if now.status == "not_applicable" else "in the baseline"
        return (
            "not_compared",
            f"the check does not apply {side}, where it applied to no case: "
            "there is no figure to compare the other with",
        )
    if now.status == "not_applicable":
        return (
            "unchanged",
            f"the check stopped applying: '{before.status}' in the baseline, and "
            f"it does not apply here: {now.reason}",
        )
    outcome: Outcome = "unchanged" if now.status == "pass" else "regressed"
    return (
        outcome,
        f"the check started applying: it did not apply in the baseline, and "
        f"here it is '{now.status}'",
    )


def _stopped(now: Verdict, before: Verdict) -> bool:
    return now.status == "not_applicable" and before.status in ("pass", "fail")


def stopped_applying(now: Verdict | None, before: Verdict | None) -> bool:
    """Whether a check judged in `before` does not apply in `now`. False where
    either side is absent or in error. (ADR 0092 §7)"""
    return now is not None and before is not None and _stopped(now, before)


def started_applying(now: Verdict | None, before: Verdict | None) -> bool:
    """Whether a check that did not apply in `before` is judged in `now`: the
    inverse. (ADR 0092 §7)"""
    return now is not None and before is not None and _stopped(before, now)


def _reads_expectations(run: Run) -> bool:
    return any(
        _read_digest(verdict) is not None
        for case in run.results
        for verdict in case.verdicts
    )


def expectations_unread(one: Run, other: Run) -> bool:
    """Whether one side read values from its cases' `expect` and the other is
    redacted, so that whether they changed cannot be read. Symmetric.

    Only then: a redacted side beside a side that read nothing has nothing
    unread, and two redacted sides do not show that anything was read at all.
    (ADR 0069 §2, point 2)
    """
    return (one.redacted and _reads_expectations(other)) or (
        other.redacted and _reads_expectations(one)
    )


def config_deltas(now: SystemConfig, before: SystemConfig) -> tuple[ConfigDelta, ...]:
    """One delta per declared parameter, on either side, ordered by name.

    Three rules, and each of them exists to avoid reporting a change nobody
    established (ADR 0005 §5, §7):

    1. **Neither side recorded anything** — a plain-function target, or two runs
       that both predate ADR 0005 — and there is nothing to say. Absent stays
       absent, and absent is not a change.
    2. **One side recorded nothing at all**: every field is `unknown`. This is
       the legacy baseline, and it is the case that decides whether a year of
       promoted baselines has to be promoted again. It does not.
    3. **A field withheld on either side** is `unknown` too: redaction took the
       value, so whether it moved is not knowable from here — `same` would be a
       guess wearing the clothes of a finding (ADR 0003 §5).

    **Both sides are reduced through `redacted()` first, and that is a boundary
    rather than a courtesy.** A `Comparison` is not an inside-the-perimeter
    value: `compare_json(full=True)` ships these deltas to a CI job, and the MCP
    server returns the same object to a model. Reading `.values` raw meant the
    perimeter fields — `base_url`, `fingerprint`, and `resolved_model` at a
    named endpoint — travelled in clear through the delta while the very same
    server's `get_run` correctly withheld them, so one field got two answers out
    of one run. `config_json`'s docstring asserted the opposite ("a withheld
    field carries no value to print in the first place"), which was true only
    when both runs had already been redacted.

    Doing it here rather than at the four call sites is what makes it hold:
    `diff()` builds its deltas through this same function, so the door closes
    once. And it needs no new rule — reducing first turns a perimeter field into
    a withheld one, and rule 3 above already answers `unknown` for those.
    (ADR 0005 §2; the 0.12.1 delta-pass)
    """
    now, before = now.redacted(), before.redacted()
    if not now.recorded and not before.recorded:
        return ()

    deltas: list[ConfigDelta] = [
        _identity_delta(label, now, before)
        for label in sorted(set(now.identities) | set(before.identities))
    ]

    # With more than one instrument in play, neither side has a single set-up to
    # compare and the identity rows above are the whole change. Emitting scalar
    # rows here would report a `max_tokens` as `missing` when what happened is
    # that a second judge joined — a fabricated fact about a real event.
    if len(now.identities) > 1 or len(before.identities) > 1:
        return tuple(deltas)

    fields = sorted(
        set(now.values) | set(before.values) | now.withheld | before.withheld
    )
    for name in fields:
        withheld = name in now.withheld or name in before.withheld
        after = now.values.get(name)
        prior = before.values.get(name)
        if withheld:
            outcome: ConfigOutcome = "unknown"
        elif not now.recorded or not before.recorded:
            outcome = "unknown"
        elif name not in before.values:
            outcome = "new"
        elif name not in now.values:
            outcome = "missing"
        else:
            outcome = "same" if after == prior else "changed"
        deltas.append(
            ConfigDelta(
                field=name,
                outcome=outcome,
                before=prior,
                after=after,
                withheld=withheld,
            )
        )
    return tuple(deltas)


def _identity_delta(label: str, now: SystemConfig, before: SystemConfig) -> ConfigDelta:
    """One instrument, and whether it graded both sides.

    `unknown` where the other side recorded nothing at all: a baseline that
    predates ADR 0005 has no instrument list, and reading its absence as "this
    judge was added" would report a change to a suite that never touched its
    judge.
    """
    here, there = label in now.identities, label in before.identities
    if not now.recorded or not before.recorded:
        outcome: ConfigOutcome = "unknown"
    elif here and there:
        outcome = "same"
    elif here:
        outcome = "new"
    else:
        outcome = "missing"
    return ConfigDelta(
        field=IDENTITY_FIELD,
        outcome=outcome,
        before=label if there else None,
        after=label if here else None,
    )


def suite_deltas(run: Run, baseline: Run) -> tuple[SuiteDelta, ...]:
    """What moved in the **rules**, named, when `config_hash` moved.

    The mirror of `config_deltas`, which names the system under test. This names
    the ruler it was held against: the checks, their thresholds and tolerances,
    how many times each case was sampled, and the aggregate gates. (ADR 0028 §2)

    **Derived, never recorded.** Everything read here is already in both
    documents and has been at every schema version: `assertion_id`, `threshold`
    and `tolerance` are mandatory on every verdict, and the sample count rides
    `metadata["samples"]`. So no field was added to the document for this, and a
    baseline promoted a year ago is read as well as one promoted today
    (ADR 0028 §1).

    It inherits `config_deltas`' three rules against reporting a change nobody
    established, and adds a fourth:

    1. **A side with no case verdict** — which takes a run whose every case is
       suspended — gives no row about the cases. Absent is not *every rule was
       removed*. Only the cases: a run carries one verdict per aggregate its
       suite declares, suspended or not, so an empty run scope is the suite's
       choice and `missing` is true there. (#671)
    2. **A field one side's verdicts did not record**: `unknown`, never `new`
       or `missing`. In practice unreachable, for the mandatory fields above;
       kept because the day a field here becomes optional is the day its
       absence in an old baseline would otherwise render as an edit.
    3. **A value not established on both sides** is `unknown` rather than
       guessed. The one that arises is the sample count of a rule whose verdicts
       all errored before the fold: an errored verdict may carry no metadata at
       all, and reading its absence as *one sample* would report `5 -> 1` about
       a suite nobody touched.
    4. **`min_agreement` is never named.** It is the one thing in `config_hash`
       that no document holds, and the measured `agreement` beside it is not it.
       Deriving the floor from the vote would be the guess wearing a finding's
       clothes that rule 3 exists to forbid. Where either side sampled, one
       `unknown` row says so; where neither did, nothing is said, because a
       floor that never gated anything is not a silence worth breaking.
       (ADR 0028 §5)

    **A case is not a rule.** The key is the assertion's identity and the rows
    are unioned over the cases, so adding, removing or suspending a case
    produces nothing here. That is the shape of the key rather than a
    convention to be careful about; the case set is named by `compare()`'s own
    `new` and `missing` deltas. §6's grouped gate is the one shape that looks
    like an exception and is not — see `_expansion`.

    Nothing read here is ever withheld: `redact()` keeps the threshold, the
    tolerance and the identity, and a sample count is an `int` that travels on
    its own merit. A redacted run therefore yields the **complete** set of rows,
    which is the point rather than a bonus — the party that holds the signal and
    none of the payload is the one least able to see a bar quietly lowered.
    """
    now, before = _rules(run), _rules(baseline)
    if not now and not before:
        return ()

    # Rule 1, per scope: where either side judged no case, the cases are left
    # out of the pairing, so the other side's checks cannot read as removed or
    # as added. The agreement row below still reads both sides whole, because
    # it is about the fingerprint and not about a case.
    paired_now, paired_before = now, before
    if not _has_case_rule(now) or not _has_case_rule(before):
        paired_now, paired_before = _run_scope(now), _run_scope(before)

    deltas: list[SuiteDelta] = []
    for key in sorted(paired_now.keys() | paired_before.keys()):
        here, there = paired_now.get(key), paired_before.get(key)
        if there is None:
            assert here is not None
            deltas.append(
                SuiteDelta(
                    rule=here.name,
                    assertion_id=key[1],
                    scope=key[0],
                    outcome="new",
                    # A rule that was not there is a bar this run is held to and
                    # the reference was not. Direction is about the rule, never
                    # about what it then measured. (ADR 0028 §4)
                    direction="tightened",
                    expansion=_expansion(here.name, key[0], before),
                )
            )
            continue
        if here is None:
            deltas.append(
                SuiteDelta(
                    rule=there.name,
                    assertion_id=key[1],
                    scope=key[0],
                    outcome="missing",
                    direction="loosened",
                )
            )
            continue
        deltas.extend(_moved(key, here, there))

    deltas.extend(
        _agreement_row(now, before, moved=run.config_hash != baseline.config_hash)
    )
    return tuple(deltas)


#: How each field moves when it is **loosened** — the bar admitting more than
#: the reference approved. A threshold falling lets a lower score pass; a
#: tolerance rising forgives a larger drop before it counts as a regression.
#: Fewer samples, on a case's check, is a less steady score judged against a
#: wider floor.
#:
#: `samples` is the one entry read by scope: on a run-level aggregate `_sign`
#: gives it no verb. See `SuiteDelta.direction`.
_LOOSENS: dict[str, int] = {"threshold": -1, "tolerance": +1, "samples": -1}


def _sign(field: str, scope: Scope) -> int:
    """Which way `field` loosens, or `0` where moving it takes no verb."""
    if field == "samples" and scope != "case":
        return 0
    return _LOOSENS.get(field, 0)


def _moved(key: _RuleKey, here: _Rule, there: _Rule) -> tuple[SuiteDelta, ...]:
    """One row per moved value, never one per rule.

    A check whose threshold and tolerance both moved gets two rows, because they
    may have moved in opposite directions and a single row would have to pick a
    verb. Ordered as `_FIELDS` declares them, so two equivalent comparisons read
    identically.
    """
    out: list[SuiteDelta] = []
    for field in ("threshold", "tolerance", "samples"):
        after, prior = getattr(here, field), getattr(there, field)
        if after is None or prior is None:
            # Rule 3: not established on both sides. The row still appears,
            # because a reader who is told nothing cannot tell "unchanged" from
            # "unknowable", and this is the one field that can be either.
            if after != prior:
                out.append(
                    SuiteDelta(
                        rule=here.name,
                        assertion_id=key[1],
                        scope=key[0],
                        outcome="unknown",
                        field=field,
                        before=prior,
                        after=after,
                    )
                )
            continue
        if after == prior:
            continue
        sign = _sign(field, key[0])
        direction: Direction = ""
        if sign:
            loosened = (after < prior) if sign < 0 else (after > prior)
            direction = "loosened" if loosened else "tightened"
        out.append(
            SuiteDelta(
                rule=here.name,
                assertion_id=key[1],
                scope=key[0],
                outcome="changed",
                direction=direction,
                field=field,
                before=prior,
                after=after,
            )
        )
    out.extend(_width_moved(key, here, there))
    return tuple(out)


def _width_moved(key: _RuleKey, here: _Rule, there: _Rule) -> tuple[SuiteDelta, ...]:
    """The declared floor width, named where it moved.

    `None` on either side is a declaration of none, so `2 -> —` is a width
    withdrawn, never *not recorded*. A width that rises, or appears where there
    was none, forgives more movement and is **loosened**; one that falls, or
    goes away, forgives less and is **tightened**. (ADR 0050, the passenger
    rule, amended 2026-10-21)
    """
    if not (here.width_known and there.width_known):
        return (
            SuiteDelta(
                rule=here.name,
                assertion_id=key[1],
                scope=key[0],
                outcome="unknown",
                field=WIDTH_FIELD,
            ),
        )
    if here.width == there.width:
        return ()
    loosened = there.width is None or (
        here.width is not None and here.width > there.width
    )
    return (
        SuiteDelta(
            rule=here.name,
            assertion_id=key[1],
            scope=key[0],
            outcome="changed",
            direction="loosened" if loosened else "tightened",
            field=WIDTH_FIELD,
            before=there.width,
            after=here.width,
        ),
    )


def _expansion(name: str, scope: Scope, before: dict[_RuleKey, _Rule]) -> Expansion:
    """Why a per-group gate is here, when the new rule is one.

    `run_assertions` is the **expanded** list, so a case labelled into a group
    that did not exist adds an aggregate and moves `config_hash`. Left
    unexplained, that reads as somebody rewriting the rules, which is the one
    thing §3 promises an ordinary edit will not do.

    **The case that introduced the group is not named, because it cannot be and
    because it would often be the wrong answer.** Neither document records
    membership — `CaseResult` has no group and `case_to_dict` writes none, which
    is ADR 0010 §1 keeping membership in the repository — and re-labelling an
    existing case produces a group with no new case behind it at all. So the
    question is answered from the one fact both documents do carry, the
    `[group=...]` grammar `split_grouped_name` reads:

    - the reference already gated this aggregate per group, and not on this
      group -> the **group** is new, and a group exists only where a case
      declares it, so a case was labelled and no rule was rewritten;
    - the reference gated this aggregate as a whole and never per group ->
      `by_group` was set on it, which is the author changing the rules.

    Both are derived. Neither is a guess, and no case is accused of anything.
    (ADR 0028 §6)
    """
    _, group = split_grouped_name(name)
    if scope != "run" or group is None:
        return ""
    base, _ = split_grouped_name(name)
    for rule in before.values():
        prefix, other = split_grouped_name(rule.name)
        if other is not None and prefix == base:
            return "new_group"
    return "now_grouped"


def _agreement_row(
    now: dict[_RuleKey, _Rule],
    before: dict[_RuleKey, _Rule],
    *,
    moved: bool,
) -> tuple[SuiteDelta, ...]:
    """The one value in `config_hash` that no document holds.

    Two conditions, and both are about not breaking a silence for nothing:

    - **the fingerprint moved.** On a suite that did not change there is nothing
      this row could be about, and printing *the agreement floor cannot be
      compared* under *the suite's checks are unchanged from the reference*
      would be the table contradicting the sentence above it. Where the hash
      **did** move and every other member of it is accounted for by a row,
      this is the reader's answer to *then what moved?* — and it is the case
      the row is worth having for.
    - **either side sampled.** A floor below one sample gated nothing, so a
      suite left at `samples=1` never meets a row about it.

    The row is `unknown` and carries no values, because there are none to carry:
    the measured `agreement` beside it is what the samples did, not the bar they
    were held to. (ADR 0028 §5)
    """
    sampled = any(
        rule.samples is not None and rule.samples > 1
        for side in (now, before)
        for rule in side.values()
    )
    if not (moved and sampled):
        return ()
    # `field` is left empty on purpose: it names the value of a rule that moved,
    # and here the rule *is* the value. `rule` carries the name so the row reads
    # like every other one, and `assertion_id` is empty because this is a
    # parameter of the suite and not a check it declares.
    return (
        SuiteDelta(
            rule=AGREEMENT_FIELD,
            assertion_id="",
            scope="run",
            outcome="unknown",
        ),
    )


def _has_case_rule(rules: dict[_RuleKey, _Rule]) -> bool:
    """Whether a side judged any case, which is what rule 1 asks."""
    return any(scope == "case" for scope, _, _ in rules)


def _run_scope(rules: dict[_RuleKey, _Rule]) -> dict[_RuleKey, _Rule]:
    """A side's aggregate rules alone, for a comparison the cases cannot enter."""
    return {key: rule for key, rule in rules.items() if key[0] == "run"}


def _rules(run: Run) -> dict[_RuleKey, _Rule]:
    """Every rule the run was judged by, read back off its own verdicts.

    Keyed `(scope, assertion_id, occurrence)`, which is `index_verdicts`' key
    without the case: the driver asks every declared assertion of every case in
    declaration order, so the n-th verdict of a given identity is the n-th
    assertion of that identity in every case it appears on. The occurrence
    matters because `identity` **excludes** threshold and tolerance, so two
    assertions differing only in where their bar sits share one identity and
    would otherwise collapse into a rule that appeared to contradict itself.
    """
    seen: dict[_RuleKey, list[Verdict]] = {}
    for case in run.results:
        counted: Counter[str] = Counter()
        for verdict in case.verdicts:
            ident = verdict.assertion_id
            seen.setdefault(("case", ident, counted[ident]), []).append(verdict)
            counted[ident] += 1
    counted_run: Counter[str] = Counter()
    for verdict in run.aggregate:
        ident = verdict.assertion_id
        seen.setdefault(("run", ident, counted_run[ident]), []).append(verdict)
        counted_run[ident] += 1
    return {key: _rule_from(verdicts) for key, verdicts in seen.items()}


def _rule_from(verdicts: Sequence[Verdict]) -> _Rule:
    """One rule, folded from every verdict that was judged by it.

    Threshold and tolerance come off the assertion, so every case records the
    same pair and folding is a formality — except for a document somebody built
    by hand, where it is not. A value the sides of the run disagree about is
    `None`, meaning *not established*, and the row it produces says `unknown`
    rather than picking the first one it met.
    """
    widths = {v.floor_standard_errors for v in verdicts}
    return _Rule(
        name=verdicts[0].score.name,
        threshold=_agreed(v.threshold for v in verdicts),
        tolerance=_agreed(tolerance_or_zero(v.tolerance) for v in verdicts),
        samples=_agreed(_samples_of(v) for v in verdicts),
        # Not `_agreed`: its `None` is *not established*, and a width's is
        # *declared none*, so a check that declares none on every case has a
        # value, and one disagreement leaves it unknown. (ADR 0050)
        width=next(iter(widths)) if len(widths) == 1 else None,
        width_known=len(widths) == 1,
    )


def _samples_of(verdict: Verdict) -> float | None:
    """How many times this check was measured, or `None` where it cannot be told.

    `combine_samples` writes the count into metadata whenever it folds, so its
    absence means one sample — **unless the verdict errored before any fold
    happened**, which is what a case whose target raised records. There the
    count is genuinely unknown, and reading the absence as one would invent a
    `5 -> 1` on a suite nobody edited. (ADR 0028 §1)
    """
    recorded = verdict.score.metadata.get("samples")
    if isinstance(recorded, int) and not isinstance(recorded, bool):
        # Kept an `int`. A count is a count, and `5.0 -> 3.0` in a report is a
        # number wearing a threshold's clothes. The field is typed `float` for
        # the two that really are fractions, and an `int` sits inside it.
        return recorded
    return None if verdict.status == "error" else 1


def _agreed(values: Iterable[float | None]) -> float | None:
    """The one value they all carry, or `None` if they do not agree on one.

    A `None` among them is *not established*, so it does not outvote the rest:
    one case that errored before its fold cannot unknow a sample count every
    other case recorded. Disagreement between two **stated** values is different
    and does produce `None`, because there is no honest way to choose.
    """
    distinct = {value for value in values if value is not None}
    return distinct.pop() if len(distinct) == 1 else None


def withhold_artifacts(comparison: Comparison) -> Comparison:
    """Keep *that* each file moved, drop *what* it was.

    For the party that holds both runs and is producing a document for someone
    who will not. `redact()` cannot do this job and must not try: it works on
    one run, and one run has nothing to compare itself with — which is why a
    redacted run file reports `unknown` and stays honest about it (ADR 0003 §5).

    Here both sides are in hand, so the outcome is a fact this caller
    established rather than a guess. The outcome travels and the payload does
    not, which is decision 9 applied to a file instead of to a reason: the same
    shape as the count of suspended cases, or the PII counts that travel while
    the matched text never does.

    Not a serializer option. A document rendered from the result of this
    function cannot print a line it was never given.
    """
    return replace(
        comparison,
        artifact_deltas=tuple(
            ArtifactDelta(
                path=delta.path,
                outcome=delta.outcome,
                before=None,
                after=None,
                before_sha="",
                after_sha="",
                withheld=True,
                # Carried beside the outcome, and the pair is the point: this
                # function exists so a party holding both runs can tell someone
                # who holds neither *that* a file moved. Keeping `outcome` and
                # dropping `pinned` would hand them a document that knows a file
                # moved and has forgotten anybody declared it must not — green,
                # type-checked and quietly wrong. Guarded by
                # `test_a_withheld_comparison_still_knows_the_path_was_pinned`
                # and its mutation control. (ADR 0029 §5)
                pinned=delta.pinned,
                # The reference's declaration, carried for the same reason:
                # dropping it would turn a withdrawn pin silent in the one
                # document whose reader cannot check. (ADR 0051 §2)
                reference_pinned=delta.reference_pinned,
            )
            for delta in comparison.artifact_deltas
        ),
    )


def artifact_deltas(run: Run, baseline: Run) -> tuple[ArtifactDelta, ...]:
    """One delta per declared file, on either side, ordered by path.

    Compared on the **digest**, never on the text — a file may be large and two
    identical texts are two identical digests.

    Where either side was withheld there is no digest to compare, and the
    outcome is `unknown`. Redaction takes the digest with the text (ADR 0003
    §4), so this is the one question a redacted comparison cannot answer; the
    alternative was a travelling digest, and a digest verifies a guessed prompt
    in milliseconds.
    """
    deltas: list[ArtifactDelta] = []
    # Read from `run` and not from the union, because a pin is a declaration
    # about the side being judged: a pin the reference carried and this run
    # dropped is an author withdrawing it, which ADR 0029 §9 reports and
    # refuses to enforce — a pin nobody could ever remove is worse than no pin.
    # The report is `Comparison.pinned_withdrawn`, read from the row's
    # `reference_pinned` below: until ADR 0051 this comment said "elsewhere"
    # and nothing read the reference's pins. `diff()` passes its right-hand run
    # here, and gates on nothing.
    pinned = set(run.pinned)
    # And the reference's, read beside them and never in their place: the
    # judged run's declaration still governs, and this is what lets a pin the
    # reference held be reported when the judged run drops it. (ADR 0051 §2)
    referenced = set(baseline.pinned)
    for path in sorted(run.artifacts.keys() | baseline.artifacts.keys()):
        now, before = run.artifacts.get(path), baseline.artifacts.get(path)
        withheld = (now is not None and now.withheld) or (
            before is not None and before.withheld
        )
        if withheld:
            outcome: ArtifactOutcome = "unknown"
        elif before is None:
            assert now is not None
            outcome = "new"
        elif now is None:
            outcome = "missing"
        else:
            outcome = "same" if now.sha == before.sha else "changed"
        deltas.append(
            ArtifactDelta(
                path=path,
                outcome=outcome,
                before=None if before is None else before.text,
                after=None if now is None else now.text,
                before_sha="" if before is None else before.sha,
                after_sha="" if now is None else now.sha,
                withheld=withheld,
                pinned=path in pinned,
                reference_pinned=path in referenced,
            )
        )
    return tuple(deltas)
