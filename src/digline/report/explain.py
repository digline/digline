"""The reading: the same facts the report compresses, expanded and in order.

Two things live here, and the order between them is the whole of ADR 0012 §2.
`facts()` produces the **fact list** — typed values, no language, no numbers of
its own — and `explain_text()` renders it. `digline.wire.explain` renders the
same list for a program. Neither rendering is the source; the list is, so two
front ends cannot come to describe one run differently.

Pure, like the rest of this package: no I/O, no clock. And **no fact carries a
reason.** Not filtered on the way out — absent from the types, which is what
makes fixed decision 9's boundary something a caller cannot get wrong here
(ADR 0012 §4). For the judge's words, `digline report` is one command away.
"""

from __future__ import annotations

import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, assert_never, cast

from digline.core import (
    AGREEMENT_FIELD,
    IDENTITY_FIELD,
    REDACTED,
    AgreementReading,
    ArtifactDelta,
    AssertionDelta,
    CaseResult,
    Causes,
    Common,
    Comparison,
    Composite,
    ConfigDelta,
    ConfigOutcome,
    ConfigValue,
    Contradiction,
    Denominator,
    Direction,
    Expansion,
    FalseWorse,
    Noise,
    RecordedResponse,
    RubricComparison,
    Run,
    ScaleLost,
    Scope,
    SourceSuite,
    Stability,
    SuiteDelta,
    SystemConfig,
    Uncertain,
    Verdict,
    awaiting_cases,
    awaiting_unjudged,
    case_count,
    cases_changed,
    checked_denominator,
    contradicted,
    counted_cases,
    key_of,
    measured_the_system,
    meets,
    misnamed,
    on_the_line,
    reviewed_agreement,
    scale_lost,
    uncertain_cases,
    unreconciled,
)
from digline.core.declared import Declared, absent_cases, not_passing
from digline.core.sampling import said_each_sample
from digline.report.render import (
    ABSENT,
    SECTIONS,
    absent_fact,
    accepted_fact,
    added_failing_fact,
    agreement_lines,
    cases_changed_fact,
    causes_text,
    contradicted_answers,
    contradicted_said,
    denominator_sentence,
    diff_lines,
    diff_tally,
    echoed_model,
    errored_counts,
    errored_verdicts,
    excluded_fact,
    field_verb,
    fmt_score,
    fmt_value,
    identity_fact,
    on_the_line_count,
    reference_failing_fact,
    rubric_lines,
    run_tally,
    uncertain_said,
    unjudged_sentence,
)
from digline.report.shape import Shape, ShapeSide, shape
from digline.report.text import Locale, phrase, strings

__all__ = [
    "CheckFact",
    "CheckKind",
    "Fact",
    "SettingFact",
    "SettingKind",
    "TallyFact",
    "TallyKind",
    "case_words",
    "contradicted_said",
    "explain_text",
    "facts",
    "judge_words",
    "rule_words",
    "suspended_words",
]

#: What a check-shaped fact can say: `Outcome`'s vocabulary, plus the states a
#: run has without a reference — a check under its bar, a check within the noise,
#: and a case somebody set aside. The list below is the list; it has grown twice
#: and a number here only recorded when somebody last looked.
#:
#: `suspended` carries a case and **no check**, which is the one place this
#: type bends. It bends the way the report already bends: `SECTIONS` puts the
#: suspended section among the outcome sections and feeds it from the run,
#: because a case set aside occupies the place checks occupy and says none ran.
type CheckKind = Literal[
    "regressed",
    # A delta whose two sides counted different cases, from 1.6: the outcome
    # `compare()` gives it. (ADR 0012 §3, as amended 2026-12-07)
    "not_compared",
    "improved",
    "unchanged",
    "within_noise",
    "new",
    "missing",
    "errored",
    "failing",
    # A check that does not apply to its case, in a run read alone; and, in a
    # comparison, one judged in the reference that does not apply here, and the
    # reverse where it passes here. Three kinds of their own, because
    # `unchanged` says a score stayed where it was and here there is no score on
    # one side. Where it fails here it is `regressed`. (ADR 0092 §7)
    "not_applicable",
    "stopped_applying",
    "started_applying",
    "suspended",
    # A reviewed answer the judge contradicted a person about: what the run
    # found on that case, whichever way the verdict went, so it is said
    # beside the failing checks and not only counted. Its own kind, because
    # `failing` says a score is under its bar, and a judge that passed an
    # answer the person said no to is above it. (ADR 0059 §1)
    "contradicted",
]

#: Which of the three things under examination a setting belongs to. Not the
#: outcome — that is `ConfigOutcome`, and it is the same five words for a
#: parameter and for a file, deliberately.
type SettingKind = Literal["target", "judge", "artifact", "rule"]
"""What a `SettingFact` is about.

`"rule"` is the odd one and the discriminator is what keeps it honest: the other
three are things **under test** — how the system was configured, which
instrument graded, which file was the subject — while a rule is the bar they
were held to. ADR 0005 §5 separated those two words on purpose, and a rule
filed as a configuration would put them back together. (ADR 0028 §8, amending
ADR 0012 §3)
"""

#: The run-level counts and states, and this list is closed by ADR 0012 §3. A
#: reading that wanted a kind this list does not carry would be saying something
#: the report does not, which is the thing the same-truth rule forbids.
type TallyKind = Literal[
    "cases",
    "checks",
    "unjudged",
    "suspended",
    "within_noise",
    "suite_config",
    "comparability",
    # The eleventh, and the same amendment a third time. A check whose measured
    # band covers its own threshold passed or failed by the draw, and a reading
    # that omitted it would describe a verdict as settled that the measurement
    # does not settle. It gates nothing. (ADR 0018 §8)
    "on_the_line",
    # The ninth, and an **amendment** to ADR 0012 §3 rather than an addition
    # under it: that section closes this list. It earns its place by that
    # section's own test — the report says it, and a reading that omitted it
    # would describe a measurement where there was a replay. (ADR 0015 §8)
    "rejudged",
    # An amendment for the same reason: every answer was given before the run,
    # so a reading that omitted it would describe a measurement of the system in
    # a run that asked the system nothing. (ADR 0089 §3)
    "given_before",
    # The tenth, the same amendment from the other record: a reading that
    # omitted it would describe a run whose exit code it could not account for.
    # (ADR 0016 §8)
    "canary",
    # The fourth amendment, from ADR 0020 §3: the endpoint returned the id it
    # was sent as the model that answered, so what answered is not identified.
    # The report says it, and a reading that omitted it would describe an
    # identity as confirmed that the record does not confirm. A fact, not a
    # verdict: it moves no exit code.
    "echoed",
    # The fifth amendment, from ADR 0024 §4.7, by the same test the canary's
    # passed: the report says it, and a reading that omitted it would describe a
    # run whose exit code it could not account for. A count — how many
    # calibration cases left their band — and it reads the run alone, so it is
    # stated with or without a reference.
    "calibration",
    # Beside it, from ADR 0059 §1 and by the same test: how many reviewed
    # answers the judge contradicted a person about, which moves the exit code
    # to 1 from the run alone, so it is stated with or without a reference.
    "reviewed",
    # The sixth, and the second amendment ADR 0024 makes to ADR 0012 §3: the
    # share of a judged check's raw scores at 0 or 1, in this run and in the
    # reference. One fact per judged check, carrying its numbers in `shape`
    # rather than in `count`, and **no sentence that judges them**: the
    # threshold for *more than the reference* is measured later. It gates
    # nothing, and it is not in the headline. (ADR 0024 §6.3)
    "shape",
    # The seventh amendment to ADR 0012 §3, and the first made because a reading
    # was found saying something **false** rather than saying nothing: a
    # run-level aggregate measured over a different number of cases than the
    # reference beside it, which the reading called `unchanged`. A count of the
    # aggregates in that state. An **incomparability, not a regression** — it
    # moves no exit code and reclassifies no check; what it withdraws is the
    # claim that nothing moved. (ADR 0012 §3, amended 2026-09-18)
    "denominator_moved",
    # The eighth amendment, from ADR 0027 §7: how many checks this run recorded
    # as gaps between what the suite asked and what came back. The headline says
    # it first, and a reading that omitted it would describe a run whose exit
    # code it could not account for. Read off the run alone, so it is stated
    # with or without a reference, and it goes to the very top.
    "unreconciled",
    # The ninth amendment, and the second made because a reading was found
    # saying something **false**: how many checks the *reference* recorded as
    # gaps. It earns its place by ADR 0012 §3's own test twice over — the
    # headline says it, and a reading that omitted it described a comparison as
    # standing on a measurement its own errored delta showed it did not. Stated
    # only against a reference, because without one there is nothing to say.
    # It moves no exit code. (F-10, the second 0.17.0 delta-pass)
    "reference_unreconciled",
    # The tenth amendment, from ADR 0027 §6 as amended on 2026-09-28: how many
    # checks this run refused because their verdict was named otherwise than
    # their assertion. It earns its place by ADR 0012 §3's own test: the
    # headline says it, and a reading that left it out would describe an exit
    # code it could not account for — in a redacted run, where the reasons are
    # gone, it is the only thing that says why those checks were not judged.
    # Read off the run alone, so it is stated with or without a reference.
    "misnamed",
    # The eleventh amendment, of 2026-11-14 (P-1685): the judged checks on a
    # case whose verdict is not firm, their samples split or their mean
    # within a margin of the threshold, each beside the count with why. It
    # earns its place by this section's test: the report says it, in a
    # section of its own, and a reading that left it out would describe a
    # verdict as settled that its own samples do not settle. Read off the run
    # alone, so it is stated with or without a reference. It gates nothing.
    "uncertain",
    # The twelfth amendment, from ADR 0067 §1 (a), and the ruling of
    # 2026-11-19 (P-1710): how many reviewed answers await a person's verdict,
    # in no gate, and how many of those the judge could not judge, which is no
    # cause of 2 for that reason. The report says both, and a reading that
    # left them out would describe a run whose judged cases and exit code it
    # could not account for. Read off the run alone. They gate nothing.
    "awaiting",
    "awaiting_unjudged",
    # The thirteenth amendment, from ADR 0067 §1 (c), (e), §2 and §5: the
    # agreement between the judge and the person, per judged check, blind and
    # after review, held in and held out, and the composite read against its
    # criteria. The report says it, in a section of its own, and a reading
    # that left it out would describe a judge as calibrated, or not, with no
    # figure behind either. Read off the run alone. It gates nothing.
    "agreement",
    # The fourteenth amendment, from ADR 0067 §1 (d), and the ruling of
    # 2026-11-22 (P-1715): a re-judge read against the run it was made from,
    # the reviewed answers that changed verdict and for which check, paired by
    # name, and the checks not paired and why. The report says it, in a
    # section of its own, and a reading that left it out would describe a
    # corrected rubric's round with nothing to say what it moved. Read off the
    # run and the run its `rejudged_from` names, which the front end reads and
    # hands in, and only on a re-judge. It gates nothing.
    "rubrics",
    # The fifteenth amendment, of 2026-12-16 (P-1915, ruled in P-1917), and
    # the third made because a reading was found saying something **false**:
    # *every case could be judged* over a run that lacks a case the suite
    # declares. How many such cases, named in `absent_cases`. Read against the
    # declaration the front end hands in, as the exit code is, and only for a
    # case the run would have had to carry: none on a re-judge. Not judged,
    # and not a regression, so it moves no exit code. (ADR 0012 §3, as amended
    # 2026-12-16; ADR 0049 §3; ADR 0076)
    "absent",
    # The sixteenth amendment, of 2026-12-19, from ADR 0092: how many checks do
    # not apply to their case. They are among the checks above and neither
    # passed nor failed, so a reading that left them out would let a green that
    # checked nothing read as any other. Read off the run alone, silent at
    # zero, and it moves no exit code.
    "not_applicable",
]


@dataclass(frozen=True, slots=True)
class CheckFact:
    """One check, and what is true of it.

    `case_id` is empty in run scope and `assertion` is empty on a suspension —
    the same convention `AssertionDelta` follows for the first, so a reader who
    has learnt it once has learnt it in both places.

    No `reason`, by ADR 0012 §4. The field is absent rather than emptied,
    because a field that exists is a field a later edit fills.
    """

    kind: CheckKind
    scope: Scope
    case_id: str
    assertion: str
    assertion_id: str
    before: float | None = None
    after: float | None = None
    delta: float | None = None
    threshold: float | None = None
    #: The interval the movement was judged against — the **baseline's**, as
    #: `compare()` measured it. Absent where there is none, and silence is what
    #: "not known" sounds like: ADR 0006 §5 refuses to print a phrase about a
    #: measurement nobody took.
    noise: Noise = Noise()
    #: Whose interval `noise` is: `reference` for the floor a movement was
    #: judged against, `run` for the samples a run read alone took — which is
    #: not a floor, and the two must not read alike. `""` where there is none.
    #: (ADR 0050)
    noise_source: Literal["", "reference", "run"] = ""
    #: What the check's noise floor says about its own false alarms, as the
    #: comparison read it: `None` where there is no comparison, or the check
    #: was not sampled. (ADR 0090)
    false_worse: FalseWorse | None = None
    #: The interval this check measured covers its own threshold, so the verdict
    #: rests on which samples were drawn. Beside the kind rather than replacing
    #: it — the check really did pass or fail, and this says how firmly.
    #: (ADR 0018 §8)
    on_the_line: bool = False
    #: This row sets two run-level scores side by side that were computed over
    #: different numbers of cases. Beside the kind and **not** a kind of its own,
    #: unlike `within_noise`: a seventh `CheckKind` is a seventh value in
    #: `kind` on the wire, which a consumer already matches on, and this release
    #: is a patch. What it changes is the sentence, which is where the defect
    #: was — the line read "recall got better: 1.000000 to 1.000000" under a
    #: tally saying the two were not comparable. (the delta-pass over 0.15.1)
    denominator_moved: bool = False
    #: How many cases each side counted, for the sentence that states both. Set
    #: only where `denominator_moved` is, because they are the numbers that
    #: disagree; `None` everywhere else, which is what every other check has.
    considered: int | None = None
    reference_considered: int | None = None
    #: Where the judge's errors are the whole of the difference between those
    #: two numbers, how many cases it could not judge here and in the
    #: reference (`render.errored_counts`); `None` everywhere else. Off the
    #: wire, like the two numbers above it. (P-1790)
    unjudged: tuple[int, int] | None = None
    #: The aggregate on the cases both runs judged, what moved its count, and
    #: why a moved count was not recounted, as the delta carries them. Off the
    #: wire here; `compare --json` carries `common`. (ADR 0078 §4, §5)
    common: Common | None = None
    causes: Causes | None = None
    uncounted: str | None = None
    #: What this run's aggregate counted and what it left out, by name, for the
    #: sentence that says "43 of 50 cases counted; 7 could not be judged" after
    #: the figure. Only on a run-level check, where there is a denominator to
    #: state. Off the wire like the two numbers above: a program reads the
    #: matrix off `compare --json full`, and this is the sentence's input.
    counted: Denominator | None = None
    #: Only on `contradicted`: what the person said, `True` for a yes and
    #: `False` for a no. The judge's verdict was the other. (ADR 0059 §1)
    good: bool | None = None
    #: Only on `contradicted`: a check on the steps contradicted the person,
    #: not the judge. Off the wire, like `counted`: it is the sentence's
    #: input, and the check's name is on the fact. (ADR 0059 §1, amended
    #: 2026-11-05)
    on_the_steps: bool = False
    #: Only on a row whose check does not apply on one side: whether the side
    #: that was judged passed, for the sentence that names the failure a
    #: reference held. Off the wire, like `counted`. (ADR 0092 §7)
    judged_passed: bool | None = None


@dataclass(frozen=True, slots=True)
class SettingFact:
    """One named thing under examination that is worth stating.

    `outcome` is `None` where there was nothing to compare against — a run read
    on its own. That is not a sixth word in the vocabulary: it is the absence of
    a comparison, and `_run_artifacts` already says why the column is missing
    rather than empty in that document. `after` then carries what the value
    *was*, which is all a single run can say.

    No digest, ever, and not only when withheld: a digest is a verifier, prompts
    live in a guessable space, and one travelling beside a withheld prompt would
    defeat the withholding it travelled beside (ADR 0003 §4).
    """

    kind: SettingKind
    name: str
    outcome: ConfigOutcome | None = None
    before: ConfigValue = None
    after: ConfigValue = None
    withheld: bool = False
    #: Lines added and removed, for a file whose two versions are both in hand.
    #: Zero and zero where they are not, which the renderer reads as "no tally"
    #: rather than as "no change".
    added: int = 0
    removed: int = 0
    #: Which way a **rule** moved: `"loosened"`, `"tightened"`, or `""` where the
    #: movement has no direction. Empty on every fact that is not a rule.
    #:
    #: A field beside the outcome and never a sixth word inside it, so the
    #: five-word vocabulary this shares with `ConfigDelta` and `ArtifactDelta`
    #: stays the one a reader has already learnt. `""` means *no verb*, which is
    #: not the same statement as *unchanged*. (ADR 0028 §4)
    direction: Direction = ""
    #: Why a per-group gate is here, when it is a new one. `""` everywhere else,
    #: including on every rule that is not an expanded aggregate. (ADR 0028 §6)
    expansion: Expansion = ""


@dataclass(frozen=True, slots=True)
class TallyFact:
    """One run-level count, one run-level state, or one judged check's shape.

    `count` for the first, `state` for the second, `shape` for the third — the
    two sides' counts, which are neither a count of the run nor a state — and
    never more than one of them: a fact that carried two would be two facts
    sharing a row.
    """

    kind: TallyKind
    count: int = 0
    state: bool | None = None
    #: Only on `shape`, whose numbers are neither a count nor a state: the two
    #: shares, their counts and what each side left out.
    shape: Shape | None = None
    #: Only on `calibration`: each case outside its band, with its check, its
    #: score, the band and the side it landed on, what the report's section
    #: shows. The count is their number, and it stays beside them. (ADR 0024
    #: §4.5)
    bands: Sequence[ScaleLost] = ()
    #: Only on `reviewed`: each check that contradicted a person about a
    #: reviewed answer, the judge's or one on the steps, with its direction.
    #: The count is the answers, each once, and an answer two checks
    #: contradicted is two entries here. (ADR 0059 §1, amended 2026-11-05)
    contradictions: Sequence[Contradiction] = ()
    #: Only on `uncertain`: each judged check on a case whose verdict is not
    #: firm, and why. The count is their number. (P-1685)
    uncertain: Sequence[Uncertain] = ()
    #: Only on `agreement`: the reading, per check and per role. The count is
    #: the reviewed answers with a person's verdict, held in and held out.
    #: (ADR 0067 §1 (c), (e))
    agreement: AgreementReading | None = None
    #: Only on `rubrics`: the re-judge against the run it was made from. The
    #: count is the reviewed answers read in both. (ADR 0067 §1 (d))
    rubrics: RubricComparison | None = None
    #: Only on `absent`: the declared cases the run does not carry, sorted.
    #: The count is their number. (P-1915)
    absent_cases: Sequence[str] = ()
    #: Only on `rejudged`, and only where the answers are another suite's: which,
    #: and what was checked of the target the two share. (ADR 0083 §5)
    source_suite: SourceSuite | None = None
    #: Only on `rejudged`: whether the re-judge is a round on the reviewed
    #: answers alone. (ADR 0067 §1 (d), as amended 2026-12-18)
    reviewed_only: bool = False


type Fact = CheckFact | SettingFact | TallyFact

#: The comparison outcomes, in the order the document reads them. Taken from
#: `SECTIONS` rather than written out again, so a change to the report's
#: reading order moves the reading with it — which is what ADR 0012 §2 asks of
#: every fact this module states about order as well as about content.
#:
#: `not_compared` is in no section, because the report gives those deltas a
#: block of its own above the sections. It is read right after `regressed`,
#: where `compare`'s groups put the incomparable ones and where this reading
#: has always put a fall over a moved denominator. (ADR 0012 §3, as amended
#: 2026-12-07)
_OUTCOME_ORDER: Sequence[str] = tuple(
    word
    for section in SECTIONS
    for outcome in section.outcomes
    for word in ((outcome, "not_compared") if outcome == "regressed" else (outcome,))
)


def facts(
    run: Run,
    comparison: Comparison | None = None,
    *,
    composites: Sequence[Composite] = (),
    rubrics: RubricComparison | None = None,
    stability: Stability | None = None,
    declared: Declared | None = None,
) -> tuple[Fact, ...]:
    """The reading, as values.

    `comparison` is `None` when the suite has no baseline, and that is the
    whole of the scope decision — the caller reads the store and passes what it
    found, exactly as `cmd_report` does. Nothing here asks which mode it is in;
    it asks whether there is a comparison, which is a fact rather than a flag.

    The baseline `Run` is deliberately not a parameter. Everything comparative
    a reading states is already on the `Comparison`, and a second copy of the
    reference in the signature would be a second place to read it from.

    `composites` is the suite's `criteria`, resolved (`Suite.composites()`):
    a run does not record it, so the front end that loaded the suite hands it
    in, as it hands in the cases the suite declares. `()` reads no composite.
    (ADR 0067 §5)

    `rubrics` is a re-judge read against the run it was made from,
    `rubric_comparison(source, run)`: the front end reads the source by
    `rejudged_from` and compares, as it hands in `composites`. `None` states
    no such fact. (ADR 0067 §1 (d))

    `stability` is `reviewed_stability(run, others)`, read across the suite's
    other stored runs by the front end, as it reads a re-judge's source;
    `None` reads this run's samples alone. (ADR 0067 §3)

    `declared` is the cases the suite declares, as the exit code reads them:
    a declared case the run does not carry is said as `absent`, and *every
    case could be judged* is not said beside it. `None` states no such fact.
    (P-1915)
    """
    out: list[Fact] = [
        # Above every caveat too, a lost scale included: those qualify what was
        # measured, and this says what it is a measurement of. (ADR 0089 §3)
        *(
            [TallyFact("given_before", state=True)]
            if measured_the_system(run).answers_from == "before_the_run"
            else []
        ),
        *_tallies(run, comparison, declared),
    ]
    # Last of the counts, and from the run alone: it reads the verdicts above
    # against the person's, and qualifies none of them. (ADR 0067 §1 (c))
    reading = reviewed_agreement(run, composites, stability)
    if reading is not None:
        out.append(
            TallyFact(
                "agreement", count=reading.held_in + reading.held_out, agreement=reading
            )
        )
    # After the agreement, which it does not qualify: what this round moved,
    # against the round before it. (ADR 0067 §1 (d))
    if rubrics is not None:
        out.append(TallyFact("rubrics", count=rubrics.answers, rubrics=rubrics))
    out.extend(_settings(run, comparison))
    out.extend(_checks(run, comparison))
    return tuple(out)


def _tallies(
    run: Run, comparison: Comparison | None, declared: Declared | None = None
) -> list[Fact]:
    """The frame, before any number in it means anything.

    Every suppression here is copied from `headline()`, and copied on purpose:
    the report is silent about noise nobody measured and about a judge that did
    not move, so a reading that spoke would be stating a fact with nowhere to
    appear — which is the visibility half of ADR 0012 §2, failing.
    """
    tally = run_tally(run)
    refused = len(misnamed(run))
    out: list[Fact] = [
        # First, because it qualifies every count under it: these verdicts were
        # produced from answers that were replayed, not measured.
        *(
            [
                TallyFact(
                    "rejudged",
                    state=True,
                    source_suite=run.rejudged_from_suite,
                    reviewed_only=run.rejudged_only is not None,
                )
            ]
            if run.rejudged_from is not None
            else []
        ),
        TallyFact("cases", count=tally.cases),
        TallyFact("checks", count=tally.checks),
        # Directly before the unjudged count it explains, as in the headline,
        # and silent at zero like the clause it mirrors. (ADR 0027 §6, amended
        # 2026-09-28)
        *([TallyFact("misnamed", count=refused)] if refused else []),
        TallyFact("unjudged", count=tally.unjudged),
        # Straight after the unjudged count, as in the headline, and silent
        # where the run carries every declared case. (P-1915)
        *(
            [TallyFact("absent", count=len(absent), absent_cases=absent)]
            if (absent := absent_cases(run, declared))
            else []
        ),
        # Straight after what it qualifies: the checks above, and whether each
        # case could be judged. (ADR 0092)
        *(
            [TallyFact("not_applicable", count=tally.not_applicable)]
            if tally.not_applicable
            else []
        ),
        TallyFact("suspended", count=tally.suspended),
    ]
    # Read off this run's own verdicts, so it says the same thing alone and
    # compared: being on the line is a fact about the measurement just taken,
    # not about the distance to a reference.
    on_line = on_the_line_count(run)
    if on_line:
        out.append(TallyFact("on_the_line", count=on_line))
    # Beside it and for its reason, read off the run alone: a split or a mean
    # at the threshold is a fact about this measurement. (P-1685)
    unsure = uncertain_cases(run)
    if unsure:
        out.append(TallyFact("uncertain", count=len(unsure), uncertain=unsure))
    # Silent at zero, like the headline clause it mirrors. (ADR 0067 §1 (a))
    waiting = len(awaiting_cases(run))
    if waiting:
        out.append(TallyFact("awaiting", count=waiting))
    waiting_unjudged = awaiting_unjudged(run)
    if waiting_unjudged:
        out.append(TallyFact("awaiting_unjudged", count=waiting_unjudged))
    # Beside it, and read off the comparison rather than the run: it is a fact
    # about two measurements not being the same measurement, which one run alone
    # cannot know. (ADR 0012 §3, amended 2026-09-18)
    incomparable = (
        0
        if comparison is None
        else sum(1 for delta in comparison.deltas if delta.incomparable)
    )
    if incomparable:
        out.append(TallyFact("denominator_moved", count=incomparable))
    # **First, before any number and before a moved judge**, and from the run
    # alone. A lost scale says the judged numbers below are not measurements at
    # all, which is a stronger caveat than a judge that moved — a moved judge
    # still measures on a scale, just a different one. It is inserted last so
    # the comparability fact below cannot displace it. (ADR 0024 §4.6)
    lost = scale_lost(run)
    against = contradicted(run)
    gaps = len(unreconciled(run))

    if comparison is None:
        # Beside the lost scale, and inserted before it so the lost scale stays
        # on top: that one says the scale is gone, this one that the judge
        # contradicted a person about a known answer. (ADR 0059 §1)
        if against:
            out.insert(
                0,
                TallyFact(
                    "reviewed",
                    count=contradicted_answers(against),
                    contradictions=against,
                ),
            )
        if lost:
            out.insert(0, TallyFact("calibration", count=len(lost), bands=lost))
        if gaps:
            out.insert(0, TallyFact("unreconciled", count=gaps))
        return out

    covered = sum(1 for delta in comparison.deltas if delta.within_noise)
    if covered:
        out.append(TallyFact("within_noise", count=covered))
    out.append(TallyFact("suite_config", state=comparison.config_changed))
    # Silent unless it holds, like the headline clause it mirrors.
    if echoed_model(comparison.target_config_deltas) is not None:
        out.append(TallyFact("echoed", state=True))
    # The judge speaks only when it moved, as in the headline sentence. A judge
    # that did not is not news; one that did makes every number above it less
    # comparable than it looks.
    # Silent unless one moved, like the judge clause above it and for the same
    # reason: a canary that stayed put is not news, and a suite that declares
    # none has nothing to say at all.
    if comparison.canary_moved:
        out.append(TallyFact("canary", state=True))
    # After the states and before any caveat is moved to the top: shape is a
    # diagnosis, read beside the calibration case rather than instead of it.
    out.extend(TallyFact("shape", shape=item) for item in shape(comparison))
    # **First of all, and before any number.** A judge that moved did not change
    # what was measured, it changed the scale it was measured on — so every
    # count above it is a count of differences read off two rulers, and a reader
    # who meets that fact last has already believed them. `rejudged` won the
    # same argument in the same words one field over ("it qualifies every count
    # under it"), and this is the stronger case: a replay still measures
    # something, a moved judge makes the comparison itself the wrong question.
    #
    # It is not a count and it gates nothing; what it does is put the caveat
    # where a caveat works. This is a deliberate departure from `headline()`,
    # which keeps the judge clause last because a sentence ends on its loudest
    # term — a reading is a list, and a list is read from the top. (ADR 0018 §8)
    if comparison.comparability_reduced:
        out.insert(0, TallyFact("comparability", state=True))
    if against:
        out.insert(
            0,
            TallyFact(
                "reviewed",
                count=contradicted_answers(against),
                contradictions=against,
            ),
        )
    if lost:
        out.insert(0, TallyFact("calibration", count=len(lost), bands=lost))
    # Above even the lost scale: that one says what the numbers were measured
    # on, this one says the run does not know what it measured. (ADR 0027 §7)
    #
    # The reference's gaps are inserted first so that the run's own end up above
    # them: this run not knowing what it measured is the larger fact, and the
    # reference's sits directly beneath it. Without this the reading printed
    # "Every case could be judged." three lines above "c2 · contains could not
    # be judged." — the second read off an errored delta whose error belonged to
    # the reference, and nothing in the tally accounting for it.
    # (F-10, the second 0.17.0 delta-pass)
    if comparison.reference_unreconciled:
        out.insert(
            0,
            TallyFact(
                "reference_unreconciled", count=len(comparison.reference_unreconciled)
            ),
        )
    if gaps:
        out.insert(0, TallyFact("unreconciled", count=gaps))
    return out


def _settings(run: Run, comparison: Comparison | None) -> list[Fact]:
    """What differed underneath the scores — or, alone, what was set up.

    Files first, then the system, then the instrument: ADR 0003 §5 and ADR 0005
    §5 both put what changed above what it did, and a prompt that moved changes
    how every line after it reads.
    """
    if comparison is None:
        alone: list[Fact] = [
            SettingFact("artifact", path, withheld=artifact.withheld)
            for path, artifact in sorted(run.artifacts.items())
        ]
        # The annotation is what keeps `kind` a `SettingKind`. A bare tuple of
        # pairs widens the literal to `str`, and every call below would then
        # accept any string at all: Python infers the narrowest type it is
        # asked for, so here it has to be asked.
        systems: Sequence[tuple[SettingKind, SystemConfig]] = (
            ("target", run.target_config),
            ("judge", run.judge_config),
        )
        for kind, config in systems:
            # `redacted()`, never `.values`. It is the one place ADR 0005 §2's
            # withholding lives, and reading around it would make a value one
            # surface keeps back reachable through another — which is the
            # hazard `tests/test_wire_boundary.py` was extended to catch, and
            # did, on this exact line.
            kept = config.redacted()
            alone.extend(
                SettingFact(kind, field, after=value)
                for field, value in sorted(kept.values.items())
            )
            # Named, and without a value. "This run kept it back" and "this run
            # recorded none" are different facts, and a reader is owed both.
            alone.extend(
                SettingFact(kind, field, withheld=True)
                for field in sorted(kept.withheld)
            )
        return alone

    out: list[Fact] = [
        _artifact_fact(delta)
        for delta in comparison.artifact_deltas
        if delta.outcome != "same"
    ]
    compared: Sequence[tuple[SettingKind, Sequence[ConfigDelta]]] = (
        ("target", comparison.target_config_deltas),
        ("judge", comparison.judge_config_deltas),
    )
    for kind, deltas in compared:
        out.extend(
            _setting_fact(kind, delta) for delta in deltas if delta.outcome != "same"
        )
    # After the system and the instrument, because that is the order the
    # documents read in and the order ADR 0003 §5 set: what was under test, then
    # what it was measured with, then the bar it was held to.
    out.extend(_rule_fact(delta) for delta in comparison.suite_deltas)
    return out


def _artifact_fact(delta: ArtifactDelta) -> SettingFact:
    """One file, with a line tally where both versions are in hand.

    `diff_tally(diff_lines(...))` is the report's own arithmetic, called rather
    than repeated. Where a side is absent or withheld it returns zeroes, and the
    renderer reads a zero tally as "no tally" — there is nothing to count, which
    is a different statement from "nothing changed".
    """
    added, removed = diff_tally(diff_lines(delta))
    return SettingFact(
        "artifact",
        delta.path,
        outcome=delta.outcome,
        withheld=delta.withheld,
        added=added,
        removed=removed,
    )


def _setting_fact(kind: SettingKind, delta: ConfigDelta) -> SettingFact:
    return SettingFact(
        kind,
        delta.field,
        outcome=delta.outcome,
        before=delta.before,
        after=delta.after,
        withheld=delta.withheld,
    )


def _rule_fact(delta: SuiteDelta) -> SettingFact:
    """One rule that moved, as a fact.

    The name carries the field where there is one — `contains.threshold` rather
    than a second column nothing else in this list has — because a
    `SettingFact`'s `name` is what the reading prints, and a rule with two
    numbers that can move needs to say which one did.

    No `withheld`, ever: nothing a rule is made of can be kept back. A
    threshold, a tolerance and a sample count survive `redact()` whole, which is
    why this table is complete at a boundary where the configuration table is
    not. (ADR 0028 §1)
    """
    return SettingFact(
        "rule",
        f"{delta.rule}.{delta.field}" if delta.field else delta.rule,
        outcome=delta.outcome,
        before=delta.before,
        after=delta.after,
        direction=delta.direction,
        expansion=delta.expansion,
    )


def _contradictions(run: Run) -> list[Fact]:
    """Each check that contradicted a person about a reviewed answer, as a
    check: first among what the run found, because the case fails and the
    person's verdict is the expected one. The judge's, and since an episode's
    answer is asked its trajectory checks, each of those that went red on a
    yes, in `contradicted`'s order. Read off the run, so a reading alone and
    one against a reference say the same. (ADR 0059 §1, amended 2026-11-05)"""
    verdicts = {
        (case.case_id, verdict.assertion_id): verdict
        for case in run.results
        for verdict in case.verdicts
    }
    out: list[Fact] = []
    for found in contradicted(run):
        verdict = verdicts[(found.case_id, found.assertion_id)]
        out.append(
            CheckFact(
                "contradicted",
                "case",
                found.case_id,
                verdict.score.name,
                verdict.assertion_id,
                after=verdict.score.score,
                threshold=verdict.threshold,
                good=found.good,
                on_the_steps=found.on_the_steps,
            )
        )
    return out


def _checks(run: Run, comparison: Comparison | None) -> list[Fact]:
    """The checks, worst first, in the document's own reading order."""
    if comparison is None:
        return _checks_alone(run)

    by_outcome: dict[str, list[AssertionDelta]] = {}
    for delta in comparison.deltas:
        if delta.instrument and not _errored(delta):
            # Not a check of the system, so not in a list of what moved in it:
            # its only gate is its band, which the tally states. An errored one
            # stays, because it is unjudged like any other. (ADR 0024 §4.4) A
            # reviewed answer's gate is the person's verdict, stated there too.
            # (ADR 0059 §1)
            continue
        if delta.outcome == "unchanged" and not _moved(delta):
            # A check that did not move at all is in the tally and nowhere
            # else. The dossier this depth is taken from draws the line in the
            # same place, and for the reason that makes the floor readable: a
            # movement the interval absorbed has to be shown, or the word
            # "noise" is printed over a page with no noise on it.
            continue
        by_outcome.setdefault(delta.outcome, []).append(delta)

    out: list[Fact] = _contradictions(run)
    for outcome in _OUTCOME_ORDER:
        for delta in by_outcome.get(outcome, []):
            out.append(_check_fact(delta))
    out.extend(_suspensions(run))
    return out


def _errored(delta: AssertionDelta) -> bool:
    return delta.current is not None and delta.current.status == "error"


def _moved(delta: AssertionDelta) -> bool:
    before = None if delta.baseline is None else delta.baseline.score.score
    after = None if delta.current is None else delta.current.score.score
    return before != after


def _check_fact(delta: AssertionDelta) -> CheckFact:
    """One delta, as a fact. `within_noise` becomes the kind rather than riding
    beside it: in a comparison it is a qualifier on `unchanged`, but a reading
    says one thing per line, and "moved, and the interval covered it" is a
    different sentence from "did not move enough to count"."""
    kind: CheckKind = "within_noise" if delta.within_noise else delta.outcome
    now = delta.current
    before = delta.baseline
    # A qualifier on the outcome again, and a sentence of its own. One that
    # started applying and fails stays `regressed`: that is what it did.
    # (ADR 0092 §7)
    if delta.stopped_applying:
        kind = "stopped_applying"
    elif delta.started_applying and delta.outcome != "regressed":
        kind = "started_applying"
    # One side is always present — `compare()` emits no delta with neither —
    # and the identity is the same on both, which is what paired them.
    named = now if now is not None else before
    assert named is not None
    return CheckFact(
        kind=kind,
        scope=delta.scope,
        case_id=delta.case_id,
        assertion=delta.assertion,
        assertion_id=named.assertion_id,
        before=None if before is None else before.score.score,
        after=None if now is None else now.score.score,
        delta=delta.delta,
        threshold=None if now is None else now.threshold,
        noise=Noise(
            delta.noise_min,
            delta.noise_max,
            delta.noise_samples,
            width=delta.noise_width,
            sd=delta.noise_sd,
            judged=delta.noise_judged,
            asked=delta.noise_asked,
        ),
        noise_source="reference" if delta.noise_min is not None else "",
        false_worse=delta.false_worse,
        # Read off *this run's* verdict, not the delta's interval: the noise
        # above is the baseline's, because that is what a movement is judged
        # against, while being on the line is a fact about the measurement this
        # run just took. (ADR 0018 §8)
        on_the_line=now is not None and on_the_line(now),
        denominator_moved=delta.denominator_moved,
        # Only where they are the point. A comparable aggregate has a
        # `considered` too, and carrying it would put on every row a number
        # nothing prints — and a field that is filled is a field a later edit
        # finds a use for, which is how a reading starts saying more than it
        # read. (the delta-pass over 0.15.1)
        considered=(
            counted_cases(now)
            if (delta.denominator_moved or delta.common is not None) and now is not None
            else None
        ),
        reference_considered=(
            counted_cases(before)
            if (delta.denominator_moved or delta.common is not None)
            and before is not None
            else None
        ),
        common=delta.common,
        causes=delta.causes,
        uncounted=delta.uncounted,
        counted=_counted(delta),
        judged_passed=(
            before is not None and before.status == "pass"
            if delta.stopped_applying
            else now is not None and now.status == "pass"
            if delta.started_applying
            else None
        ),
        unjudged=(
            errored_counts(now, before)
            if delta.denominator_moved and now is not None and before is not None
            else None
        ),
    )


def _counted(delta: AssertionDelta) -> Denominator | None:
    """The denominator this run's side of `delta` was computed over, where it
    has one the run does not disprove.

    Read off the row rather than recomputed from the verdict: `compare()` has
    already checked the number against the run, and a delta carries no run of
    its own to check it against. (F-4, the second 0.17.0 delta-pass)
    """
    return None if delta.scope != "run" else delta.counted


def _checks_alone(run: Run) -> list[Fact]:
    """A run with no reference: what it found, not what moved.

    A check that passed is in the tally and nowhere
    else — naming every green check would bury the ones that are not, and the
    document this is held against files them in a section that is closed.
    A reviewed answer the judge contradicted leads, whichever way its verdict
    went: that is what the run found on it. (ADR 0059 §1)
    """
    out: list[Fact] = _contradictions(run)
    out += [
        CheckFact(
            "failing",
            "case",
            case.case_id,
            verdict.score.name,
            verdict.assertion_id,
            after=verdict.score.score,
            threshold=verdict.threshold,
            noise=_recorded_noise(verdict),
            noise_source="run" if verdict.score.sampled else "",
            on_the_line=on_the_line(verdict),
        )
        for case in run.results
        for verdict in case.verdicts
        # A calibration case's pass or fail is a threshold read against an
        # answer nobody generated; what it found is its band, in the tally.
        # And a reviewed answer's, whose fail is the person's no when the judge
        # agrees: its finding is the tally's. (ADR 0059 §1)
        if verdict.status == "fail"
        and case.calibration is None
        and case.reviewed is None
    ]
    out.extend(
        CheckFact(
            "failing",
            "run",
            "",
            verdict.score.name,
            verdict.assertion_id,
            after=verdict.score.score,
            threshold=verdict.threshold,
            noise=_recorded_noise(verdict),
            noise_source="run" if verdict.score.sampled else "",
            on_the_line=on_the_line(verdict),
            # Checked against the run, which this reading holds: a figure whose
            # matrix the run disproves states no denominator rather than a
            # wrong one. (F-4, the second 0.17.0 delta-pass)
            counted=checked_denominator(verdict, case_count(run)),
        )
        for verdict in run.aggregate
        if verdict.status == "fail"
    )
    out.extend(
        CheckFact(
            "errored",
            found.scope,
            found.case_id,
            found.verdict.score.name,
            found.verdict.assertion_id,
            threshold=found.verdict.threshold,
            counted=(
                checked_denominator(found.verdict, case_count(run))
                if found.scope == "run"
                else None
            ),
        )
        for found in errored_verdicts(run)
    )
    # Named, every one: nothing was checked there, and a run read alone has no
    # other line that would say it. (ADR 0092, *Consequences*)
    out.extend(
        CheckFact(
            "not_applicable",
            "case",
            case.case_id,
            verdict.score.name,
            verdict.assertion_id,
            threshold=verdict.threshold,
        )
        for case in run.results
        for verdict in case.verdicts
        if verdict.status == "not_applicable"
    )
    out.extend(
        CheckFact(
            "not_applicable",
            "run",
            "",
            verdict.score.name,
            verdict.assertion_id,
            threshold=verdict.threshold,
            counted=checked_denominator(verdict, case_count(run)),
        )
        for verdict in run.aggregate
        if verdict.status == "not_applicable"
    )
    out.extend(_suspensions(run))
    return out


def _recorded_noise(verdict: Verdict) -> Noise:
    """The interval this run's own samples spanned, where it took more than one.

    Not the baseline's — read alone, there is no baseline, and this is the only
    interval such a run can honestly show: what the instrument did when asked
    the same question several times. Absent at `samples=1`, where `Score` records
    none and ADR 0006 §5's silence applies unchanged.
    """
    score = verdict.score
    if not score.sampled:
        return Noise()
    return Noise(score.sample_min, score.sample_max, len(score.samples))


def _suspensions(run: Run) -> list[Fact]:
    """The cases somebody set aside, named and without their reasons.

    That a case was set aside is a fact about coverage and travels; the stated
    reason is payload and does not, exactly as `run_document` carries
    `suspended` as a boolean. A developer writes things like "fails on the
    Rossi account".
    """
    return [
        CheckFact("suspended", "case", case.case_id, "", "")
        for case in run.results
        if case.suspended is not None
    ]


# --------------------------------------------------------------------------- #
# The prose. One rendering of the list above, and the wire is the other.
# --------------------------------------------------------------------------- #


def _band_left(item: ScaleLost, locale: Locale) -> str:
    """One case outside its band, as the report's section reads it: the case,
    the check, the score and which side of which band."""
    return phrase(
        locale,
        "explain.tally.calibration.case",
        case=item.case_id,
        check=item.check,
        score=fmt_score(item.score),
        side=phrase(locale, f"explain.side.{item.side}"),
        low=fmt_score(item.low),
        high=fmt_score(item.high),
    )


def judge_words(
    run: Run,
    *,
    locale: Locale,
    answer_chars: int = 600,
    report: Sequence[str] = (),
) -> tuple[str, ...]:
    """What the judge said, case by case under each check, where its samples
    did not reach the same verdict or one of them could not judge: the reason
    the fold kept, which closes with each sample's words, and under it the
    answer the target gave in the sample that disagreed. Then, where the run
    recorded the answers or the samples failed for different reasons, each case
    a judged check failed in every sample: the reason as recorded, which then
    closes with each sample's words, and the first answer where there is one.
    Empty where there is none, and for a redacted run, which carries no
    reason and no answer.

    An answer is cut at `answer_chars` characters, and the cut says how many
    remain and the command that shows the whole answer. A structured answer is
    shown as the compact JSON the run recorded it as.

    `report` is that command's words as the front end that prints this
    builds them, with the suite, the locale and where to look, as `run`'s
    next line names them. Without it the command is `digline report --run`
    and the run's key, which no shell completes on its own: `report` needs
    the suite and the locale too.

    **Not a fact, and read beside them.** No fact carries a reason or an
    answer (§4), so this reads the run, and only `digline explain`'s terminal
    reading prints it, after the facts; `explain --json` and the MCP `explain`
    never do, no sentence that sums the run up quotes it, and the run report
    keeps its own section of answers. (ADR 0012 §4, as amended 2026-11-12 and
    2026-12-01)
    """
    if answer_chars < 1:
        raise ValueError(f"answer_chars is {answer_chars}: it is at least 1")
    if run.redacted:
        return ()
    key = key_of(run.created_at, run.config_hash)
    command = shlex.join(report or ("digline", "report", "--run", key))
    torn: list[str] = []
    failed: list[str] = []
    for case in run.results:
        for verdict in case.verdicts:
            if not verdict.judged or not verdict.reason:
                continue
            # In every sample it said the same: that it does not apply.
            # (ADR 0092 §4)
            if verdict.status == "not_applicable":
                continue
            metadata = verdict.score.metadata
            samples = metadata.get("samples")
            several = isinstance(samples, int) and samples >= 2
            unanimous = not several or (
                metadata.get("agreement") == 1 and not metadata.get("errored_samples")
            )
            if not unanimous:
                torn.append(f"{case.case_id} · {verdict.score.name}")
                torn.append(f"  {verdict.reason}")
                torn.extend(
                    _disagreeing_answers(
                        case,
                        verdict,
                        command=command,
                        locale=locale,
                        limit=answer_chars,
                    )
                )
            elif verdict.status == "fail" and (
                case.responses or said_each_sample(verdict)
            ):
                # Where the run recorded the answers, or where the samples
                # failed for different reasons: otherwise this would be every
                # failed case's reason again, which the run report's Reason
                # column already is (P-1742). The fold closes such a reason
                # with what each sample said, and that is the judge's words a
                # reader came for. (P-1795)
                failed.append(f"{case.case_id} · {verdict.score.name}")
                failed.append(f"  {verdict.reason}")
                if case.responses:
                    failed.extend(
                        _answer_lines(
                            case.responses[0],
                            label=_label(locale, case, 0),
                            command=command,
                            locale=locale,
                            limit=answer_chars,
                        )
                    )
                else:
                    # Where the run recorded no answer, one line says so, as
                    # under a check whose samples disagreed. (ADR 0012 §4, as
                    # amended 2026-12-01)
                    failed.append(
                        f"  {phrase(locale, 'explain.judge.answer.unrecorded')}"
                    )
    lines: list[str] = []
    if torn:
        lines.extend((phrase(locale, "explain.heading.judge"), *torn))
    if failed:
        if lines:
            lines.append("")
        lines.extend((phrase(locale, "explain.heading.judge.failed"), *failed))
    return tuple(lines)


def _disagreeing_answers(
    case: CaseResult, verdict: Verdict, *, command: str, locale: Locale, limit: int
) -> list[str]:
    """The answers under a check whose samples disagreed, in the four cases
    P-1742 ruled.

    - **No answer recorded**: one line that says so.
    - **One answer**: the samples were the judge's, over that answer.
    - **One score per sample judged**: each judged sample's verdict is its
      score against the threshold, and the answers in the minority are shown,
      every judged one where the two sides are even. The samples that errored
      are the ones `Score.errored_at` names, and are not shown. Nor are those
      the check did not apply to, `Score.not_applicable_at`: they voted for
      neither side. (ADR 0080 §3, ADR 0092 §4)
    - **Otherwise** the scores cannot be put against the answers: a run
      written before schema 26 kept the scores of the samples that were
      judged and not which ones errored. Every answer is shown, numbered,
      under a line that says so.
    """
    responses = case.responses
    if not responses:
        return [f"  {phrase(locale, 'explain.judge.answer.unrecorded')}"]
    if len(responses) == 1:
        return _answer_lines(
            responses[0],
            label=_label(locale, case, 0),
            command=command,
            locale=locale,
            limit=limit,
        )
    metadata = verdict.score.metadata
    scores = metadata.get("scores")
    errored = {*verdict.score.errored_at, *verdict.score.not_applicable_at}
    # The samples the scores belong to, in order: every one but those that
    # errored. Before schema 26 nothing said which errored, so the scores line
    # up only where none did. (ADR 0080 §3)
    judged = [i for i in range(len(responses)) if i not in errored]
    shown: list[int]
    lines: list[str] = []
    if (
        isinstance(scores, list)
        and len(cast(list[object], scores)) == len(judged)
        and all(isinstance(s, int | float) for s in cast(list[object], scores))
        and all(i < len(responses) for i in errored)
    ):
        passed = [
            meets(float(cast(float, s)), verdict.threshold)
            for s in cast(list[object], scores)
        ]
        in_favour = sum(passed)
        against = len(passed) - in_favour
        if in_favour == against:
            shown = judged
        else:
            minority = in_favour < against
            shown = [i for i, p in zip(judged, passed, strict=True) if p == minority]
    else:
        shown = list(range(len(responses)))
        lines.append(f"  {phrase(locale, 'explain.judge.answer.unaligned')}")
    for index in shown:
        lines.extend(
            _answer_lines(
                responses[index],
                label=_label(locale, case, index),
                command=command,
                locale=locale,
                limit=limit,
            )
        )
    return lines


def _label(locale: Locale, case: CaseResult, index: int) -> str:
    """`the answer:` where the case recorded one, `the answer in sample N:`
    where it recorded several, numbered from 1 as the run report numbers them."""
    if len(case.responses) == 1:
        return phrase(locale, "explain.judge.answer.one")
    return phrase(locale, "explain.judge.answer.sample", sample=index + 1)


def _answer_lines(
    response: RecordedResponse,
    *,
    label: str,
    command: str,
    locale: Locale,
    limit: int,
) -> list[str]:
    """One recorded answer, under its label, cut at `limit` characters."""
    if response.output is None:
        # Over the recorder's ceiling: measured, and not kept. (ADR 0015 §3)
        return [f"  {label} {phrase(locale, 'explain.judge.answer.oversize')}"]
    text = response.output
    lines = [f"  {label}"]
    lines.extend(f"    {line}" for line in text[:limit].splitlines() or [""])
    if len(text) > limit:
        lines.append(
            "    "
            + phrase(
                locale,
                "explain.judge.answer.more",
                count=len(text) - limit,
                command=command,
            )
        )
    return lines


def rule_words(rule: str | None, *, locale: Locale) -> tuple[str, ...]:
    """The suite's review rule, for `explain`'s terminal reading, under the
    agreement reading: what a yes meant to the person whose verdicts the
    figures read, or that the suite does not say. (ADR 0067 §2)

    **Not a fact, and read beside them**, as the judge's words are: a rule is
    a suite's words, which may carry the end company's own, and no fact
    carries those. Only `digline explain`'s terminal reading prints it;
    `explain --json` and the MCP `explain` never do. (ADR 0012 §4)
    """
    if rule is None:
        return (phrase(locale, "agreement.no_rule"),)
    return (phrase(locale, "agreement.rule", rule=rule),)


def suspended_words(run: Run) -> Mapping[str, str]:
    """The reason each suspended case states, by case id, as the run recorded
    it from the suite: for `explain`'s terminal reading, under the line that
    says the case was set aside. Empty for a redacted run, and without a case
    whose reason was withheld: a placeholder is not a reason.

    **Not a fact, and read beside them**, as the judge's words are: the
    reason is a developer's words, which may carry the end company's ("fails
    on the Rossi account"), and no fact carries those. Only `digline
    explain`'s terminal reading prints it; `explain --json` and the MCP
    `explain` never do. (ADR 0012 §4, as amended 2026-12-06)
    """
    if run.redacted:
        return {}
    return {
        case.case_id: case.suspended
        for case in run.results
        if case.suspended is not None and case.suspended != REDACTED
    }


def case_words(run: Run, baseline: Run | None, *, locale: Locale) -> tuple[str, ...]:
    """The two sentences of ADR 0065 that `compare` says, for `explain`: the
    cases on one side only, by name, and the cases a person left out of the
    reference at its promotion, with who. Empty without a reference, and
    where neither holds.

    **Not facts, and read beside them**, as the judge's words are: the fact
    list is closed by ADR 0012 §3, and these move no exit code. Only
    `digline explain`'s terminal reading prints them, after the counts;
    `explain --json` and the MCP `explain` never do. The sentences are
    `compare`'s own, so the two commands cannot say the change two ways.
    (P-1676)
    """
    if baseline is None:
        return ()
    carried = frozenset(case.case_id for case in run.results)
    # An excluded case this run carries is said in the exclusion's sentence
    # and not among the cases added, as `compare` says it. (ADR 0072 §3)
    measured = (
        frozenset(item.case_id for item in baseline.excluded_at_promotion) & carried
    )
    moved = cases_changed(
        frozenset(case.case_id for case in baseline.results) | measured,
        carried,
    )
    lines = (
        # Not for a re-judge, as `compare` does not say it: its cases are its
        # source's, read where the source is. (P-1919)
        "" if run.rejudged_from is not None else cases_changed_fact(moved, locale),
        # Which of the cases added this run fails, and what the reference
        # itself does not pass: `compare`'s two sentences. (ADR 0072 §6)
        added_failing_fact(
            tuple(
                case_id
                for case_id, _checks in not_passing(run).cases
                if case_id in moved.added
            ),
            locale,
        ),
        reference_failing_fact(not_passing(baseline), locale),
        excluded_fact(baseline.excluded_at_promotion, locale, measured=measured),
        accepted_fact(baseline.accepted_contradictions, locale),
    )
    return tuple(line for line in lines if line)


def explain_text(
    reading: Sequence[Fact],
    *,
    locale: Locale,
    cases: Sequence[str] = (),
    rule: Sequence[str] = (),
    stated: Mapping[str, str] | None = None,
    show_held_out: bool = False,
) -> tuple[str, ...]:
    """The reading, in sentences. One line per fact, in the list's order, but
    for the unjudged tally of a run that judged no case, which says nothing
    rather than something false of it (#576).

    A pure function of the fact list and of nothing else — that is what makes
    "the prose is a render of the list" a property rather than a promise
    (ADR 0012 §3). It is not told which scope it is in: it reads that off the
    list, because a comparison always states whether the suite's rules moved
    and a run read alone has nothing to say about a reference.

    Headings are structure, not facts. They name a group and state nothing, so
    they are the one thing here that answers to no entry in the list.

    `cases` is the other: `case_words()`'s sentences, which are text and not
    facts, printed after the counts as they were handed in. `()` prints
    nothing, which is every reading but a terminal one. (P-1676)

    `rule` is `rule_words()`'s line, the suite's review rule, printed under
    the agreement reading where there is one, and text for the reason `cases`
    is: no fact carries a suite's words. (ADR 0067 §2, ADR 0012 §4)

    `stated` is `suspended_words()`: the reason each suspended case states,
    printed in the line that says it was set aside. `None` prints, for every
    suspended case, that the reason is not carried here, which is every
    reading but a terminal one. (ADR 0012 §4, as amended 2026-12-06)

    `show_held_out` is `explain --show-held-out`: the agreement reading names
    its held-out answers, each disagreement with the judge's reason, under
    the line that says they are no longer held out once read. Without it they
    are counted and never named. (ADR 0067 §1 (e))
    """
    strings(locale)  # fail here, not halfway through a reading

    compared = any(
        isinstance(fact, TallyFact) and fact.kind == "suite_config" for fact in reading
    )
    tallies = [f for f in reading if isinstance(f, TallyFact)]
    settings = [f for f in reading if isinstance(f, SettingFact)]
    checks = [f for f in reading if isinstance(f, CheckFact)]
    where = "compared" if compared else "alone"

    # The two counts the unjudged sentence divides by, read off the list like
    # every other number here rather than off the run.
    counts = {fact.kind: fact.count for fact in tallies}
    lines: list[str] = [phrase(locale, "explain.heading.tally")]
    # A tally line can be empty: one that would say something false of this run
    # says nothing instead. (#576)
    lines.extend(
        line for fact in tallies if (line := _tally_line(fact, locale, counts))
    )
    lines.extend(cases)

    agreed = [f for f in tallies if f.kind == "agreement" and f.agreement]
    for fact in agreed:
        assert fact.agreement is not None
        lines.append("")
        lines.append(phrase(locale, "section.agreement"))
        lines.extend(
            agreement_lines(fact.agreement, locale, show_held_out=show_held_out)
        )
        lines.extend(rule)

    for fact in tallies:
        if fact.kind == "rubrics" and fact.rubrics is not None:
            lines.append("")
            lines.append(phrase(locale, "section.rubric"))
            lines.extend(rubric_lines(fact.rubrics, locale))

    lines.append("")
    lines.append(phrase(locale, f"explain.heading.settings.{where}"))
    if settings:
        lines.extend(_setting_line(fact, locale) for fact in settings)
    else:
        lines.append(phrase(locale, "explain.nothing"))

    lines.append("")
    lines.append(phrase(locale, f"explain.heading.checks.{where}"))
    if checks:
        lines.extend(
            _check_line(fact, locale, compared=compared, stated=stated)
            for fact in checks
        )
    else:
        lines.append(phrase(locale, "explain.nothing"))
    return tuple(lines)


def _none_applied(counts: dict[str, int]) -> bool:
    """Whether every check of the run does not apply to its case."""
    return 0 < counts.get("not_applicable", 0) == counts.get("checks", 0)


def _tally_line(fact: TallyFact, locale: Locale, counts: dict[str, int]) -> str:
    match fact.kind:
        case "unjudged":
            # *Every case could be judged.* means no case ended unjudged, and a
            # run whose every case was suspended, or that holds none, meets that
            # while judging nothing; the Italian says *every case was judged*,
            # which is false there. So it is said only where a case was judged.
            # The suspensions, on their own line, say why. (#576)
            judged = counts.get("cases", 0) - counts.get("suspended", 0) - fact.count
            if fact.count == 0 and judged <= 0:
                return ""
            # Nor where no check applied to any case: the next line says so,
            # and *every case was judged* beside it is its opposite. (ADR 0092)
            if fact.count == 0 and _none_applied(counts):
                return ""
            # Nor over a run that lacks a declared case, which the next line
            # names: that case was not judged either. (P-1915)
            if fact.count == 0 and counts.get("absent", 0):
                return ""
            return unjudged_sentence(
                counts.get("cases", 0),
                fact.count,
                counts.get("suspended", 0),
                locale=locale,
                key="explain.tally.unjudged",
            )
        case "cases" | "checks" | "suspended":
            return phrase(
                locale,
                f"explain.tally.{fact.kind}.{_count(fact.count)}",
                count=fact.count,
            )
        case "within_noise":
            return phrase(
                locale,
                f"explain.tally.within_noise.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
            )
        case "suite_config":
            moved = "changed" if fact.state else "unchanged"
            return phrase(locale, f"explain.tally.suite_config.{moved}")
        case "comparability":
            return phrase(locale, "explain.tally.comparability")
        case "on_the_line":
            return phrase(
                locale,
                f"explain.tally.on_the_line.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
            )
        case "given_before":
            return phrase(locale, "fact.given_before")
        case "rejudged":
            if fact.reviewed_only:
                return phrase(locale, "explain.tally.rejudged.reviewed")
            other = fact.source_suite
            if other is None:
                return phrase(locale, "explain.tally.rejudged")
            said = phrase(locale, "explain.tally.rejudged.suite", suite=other.suite)
            return f"{said} {identity_fact(other, locale)}"
        case "canary":
            return phrase(locale, "explain.tally.canary")
        case "echoed":
            return phrase(locale, "explain.tally.echoed")
        case "denominator_moved":
            return phrase(
                locale,
                "explain.tally.denominator_moved."
                f"{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
            )
        case "absent":
            return absent_fact(fact.absent_cases, locale)
        case "not_applicable":
            how = (
                "all" if _none_applied(counts) else "one" if fact.count == 1 else "many"
            )
            return phrase(
                locale, f"explain.tally.not_applicable.{how}", count=fact.count
            )
        case "awaiting":
            return phrase(
                locale,
                f"fact.awaiting.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
            )
        case "awaiting_unjudged":
            return phrase(
                locale,
                f"fact.awaiting.unjudged.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
            )
        case "uncertain":
            return phrase(
                locale,
                f"explain.tally.uncertain.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
                cases="; ".join(
                    uncertain_said(item, locale) for item in fact.uncertain
                ),
            )
        case "calibration":
            return phrase(
                locale,
                f"explain.tally.calibration.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
                cases="; ".join(_band_left(item, locale) for item in fact.bands),
            )
        case "reviewed":
            said = contradicted_said(fact.contradictions, locale)
            return phrase(
                locale,
                f"explain.tally.reviewed.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
                said=said[:1].upper() + said[1:],
                cases="; ".join(
                    phrase(
                        locale,
                        f"explain.tally.reviewed.{item.direction}",
                        case=item.case_id,
                        check=item.check,
                    )
                    for item in fact.contradictions
                ),
            )
        case "unreconciled":
            return phrase(
                locale,
                f"explain.tally.unreconciled.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
            )
        case "misnamed":
            return phrase(
                locale,
                f"explain.tally.misnamed.{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
            )
        case "reference_unreconciled":
            return phrase(
                locale,
                "explain.tally.reference_unreconciled."
                f"{'one' if fact.count == 1 else 'many'}",
                count=fact.count,
            )
        case "shape":
            assert fact.shape is not None
            return _shape_line(fact.shape, locale)
        case "agreement" | "rubrics":
            # Not a line among the counts: a block of its own, under them,
            # which `explain_text` prints. (ADR 0067 §1 (c), (d))
            return ""
    assert_never(fact.kind)


def _share(side: ShapeSide) -> str:
    """`97.1%`: one decimal, the dot in every locale."""
    return f"{100 * side.extremes / side.scores:.1f}%"


def _shape_line(item: Shape, locale: Locale) -> str:
    """The two shares and their counts, and what each left out — never a word
    about whether one is more than the other. (ADR 0024 §6.3)"""
    run, reference = item.run, item.reference
    if not run.scores:
        text = phrase(locale, "explain.tally.shape.none", check=item.check)
    elif reference is None or not reference.scores:
        text = phrase(
            locale,
            "explain.tally.shape.noreference",
            check=item.check,
            share=_share(run),
            scores=run.scores,
        )
    else:
        text = phrase(
            locale,
            "explain.tally.shape",
            check=item.check,
            share=_share(run),
            scores=run.scores,
            reference_share=_share(reference),
            reference_scores=reference.scores,
        )
    for count, key in (
        (run.sample_means, "explain.tally.shape.sample_means"),
        (run.single_claim, "explain.tally.shape.single_claim"),
        (run.claims_unrecorded, "explain.tally.shape.claims_unrecorded"),
        # The reference's own, because the pairing leaves verdicts out there
        # too, and an absence nobody names is a misreading by omission.
        (
            0 if reference is None else reference.sample_means,
            "explain.tally.shape.reference_sample_means",
        ),
    ):
        if count:
            suffix = "one" if count == 1 else "many"
            text += phrase(locale, f"{key}.{suffix}", count=count)
    return text


def _count(count: int) -> str:
    """`none`, `one` or `many` — the suffix the tables are written in.

    Three forms rather than a plural rule: "1 case ran" and "no case ran" are
    different sentences in both locales, and a `{count}` template that produced
    "1 cases" would be the sort of thing a reader stops trusting the rest of
    the document for.
    """
    if count == 0:
        return "none"
    return "one" if count == 1 else "many"


def _setting_line(fact: SettingFact, locale: Locale) -> str:
    before, after = fmt_value(fact.before), fmt_value(fact.after)
    if fact.outcome is None:
        # Read alone: what it *was*, because there is no second version for it
        # to have moved from. `_run_artifacts` says the same thing by leaving
        # the outcome column out rather than filling it with a dash.
        if fact.kind != "artifact":
            return phrase(
                locale,
                f"explain.setting.{fact.kind}.alone{_verb(fact)}",
                name=fact.name,
                after=after,
            )
        withheld = ".withheld" if fact.withheld else ""
        return phrase(
            locale, f"explain.setting.artifact.alone{withheld}", name=fact.name
        )

    if fact.kind == "artifact":
        return _artifact_line(fact, locale)
    if fact.kind == "rule":
        return _rule_line(fact, locale, before=before, after=after)
    # An identity row names an instrument rather than a parameter, so a judge
    # that appears or disappears is one that started or stopped grading — never
    # a value that moved. `config_deltas` fixes that; this only reads it.
    if fact.kind == "judge" and fact.name == IDENTITY_FIELD:
        if fact.outcome == "new":
            return phrase(locale, "explain.setting.judge.added", after=after)
        if fact.outcome == "missing":
            return phrase(locale, "explain.setting.judge.removed", before=before)
    return phrase(
        locale,
        f"explain.setting.{fact.kind}.{fact.outcome}{_verb(fact)}",
        name=fact.name,
        before=before,
        after=after,
    )


def _rule_line(fact: SettingFact, locale: Locale, *, before: str, after: str) -> str:
    """One rule, with its direction where it has one.

    The key carries the direction as a suffix rather than the sentence carrying
    it as a clause, because the two directions are different sentences in both
    locales and a clause bolted onto one sentence would have to be grammatical
    in both. `""` falls through to the key with no suffix, which is the sentence
    that names both values and no verb — `samples` on a run-level aggregate,
    and only that. (ADR 0028 §4)

    The agreement floor is its own key, because it is the one row here that is
    not a rule that moved but a rule nobody can say moved. (ADR 0028 §5)
    """
    if fact.name == AGREEMENT_FIELD:
        return phrase(locale, "explain.setting.rule.unnameable")
    # The expansion wins where there is one: a gate that arrived because a case
    # was labelled is a tightening, but *why* it arrived is the thing the reader
    # would otherwise misread, and only one suffix fits in one key.
    marker = fact.expansion or fact.direction
    return phrase(
        locale,
        f"explain.setting.rule.{fact.outcome}{'.' + marker if marker else ''}",
        name=fact.name,
        before=before,
        after=after,
    )


def _verb(fact: SettingFact) -> str:
    """The suffix that picks the verb: withheld, reported, recorded, or
    configured.

    A sent parameter is one the suite *configured*; an `OBSERVED_FIELDS` one is
    one the provider *reported*, and saying the run "was configured with"
    `resolved_model` would be as false as the "answered with" this replaces —
    nobody configured it. Where the name is a token neither can be told, and
    the verb is "recorded", which is true of both (#275). `render.field_verb`
    makes that split, for this reading and for the report, and only where a
    verb is spoken: `new`, `missing` and `unknown` say "recorded" already.
    (ADR 0005 §9; ADR 0020 §3, row 7)
    """
    if fact.outcome is None and fact.withheld:
        # `.withheld` exists on the `alone` keys only. Compared, a withheld
        # field is `unknown`, and that string already says "or it was withheld".
        return ".withheld"
    if fact.outcome in (None, "changed"):
        return field_verb(fact.name)
    return ""


def _artifact_line(fact: SettingFact, locale: Locale) -> str:
    if fact.outcome != "changed":
        return phrase(
            locale, f"explain.setting.artifact.{fact.outcome}", name=fact.name
        )
    # A zero tally means there was nothing to count — a side absent, or a text
    # withheld — which is a different statement from "nothing changed", and the
    # sentence without the numbers is the one that does not claim otherwise.
    if not fact.added and not fact.removed:
        return phrase(
            locale, "explain.setting.artifact.changed.untallied", name=fact.name
        )
    # `artifacts.tally` and not a second spelling of the same two numbers: the
    # report prints "+3 −1 lines" and the terminal summary prints it too, so a
    # reading that wrote its own would be a third rendering of one arithmetic.
    return phrase(
        locale,
        "explain.setting.artifact.changed",
        name=fact.name,
        tally=phrase(locale, "artifacts.tally", added=fact.added, removed=fact.removed),
    )


#: What separates a case from the check on it. The same middle dot the terminal
#: summary uses, and not a slash: a slash reads as a path, and a case id can
#: contain one.
SUBJECT_SEPARATOR = " · "


def _where(fact: CheckFact, locale: Locale) -> str:
    subject = (
        fact.case_id if fact.scope == "case" else phrase(locale, "explain.where.run")
    )
    return f"{subject}{SUBJECT_SEPARATOR}{fact.assertion}"


def _check_line(
    fact: CheckFact,
    locale: Locale,
    *,
    compared: bool,
    stated: Mapping[str, str] | None = None,
) -> str:
    """One check in a sentence, and then — for a run-level figure that left
    cases out — the sentence that says how many and why. A suspended case
    whose reason `stated` holds says it."""
    if fact.kind == "suspended" and stated is not None and fact.case_id in stated:
        return phrase(
            locale,
            "explain.check.suspended.stated",
            case=fact.case_id,
            reason=stated[fact.case_id],
        )
    said = _check_said(fact, locale, compared=compared)
    if fact.counted is None:
        return said
    counted = denominator_sentence(fact.counted, locale=locale, whole=False)
    return f"{said} {counted}" if counted else said


def _common_said(fact: CheckFact, where: str | None, locale: Locale) -> str:
    """`explain.check.common` for `where`, or `detail.common` where there is
    none, the clause a flip carries; `""` where the fact carries no `common`.
    (ADR 0078 §5)"""
    common = fact.common
    if common is None or fact.before is None or fact.after is None:
        return ""
    return phrase(
        locale,
        "detail.common" if where is None else "explain.check.common",
        **({} if where is None else {"where": where}),
        cases=common.cases,
        before=fmt_score(common.score_before),
        now=fmt_score(common.score_now),
        whole_before=fmt_score(fact.before),
        whole_now=fmt_score(fact.after),
        reference_considered=fact.reference_considered,
        considered=fact.considered,
    )


def _check_said(fact: CheckFact, locale: Locale, *, compared: bool) -> str:
    where = _where(fact, locale)
    before = ABSENT if fact.before is None else fmt_score(fact.before)
    now = ABSENT if fact.after is None else fmt_score(fact.after)
    # The size of the movement, unsigned: the direction is in the verb, and
    # "a drop of -0.130000" is the sort of double negative a reader has to
    # stop and unpick.
    moved = ABSENT if fact.delta is None else fmt_score(abs(fact.delta))

    # Before the match and not a branch inside it, because it overrides the kind
    # rather than qualifying it: `regressed` and `improved` are the two kinds a
    # moved denominator can carry, and both of their sentences name a direction
    # this comparison cannot establish. This is the line that stopped a reading
    # from printing "recall got better: 1.000000 to 1.000000" under a tally
    # saying the two were not the same measurement. (ADR 0012 §3; the delta-pass
    # over 0.15.1)
    # From 1.6 the kind is `not_compared` wherever the flag is true; the flag
    # is still read, so a fact built by hand says the same. (ADR 0012 §3, as
    # amended 2026-12-07)
    # Compared on the cases both runs judged: the figure that decided the
    # kind, both whole runs, and what moved the count. A flip from `pass` to
    # `fail` keeps its own sentence, with this beside it. (ADR 0078 §5)
    # `common` without the flag is that flip: the flag never rides down.
    common = _common_said(fact, where, locale)
    if common and fact.denominator_moved:
        return common + causes_text(fact.causes, locale)
    if fact.kind == "not_compared" and (fact.before is None or fact.after is None):
        # The check the aggregate counts applied to no case on one side, so
        # there is one figure and nothing to set beside it. (ADR 0092 §7)
        side = "run" if fact.after is None else "reference"
        return phrase(
            locale,
            f"explain.check.not_compared.{side}",
            where=where,
            before=before,
            now=now,
        ) + causes_text(fact.causes, locale)
    if fact.denominator_moved or fact.kind == "not_compared":
        said = phrase(
            locale,
            "explain.check.incomparable",
            where=where,
            before=before,
            now=now,
            considered=fact.considered,
            reference_considered=fact.reference_considered,
        )
        if fact.uncounted is not None:
            said += phrase(locale, f"detail.uncounted.{fact.uncounted}")
        if fact.causes is not None:
            return said + causes_text(fact.causes, locale)
        if fact.unjudged is None:
            return said
        here, there = fact.unjudged
        return said + phrase(
            locale, "detail.incomparable.unjudged", now=here, before=there
        )

    match fact.kind:
        case "regressed" if fact.judged_passed is False:
            return phrase(
                locale, "explain.check.started_applying.fail", where=where, now=now
            )
        case "stopped_applying" | "started_applying":
            word = "pass" if fact.judged_passed else "fail"
            return phrase(
                locale,
                f"explain.check.{fact.kind}.{word}",
                where=where,
                before=before,
                now=now,
            )
        case "not_applicable":
            return phrase(locale, "explain.check.not_applicable", where=where)
        case "regressed" | "improved":
            said = phrase(
                locale,
                f"explain.check.{fact.kind}",
                where=where,
                before=before,
                now=now,
                delta=moved,
            )
            # A flip from `pass` to `fail` over a moved count: the figure on
            # the cases both runs judged beside it. (ADR 0078 §4)
            flip = _common_said(fact, None, locale)
            return (
                said
                + _beyond(fact, locale)
                + _bar(fact, locale, compared=compared)
                + _on_line(fact, locale)
                + (f" {flip}" if flip else "")
                + causes_text(fact.causes, locale)
            )
        case "unchanged" | "within_noise":
            if fact.kind == "within_noise" and fact.noise.from_the_mean:
                # The floor printed with its inputs, because a declared width
                # cannot be checked by eye otherwise. (ADR 0050, the fourth item)
                said = phrase(
                    locale,
                    "explain.check.within_noise.mean",
                    where=where,
                    before=before,
                    now=now,
                    noise=_interval(fact.noise, locale),
                )
            else:
                said = phrase(
                    locale,
                    f"explain.check.{fact.kind}",
                    where=where,
                    before=before,
                    now=now,
                )
            return said + _bar(fact, locale, compared=compared) + _on_line(fact, locale)
        case "new":
            # No score, and the document is why: `detail.new` states that the
            # check is here and not in the reference, and states no number. A
            # reading that printed one would be stating a fact with nowhere to
            # appear. The value is on the fact and in `--json` either way.
            return phrase(locale, "explain.check.new", where=where)
        case "missing":
            return phrase(locale, "explain.check.missing", where=where)
        case "errored":
            return phrase(locale, "explain.check.errored", where=where)
        case "failing":
            said = phrase(locale, "explain.check.failing", where=where, now=now)
            return said + _bar(fact, locale, compared=compared) + _on_line(fact, locale)
        case "suspended":
            return phrase(locale, "explain.check.suspended", case=fact.case_id)
        case "contradicted":
            said = "steps" if fact.on_the_steps else "yes" if fact.good else "no"
            return phrase(
                locale, f"explain.check.contradicted.{said}", where=where, now=now
            )
    assert_never(fact.kind)


def _on_line(fact: CheckFact, locale: Locale) -> str:
    """The clause for a check whose band covers its threshold, or nothing.

    It states **no number**, and that is the point rather than economy. In a
    comparison `fact.noise` is the *baseline's* interval, because that is what a
    movement is judged against, while being on the line is a fact about the band
    this run just measured — so printing an interval here would put the wrong
    one under a sentence about the right one. The fact is the finding; the
    numbers are already on the row.
    """
    return phrase(locale, "explain.check.on_the_line") if fact.on_the_line else ""


def _interval(noise: Noise, locale: Locale) -> str:
    """The interval, rendered by the key the report already renders it with, so
    one movement reads the same in a reading and in a document."""
    assert noise.low is not None and noise.high is not None
    if noise.width is not None and noise.sd is not None:
        mean_se, movement_se = noise.standard_errors()
        # As the report words it: the count asked for only where it differs.
        return phrase(
            locale,
            "noise.mean"
            if noise.asked is None or noise.asked == noise.count
            else "noise.mean.asked",
            asked=noise.asked,
            low=fmt_score(noise.low),
            high=fmt_score(noise.high),
            width=f"{noise.width:g}",
            sd=fmt_score(noise.sd),
            count=noise.count,
            values=", ".join(f"{value:g}" for value in noise.judged),
            mean_se=fmt_score(mean_se),
            movement_se=fmt_score(movement_se),
        )
    return phrase(
        locale,
        "noise.interval",
        low=fmt_score(noise.low),
        high=fmt_score(noise.high),
        count=noise.count,
    )


def _beyond(fact: CheckFact, locale: Locale) -> str:
    """The clause a movement that left the interval carries — and nothing at
    all where no interval was measured. Silence is what "not known" sounds
    like, and a sentence about an absent measurement would read as one
    (ADR 0006 §5)."""
    if not fact.noise.known:
        return ""
    key = (
        "explain.noise.beyond.mean"
        if fact.noise.from_the_mean
        else "explain.noise.beyond"
    )
    return phrase(locale, key, noise=_interval(fact.noise, locale))


def _bar(fact: CheckFact, locale: Locale, *, compared: bool) -> str:
    """The threshold, where a document states it and nowhere else.

    A run read alone prints `score / threshold` on every verdict row, and the
    aggregates table prints it in both documents. A comparison's case tables do
    not — they are about movement against a reference — so a reading of one
    states no bar either. The value stays on the fact and in `--json`
    regardless: what is held here is what the prose claims. (ADR 0012 §2)
    """
    if fact.threshold is None or (compared and fact.scope == "case"):
        return ""
    return phrase(locale, "explain.bar", threshold=fmt_score(fact.threshold))
