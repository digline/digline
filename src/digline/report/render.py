"""The report: a comparison rendered for someone who does not read code.

Pure functions. Nothing here opens a file, reads the clock or touches the
network — the caller writes the string wherever it belongs. The report is itself
a committable artifact, so it is deterministic byte for byte: the only dates it
shows are the ones the runs recorded.
"""

from __future__ import annotations

import difflib
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from html import escape as _html_escape
from typing import Literal

from digline.core import (
    AGREEMENT_FIELD,
    IDENTITY_FIELD,
    NEVER_LANGUAGE,
    OBSERVED_FIELDS,
    AcceptedContradiction,
    AgreementReading,
    AgreementTally,
    ArtifactDelta,
    AssertionDelta,
    CaseResult,
    CasesChanged,
    CauseOfOne,
    CauseOfTwo,
    Causes,
    CheckAgreement,
    Comparison,
    Composite,
    CompositeMismatch,
    ConfigDelta,
    ConfigValue,
    Contradiction,
    Declared,
    Denominator,
    ErrorKind,
    Exclusion,
    ExpectedFalseWorse,
    FalseWorse,
    Instability,
    Noise,
    Outcome,
    RubricComparison,
    Run,
    ScaleLost,
    Scope,
    SourceSuite,
    Stability,
    Status,
    SuiteDelta,
    SystemConfig,
    Uncertain,
    Unpairable,
    Verdict,
    all_awaiting,
    all_not_applicable,
    awaiting_cases,
    awaiting_unjudged,
    budget_exceedances,
    case_count,
    case_judged,
    causes_of_one,
    causes_of_two,
    checked_denominator,
    contradicted,
    counted_cases,
    directions,
    is_token,
    key_of,
    measured_the_system,
    misnamed,
    on_the_line,
    reviewed_agreement,
    scale_lost,
    tolerance_or_zero,
    uncertain_cases,
    unjudged_cases,
    unpaired,
    unreconciled,
    within,
)
from digline.core.compare import WIDTH_FIELD, asked_samples, denominator
from digline.core.declared import NotPassing, absent_cases
from digline.core.reviewed import Against
from digline.core.run import CallTotals
from digline.core.sampling import IN_FAVOUR_KEY, JUDGEMENTS_KEY, MEAN_SCORE_KEY
from digline.core.signed_ranks import FEWEST_CASES
from digline.report.partial import partial_line
from digline.report.sheet import SHEET
from digline.report.text import Locale, phrase, strings
from digline.report.timings import (
    case_time_heading,
    case_time_lines,
    duration_lines,
    judge_time_lines,
    run_timing_lines,
    timing_heading,
)

__all__ = [
    "causes_text",
    "expected_false_worse_sentence",
    "false_alarm_lines",
    "false_worse_sentence",
    "fmt_score",
    "agreement_lines",
    "agreement_section",
    "ABSENT",
    "DIRTY_SUFFIX",
    "RUN_SECTIONS",
    "SECTIONS",
    "SUMMARY_OUTCOMES",
    "ErroredVerdict",
    "Headline",
    "RunTally",
    "Section",
    "check_line",
    "config_changes",
    "on_the_line_count",
    "config_lines",
    "rule_lines",
    "denominator_sentence",
    "errored_verdicts",
    "fmt_value",
    "headline",
    "render_html",
    "render_run_html",
    "run_tally",
    "calibration_fact",
    "calibration_section",
    "contradicted_answers",
    "contradicted_said",
    "reviewed_fact",
    "reviewed_section",
    "scale_lost",
    "summary_lines",
    "suspended_cases",
    "unjudged_cases",
    "unjudged_sentence",
    "absent_fact",
    "cases_changed_fact",
    "expectations_fact",
    "commits_fact",
    "tolerance_fraction_lines",
    "short_commit",
    "excluded_fact",
    "accepted_fact",
    "misnamed_fact",
    "reference_unreconciled_fact",
    "unreconciled_fact",
]

#: What stands where a parameter has no value on one side. Not localized, for
#: the reason ISO dates are not: two reports of one run must diff line by line.
ABSENT = "—"

#: How many gaps `unreconciled_fact` names before it stops naming and counts.
#: Five rather than one: the shape a dispatch defect actually produces is one to
#: three, and a cap that hid the second of three would cost every real run the
#: names ADR 0027 §3 asked for to save a pathological one. And five rather than
#: `SUMMARY_LIMIT`'s twenty, because this clause is not a list a reader scans —
#: it is the opening of one sentence. (F-5, the second 0.17.0 delta-pass)
NAMED_GAPS = 5

#: How the CLI marks a commit taken from a tree with uncommitted changes. The
#: report only reads it: reaching for git is the CLI's job alone.
DIRTY_SUFFIX = "-dirty"


#: Reading order, worst first. The layout is data so it can be reviewed without
#: reading markup, and so the order is one obvious edit rather than a rewrite.
@dataclass(frozen=True, slots=True)
class Section:
    key: str
    open_by_default: bool
    #: Which comparison outcomes land here. Empty for a section fed by the run
    #: itself rather than by the comparison.
    outcomes: Sequence[Outcome] = ()
    #: `suspended` reads the run: a case set aside produces no verdicts, so it
    #: produces no deltas, so the comparison cannot report it at all.
    source: Literal["outcomes", "suspended"] = "outcomes"


SECTIONS: Sequence[Section] = (
    Section("regressions", True, ("regressed",)),
    Section("unjudged", True, ("errored",)),
    Section("suspended", True, source="suspended"),
    Section("changes", False, ("new", "missing")),
    Section("improvements", False, ("improved",)),
    Section("unchanged", False, ("unchanged",)),
)

#: Fixed iteration order for counts, so two renders of one comparison are equal
#: byte for byte regardless of how the mapping was built.
OUTCOME_ORDER: Sequence[Outcome] = (
    "regressed",
    # After `regressed`, where `compare`'s groups and `explain` read it.
    # (ADR 0012 §3, as amended 2026-12-07)
    "not_compared",
    "errored",
    "new",
    "missing",
    "improved",
    "unchanged",
)


@dataclass(frozen=True, slots=True)
class Headline:
    """The first screen, and what a CLI exits on.

    The facts it carries are deliberately not merged into one.

    A regression, a case the suite could not judge, and a case someone chose to
    set aside are three different events needing three different actions: an
    error is neither green nor a regression (ADR 0001), and a suspension is a
    decision rather than an outcome. `config_changed` then changes the meaning
    of all three — if the rules moved, the numbers compare different rules, and
    a reader who does not know that draws the wrong conclusion from every one.

    `target_config_changed` and `judge_config_changed` joined them with ADR
    0005, and they are the answer to the same complaint from the other side:
    `config_changed` says the *rules* moved, `artifacts_changed` says the prompt
    moved, and these two say the system that answered — or the judge that graded
    — was set up differently. Both are absent from the sentence when nothing was
    recorded, for the reason the artifact clause is.

    `artifacts_changed` is the fifth and joined them with ADR 0003. It answers
    the question `config_changed` cannot: the rules are the same and the
    *system* is not, because the prompt moved. Absent from the sentence when the
    suite declares no artifact — a clause about files nobody named would be an
    answer to a question nobody asked.

    `sentence` is the same wording the report prints, so a CLI gate and the
    document a customer opens can never say two different things about one run.
    """

    worse: bool
    unjudged: int
    suspended: int
    config_changed: bool
    counts: Mapping[Outcome, int]
    reasons_available: bool
    sentence: str
    #: Every cause of exit code 2 that holds, by the name of the field that
    #: reports it: `unjudged`, `scale_lost`, `pinned_drifted`, `pinned_lost`,
    #: `nothing_judged`, `unpaired`. What `exit_code()` reads, behind a regression or a
    #: moved canary, and the same tuple promotion refuses on. The flags above
    #: and below are derived from it in `headline()`. **Mandatory**, because no
    #: default is safe: an empty one would let a headline built by hand with
    #: `unjudged=3` exit 0. (ADR 0053)
    unjudged_causes: tuple[CauseOfTwo, ...]
    artifacts_changed: bool = False
    #: The system that answered was configured differently — model, temperature,
    #: token cap, region, endpoint. The sixth fact, and the one that separates
    #: "the rules moved" from "the thing being judged moved". (ADR 0005)
    target_config_changed: bool = False
    #: The instrument that graded is not the one that graded the reference, so
    #: the scores are less comparable than their difference suggests. Reported
    #: more strongly than a target change for exactly that reason.
    judge_config_changed: bool = False
    #: The answers were replayed from a stored run rather than measured. The
    #: ninth fact, and it qualifies every number above it: the target was not
    #: asked anything, so what these scores measure is the judging. (ADR 0015 §8)
    rejudged: bool = False
    #: A case that watches the model moved. The tenth fact, and the one that is
    #: **not** folded into `worse`: a canary that improved is a changed model
    #: just as loudly as one that got worse, and saying "one check got worse"
    #: about a check that got better would be the report telling a reader
    #: something untrue in order to produce the right exit code. `exit_code()`
    #: returns 1 for either. (ADR 0016 §5)
    canary_moved: bool = False
    #: A file the suite declared **must not drift** is known to have moved. Read
    #: by `exit_code()`, which returns 2 — never folded into `worse`, because no
    #: score moved and calling a changed input a regression would send a reader
    #: looking for a check that got worse. (ADR 0029 §2, §6)
    pinned_drifted: bool = False
    #: None of the cases that count was judged: every case suspended, or a
    #: document with no cases, read against what the suite declares. Read by
    #: `exit_code()`, which returns 2. (ADR 0049 §3, §4)
    nothing_judged: bool = False
    #: How many pinned paths this comparison could not answer for.
    #:
    #: **Visible, and deliberately not a failure** — the line between those two
    #: is this feature's whole ruling, so it is stated here rather than left to
    #: be inferred from `exit_code()`'s silence.
    #:
    #: Every other fact on this headline says something about *the world*: a
    #: check got worse, a canary moved, a file drifted. This one says something
    #: about **the comparison's own competence** — not that the file moved, but
    #: that nobody holding these two documents can say. Gating on it would turn
    #: an epistemic gap into a verdict, which is exactly the error §6 refuses one
    #: layer down when it declines to return 1 off an `unknown`. The fact layer
    #: will not assert drift it cannot see; `exit_code()` must not assert it
    #: either.
    #:
    #: Silence, though, is the other failure and the worse one: a control that
    #: reports nothing when it could not run produces the same green as one that
    #: ran. So it is named in the sentence, on the wire and in the document, and
    #: the reader who *can* settle it is told how — `withhold_artifacts` answers
    #: it for the party holding neither run. It joins `target_echoed` and
    #: `on_the_line` as a fact that informs and moves no number. (ADR 0029 §8)
    pinned_unchecked: int = 0
    #: How many pinned paths have no reference value: the reference never
    #: recorded them, so whether they changed was not checked. Named, and moves
    #: no number, like `pinned_unchecked` beside it — and kept apart from it,
    #: whose count consumers were invited to build a rule on. (ADR 0051 §1)
    pinned_unreferenced: int = 0
    #: How many paths the reference pinned and the judged run does not. ADR
    #: 0029 §9's report of a withdrawn pin, which nothing built until ADR 0051.
    #: Moves no number. (ADR 0051 §2)
    pinned_withdrawn: int = 0
    #: A path the reference pinned is gone from the judged run and a pinned path
    #: there has no reference value. Read by `exit_code()`, which returns 2 — the
    #: two readings, a rename and a removal, cannot be told apart, and in one of
    #: them a guarantee was lost. (ADR 0051 §3)
    pinned_lost: bool = False
    #: How many checks the comparison could not pair with their reference: a
    #: `missing` and a `new` on the same case, in the same scope and under the
    #: same name. Read by `exit_code()`, which returns 2 — neither side was
    #: counted, so *nothing got worse* was not said about them, and a fall
    #: between the two is visible only in the sentence that names them. Whether
    #: each check was edited or replaced, the two documents cannot say. (#642)
    unpaired: int = 0
    #: How many modules the judged run found already loaded from elsewhere, or
    #: `None` where the judged run did not record it. Read from the judged run
    #: alone, and moves no number. (ADR 0052, decision 3)
    modules_unchecked: int | None = 0
    #: The endpoint returned the id it was sent as the model that answered, on
    #: the run being compared — so the identity the record seems to confirm is
    #: not identified at all. The twelfth fact: an absence disguised as a
    #: presence, stated and never diagnosed. Never set behind a named endpoint,
    #: where the answering model is withheld and *echoed* would disclose it. It
    #: moves no exit code. (ADR 0020 §3, row 7)
    target_echoed: bool = False
    #: How many of this run's checks measured a band that covers their own
    #: threshold. The eleventh fact, and the one that is about **this**
    #: measurement rather than about a distance from the reference: a check on
    #: the line passed or failed by which samples were drawn, and a reader shown
    #: it as a clean pass has been told more than was measured. It moves no exit
    #: code — the exit codes are the contract and this is not a regression.
    #: (ADR 0018 §8)
    on_the_line: int = 0
    #: How many checks moved and were covered by the interval their baseline
    #: measured. The eighth fact, and the one that keeps the first honest: a run
    #: reported as clean because nothing moved and one reported as clean because
    #: what moved was noise are two different states of the world. (ADR 0006 §9)
    within_noise: int = 0
    #: A calibration case scored outside its declared band, so the judged
    #: numbers in this run exist and are not measurements. The thirteenth fact,
    #: and the only one that moves the exit code without being about the system:
    #: `exit_code()` returns 2 for it, as for a case that could not be judged.
    #: Its clause leads the sentence whichever code is returned — a reader who
    #: learns the scale is gone after reading "2 checks got worse" has already
    #: believed the 2. (ADR 0024 §4.5, §4.6)
    scale_lost: bool = False
    #: How many reviewed answers the judge passed where the person said no,
    #: and how many it failed where the person said yes: a judge that
    #: contradicts a person fails the case, in the gate. Read by `exit_code()`,
    #: which returns 1 for either, as for a regression and from the run alone:
    #: the person's verdict is the expected one, and it needs no reference.
    #: Counted apart, because a judge too lenient and a judge too strict are
    #: two faults. (ADR 0059 §1)
    reviewed_passed_no: int = 0
    reviewed_failed_yes: int = 0
    #: How many reviewed answers await a person's verdict, and how many of
    #: those their judge could not judge. Said, and read by no exit code: an
    #: answer awaiting a verdict is in no gate. (ADR 0067 §1 (a); P-1710)
    awaiting: int = 0
    awaiting_unjudged: int = 0
    #: The cases the suite declares and the run does not carry, sorted. Not
    #: judged, and not a regression: they move no exit code (ADR 0049 §3, ADR
    #: 0076), and `promote` refuses the run (ADR 0065 §2). Named so that
    #: *every case could be judged* is not said over a run that lacks one.
    #: Empty where no declaration was handed in. (Ruled 2026-12-16, P-1915)
    absent_cases: tuple[str, ...] = ()
    #: How many run-level checks were measured over a different number of cases
    #: than the reference they are set beside. The fourteenth fact, and the
    #: first one added because a *sentence* was found saying something false
    #: rather than saying nothing: "Nothing got worse." over a gate computed on
    #: a smaller suite. It is counted in none of `counts` — an incomparability
    #: is not an outcome — and it moves no exit code, which is what ADR 0012 §3
    #: decided and what `Comparison.counts` now enforces rather than describes.
    #: Its clause sits directly after the `worse` clause, because the sentence
    #: it qualifies is that one. (the delta-pass over 0.15.1)
    denominator_moved: int = 0
    #: How many checks this run recorded as gaps between what the suite asked
    #: and what came back. Its clause leads the sentence, before the calibration
    #: one, because a run that does not reconcile does not know what it
    #: measured. It moves the exit code only through the errored verdict each
    #: gap already is, so it needs no branch in `exit_code()`. (ADR 0027 §3)
    unreconciled: int = 0
    #: How many checks the **reference** recorded as gaps. The sixteenth fact,
    #: and the second added because a sentence was found saying something false:
    #: "Every case could be judged." over a comparison whose reference admits it
    #: did not know what it measured.
    #:
    #: It moves **no exit code**, and that is deliberate rather than an
    #: omission. This run is not wrong — it may be perfectly reconciled — and
    #: failing it for the state of a document promoted weeks ago would punish
    #: the wrong run. What the clause withdraws is the standing of the
    #: comparison, which is `config_changed`'s shape and `denominator_moved`'s.
    #: The reference needs re-promoting, and only a person can do that.
    #: (F-10, the second 0.17.0 delta-pass)
    reference_unreconciled: int = 0
    #: How many checks this run refused because their verdict was named
    #: otherwise than their assertion. Each is already an errored verdict, so it
    #: moves the exit code through that and needs no branch in `exit_code()`,
    #: like `unreconciled`. What it adds is the reason those checks could not be
    #: judged, which a redacted reader has no other way to learn.
    #: (ADR 0027 §6, amended 2026-09-28)
    misnamed: int = 0
    #: How many cases this run has that the reference has not, and how many
    #: the reference has that this run has not: one fact, *cases changed*,
    #: said with their names. It moves no exit code: the cases both share are
    #: compared as before, and the checks did not change. (ADR 0065 §2)
    cases_added: int = 0
    cases_removed: int = 0
    #: How many cases a person left out of the reference at its promotion,
    #: by name. A fact about the reference while it is in force; it moves no
    #: exit code. (ADR 0065 §1)
    cases_excluded: int = 0
    #: How many checks read a value from their case's `expect` that changed
    #: since the reference, named in the sentence, and whether that could not
    #: be read because one side is redacted. Neither moves an exit code: the
    #: check is the same, and its verdict is compared as before. (ADR 0069 §2)
    expectations_changed: int = 0
    expectations_unread: bool = False
    #: How many checks were judged in the reference and do not apply in this
    #: run, named in the sentence. It moves no exit code. (ADR 0091 §5, ADR
    #: 0092 §7)
    rules_stopped_applying: int = 0
    #: How many checks did not apply in the reference and are judged in this
    #: run, named in the sentence. It moves no exit code; one that fails here is
    #: a regression, counted there. (ADR 0092 §7)
    rules_started_applying: int = 0
    #: How many cases that measure the system, and how many run-level checks,
    #: the reference itself does not pass: the cases named in the sentence,
    #: both named in `--json full`. A fact about the reference; it moves no
    #: exit code. (ADR 0072 §6)
    reference_failing_cases: int = 0
    reference_failing_checks: int = 0
    #: How many of the cases added since the reference this run fails, named
    #: in the sentence. It moves no exit code. (ADR 0072 §6)
    added_failing: int = 0


def fmt_value(value: ConfigValue) -> str:
    """One configuration value, as a reader sees it.

    `str()` and not `fmt_score()`: `0.7` is a temperature somebody typed, and
    `0.700000` reads as a measurement it is not. Python's float repr is the
    shortest one that round-trips, so `0.3` stays `0.3` — and it keeps the dot
    in every locale, like every other number in this document.
    """
    if value is None:
        return ABSENT
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def config_changes(deltas: Sequence[ConfigDelta], locale: Locale) -> str:
    """`temperature 0.3 → 0.7, max_tokens 1024 → 512`.

    The sentence the whole ADR is for: "the configuration differs" sends a
    reader to reconstruct what differed; this is what they would have
    reconstructed. `same` and `unknown` are left out — neither is a change, and
    `unknown` in particular must never be reported as one.
    """
    parts = [
        _change(delta, locale)
        for delta in deltas
        if delta.outcome in ("changed", "new", "missing")
    ]
    return ", ".join(parts)


def _change(delta: ConfigDelta, locale: Locale) -> str:
    """One line of it: a parameter that moved, or an instrument that joined or
    left.

    An instrument is not a value, so it does not read as one. `model a → b` is
    what a *single* judge replaced looks like; two judges where one was swapped
    is one gone and one arrived, and saying it that way is the only phrasing
    that stays true when there are three.
    """
    if delta.field == IDENTITY_FIELD:
        key = "added" if delta.outcome == "new" else "removed"
        label = delta.after if delta.outcome == "new" else delta.before
        return phrase(locale, f"config.judge.{key}", judge=fmt_value(label))
    # `new` and `missing` say "not sent", which is true of a parameter and false
    # of a field the *provider* reported: nobody sent a resolved model id, on
    # either side. `changed` needs no variant — a value that moved reads the
    # same however it was learnt. (ADR 0005 §9)
    key = f"config.change.{delta.outcome}"
    if delta.outcome != "changed":
        key += field_verb(delta.field)
    return phrase(
        locale,
        key,
        field=delta.field,
        before=fmt_value(delta.before),
        after=fmt_value(delta.after),
    )


def field_verb(field: str) -> str:
    """The suffix that picks how a configuration field was learnt: reported,
    not knowable, or sent.

    `.observed` for a field the provider *reported* (`OBSERVED_FIELDS`), `""`
    for one the suite *sent*, and **`.recorded` where the key is a token.** On a
    projected document every key is one, so which of the two it was cannot be
    told, and "recorded" is the verb that is true of both. Without that branch
    the lookup missed and the sentence for a sent field was used, which is false
    of a reported one (#275). A key in clear that merely has a token's form gets
    "recorded" too: less than could be said, and still true.

    The verb depends on the regime, and that is the price of the distinction.
    One verb everywhere would be true, and would lose what ADR 0005 §9 and ADR
    0020 ruled worth saying in clear. Every branch is true. `explain.py` picks
    its verb off this function too.
    """
    if field in OBSERVED_FIELDS:
        return ".observed"
    if is_token(field):
        return ".recorded"
    return ""


def config_lines(comparison: Comparison, *, locale: Locale) -> Sequence[str]:
    """One compact line per side that moved, for the terminal.

    `system · temperature 0.3 → 0.7`. Short enough to print beside the
    regressions rather than in place of them — unlike a prompt diff, a
    configuration delta *is* the tally.
    """
    lines: list[str] = []
    for key, deltas in (
        ("target", comparison.target_config_deltas),
        ("judge", comparison.judge_config_deltas),
    ):
        changes = config_changes(deltas, locale)
        if changes:
            lines.append(f"{phrase(locale, f'config.terminal.{key}')} · {changes}")
    return tuple(lines)


def rule_lines(comparison: Comparison, *, locale: Locale) -> Sequence[str]:
    """One compact line per rule that moved, for the terminal.

    `rules · threshold of contains 0.60 → 0.50 (looser)`. Beside
    `config_lines` and read the same way: short enough to print above the
    regressions rather than in place of them, because a moved bar is the tally.

    **The loosened rules come first**, which is the one ordering decision here.
    A suite that tightened three bars and loosened one has nothing to net out —
    there is no *tightened on balance* — and a reader scanning the first line is
    owed the edit that lets more through, not the alphabetically first one.
    (ADR 0028 §4)
    """
    ordered = sorted(comparison.suite_deltas, key=lambda d: (not d.loosened, d.rule))
    sampled = _sampled_checks(comparison)
    parts = [_rule_change(delta, locale, sampled=sampled) for delta in ordered]
    if not parts:
        return ()
    return (f"{phrase(locale, 'rules.terminal')} · {', '.join(parts)}",)


def _with_field(delta: SuiteDelta) -> str:
    """`contains.samples`: the rule and the field, composed as `explain` does."""
    return f"{delta.rule}.{delta.field}"


def _unknown_key(key: str, delta: SuiteDelta) -> str:
    """The sentence for a field whose movement is not known.

    A threshold, a tolerance or a count of samples is `unknown` where exactly
    one side has no single value, none or more than one: `_moved` gives no row
    where both lack one. A width is `unknown` where the cases of one side **or
    of both** declare different widths, so both sides have values, and *no
    single value on one side* was false of the second. Its sentence says what
    is true of both; the row carries nothing that tells the two apart. (F-2,
    the delta-pass over 1.0.2)
    """
    return f"{key}.width" if delta.field == WIDTH_FIELD else key


def _sampled_checks(comparison: Comparison) -> str:
    """The checks the agreement floor holds, by name, joined: those sampled
    more than once on either side. The floor is the suite's `min_agreement`,
    one value over all of them, and no document records it."""
    names = sorted(
        {
            delta.assertion
            for delta in comparison.deltas
            for verdict in (delta.current, delta.baseline)
            if verdict is not None and (asked_samples(verdict) or 1) > 1
        }
    )
    return ", ".join(names)


def _rule_change(delta: SuiteDelta, locale: Locale, *, sampled: str = "") -> str:
    """One rule in the terminal's grammar, with the direction in a suffix.

    The bare `0.60 → 0.50` of the configuration line is not enough here and that
    is the whole point of the record: a number with no verb beside it is what
    let a lowered bar read like an added test. A row whose movement has no
    direction prints without one, deliberately — see `SuiteDelta.direction`.
    """
    if delta.rule == AGREEMENT_FIELD:
        # Its own sentence: this row is not a rule that moved, it is the one
        # member of `config_hash` no document records. "not recorded on both
        # sides" would read as a rule half the runs forgot. (ADR 0028 §5)
        # Named: the checks it holds, and where it is not recorded, which is
        # both sides, since no document records it. A reader who met *the
        # agreement floor* alone asked which check, and on which run.
        if sampled:
            return phrase(locale, "rules.unnameable.named", checks=sampled)
        return phrase(locale, "rules.unnameable")
    if delta.outcome == "unknown" and delta.field:
        # Before the `field` branch, which would print an unknown value in the
        # grammar of a change: `samples of contains 2 → —`. The name carries
        # the field, as `explain` composes it. (#671) A width has a sentence
        # of its own: both sides have values there (F-2).
        return phrase(
            locale, _unknown_key("rules.unknown", delta), name=_with_field(delta)
        )
    if not delta.field:
        key = f"rules.{delta.outcome}"
        if delta.expansion:
            key = f"{key}.{delta.expansion}"
        return phrase(locale, key, name=delta.rule)
    suffix = f".{delta.direction}" if delta.direction else ""
    return phrase(
        locale,
        f"rules.moved{suffix}",
        name=delta.rule,
        field=phrase(locale, f"rules.field.{delta.field}"),
        before=fmt_value(delta.before),
        after=fmt_value(delta.after),
    )


#: Every C0 control character, `DEL`, and the C1 block — including `\n`, `\r`
#: and `\t`, because `visible()` renders **one line** and a newline inside a
#: value is a line somebody else wrote.
_CONTROL = {
    code: f"\\x{code:02x}" for code in (*range(0x00, 0x20), 0x7F, *range(0x80, 0xA0))
}


#: C0, DEL and C1 as numeric character references. Built once, like `_CONTROL`.
_REFERENCES = {
    code: f"&#x{code:02x};" for code in (*range(0x20), 0x7F, *range(0x80, 0xA0))
}


def escape(text: str) -> str:
    """HTML-escape, and neutralise the control characters HTML does not.

    `html.escape` covers `& < > " '` — the characters that change how a *browser*
    reads a document. It does nothing to `0x1b`, and the report is not only read
    by a browser: `digline report` with no `--out` prints it to stdout, where a
    judge's `reason` quoting a model's answer can carry an erase-line sequence
    and forge a line over the one above it. 0.10.1 closed that at `say()` and
    `emit()` was left out on the ground that the values were "already
    HTML-escaped where they are rendered" — true, and not the property that was
    needed.

    C0, DEL and C1 become **numeric character references**, which is the one
    answer that serves both readers at once: the bytes on the wire are
    `&#x1b;`, so nothing rewrites a terminal, and a browser resolves them back
    to the inert characters they were, so the document still says what the model
    said. No branch on whether stdout is a tty — a document that changes shape
    depending on where it is piped is a document two readers cannot compare.

    **Bidi *marks* are still not touched, and the overrides now are.** The
    paragraph this replaces said "BiDi overrides are deliberately not touched
    here ... they are legitimate text in languages this report is written for",
    and it ran two different things together. U+200E/U+200F and U+061C are
    language: they set direction in ordinary Arabic and Hebrew prose, and
    neutralising them would corrupt the page, exactly as that paragraph said.
    U+202A–U+202E are not language — they are deprecated formatting
    instructions, and the overrides among them reverse display order, which is
    how a path can read as a name that is not there. The list that separates
    the two is `core.NEVER_LANGUAGE`.

    **These are written as their escape text and not as character references**,
    which is the one place this function treats a class differently from C0.
    A reference is right for C0 because a browser resolves `&#x1b;` back to an
    inert character and the document still says what the model said. Resolving
    a tag character back gives an invisible character again — so the page would
    look clean while still carrying a sentence to whatever reads the rendered
    text. For this class the escape has to survive rendering, so `\U000e0041`
    is what the document holds and what every reader sees.

    The C0/DEL/C1 half of this function is from 0.12.1, from the release
    delta-pass; the class above was added when its argument was rewritten.
    """
    return _html_escape(text).translate(_REFERENCES).translate(NEVER_LANGUAGE)


def visible(text: str) -> str:
    """`text` with every control character shown rather than obeyed.

    A stored document is not trusted text: `<tenant>/baselines/` is committed and
    reviewed in a pull request, and a judge's `reason` quotes what a model
    answered. `\x1b[2K\r` erases the line being printed and lets what follows
    read as digline's own output while the exit code says otherwise — which is
    the one trick a reading cannot catch, because the reading is what it forges.

    Shown and not stripped: a value that carried an escape is a value somebody
    should look at, and `\x1b` is four printable characters that cannot move a
    cursor. Language is untouched — this neutralises control characters and the
    characters that are never language (`core.NEVER_LANGUAGE`), not accents,
    arrows, em dashes or bidi marks.

    **The second class arrived later and for a different reader.** Control
    characters rewrite a terminal. U+202A–U+202E reverse what a terminal
    *shows*, which is the same harm reached without a cursor; the tag block
    shows nothing at all, so a line can carry a sentence no reader of this
    terminal will ever see. Both are neutralised here for the same reason the
    first class was: a line nobody can trust is not a line.

    It lives here, in the layer that renders for people, because **both** front
    ends need it: `digline.cli` wraps it in `say()`, and `pytest-digline` puts
    digline's sentences into pytest's report. A front end may not import another
    one, so a helper only one of them could reach would be a rule the other has
    to reinvent. (0.10.1, from the release delta-pass)
    """
    return text.translate(_CONTROL).translate(NEVER_LANGUAGE)


def fmt_score(value: float) -> str:
    """Numbers keep the dot in every locale: two reports of one run must stay
    comparable line by line."""
    return f"{value:.6f}"


def suspended_cases(run: Run) -> int:
    """How many cases somebody set aside.

    Beside `unjudged_cases` and counted the same way, from the run alone: a
    suspension is a decision rather than an outcome, so it is true whether or
    not there is a reference to compare against.

    A function rather than the expression it replaces, and the expression is
    why: it was written out twice, independently, in `headline()` and in
    `_run_answer()`. Two counters over one fact are two chances to disagree
    about it, and the document that would then contradict itself is the one
    where the headline says a case is suspended and the tally beside it says
    none is. (ADR 0012 §2)
    """
    return sum(1 for case in run.results if case.suspended is not None)


@dataclass(frozen=True, slots=True)
class RunTally:
    """What a run counts about itself, with no reference in sight.

    Four numbers rather than four locals, because they are now read by two
    renderings — the document's tally and the reading `digline explain` gives —
    and a fact two documents state has to come from one place. (ADR 0012 §2)

    `checks` counts verdicts and `unjudged` counts cases, which is a difference
    the report already carries in its labels: one errored case can hold three
    errored verdicts, and both numbers are true. Anything printing them says
    which it is counting.

    `asked_nothing` counts the judged cases that hold no verdict: every check
    of the suite reads a key of `expect` the case does not declare, so none
    was asked of it (ADR 0069 §2). They are among `cases` and in no other
    number, which is why they are counted at all: without them a tally of two
    cases and one check reads as a case lost. It defaults to 0 so that a
    `RunTally` built by hand with the four numbers it had keeps meaning what
    it meant.
    """

    cases: int
    checks: int
    unjudged: int
    suspended: int
    asked_nothing: int = 0
    #: The checks that do not apply to their case: among `checks`, and in no
    #: count of what passed or failed. (ADR 0092)
    not_applicable: int = 0


def run_tally(run: Run) -> RunTally:
    """The run's own numbers."""
    return RunTally(
        cases=len(run.results),
        checks=sum(len(case.verdicts) for case in run.results),
        unjudged=unjudged_cases(run),
        suspended=suspended_cases(run),
        asked_nothing=sum(
            1 for case in run.results if case_judged(case) and not case.verdicts
        ),
        not_applicable=sum(
            1
            for case in run.results
            for verdict in case.verdicts
            if verdict.status == "not_applicable"
        ),
    )


def unjudged_sentence(
    cases: int, unjudged: int, suspended: int, *, locale: Locale, key: str
) -> str:
    """The count with its denominator: "43 of 50 cases judged, 7 could not be."

    `key` is the table the sentence comes from, `fact.unjudged` for the
    headline or `explain.tally.unjudged` for a reading: the two already word
    the zero case differently in Italian, so each keeps its own and this only
    chooses the form. Taking three integers rather than a `RunTally` is what
    lets a reading call it with the counts off its own fact list, which is the
    only place a reading may take a number from. (ADR 0012 §3)

    `judged` leaves the suspended cases out as well as the unjudged ones: a
    case set aside was not judged either, and the headline names it in the
    clause after this one, so the three numbers add up across the two.

    The bare form survives for a run of one case, where "0 of 1 cases" is
    the arithmetic and not a sentence. A run with nothing unjudged says so in
    the sentence it always said: no parenthesis of zeros on a clean run.
    """
    if unjudged == 0:
        return phrase(locale, f"{key}.none")
    if cases <= 1:
        return phrase(locale, f"{key}.one")
    return phrase(
        locale,
        f"{key}.of.{'one' if unjudged == 1 else 'many'}",
        judged=cases - unjudged - suspended,
        total=cases,
        count=unjudged,
    )


def denominator_sentence(
    counted: Denominator | None, *, locale: Locale, whole: bool
) -> str:
    """What an aggregate counted, as a sentence — or nothing.

    "43 of 50 cases counted; 7 could not be judged."

    The figure an aggregate prints is a ratio, and a ratio read without its
    denominator is the trap the reader was never shown: 0.860000 over 50 and
    0.860000 over 43 of 50 are different claims. So the sentence travels with
    the figure, in every place the figure is read.

    Every exclusion is named, the canary and the calibration case too: they are
    left out on purpose, but leaving one unnamed would give two numbers that do
    not add up, which is a denominator nobody can check.

    `whole` asks for the sentence that says nothing was left out, and only a
    table cell asks for it: a cell has to hold something, and "All 50 cases
    counted." is shorter than a row of zeros. Everywhere else a figure that
    left nothing out gets no clause at all. Empty, too, for `None` — a verdict
    that is not an aggregate or that predates the recorded matrix.

    It takes the `Denominator` rather than the verdict so that a reading, which
    renders its fact list and nothing else, can call it too. (ADR 0012 §3)
    """
    if counted is None:
        return ""
    # A pass rate counts a case that could not be judged, as not passed: it is
    # in the count, so it is no exclusion, and it is said after the sentence
    # about the count, wherever the count is said or not. (`PassRate`)
    tail = (
        phrase(
            locale,
            "denominator.errored_counted."
            f"{'one' if counted.errored_counted == 1 else 'many'}",
            count=counted.errored_counted,
        )
        if counted.errored_counted
        else ""
    )
    said = _counted_sentence(counted, locale=locale, whole=whole)
    return " ".join(part for part in (said, tail) if part)


def _counted_sentence(counted: Denominator, *, locale: Locale, whole: bool) -> str:
    if not counted.excluded:
        if not whole:
            return ""
        return phrase(
            locale, f"denominator.whole.{_count_form(counted.seen)}", seen=counted.seen
        )
    excluded = ", ".join(
        phrase(
            locale,
            f"denominator.{key}.{'one' if count == 1 else 'many'}",
            count=count,
        )
        for key, count in counted.excluded
    )
    return phrase(
        locale,
        f"denominator.partial.{'one' if counted.seen == 1 else 'many'}",
        considered=counted.considered,
        seen=counted.seen,
        excluded=excluded,
    )


def _count_form(count: int) -> str:
    if count == 0:
        return "none"
    return "one" if count == 1 else "many"


@dataclass(frozen=True, slots=True)
class ErroredVerdict:
    """One check that could not be judged, and where it sits.

    `case_id` is empty in run scope, where the verdict belongs to no case —
    the same convention `AssertionDelta` follows, so a reader who has learnt
    it once has learnt it everywhere.
    """

    scope: Scope
    case_id: str
    verdict: Verdict


def errored_verdicts(run: Run) -> tuple[ErroredVerdict, ...]:
    """Every check this run could not judge, named.

    `unjudged_cases` answers *how many* and is what an exit code is built from.
    This answers *which*, which is what a reading has to say, and it answers it
    **from the run alone**. `_summarized()` can already name them, but only out
    of a `Comparison` — so without a baseline there is nothing that can, and
    "1 case could not be judged" would be as much as any document could manage.

    The traversal is `index_verdicts`' — every case in the run's order, then the
    aggregates — because that is the one walk over a run's verdicts this
    codebase has already fixed, and a second order would be a second answer to
    "which check comes first".
    """
    found = [
        ErroredVerdict("case", case.case_id, verdict)
        for case in run.results
        for verdict in case.verdicts
        if verdict.status == "error"
    ]
    found.extend(
        ErroredVerdict("run", "", verdict)
        for verdict in run.aggregate
        if verdict.status == "error"
    )
    return tuple(found)


def _unpaired_text(
    pairs: Sequence[tuple[AssertionDelta, AssertionDelta]],
    locale: Locale,
    *,
    run: Run,
    baseline: Run,
) -> str:
    """The clause for the checks `compare()` could not pair, or empty.

    Each pair says where it is, what each side scored and whether it passed,
    and which of the bar's two values differ between the two verdicts: the
    facts both documents hold. It says what they do not, whether the check
    was edited or replaced, because a clause that guessed would be the
    fabricated cause the rules table refuses. (#642)

    And it ends on the way back in line: this run made the reference, with
    the command that does it, naming both keys. `promote` does not refuse a
    run for `unpaired` (`refusal_for_unaccepted_pins`), so the step it names
    is one the store takes. The suite is `<suite>`, because a document does
    not know the file it was run from.
    """
    if not pairs:
        return ""
    described: list[str] = []
    for before, after in pairs:
        assert before.baseline is not None and after.current is not None
        where = (
            before.case_id if before.scope == "case" else phrase(locale, "scope.run")
        )
        text = phrase(
            locale,
            "fact.unpaired.pair",
            case=where,
            check=before.assertion,
            before=_unpaired_state(before.baseline, locale),
            after=_unpaired_state(after.current, locale),
        )
        for field, was, now in (
            ("threshold", before.baseline.threshold, after.current.threshold),
            (
                "tolerance",
                tolerance_or_zero(before.baseline.tolerance),
                tolerance_or_zero(after.current.tolerance),
            ),
        ):
            if was != now:
                text += phrase(
                    locale,
                    "fact.unpaired.moved",
                    field=phrase(locale, f"fact.unpaired.field.{field}"),
                    before=fmt_score(was),
                    after=fmt_score(now),
                )
        described.append(_one_line(text))
    # One pair alone stays inside its sentence; more go one to a line, each
    # after a dash, so a reader scans them as a list (P-1704).
    said = phrase(
        locale,
        f"fact.unpaired.{'one' if len(pairs) == 1 else 'many'}",
        count=len(pairs),
        pairs=described[0]
        if len(pairs) == 1
        else "\n".join(f"- {text}" for text in described),
    )
    # Never a step `promote` refuses: a re-judge cannot be made the reference
    # (ADR 0015 §7), so the way back is a run that measures the suite. (P-1919)
    step = (
        phrase(
            locale,
            "fact.unpaired.step.rejudged",
            reference=key_of(baseline.created_at, baseline.config_hash),
        )
        if run.rejudged_from is not None
        else phrase(
            locale,
            "fact.unpaired.step",
            run=key_of(run.created_at, run.config_hash),
            reference=key_of(baseline.created_at, baseline.config_hash),
        )
    )
    return f"{said} {step}"


def _unpaired_state(verdict: Verdict, locale: Locale) -> str:
    """`passing at 0.750000`: a side's outcome with the score it was read on."""
    if verdict.score.score is None:
        return phrase(locale, f"fact.unpaired.state.{verdict.status}.unscored")
    return phrase(
        locale,
        f"fact.unpaired.state.{verdict.status}",
        score=fmt_score(verdict.score.score),
    )


def tolerance_fraction_lines(
    aggregates: Sequence[object], run: Run, locale: Locale
) -> tuple[str, ...]:
    """A line for each aggregate whose tolerance was written as a fraction
    `k/n` and whose verdict in `run` counted a number of cases other than
    `n`: *precision: tolerance 2/21 over 27 counted cases*, and what it then
    allows. A tolerance of `2/21` was meant as two cases of twenty-one, and
    over twenty-seven it is a little more than two and a half. Nothing where
    the count is the denominator, the tolerance was written as a number, or
    the run holds no such verdict.

    `aggregates` is the suite's, as declared and expanded: the fraction as
    written is on the assertion, never in a document."""
    by_name = {verdict.score.name: verdict for verdict in run.aggregate}
    lines: list[str] = []
    for aggregate in aggregates:
        written = getattr(aggregate, "tolerance_written", None)
        name = getattr(aggregate, "name", None)
        if not isinstance(written, str) or not isinstance(name, str):
            continue
        verdict = by_name.get(name)
        counted = None if verdict is None else denominator(verdict)
        head, _slash, tail = written.partition("/")
        if counted is None or not (head.isdigit() and tail.isdigit()):
            continue
        k, n = int(head), int(tail)
        if n == 0 or counted.considered == n:
            continue
        allows = f"{k * counted.considered / n:.2f}".rstrip("0").rstrip(".")
        lines.append(
            phrase(
                locale,
                "fact.tolerance_fraction",
                check=name,
                written=written,
                counted=counted.considered,
                cases=n,
                allows=allows,
                count=k,
            )
        )
    return tuple(lines)


def short_commit(commit: str) -> str:
    """A recorded commit as a reader compares it: twelve characters of the
    hash, and the dirty mark where the tree had one."""
    dirty = commit.endswith(DIRTY_SUFFIX)
    bare = commit.removesuffix(DIRTY_SUFFIX)
    return bare[:12] + (DIRTY_SUFFIX if dirty else "")


def commits_fact(
    reference: str | None, run: str | None, locale: Locale, *, key: str = "fact"
) -> str:
    """The clause that says two runs were made at different commits, the
    reference's first, or nothing. Nothing too where either side recorded no
    commit: a commit not recorded is not a different one. `key` is `diff` for
    `digline diff`, which has no reference and says the two in argument order.
    """
    if reference is None or run is None or reference == run:
        return ""
    if key == "diff":
        return phrase(
            locale,
            "diff.commits",
            left=short_commit(reference),
            right=short_commit(run),
        )
    return phrase(
        locale,
        "fact.commits",
        reference=short_commit(reference),
        run=short_commit(run),
    )


def _flipped(delta: AssertionDelta) -> bool:
    """Whether this row's verdict passed in the reference and fails now."""
    return (
        delta.baseline is not None
        and delta.current is not None
        and delta.baseline.status == "pass"
        and delta.current.status == "fail"
    )


def _judge_flips(comparison: Comparison, run: Run) -> int:
    """The checks that measure the judge, on a reviewed answer or a calibration
    case, that passed in the reference and fail now, where failing is wrong.
    Counted apart from the system's checks (ADR 0059 §1, ADR 0024 §4.4), and
    read by the headline's sentence and the report's answer alike, so neither
    says *nothing got worse* beside them. (P-1929)

    **Where failing is wrong**, because on these rows a failure is not one by
    itself: a judge that now fails an answer a person said no to has come to
    agree with the person, and a calibration score may cross its check's
    threshold inside its declared band. So a reviewed answer counts where the
    judge contradicts the person, and a calibration case where it left its
    band, which are the two facts their gates read."""
    against = {(c.case_id, c.assertion_id) for c in contradicted(run)}
    lost = {(item.case_id, item.check) for item in scale_lost(run)}
    return sum(
        1
        for d in comparison.deltas
        if _flipped(d)
        and d.current is not None
        and (
            (d.reviewed and (d.case_id, d.current.assertion_id) in against)
            or (d.calibration and (d.case_id, d.assertion) in lost)
        )
    )


def exit_one_why(
    causes: Sequence[CauseOfOne] | None, locale: Locale, *, worse: bool = True
) -> str:
    """Why a run exits 1, in a few words a line can carry beside the number,
    or nothing where no cause holds. `None` is *not recorded*, which a register
    line from before the causes were is, and it is said. `worse=False` leaves
    out the check that got worse, for a line that already counts them.

    Every place that prints the number and not the sentence says this beside
    it: the run list, `where`, the state of a suite and `log`. (ADR 0012 §2,
    as amended 2026-12-17)"""
    if causes is None:
        return phrase(locale, "exit_one.unrecorded")
    # The two directions of a contradiction are one reason here: which way it
    # went is said where the answers are named.
    keys = dict.fromkeys(
        "contradicted" if cause.startswith("reviewed") else cause
        for cause in causes
        if worse or cause != "worse"
    )
    return "; ".join(phrase(locale, f"exit_one.{key}") for key in keys)


def exit_said(
    code: int | None, causes: Sequence[CauseOfOne] | None, locale: Locale
) -> str:
    """An exit code as a sentence says it: `0`, `2`, or `1 (why)`."""
    why = exit_one_why(causes, locale) if code == 1 else ""
    return phrase(locale, "exit_one.said", code=code, why=why) if why else str(code)


def headline(
    comparison: Comparison,
    run: Run,
    baseline: Run,
    *,
    locale: Locale,
    declared: Declared | None,
) -> Headline:
    strings(locale)  # fail here, not halfway through a document
    counts: dict[Outcome, int] = {o: comparison.counts.get(o, 0) for o in OUTCOME_ORDER}
    regressed = counts["regressed"]

    # Counted from the run, not from the comparison outcomes, and counted in
    # cases because that is what the sentence says.
    #
    # `errored` as an outcome only appears where a verdict *met* its counterpart
    # in the baseline: rule 1 of `compare()` classifies an absent counterpart as
    # `new` before rule 2 can call it `errored`. So a case that is both new and
    # unjudgeable — a case added to the suite that immediately fails to run — is
    # reported as `new`, and reading the tally would let the report announce
    # that every case could be judged while three of them could not.
    unjudged = unjudged_cases(run)
    # The causes of 2, from the one function promotion reads them with too.
    # Every flag below that is a cause is read off this tuple and computed
    # nowhere else, so the headline and a promotion cannot disagree about which
    # causes hold. `unjudged` stays the count above, because the sentence and
    # the wire carry the number; a test holds the two to each other.
    # (ADR 0053)
    causes = causes_of_two(run, comparison, declared=declared)

    # Read against the suite's declaration, never the run alone: a run that
    # carries none of its subject cases still judged none of them. (ADR 0049 §3)
    judged_nothing = "nothing_judged" in causes
    nothing_text = nothing_judged_text(run, declared, locale) if judged_nothing else ""

    # *Nothing got worse.* is about the checks that were compared. It is not said
    # where no case was judged and no check was compared: a run whose every case
    # was suspended or errored, where beside *None of the cases … was judged* it
    # read as a third fact contradicting the first (#576). Two neighbours keep
    # it. A run-level check compared over such a run makes it true of that
    # check. And a run that judged a case but compared no check, because each
    # was redefined, keeps it qualified by the clause after it, which names the
    # pairs (#642). A regression is always counted.
    # A calibration delta is compared and counts for nothing, as
    # `Comparison.counts` says: it places the judge, not the system, so it is
    # not a check this sentence is about. (#672)
    # `not_compared` is here because it read `regressed` or `improved` before
    # 1.6, and this sentence does not move with the word. (ADR 0012 §3, as
    # amended 2026-12-07)
    compared = any(
        d.outcome in ("regressed", "improved", "unchanged", "not_compared")
        and not d.instrument
        # A check that does not apply on a side was not compared there.
        # (ADR 0092 §7)
        and not _unapplied(d)
        for d in comparison.deltas
    )
    # A check on a reviewed answer or a calibration case measures the judge
    # and is counted apart (ADR 0059 §1, ADR 0024 §4.4), but one that went
    # from pass to fail did get worse, and *Nothing got worse* beside it is
    # false. A suite of reviewed answers alone has no other check to compare,
    # and said it over a red gate. (P-1929)
    judge_flips = _judge_flips(comparison, run)
    if regressed == 0 and judge_flips:
        worse_text = phrase(
            locale,
            f"fact.worse.judge.{'beside' if compared else 'alone'}."
            f"{'one' if judge_flips == 1 else 'many'}",
            count=judge_flips,
        )
    elif regressed == 0 and judged_nothing and not compared:
        worse_text = ""
    elif regressed == 0:
        worse_text = phrase(locale, "fact.worse.none")
    elif regressed == 1:
        worse_text = phrase(locale, "fact.worse.one")
    else:
        worse_text = phrase(locale, "fact.worse.many", count=regressed)
    # And what got better, beside it: a headline that counted only the
    # regressions read the same over a run that improved five checks and one
    # that moved none. Silent at zero, like the clauses below.
    improved = counts["improved"]
    improved_text = (
        phrase(
            locale,
            f"fact.improved.{'one' if improved == 1 else 'many'}",
            count=improved,
        )
        if improved
        else ""
    )

    # Read off the causes like every flag that is one, so the clause, the count
    # and the code cannot disagree about whether a check went unpaired.
    pairs = unpaired(comparison) if "unpaired" in causes else ()
    unpaired_text = _unpaired_text(pairs, locale, run=run, baseline=baseline)

    suspended = suspended_cases(run)

    # Silent at zero, like the artifact clause and for the same reason: a
    # sentence about noise nobody measured is one the reader learns to skip, and
    # the clause that matters gets skipped with it.
    within_noise = sum(
        1 for d in comparison.deltas if d.within_noise and not d.instrument
    )
    if within_noise == 0:
        noise_text = ""
    elif within_noise == 1:
        noise_text = phrase(locale, "fact.noise.one")
    else:
        noise_text = phrase(locale, "fact.noise.many", count=within_noise)

    # Silent at zero like the clause above it, and read from the comparison for
    # the reason that one is read from the run: whether two aggregates counted
    # the same cases is a fact about a pair, which no run alone can answer.
    incomparable = sum(
        1 for d in comparison.deltas if d.incomparable and not d.instrument
    )
    if incomparable == 0:
        incomparable_text = ""
    else:
        incomparable_text = phrase(
            locale,
            f"fact.denominator_moved.{'one' if incomparable == 1 else 'many'}",
            count=incomparable,
        )

    # *Every case could be judged.* means no case ended unjudged, and a run whose
    # every case was suspended meets that while judging nothing: said beside
    # *None of the cases … was judged* it reads as its opposite, and the Italian
    # says *every case was judged*, which is false. So a run that judged nothing
    # does not say it. Its reason is said by the clause after this one, the
    # suspensions, or, where cases are unjudged, by this one's count. (#576)
    # And not over a run that lacks a case the suite declares: that case was
    # not judged either, and the clause after this one names it. Where a case
    # that was run could not be judged, the count with its denominator is
    # still said, because it is true of the cases the run carries.
    # (Ruled 2026-12-16, P-1915)
    absent = absent_cases(run, declared)
    unjudged_text = (
        ""
        if (judged_nothing or absent) and unjudged == 0
        else unjudged_sentence(
            len(run.results), unjudged, suspended, locale=locale, key="fact.unjudged"
        )
    )
    absent_text = absent_fact(absent, locale)

    if suspended == 0:
        suspended_text = phrase(locale, "fact.suspended.none")
    elif suspended == 1:
        suspended_text = phrase(locale, "fact.suspended.one")
    else:
        suspended_text = phrase(locale, "fact.suspended.many", count=suspended)

    config_text = phrase(
        locale,
        "fact.config.changed" if comparison.config_changed else "fact.config.unchanged",
    )

    # Nothing at all when no artifact was declared: most suites declare none,
    # and a sentence that reassures about files nobody named is a sentence the
    # reader learns to skip — which is how the clause that matters gets skipped
    # with it.
    # `unknown` is not a change. A redacted comparison cannot tell whether the
    # prompt moved, and a sentence that counted "cannot tell" as "changed" would
    # put in front of a customer a fact nobody established.
    changed_artifacts = [
        d for d in comparison.artifact_deltas if d.outcome not in ("same", "unknown")
    ]
    unknown_artifacts = [
        d for d in comparison.artifact_deltas if d.outcome == "unknown"
    ]
    artifact_text = ""
    if comparison.artifact_deltas:
        if unknown_artifacts and not changed_artifacts:
            artifact_text = phrase(locale, "fact.artifacts.unknown")
        elif not changed_artifacts:
            artifact_text = phrase(locale, "fact.artifacts.unchanged")
        elif len(changed_artifacts) == 1:
            artifact_text = phrase(locale, "fact.artifacts.one")
        else:
            artifact_text = phrase(
                locale, "fact.artifacts.many", count=len(changed_artifacts)
            )

    # The pinned clauses, beside the artifact clause because they qualify it: the
    # tally says how many files moved, these say whether one of them was a file
    # somebody said must not. Both silent when the suite pins nothing, like every
    # other clause here.
    # Read off the comparison, never filtered again here: the clause and the
    # gate are one fact. (#483)
    drifted = comparison.pinned_changed_count
    unchecked_count = comparison.pinned_unchecked_count
    pinned_text = ""
    if drifted:
        pinned_text = phrase(
            locale,
            f"fact.pinned.{'one' if drifted == 1 else 'many'}",
            count=drifted,
        )
    # Its own clause rather than a branch of the one above: *a pin drifted* and
    # *a pin could not be checked* can both be true of one comparison, and a
    # reader shown only the louder one would think the quieter had been settled.
    unchecked_text = (
        phrase(
            locale,
            f"fact.pinned.unchecked.{'one' if unchecked_count == 1 else 'many'}",
            count=unchecked_count,
        )
        if unchecked_count
        else ""
    )
    # The three of ADR 0051, each its own clause for the reason the unchecked one
    # is: they can all be true of one comparison, and a reader shown only the
    # loudest would think the others had been settled. Counts and never paths,
    # by `pinned_unchecked_count`'s reason.
    unreferenced_count = comparison.pinned_unreferenced_count
    unreferenced_text = (
        phrase(
            locale,
            f"fact.pinned.unreferenced.{'one' if unreferenced_count == 1 else 'many'}",
            count=unreferenced_count,
        )
        if unreferenced_count
        else ""
    )
    withdrawn_count = comparison.pinned_withdrawn_count
    withdrawn_text = (
        phrase(
            locale,
            f"fact.pinned.withdrawn.{'one' if withdrawn_count == 1 else 'many'}",
            count=withdrawn_count,
        )
        if withdrawn_count
        else ""
    )
    lost_text = phrase(locale, "fact.pinned.lost") if comparison.pinned_lost else ""
    # From the judged run alone, as pins are, and three states rather than two:
    # silent at zero, a count, or *not recorded*, which is said rather than read
    # as zero. It warns about runs ADR 0052 declares suspect, so the silence of
    # `fact.target_config.unknown`, which would only reassure, is not its rule.
    # Moves no number. (ADR 0052, decision 3 and Its price)
    modules_count = (
        None if run.modules_unchecked is None else len(run.modules_unchecked)
    )
    if modules_count is None:
        modules_text = phrase(locale, "fact.modules_unchecked.unrecorded")
    elif modules_count:
        modules_text = phrase(
            locale,
            f"fact.modules_unchecked.{'one' if modules_count == 1 else 'many'}",
            count=modules_count,
        )
    else:
        modules_text = ""

    # The canary speaks after what the system *declared* and before the judge,
    # because it says what the system *did*: measured rather than declared, and
    # the stronger of the two. The judge stays last — a moved scale makes even
    # the canary's own numbers less comparable. (ADR 0016 §7)
    canary_text = _canary_fact(comparison, locale)
    lost = scale_lost(run)
    calibration_text = calibration_fact(lost, locale)
    contradictions = contradicted(run)
    reviewed_text = reviewed_fact(contradictions, locale)
    waiting, waiting_unjudged = len(awaiting_cases(run)), awaiting_unjudged(run)
    awaiting_text = awaiting_fact(waiting, waiting_unjudged, locale)
    gaps = unreconciled(run)
    unreconciled_text = unreconciled_fact(gaps, locale)
    # **And the reference's own gaps, which nothing read until now.** ADR 0027
    # §3's ground for refusing to promote an unreconciled run is that "a
    # reference nobody can say that of is no reference" — and the refusal fires
    # once, on the machine that promoted. Every reader afterwards asked the run
    # and never the baseline, so a reference that admits it did not know what it
    # measured was used in silence, under a headline saying "Every case could be
    # judged." `baselines/` is versioned in git, so that document's surface is a
    # pull request rather than a local file. (F-10, the second 0.17.0
    # delta-pass)
    reference_gaps = unreconciled(baseline)
    reference_unreconciled_text = reference_unreconciled_fact(reference_gaps, locale)
    refused = misnamed(run)
    misnamed_text = misnamed_fact(refused, locale)
    # Not for a re-judge: what it carries is its source's, so the cases it
    # lacks are said where the source is read. (P-1919)
    cases_text = (
        ""
        if run.rejudged_from is not None
        else cases_changed_fact(comparison.cases, locale)
    )
    expectations_text = expectations_fact(
        [(d.case_id, d.assertion) for d in comparison.expectations_changed],
        unread=comparison.expectations_unread,
        locale=locale,
        against="reference",
    )
    stopped_text = stopped_fact(
        [
            (d.case_id, d.assertion, _failed_before(d))
            for d in comparison.rules_stopped_applying
        ],
        locale,
    )
    started_text = started_fact(
        [(d.case_id, d.assertion) for d in comparison.rules_started_applying],
        locale,
    )
    excluded_text = excluded_fact(
        comparison.excluded_at_promotion,
        locale,
        measured=comparison.excluded_measured,
    )
    accepted_text = accepted_fact(comparison.accepted_contradictions, locale)
    reference_failing_text = reference_failing_fact(
        comparison.reference_failing, locale
    )
    added_failing_text = added_failing_fact(comparison.added_failing, locale)
    # Before the configuration clause, because it qualifies what the numbers
    # *are* rather than how the system was set up: a replay did not ask the
    # target anything. The configuration clause still prints below it — it
    # describes the system that produced the answers being judged, which is
    # still true of them. (ADR 0015 §8)
    given_text = given_before_fact(run, locale)
    rejudged_text = rejudged_fact(run, locale)
    commits_text = commits_fact(baseline.git_commit, run.git_commit, locale)

    # Silent at zero, like every other clause here. "0 checks are on the line"
    # reads as a slot the renderer had to fill, and a suite at `samples=1`
    # measures no band at all, so there is nothing to be on the line of.
    on_line = on_the_line_count(run)
    on_line_text = (
        phrase(
            locale,
            f"fact.on_the_line.{'one' if on_line == 1 else 'many'}",
            count=on_line,
        )
        if on_line
        else ""
    )
    # Same shape as the artifact clause, and silent for the same reason: most
    # runs before ADR 0005 recorded nothing, and a sentence that reassures about
    # a configuration nobody recorded is one the reader learns to skip.
    target_text = _config_fact(
        comparison.target_config_deltas, locale, key="target_config"
    )
    # Straight after what the system declared, because it qualifies it: the
    # identity the record seems to confirm was the id the endpoint was sent.
    # (ADR 0020 §3, row 7)
    echoed = echoed_model(comparison.target_config_deltas)
    echo_text = (
        phrase(locale, "fact.target_config.echoed", model=echoed)
        if echoed is not None
        else ""
    )
    # The judge speaks only when it moved. A judge that did not is not news, and
    # `unknown` about an instrument nobody recorded is not either — while a
    # judge that *did* move is the loudest thing on the page, because it makes
    # every number above it less comparable than it looks.
    judge_changes = config_changes(comparison.judge_config_deltas, locale)
    judge_text = (
        phrase(locale, "fact.judge_config.changed", changes=judge_changes)
        if judge_changes
        else ""
    )

    return Headline(
        worse=regressed > 0,
        on_the_line=on_line,
        within_noise=within_noise,
        unjudged=unjudged,
        suspended=suspended,
        config_changed=comparison.config_changed,
        counts=counts,
        reasons_available=not (run.redacted or baseline.redacted),
        artifacts_changed=bool(changed_artifacts),
        pinned_drifted="pinned_drifted" in causes,
        nothing_judged=judged_nothing,
        pinned_unchecked=unchecked_count,
        pinned_unreferenced=unreferenced_count,
        pinned_withdrawn=withdrawn_count,
        pinned_lost="pinned_lost" in causes,
        unpaired=len(pairs),
        modules_unchecked=modules_count,
        target_config_changed=comparison.target_config_changed,
        judge_config_changed=comparison.judge_config_changed,
        target_echoed=echoed is not None,
        rejudged=run.rejudged_from is not None,
        canary_moved=comparison.canary_moved,
        scale_lost="scale_lost" in causes,
        reviewed_passed_no=_directed(contradictions, "passed_no"),
        reviewed_failed_yes=_directed(contradictions, "failed_yes"),
        awaiting=waiting,
        awaiting_unjudged=waiting_unjudged,
        absent_cases=absent,
        denominator_moved=incomparable,
        unreconciled=len(gaps),
        reference_unreconciled=len(reference_gaps),
        misnamed=len(refused),
        cases_added=len(comparison.cases.added),
        cases_removed=len(comparison.cases.removed),
        cases_excluded=len(comparison.excluded_at_promotion),
        expectations_changed=len(comparison.expectations_changed),
        expectations_unread=comparison.expectations_unread,
        rules_stopped_applying=len(comparison.rules_stopped_applying),
        rules_started_applying=len(comparison.rules_started_applying),
        reference_failing_cases=len(comparison.reference_failing.cases),
        reference_failing_checks=len(comparison.reference_failing.run_level),
        added_failing=len(comparison.added_failing),
        unjudged_causes=causes,
        # Config and artifacts last, because they modify the meaning of
        # everything before them: same rules, different prompt, different run.
        # The judge is last of all: it is the only one that makes the numbers
        # themselves less comparable rather than explaining them.
        # Every clause one line, but the unpaired one, whose breaks between its
        # pairs are digline's and whose pairs were made one line each before
        # they were joined (`_one_line`).
        sentence=" ".join(
            part if part is unpaired_text else _one_line(part)
            for part in (
                # Before everything, the calibration clause included: that one
                # says the scale moved, this one says the run does not know
                # what it measured at all. (ADR 0027 §3)
                unreconciled_text,
                # And beside it, the reference's. Second rather than first: this
                # run not knowing what it measured is the larger fact, and a
                # reader who has just been told it does not need the reference's
                # gaps to come first — but they must come before any count that
                # was measured *against* that reference. (F-10)
                reference_unreconciled_text,
                # And what a person left out of the reference by name, beside
                # the reference's other fact: every count below was measured
                # against a reference without these cases. (ADR 0065 §1)
                excluded_text,
                # And the contradictions a person accepted by name at that
                # promotion, beside it and for its reason: said while the
                # reference stands, and moving no exit code. (ADR 0067 §6)
                accepted_text,
                # And what the reference itself does not pass, beside its other
                # facts: every count below was measured against it, and a
                # failure that stays a failure is not among them. (ADR 0072 §6)
                reference_failing_text,
                # First of all, before the counts and not only before the
                # canary: every number after it was graded by a judge that put
                # a known answer where it cannot be. (ADR 0024 §4.6)
                calibration_text,
                # Beside it, and for its reason: the judge contradicted a
                # person about a known answer, so every judged number after it
                # was graded by that judge. (ADR 0059 §1)
                reviewed_text,
                # And the answers no person has judged yet, beside them: in no
                # gate, so said and never counted. (ADR 0067 §1 (a))
                awaiting_text,
                # Before the counts it would otherwise sit under: "Nothing got
                # worse." about a run that judged nothing is the false sentence
                # ADR 0049 exists to stop. (§1, §3)
                nothing_text,
                worse_text,
                improved_text,
                # Straight after the count it qualifies, on
                # `fact.denominator_moved`'s precedent and for its reason:
                # "Nothing got worse." is about the checks that were compared,
                # and these were not. Each pair with both sides' scores, because
                # this clause is the only place a fall between them shows. (#642)
                unpaired_text,
                # Before the noise clause and for a stronger version of its
                # reason: noise says a movement was too small to count, this
                # says there was no movement to measure — the two sides counted
                # different cases. It is the clause that keeps "Nothing got
                # worse." from being read as "every check was compared", which
                # is what it was read as until it existed.
                # (the delta-pass over 0.15.1)
                incomparable_text,
                # Straight after "nothing got worse", because it is what
                # qualifies it: something did move, and it moved no further than
                # the check moves by itself.
                noise_text,
                # And straight after that, for the same kind of reason one step
                # further in: a check on the line did not merely move within its
                # own noise, it *sits* on the bar, so which side it reports is a
                # property of the draw. Both qualify the counts above them.
                on_line_text,
                # Directly before the unjudged clause, because it says why some
                # of those cases could not be judged: an assertion broke its own
                # contract. (ADR 0027 §6, amended 2026-09-28)
                misnamed_text,
                unjudged_text,
                # Straight after the unjudged count, which is about the cases
                # the run carries: these are the ones it does not. (P-1915)
                absent_text,
                suspended_text,
                # Beside the configuration, because it is the other thing
                # about the system that moved between the two: the code.
                commits_text,
                config_text,
                # Beside the rules that moved, because it says what else about
                # the suite moved: its cases. Never *the suite changed*: the
                # checks did not, and the cases both share were compared.
                # (ADR 0065 §2)
                cases_text,
                # Straight after the cases added, because it says which of them
                # fail: no reference holds a verdict for them. (ADR 0072 §6)
                added_failing_text,
                # Beside the cases, because it says what else about them moved:
                # what a case expects of a check, which the check reads by its
                # key and so is compared as the same check. (ADR 0069 §2)
                expectations_text,
                # And what a green no longer says: the rule met no step.
                stopped_text,
                started_text,
                artifact_text,
                # Straight after the tally they qualify: *2 files under test
                # changed* then *1 of them must not have*. The unchecked clause
                # last of the three, because it is the one a reader may have to
                # act on outside this run.
                pinned_text,
                unchecked_text,
                # The two halves, then what they amount to together. (ADR 0051)
                unreferenced_text,
                withdrawn_text,
                lost_text,
                # Beside the pins: the same shape, a control that could not run
                # for some of what the run measured. (ADR 0052, decision 3)
                modules_text,
                # First of the two: what the answers are, before whose.
                given_text,
                rejudged_text,
                target_text,
                echo_text,
                canary_text,
                judge_text,
            )
            if part
        ),
    )


#: The two line breaks, as `_CONTROL` spells them.
_BREAKS = {code: _CONTROL[code] for code in (0x0A, 0x0D)}


def _one_line(text: str) -> str:
    """`text` with a newline or a return shown, in `visible()`'s spelling.

    The sentence's own line breaks are digline's: the unpaired clause lists its
    pairs one to a line. A break inside a value — a case id, a check's name,
    anything a stored document carries — is a line somebody else wrote, and a
    front end that prints the sentence a line at a time would print it as one
    of digline's. So every value-bearing clause goes through this, and the
    breaks left in the sentence are only the ones digline put there. (P-1704)
    """
    return text.translate(_BREAKS)


def unreconciled_fact(gaps: Sequence[tuple[str, str]], locale: Locale) -> str:
    """The clause a run that does not reconcile earns, naming the gaps as
    *case · check*, or nothing at all. (ADR 0027 §3)

    **Capped at `NAMED_GAPS`, on `calibration_fact`'s precedent below.** ADR
    0027 §3 argued for the names — "a count of them sends somebody hunting
    while the names end the question" — and that is right for the one-to-three
    gaps a dispatch defect actually produces. It does not survive the run that
    gaps a whole suite: every pair joined, this clause leads `Headline.sentence`,
    and `compare_json` copies the sentence whole, so a thousand gaps put twenty
    kilobytes of names on the wire, into the report a customer reads, and
    through the MCP `compare` tool into a model's context. Measured at 1 000
    gaps: 20 131 characters of clause.

    The names still end the question, because the count travels with them and
    the run file has all of them. What the cap removes is a sentence nobody can
    read. (F-5, the second 0.17.0 delta-pass)
    """
    if not gaps:
        return ""
    named = ", ".join(
        f"{case}{SUMMARY_SEPARATOR}{check}" for case, check in gaps[:NAMED_GAPS]
    )
    # Three forms, not two, so that **every sentence a real run produces stays
    # byte for byte what it was**: a run with one to `NAMED_GAPS` gaps names
    # them all and reads exactly as it did, and only the run that overflows gets
    # the "including" wording — which is `fact.calibration.many`'s word for the
    # same job.
    if len(gaps) == 1:
        key = "fact.unreconciled.one"
    elif len(gaps) <= NAMED_GAPS:
        key = "fact.unreconciled.many"
    else:
        key = "fact.unreconciled.capped"
    return phrase(locale, key, count=len(gaps), gaps=named)


def misnamed_fact(refused: Sequence[tuple[str, str]], locale: Locale) -> str:
    """The clause a run earns for refusing a verdict named otherwise than its
    assertion, naming each as *case · check*, or nothing at all. The check is
    the declared name, which is the only one the document carries.

    Capped at `NAMED_GAPS`, for `unreconciled_fact`'s reason: a third-party
    assertion that names every verdict from the answer is refused on every
    case. (ADR 0027 §6, amended 2026-09-28)
    """
    if not refused:
        return ""
    named = ", ".join(
        f"{case}{SUMMARY_SEPARATOR}{check}" for case, check in refused[:NAMED_GAPS]
    )
    if len(refused) == 1:
        key = "fact.misnamed.one"
    elif len(refused) <= NAMED_GAPS:
        key = "fact.misnamed.many"
    else:
        key = "fact.misnamed.capped"
    return phrase(locale, key, count=len(refused), gaps=named)


def reference_unreconciled_fact(gaps: Sequence[tuple[str, str]], locale: Locale) -> str:
    """The clause a *reference* that does not reconcile earns, or nothing.

    Its own clause rather than a plural of the run's: the two facts ask for
    different actions. A run that does not reconcile is re-run; a reference that
    does not is re-promoted, and until it is, every comparison against it stands
    on a measurement nobody can state. Saying both in one sentence would leave
    the reader to work out which document is the problem.

    Capped like the run's, for the run's reason. (F-10, the second 0.17.0
    delta-pass)
    """
    if not gaps:
        return ""
    named = ", ".join(
        f"{case}{SUMMARY_SEPARATOR}{check}" for case, check in gaps[:NAMED_GAPS]
    )
    if len(gaps) == 1:
        key = "fact.reference_unreconciled.one"
    elif len(gaps) <= NAMED_GAPS:
        key = "fact.reference_unreconciled.many"
    else:
        key = "fact.reference_unreconciled.capped"
    return phrase(locale, key, count=len(gaps), gaps=named)


def _named(ids: Sequence[str], locale: Locale) -> str:
    """At most `NAMED_GAPS` ids, then how many more: the cap
    `unreconciled_fact` gives its gaps, for its reason."""
    named = ", ".join(ids[:NAMED_GAPS])
    if len(ids) <= NAMED_GAPS:
        return named
    return phrase(locale, "fact.names.more", names=named, count=len(ids) - NAMED_GAPS)


def _named_items(items: Sequence[str], locale: Locale) -> str:
    """`_named`'s cap, for items that carry commas of their own: joined with
    a semicolon, so `a (x, y); b (z)` is read as two cases."""
    named = "; ".join(items[:NAMED_GAPS])
    if len(items) <= NAMED_GAPS:
        return named
    return phrase(locale, "fact.names.more", names=named, count=len(items) - NAMED_GAPS)


def _counted(locale: Locale, key: str, count: int) -> str:
    return phrase(locale, f"{key}.{'one' if count == 1 else 'many'}", count=count)


def reference_failing_fact(failing: NotPassing, locale: Locale) -> str:
    """*The reference itself does not pass N cases and M run-level checks*,
    with the cases named and their failed checks, or nothing where the
    reference passes everything it measured. (ADR 0072 §6)

    **The run-level checks are counted and not named here.** The report names
    them in its table of run-level checks, and where they are below the bar in
    this run too it already says why that is not a regression, in
    `aggregates.failing_not_worse`; naming them here would say it twice. A
    program reads their names in `--json full`. (ADR 0072, noted 2026-12-03)
    """
    if not failing:
        return ""
    names = _named_items(
        [f"{case} ({', '.join(checks)})" for case, checks in failing.cases], locale
    )
    return phrase(
        locale,
        "fact.reference_failing",
        cases=_counted(locale, "fact.reference_failing.cases", len(failing.cases)),
        run_level=_counted(
            locale, "fact.reference_failing.run_level", len(failing.run_level)
        ),
        names=phrase(locale, "fact.reference_failing.names", names=names)
        if failing.cases
        else "",
    )


def added_failing_fact(cases: Sequence[str], locale: Locale) -> str:
    """*K of the cases added since the reference fail in this run*, named, or
    nothing where none does. (ADR 0072 §6)"""
    if not cases:
        return ""
    return phrase(
        locale,
        f"fact.added_failing.{'one' if len(cases) == 1 else 'many'}",
        count=len(cases),
        names=_named(cases, locale),
    )


def not_passing_said(failing: NotPassing, locale: Locale) -> str:
    """What `promote` says where the reference it signs does not pass its own
    checks, and `digline view` beside the promote button: the cases that
    measure the system with their failed checks, and the run-level checks,
    each by name. `""` where everything passed. (ADR 0072 §2)"""
    if not failing:
        return ""
    names = [
        phrase(locale, "promote.not_passing.case", case=case, checks=", ".join(checks))
        for case, checks in failing.cases
    ]
    if failing.run_level:
        names.append(
            phrase(
                locale,
                "promote.not_passing.aggregate",
                names=", ".join(failing.run_level),
            )
        )
    return phrase(
        locale,
        "promote.not_passing",
        cases=_counted(locale, "promote.not_passing.cases", len(failing.cases)),
        run_level=_counted(
            locale, "promote.not_passing.run_level", len(failing.run_level)
        ),
        names="; ".join(names),
    )


def absent_fact(absent: Sequence[str], locale: Locale) -> str:
    """*N cases the suite declares are not in this run*, named to the cap
    `_named` gives, or nothing where the run carries every declared case.
    (Ruled 2026-12-16, P-1915)"""
    if not absent:
        return ""
    return phrase(
        locale,
        f"fact.absent.{'one' if len(absent) == 1 else 'many'}",
        count=len(absent),
        names=_named(absent, locale),
    )


def cases_changed_fact(cases: CasesChanged, locale: Locale) -> str:
    """*Cases changed*, with the added and the removed named, or nothing where
    both sides hold the same cases. (ADR 0065 §2)"""
    if not cases:
        return ""
    parts = [
        phrase(
            locale,
            f"fact.cases_changed.{side}",
            count=len(ids),
            names=_named(ids, locale),
        )
        for side, ids in (("added", cases.added), ("removed", cases.removed))
        if ids
    ]
    return phrase(locale, "fact.cases_changed", changes="; ".join(parts))


def expectations_fact(
    changed: Sequence[tuple[str, str]],
    *,
    unread: bool,
    locale: Locale,
    against: Literal["reference", "other"],
) -> str:
    """*The case's expectation changed*, with each case and check named, and
    that it could not be read where one side is redacted; nothing where
    neither holds. `against` says what the change is measured from: the
    reference in a comparison, the other run in a diff. (ADR 0069 §2)"""
    parts: list[str] = []
    if changed:
        named = [f"{case}{SUMMARY_SEPARATOR}{check}" for case, check in changed]
        parts.append(
            phrase(
                locale,
                f"fact.expectations_changed.{against}."
                f"{'one' if len(changed) == 1 else 'many'}",
                count=len(changed),
                names=_named(named, locale),
            )
        )
    if unread:
        parts.append(phrase(locale, f"fact.expectations_unread.{against}"))
    return " ".join(parts)


def stopped_fact(stopped: Sequence[tuple[str, str, bool]], locale: Locale) -> str:
    """The checks judged in the reference that do not apply in this run, each
    case and check named, or nothing where there is none. The third value is
    whether it failed in the reference, and is said beside the name: that
    failure is gone because the rule was not reached, and an `unchanged` row
    would say nothing of it. (ADR 0091 §5, ADR 0092 §7)"""
    if not stopped:
        return ""
    names = [
        f"{case}{SUMMARY_SEPARATOR}{check}"
        if not failed
        else phrase(
            locale,
            "fact.stopped_applying.failed",
            name=f"{case}{SUMMARY_SEPARATOR}{check}",
        )
        for case, check, failed in stopped
    ]
    return phrase(
        locale,
        f"fact.stopped_applying.{'one' if len(stopped) == 1 else 'many'}",
        count=len(stopped),
        names=_named(names, locale),
    )


def started_fact(started: Sequence[tuple[str, str]], locale: Locale) -> str:
    """The inverse: the checks that did not apply in the reference and are
    judged in this run, named, or nothing. (ADR 0092 §7)"""
    if not started:
        return ""
    return phrase(
        locale,
        f"fact.started_applying.{'one' if len(started) == 1 else 'many'}",
        count=len(started),
        names=_named(
            [f"{case}{SUMMARY_SEPARATOR}{check}" for case, check in started], locale
        ),
    )


def _failed_before(delta: AssertionDelta) -> bool:
    return delta.baseline is not None and delta.baseline.status == "fail"


def _unapplied(delta: AssertionDelta) -> bool:
    """Whether the check does not apply on at least one side of this row."""
    return any(
        side is not None and side.status == "not_applicable"
        for side in (delta.current, delta.baseline)
    )


def unscored_text(verdict: Verdict, locale: Locale) -> str:
    """What stands in the place of a score a verdict does not have: that the
    check could not run, or that it does not apply. (ADR 0092)"""
    return phrase(
        locale,
        "detail.not_applicable"
        if verdict.status == "not_applicable"
        else "detail.errored",
    )


def excluded_fact(
    excluded: Sequence[Exclusion],
    locale: Locale,
    *,
    measured: Collection[str] = (),
) -> str:
    """The cases a person left out of the reference at its promotion, each
    with who, or nothing where the reference holds every case its run did.
    (ADR 0065 §1)

    `measured` names the excluded cases the run compared carries: the suite
    still declares them and the run measured them, and each says so, since
    they are not among the cases added. (ADR 0072 §3)"""
    if not excluded:
        return ""
    named = [
        phrase(
            locale,
            "fact.excluded.case.measured"
            if item.case_id in measured
            else "fact.excluded.case",
            case=item.case_id,
            by=item.by,
        )
        for item in excluded
    ]
    return phrase(
        locale,
        f"fact.excluded.{'one' if len(excluded) == 1 else 'many'}",
        count=len(excluded),
        cases=_named(named, locale),
    )


def accepted_fact(accepted: Sequence[AcceptedContradiction], locale: Locale) -> str:
    """The contradictions a person accepted by name at the reference's
    promotion, each with its check, which way the judge went, how many
    judgements went against the person, who and when; or nothing where the
    reference accepted none. (ADR 0067 §6)"""
    if not accepted:
        return ""
    named = [
        phrase(
            locale,
            "fact.accepted.case",
            case=item.case_id,
            check=item.check,
            went=phrase(locale, f"fact.accepted.{item.direction}"),
            against=item.against,
            judgements=item.judgements,
            by=item.by,
        )
        + (f", {item.at[:10]}" if item.at else "")
        for item in accepted
    ]
    return phrase(
        locale,
        f"fact.accepted.{'one' if len(accepted) == 1 else 'many'}",
        count=len(accepted),
        cases=_named(named, locale),
    )


def uncertain_said(item: Uncertain, locale: Locale) -> str:
    """One uncertain check on a case, as the reading and the report say it:
    the case, the check, and each reason that holds, the margin said with
    where it came from. (P-1685)"""
    why: list[str] = []
    if item.split:
        why.append(
            phrase(
                locale,
                "explain.uncertain.split.errored"
                if item.errored
                else "explain.uncertain.split",
                agreement=f"{item.agreement:.2f}"
                if item.agreement is not None
                else "?",
                errored=item.errored,
            )
        )
    if item.near:
        why.append(
            phrase(
                locale,
                "explain.uncertain.near",
                score=fmt_score(item.score),
                margin=f"{item.margin:g}",
                threshold=fmt_score(item.threshold),
                source=phrase(
                    locale,
                    "explain.uncertain.margin.declared"
                    if item.declared
                    else "explain.uncertain.margin.default",
                    margin=f"{item.margin:g}",
                ),
            )
        )
    return phrase(
        locale,
        "explain.uncertain.case",
        case=item.case_id,
        check=item.check,
        why=phrase(locale, "explain.uncertain.and").join(why),
    )


def calibration_fact(lost: Sequence[ScaleLost], locale: Locale) -> str:
    """The clause a lost scale earns, or nothing at all.

    Silent when every calibration case held, and when a suite declares none —
    the canary's silence, for the canary's reason. The raw samples are printed
    because *every one at an extreme* and *a mean just outside the band* are
    different pictures, and the reader is owed which one it is without a second
    sentence to choose between them.
    """
    if not lost:
        return ""
    first = lost[0]
    across = (
        phrase(
            locale,
            "fact.calibration.across",
            count=len(first.samples),
            values=", ".join(fmt_score(v) for v in first.samples),
        )
        if first.samples
        else ""
    )
    return phrase(
        locale,
        "fact.calibration.one" if len(lost) == 1 else "fact.calibration.many",
        count=len(lost),
        case=first.case_id,
        score=fmt_score(first.score),
        across=across,
        low=fmt_score(first.low),
        high=fmt_score(first.high),
    )


def _directed(found: Sequence[Contradiction], direction: Against) -> int:
    """How many reviewed answers were contradicted in `direction`: answers,
    not checks, because ADR 0059 §1 counts the cases. One answer whose steps
    went red on two checks is one answer failed where a person said yes."""
    return len({c.case_id for c in found if c.direction == direction})


def contradicted_answers(found: Sequence[Contradiction]) -> int:
    """How many reviewed answers `found` contradicts, each counted once
    however many checks contradicted it."""
    return len({c.case_id for c in found})


def contradicted_said(found: Sequence[Contradiction], locale: Locale) -> str:
    """Who contradicted a person, and on how many reviewed answers: the judge,
    through the check an answer was reviewed for, or a check on the steps
    beside it, named with its case; both where both did. Lower case and with
    no full stop, so a caller opens and closes it as its line needs.

    The one sentence `digline run` says beside the bill and `explain` at the
    top of what it found, so the two cannot name the same run's contradictions
    two ways. (ADR 0059 §1, amended 2026-11-05)"""
    judge = [c for c in found if not c.on_the_steps]
    steps = [c for c in found if c.on_the_steps]
    parts: list[str] = []
    if judge:
        answers = len({c.case_id for c in judge})
        parts.append(
            phrase(locale, f"fact.contradicted.{_many(answers)}", count=answers)
        )
    if steps:
        answers = len({c.case_id for c in steps})
        parts.append(
            phrase(
                locale,
                f"fact.contradicted.steps.{_many(len(steps))}",
                answers=phrase(
                    locale, f"fact.contradicted.answers.{_many(answers)}", count=answers
                ),
                checks="; ".join(
                    phrase(
                        locale,
                        "fact.contradicted.step_check",
                        check=c.check,
                        case=c.case_id,
                    )
                    for c in steps
                ),
            )
        )
    return "; ".join(parts)


def _many(count: int) -> str:
    return "one" if count == 1 else "many"


def nothing_judged_text(run: Run, declared: Declared | None, locale: Locale) -> str:
    """`fact.nothing_judged`, or its own sentence where the reason is that
    every case that counts awaits a person's verdict. (ADR 0067 §1 (a);
    P-1710)"""
    if all_awaiting(run, declared):
        return phrase(locale, "fact.nothing_judged.awaiting")
    if all_not_applicable(run, declared):
        return phrase(locale, "fact.nothing_judged.not_applicable")
    return phrase(locale, "fact.nothing_judged")


def awaiting_fact(awaiting: int, unjudged: int, locale: Locale) -> str:
    """How many answers await a person's verdict, and how many of them their
    judge could not judge, or nothing at all where none await. (ADR 0067 §1
    (a); P-1710)"""
    if not awaiting:
        return ""
    text = phrase(locale, f"fact.awaiting.{_many(awaiting)}", count=awaiting)
    if unjudged:
        text += " " + phrase(
            locale, f"fact.awaiting.unjudged.{_many(unjudged)}", count=unjudged
        )
    return text


def reviewed_fact(found: Sequence[Contradiction], locale: Locale) -> str:
    """The clause a contradicted reviewed answer earns, or nothing at all.

    Silent when every check agreed with every person, and when a suite
    declares no reviewed answer, for the canary's reason. It opens with
    `contradicted_said`, the sentence `run` and `explain` say, so the three
    cannot name one run's contradictions three ways, and it counts answers,
    not checks. Then each contradiction, with its direction, because a judge
    too lenient and a judge too strict are two faults. (ADR 0059 §1, amended
    2026-11-05)
    """
    if not found:
        return ""
    said = contradicted_said(found, locale)
    return phrase(
        locale,
        f"fact.reviewed.{_many(contradicted_answers(found))}",
        said=said[:1].upper() + said[1:],
        cases="; ".join(
            phrase(
                locale,
                f"explain.tally.reviewed.{c.direction}",
                case=c.case_id,
                check=c.check,
            )
            for c in found
        ),
    )


def reviewed_section(run: Run, locale: Locale, *, reasons: bool) -> str:
    """What the judge said of each reviewed answer, beside what the person said.

    Nothing at all when the run has no reviewed answer, so every report of a
    suite that declares none stays byte for byte what it was. Open when the
    judge contradicted a person, closed when it agreed with every one: the
    calibration section's rule. Bound by `assertion_id`, as `contradicted` is,
    so the two cannot disagree about which verdict a row is. (ADR 0059 §1)
    """
    rows: list[str] = []
    against = 0
    held_out = 0
    for case in run.results:
        reviewed = case.reviewed
        # An answer awaiting a person's verdict has none to set the judge's
        # beside, and is in no gate: counted in the headline, never a row
        # here. (ADR 0067 §1 (a))
        if reviewed is None or reviewed.good is None:
            continue
        if reviewed.held_out:
            # Counted and never named: the report has no options, and
            # `explain --show-held-out` is where a person asks to read one.
            # A contradiction on it still opens the section, as the gate's
            # sentence still names it. (ADR 0067 §1 (e), as noted 2026-11-22)
            held_out += 1
            against += any(
                verdict.status in ("pass", "fail")
                and (expected := reviewed.expects_pass(verdict.assertion_id))
                is not None
                and (verdict.status == "pass") != expected
                for verdict in case.verdicts
            )
            continue
        for verdict in case.verdicts:
            # Per check, as the person expected each: one check for an answer
            # reviewed about it, every judged check for the whole answer, a
            # yes for each but those she expected to fail. (ADR 0067 §4)
            expected = reviewed.expects_pass(verdict.assertion_id)
            if expected is None:
                continue
            said = phrase(locale, f"reviewed.{'yes' if expected else 'no'}")
            if verdict.status not in ("pass", "fail"):
                # Neither agrees nor contradicts. (ADR 0059 §1, ADR 0092 §6)
                result, agreement = unscored_text(verdict, locale), ""
            else:
                agrees = (verdict.status == "pass") == expected
                against += 0 if agrees else 1
                score = verdict.score.score
                result = verdict.status if score is None else fmt_score(score)
                agreement = phrase(
                    locale, f"reviewed.{'agrees' if agrees else 'contradicts'}"
                )
            why = verdict.reason if reasons else phrase(locale, "reason.unavailable")
            rows.append(
                "<tr>"
                f'<td><code class="case">{escape(case.case_id)}</code></td>'
                f"<td><code>{escape(reviewed.check or verdict.score.name)}</code></td>"
                f"<td>{escape(said)}</td>"
                f"<td><b>{escape(result)}</b> {escape(agreement)}</td>"
                f"<td>{escape(why)}</td>"
                "</tr>"
            )
    if not rows and not held_out:
        return ""
    title = escape(phrase(locale, "section.reviewed"))
    table = _table(
        (
            "column.case",
            "column.check",
            "column.person",
            "column.result",
            "column.reason",
        ),
        rows,
        locale,
    )
    open_attr = " open" if against else ""
    counted = phrase(locale, f"reviewed.held_out.{_many(held_out)}", count=held_out)
    hidden = f'<p class="note">{escape(counted)}</p>' if held_out else ""
    return (
        f"<details{open_attr}><summary>{title} ({len(rows)})</summary>"
        f"{table if rows else ''}{hidden}</details>"
    )


def agreement_lines(
    reading: AgreementReading, locale: Locale, *, show_held_out: bool = False
) -> tuple[str, ...]:
    """The agreement reading, one sentence per line: a row per judged check
    and role, the line that says whether the suite can gate, the stability
    line, and the composite's disagreements with its criteria. `explain`
    prints these, and the report's section is built from them, so the two
    cannot word one figure two ways. (ADR 0067 §1 (c), (e), §2, §5)

    **A held-out answer is counted and never named** (§1 (e)): its rows are
    counts, and its composite disagreements and unstable verdicts are a count
    beside the named held-in ones. `show_held_out`, `explain
    --show-held-out`, names them, each disagreement with the judge's reason,
    under the line that says reading them ends their being held out.

    **An unstable verdict is in no figure** (§3): named with why, or counted
    where it is held out, under the line that says across how many runs
    stability was read.
    """
    lines = [_agreement_row(row, locale) for row in reading.rows]
    if reading.held_out:
        total = reading.total(held_out=True)
        key = (
            "agreement.ready.none_in"
            if not reading.held_in
            else f"agreement.ready.{_many(reading.held_in)}"
        )
        lines.append(
            phrase(
                locale,
                key,
                agree=total.agree,
                judged=total.judged,
                held_in=reading.held_in,
            )
        )
    else:
        lines.append(phrase(locale, "agreement.no_held_out"))
    lines.extend(_stability_lines(reading, locale, show_held_out=show_held_out))
    named = [m for m in reading.mismatches if not m.held_out]
    if named:
        lines.append(
            phrase(
                locale,
                f"agreement.composite.{_many(len(named))}",
                count=len(named),
                cases="; ".join(_mismatch_said(m, locale) for m in named),
            )
        )
    hidden = len(reading.mismatches) - len(named)
    if hidden and not show_held_out:
        lines.append(
            phrase(
                locale, f"agreement.composite.held_out.{_many(hidden)}", count=hidden
            )
        )
    disagreed = [d for d in reading.disagreements if d.held_out]
    if not show_held_out:
        if disagreed:
            lines.append(
                phrase(
                    locale,
                    f"agreement.held_out.hidden.{_many(len(disagreed))}",
                    count=len(disagreed),
                )
            )
        return tuple(lines)
    shown = [m for m in reading.mismatches if m.held_out]
    unsteady = [u for u in reading.unstable if u.held_out]
    if not (disagreed or shown or unsteady):
        return tuple(lines)
    lines.append(phrase(locale, "agreement.held_out.shown"))
    for item in disagreed:
        lines.append(
            phrase(
                locale,
                "agreement.held_out.disagreement",
                case=item.case_id,
                check=item.check,
                went=phrase(locale, f"fact.accepted.{item.direction}"),
                reason=item.reason or phrase(locale, "reason.unavailable"),
            )
        )
    if unsteady:
        lines.append(
            phrase(
                locale,
                f"agreement.unstable.held_out.named.{_many(len(unsteady))}",
                count=len(unsteady),
                cases="; ".join(_unstable_said(u, locale) for u in unsteady),
            )
        )
    if shown:
        lines.append(
            phrase(
                locale,
                f"agreement.composite.held_out.named.{_many(len(shown))}",
                count=len(shown),
                cases="; ".join(_mismatch_said(m, locale) for m in shown),
            )
        )
    return tuple(lines)


def _stability_lines(
    reading: AgreementReading, locale: Locale, *, show_held_out: bool
) -> list[str]:
    """Across how many runs stability was read, then the held-in unstable
    verdicts named and the held-out ones counted. (ADR 0067 §3)"""
    inside = [u for u in reading.unstable if not u.held_out]
    outside = [u for u in reading.unstable if u.held_out]
    if not reading.stability_measured:
        lines = [phrase(locale, "agreement.stability.alone")]
    elif reading.unstable:
        lines = [phrase(locale, "agreement.stability.measured", runs=reading.runs_read)]
    else:
        lines = [phrase(locale, "agreement.stability.held", runs=reading.runs_read)]
    if reading.runs_unread:
        lines.append(
            phrase(
                locale,
                f"agreement.stability.unread.{_many(reading.runs_unread)}",
                count=reading.runs_unread,
            )
        )
    if inside:
        lines.append(
            phrase(
                locale,
                f"agreement.unstable.{_many(len(inside))}",
                count=len(inside),
                cases="; ".join(_unstable_said(u, locale) for u in inside),
            )
        )
    if outside and not show_held_out:
        lines.append(
            phrase(
                locale,
                f"agreement.unstable.held_out.{_many(len(outside))}",
                count=len(outside),
            )
        )
    return lines


def _unstable_said(item: Instability, locale: Locale) -> str:
    return phrase(
        locale,
        "agreement.unstable.case",
        case=item.case_id,
        check=item.check,
        why=phrase(locale, f"agreement.unstable.why.{item.why}"),
    )


def _agreement_row(row: CheckAgreement, locale: Locale) -> str:
    said = phrase(
        locale,
        "agreement.row",
        check=row.check,
        role=phrase(locale, f"agreement.role.{'out' if row.held_out else 'in'}"),
        blind=_agreement_tally(row.blind, locale),
        after=_agreement_tally(row.after, locale),
    )
    if row.revised:
        said += phrase(
            locale, f"agreement.revised.{_many(row.revised)}", count=row.revised
        )
    if row.unjudged:
        said += phrase(
            locale, f"agreement.unjudged.{_many(row.unjudged)}", count=row.unjudged
        )
    if row.not_applicable:
        said += phrase(
            locale,
            f"agreement.not_applicable.{_many(row.not_applicable)}",
            count=row.not_applicable,
        )
    return said


def _agreement_tally(tally: AgreementTally, locale: Locale) -> str:
    against = tally.passed_no or tally.failed_yes
    return phrase(
        locale,
        "agreement.tally.against" if against else "agreement.tally",
        agree=tally.agree,
        judged=tally.judged,
        passed_no=tally.passed_no,
        failed_yes=tally.failed_yes,
    )


def _mismatch_said(item: CompositeMismatch, locale: Locale) -> str:
    if item.composite_passed:
        return phrase(
            locale,
            "agreement.composite.passed",
            case=item.case_id,
            composite=item.composite,
            failed=", ".join(item.failed),
        )
    return phrase(
        locale,
        "agreement.composite.failed",
        case=item.case_id,
        composite=item.composite,
    )


def agreement_section(
    run: Run,
    locale: Locale,
    *,
    composites: Sequence[Composite] = (),
    stability: Stability | None = None,
) -> str:
    """`agreement_lines` as a section of the report, or nothing at all where
    no reviewed answer carries a person's verdict, so every report of a suite
    that declares none stays byte for byte what it was. Open where the judge
    disagreed with the person after review, closed where it agreed with every
    verdict: the calibration section's rule. (ADR 0067 §1 (c))"""
    reading = reviewed_agreement(run, composites, stability)
    if reading is None:
        return ""
    title = escape(phrase(locale, "section.agreement"))
    items = "".join(
        f"<li>{escape(line)}</li>" for line in agreement_lines(reading, locale)
    )
    disagreed = any(
        row.after.passed_no or row.after.failed_yes for row in reading.rows
    ) or bool(reading.mismatches)
    open_attr = " open" if disagreed else ""
    return f"<details{open_attr}><summary>{title}</summary><ul>{items}</ul></details>"


def rubric_lines(comparison: RubricComparison, locale: Locale) -> tuple[str, ...]:
    """A re-judge against the run it was made from, one sentence per line:
    the source and how many reviewed answers it read, a line per check the
    person said something about, paired or not and why, then each held-in
    answer that changed verdict and in which direction, and the held-out ones
    counted. `rejudge --reviewed` prints these, `explain` prints them, and the
    report's section is built from them. (ADR 0067 §1 (d), (e))"""
    if not comparison.source_held:
        return (phrase(locale, "rubric.unread", source=comparison.source),)
    lines = [
        phrase(
            locale,
            f"rubric.source.{_many(comparison.answers)}",
            source=comparison.source,
            count=comparison.answers,
        )
    ]
    for check in comparison.paired:
        key = "rubric.changed" if check.changed else "rubric.unchanged"
        lines.append(phrase(locale, key, check=check.check))
    for item in comparison.unpaired:
        lines.append(
            phrase(
                locale,
                f"rubric.{item.why}",
                check=item.check,
                before=_type_word(item.before, locale),
                after=_type_word(item.after, locale),
            )
        )
    for change in comparison.changes:
        way = {True: "toward", False: "away", None: "neither"}[change.toward]
        if "not_applicable" in (change.before, change.after) and "error" not in (
            change.before,
            change.after,
        ):
            way += ".not_applicable"
        lines.append(
            phrase(
                locale,
                f"rubric.change.{way}",
                case=change.case_id,
                check=change.check,
                before=phrase(locale, f"rubric.status.{change.before}"),
                after=phrase(locale, f"rubric.status.{change.after}"),
            )
        )
    if comparison.held_out_changes:
        count = comparison.held_out_changes
        lines.append(phrase(locale, f"rubric.held_out.{_many(count)}", count=count))
    if comparison.paired and not comparison.changes and not comparison.held_out_changes:
        lines.append(phrase(locale, "rubric.none"))
    return tuple(lines)


def _type_word(word: str | None, locale: Locale) -> str:
    return phrase(locale, "rubric.type_unnamed") if word is None else word


def rubric_section(comparison: RubricComparison | None, locale: Locale) -> str:
    """`rubric_lines` as a section of the report, or nothing where the run is
    no re-judge or no reviewed answer is in both. Open where a verdict
    changed, a check was not paired, or the source could not be read; closed
    where nothing moved. (ADR 0067 §1 (d))"""
    if comparison is None:
        return ""
    title = escape(phrase(locale, "section.rubric"))
    items = "".join(
        f"<li>{escape(line)}</li>" for line in rubric_lines(comparison, locale)
    )
    moved = (
        not comparison.source_held
        or bool(comparison.changes)
        or bool(comparison.unpaired)
        or bool(comparison.held_out_changes)
    )
    open_attr = " open" if moved else ""
    return f"<details{open_attr}><summary>{title}</summary><ul>{items}</ul></details>"


def calibration_section(run: Run, locale: Locale, *, reasons: bool) -> str:
    """Where the judge placed each calibration answer, against its band.

    Nothing at all when the run has no calibration case, so every report of a
    suite that declares none stays byte for byte what it was. Otherwise the
    section is open when a band was left and closed when all held: movement
    inside a band is information, not a finding. (ADR 0024 §4.4)

    Read from the run, not from the comparison, like the suspended section: the
    band is a fact about this run, and it needs no reference to be true.
    """
    rows: list[str] = []
    outside = 0
    for case in run.results:
        band = case.calibration
        if band is None:
            continue
        for verdict in case.verdicts:
            if verdict.score.name != band.check:
                continue
            score = verdict.score.score
            if score is None:
                result, where = unscored_text(verdict, locale), ""
            else:
                held = band.holds(score)
                outside += 0 if held else 1
                result = fmt_score(score)
                where = phrase(locale, f"calibration.{'inside' if held else 'outside'}")
            why = verdict.reason if reasons else phrase(locale, "reason.unavailable")
            rows.append(
                "<tr>"
                f'<td><code class="case">{escape(case.case_id)}</code></td>'
                f"<td><code>{escape(band.check)}</code></td>"
                f"<td><b>{escape(result)}</b> {escape(where)}</td>"
                f"<td>{fmt_score(band.low)}–{fmt_score(band.high)}</td>"
                f"<td>{escape(why)}</td>"
                "</tr>"
            )
    if not rows:
        return ""
    title = escape(phrase(locale, "section.calibration"))
    table = _table(
        (
            "column.case",
            "column.check",
            "column.result",
            "column.band",
            "column.reason",
        ),
        rows,
        locale,
    )
    open_attr = " open" if outside else ""
    return (
        f"<details{open_attr}><summary>{title} ({len(rows)})</summary>{table}</details>"
    )


def _uncertain_block(
    run: Run, locale: Locale, *, worse: Collection[tuple[str, str]] = ()
) -> str:
    """The judged checks on a case whose verdict is not firm, one sentence
    each, or nothing at all: a report of a run whose every judged verdict is
    firm, and of a suite that judges nothing, is byte for byte what it was.
    Open, because it exists only when there is something to read. (P-1685)

    It opens by saying that none of it moves an exit code or changes a
    verdict, which is what `uncertain_cases` reads. `worse` is the case and
    check of each row of *What got worse*, on the comparison page: such a
    check says, here, that it also got worse and that that is what exits 1.
    The run read alone passes none."""
    found = uncertain_cases(run)
    if not found:
        return ""
    title = escape(phrase(locale, "section.uncertain"))
    lead = escape(phrase(locale, "uncertain.moves_nothing"))
    items = "".join(
        f"<li>{escape(_uncertain_item(item, locale, worse=worse))}</li>"
        for item in found
    )
    return (
        f'<details open class="uncertain"><summary>{title} ({len(found)})</summary>'
        f"<p>{lead}</p><ul>{items}</ul></details>\n"
    )


def _uncertain_item(
    item: Uncertain, locale: Locale, *, worse: Collection[tuple[str, str]]
) -> str:
    said = uncertain_said(item, locale)
    if (item.case_id, item.check) in worse:
        said += phrase(
            locale,
            "uncertain.also_worse",
            section=phrase(locale, "section.regressions"),
        )
    return said


def _unfailed_block(run: Run, locale: Locale) -> str:
    """`unfailed_lines` as a section, or nothing where no measured case
    passed in every sample. A heading and its lines, never folded: it is
    a sentence or two about the run, not a list of verdicts to open."""
    found = unfailed_lines(run, locale)
    if not found:
        return ""
    title = escape(phrase(locale, "section.unfailed"))
    items = "".join(f"<li>{escape(line)}</li>" for line in found)
    return f'<section class="unfailed"><h2>{title}</h2><ul>{items}</ul></section>\n'


def false_alarm_lines(comparison: Comparison, *, locale: Locale) -> list[str]:
    """What each check's noise floor says about its own false alarms, one line
    per check whose reference was sampled, after the run's expected count; or
    nothing where no row carries a reading, so a comparison of a suite that
    samples nothing reads as it always did. The rows `expected_false_worse`
    counts over, so the count is the sum of the rates on the lines below it.
    (ADR 0090)"""
    rows = [
        d
        for d in comparison.deltas
        if d.false_worse is not None and not d.instrument and not d.incomparable
    ]
    if not rows:
        return []
    lines = [
        expected_false_worse_sentence(comparison.expected_false_worse, locale=locale)
    ]
    for delta in rows:
        assert delta.false_worse is not None
        lines.append(
            f"{delta.case_id} · {delta.assertion}: "
            f"{false_worse_sentence(delta.false_worse, locale=locale)}"
        )
    return lines


def _false_alarm_block(comparison: Comparison, locale: Locale) -> str:
    """`false_alarm_lines` as a section, or nothing where it has none. Never
    folded, like the run's other readings: the first line is a sentence about
    the run, and the rest say how far each check may be trusted. (ADR 0090)"""
    found = false_alarm_lines(comparison, locale=locale)
    if not found:
        return ""
    title = escape(phrase(locale, "false_worse.title"))
    items = "".join(f"<li>{escape(line)}</li>" for line in found)
    return f'<section class="false-alarms"><h2>{title}</h2><ul>{items}</ul></section>\n'


def _timings_block(run: Run, locale: Locale) -> str:
    """The run's declared timings as a section, one line per name, or nothing
    where the run records none: a report of a suite that declares no timing
    is byte for byte what it was. Read, never judged. (ADR 0077 §5)"""
    found = run_timing_lines(run, locale=locale)
    if not found:
        return ""
    title = escape(timing_heading(run, locale=locale))
    items = "".join(f"<li>{escape(line)}</li>" for line in found)
    return f'<section class="timings"><h2>{title}</h2><ul>{items}</ul></section>\n'


def _case_time_block(run: Run, locale: Locale) -> str:
    """How long the run took by phase, with its legs, then each case's target
    time, from its recorded answers, and its judges'. Always present: where a
    time was not recorded, the section says so, because a section that vanished
    would read as a suite with no time to report. Read, never judged.
    (ADR 0088 §7)"""
    return "".join(
        f'<section class="timings"><h2>{escape(title)}</h2><ul>'
        + "".join(f"<li>{escape(line)}</li>" for line in lines(run, locale=locale))
        + "</ul></section>\n"
        for title, lines in (
            (phrase(locale, "duration.heading"), duration_lines),
            (case_time_heading(run, locale=locale), case_time_lines),
            (phrase(locale, "judge_time.heading"), judge_time_lines),
        )
    )


#: The confidence the bound below is stated at.
_CONFIDENCE = 0.95


def failure_bound(samples: int) -> float:
    """The highest per-sample failure rate that `samples` passes out of
    `samples` do not rule out at 95 %: `1 - 0.05 ** (1 / n)`, the exact
    one-sided bound for no failure seen, of which the rule of three, `3 / n`,
    is the approximation for large `n`. The exact one, because the
    approximation is above it for every `n` and a sentence saying a rate
    between the two is *not ruled out* would be false. (P-1790)"""
    if samples < 1:
        raise ValueError(f"samples is {samples}: it is at least 1")
    return 1 - (1 - _CONFIDENCE) ** (1 / samples)


def _samples_passed(case: CaseResult) -> tuple[int, bool]:
    """How many samples `case` asked for, and whether every check passed in
    every one of them: a folded verdict that passed with every sample
    agreeing and none errored. A pass whose samples split passed on the
    mean, and some sample failed. A check that does not apply to the case says
    nothing either way, and one that applied to some samples only passed in
    fewer than the case asked for, so it is not evidence over all of them.
    (ADR 0092 §4)"""
    samples = 1
    every = True
    for verdict in case.verdicts:
        if verdict.status == "not_applicable":
            continue
        asked = verdict.score.metadata.get("samples")
        several = False
        if isinstance(asked, int) and not isinstance(asked, bool) and asked >= 2:
            several = True
            samples = max(samples, asked)
        split = several and (
            verdict.score.metadata.get("agreement") != 1
            or bool(verdict.score.metadata.get("errored_samples"))
            or bool(verdict.score.not_applicable_at)
        )
        if verdict.status != "pass" or split:
            every = False
    return samples, every


def unfailed_lines(run: Run, locale: Locale) -> tuple[str, ...]:
    """What passing in every sample does not rule out, for the run and by
    case: *N of N passed* is no evidence of a failure rate of zero, and the
    sentence states the rate it does not exclude at 95 % (`failure_bound`).
    The run's line where every measured case passed in every sample, then
    one line per sample count for the cases that did, named. Empty where no
    measured case did, and a case whose every check does not apply passed
    nothing. (ADR 0092) A measured case is one that measured the system: not
    suspended, not a canary, a calibration case or a reviewed answer, as the
    aggregates count them. (P-1790)"""
    measured = [
        case
        for case in run.results
        if case.suspended is None
        and not case.canary
        and case.calibration is None
        and case.reviewed is None
        and any(verdict.status != "not_applicable" for verdict in case.verdicts)
    ]
    read = [(case.case_id, *_samples_passed(case)) for case in measured]
    passed = [(case_id, samples) for case_id, samples, every in read if every]
    if not passed:
        return ()
    lines: list[str] = []
    if len(passed) == len(read):
        total = sum(samples for _, samples in passed)
        lines.append(
            phrase(
                locale,
                "unfailed.run",
                total=total,
                rate=_percent(failure_bound(total)),
            )
        )
    for samples in sorted({samples for _, samples in passed}):
        named = [case_id for case_id, n in passed if n == samples]
        lines.append(
            phrase(
                locale,
                "unfailed.cases.one" if len(named) == 1 else "unfailed.cases.many",
                count=len(named),
                samples=samples,
                cases=", ".join(named),
                rate=_percent(failure_bound(samples)),
            )
        )
    return tuple(lines)


def _percent(rate: float) -> str:
    """A rate as a percentage to one decimal, rounded up: the bound is a
    ceiling, and rounding it down would state a smaller one than measured."""
    return f"{math.ceil(rate * 1000) / 10:.1f}"


def _calibration_block(
    run: Run,
    locale: Locale,
    *,
    reasons: bool,
    composites: Sequence[Composite] = (),
    rubrics: RubricComparison | None = None,
    stability: Stability | None = None,
) -> str:
    """`calibration_section` with its own line break, or nothing — so a report
    of a suite with no calibration case gains not even an empty line. The
    reviewed answers' section follows it, the agreement read off them after
    that, and last, on a re-judge, what it changed against the run it was made
    from. (ADR 0067 §1 (c), (d))"""
    section = calibration_section(run, locale, reasons=reasons)
    reviewed = reviewed_section(run, locale, reasons=reasons)
    agreed = agreement_section(run, locale, composites=composites, stability=stability)
    changed = rubric_section(rubrics, locale)
    return "".join(f"{part}\n" for part in (section, reviewed, agreed, changed) if part)


def _incomparable_section(
    comparison: Comparison, locale: Locale, *, reasons: bool
) -> str:
    """The gates that were set beside a reference they cannot be compared with.

    **Deliberately not a seventh entry in `SECTIONS`.** Every section in that
    list renders whether or not it has rows — `Regressions (0)` and its "nothing
    in this group" line are part of the document's shape — so adding one there
    would rewrite every report ever rendered, including the ones committed under
    `examples/`, to carry an empty `(0)` that is empty in almost every run. This
    is the shape `calibration_section` already chose for the same problem, in
    the same document: nothing at all when there is nothing, so a report of a
    suite whose denominators held stays byte for byte what it was.

    Open, unlike the calibration section when its bands held: this exists only
    when something is wrong with a comparison, so there is no quiet state of it
    worth folding away.
    """
    rows = [
        _row(d, locale, reasons=reasons)
        for d in comparison.deltas
        if d.incomparable and not d.instrument
    ]
    if not rows:
        return ""
    title = escape(phrase(locale, "section.incomparable"))
    table = _table(
        ("column.case", "column.check", "column.detail", "column.reason"),
        rows,
        locale,
    )
    return f"<details open><summary>{title} ({len(rows)})</summary>{table}</details>"


def _incomparable_block(
    comparison: Comparison, locale: Locale, *, reasons: bool
) -> str:
    """`_incomparable_section` with its own line break, or nothing — the rule
    `_calibration_block` follows, for the reason it follows it."""
    section = _incomparable_section(comparison, locale, reasons=reasons)
    return f"{section}\n" if section else ""


def _canary_side(verdict: Verdict, locale: Locale) -> str:
    """The score, or that the check did not apply: a canary whose check did not
    apply in the reference and fails here has moved, and from no number.
    (ADR 0092 §7)"""
    score = verdict.score.score
    if score is None:
        return phrase(locale, f"rubric.status.{verdict.status}")
    return fmt_score(score)


def _canary_fact(comparison: Comparison, locale: Locale) -> str:
    """The clause a moved canary earns, or nothing at all.

    Silent when no canary moved — and silent when a suite declares none, which
    is the same silence for the same reason as the artifact clause: a sentence
    reassuring about a watch nobody set is one the reader learns to skip.

    The first moved canary is named with its numbers, because a name and a pair
    of scores is what a reader acts on; where several moved the count leads and
    one is still named, so the sentence stays a sentence.
    """
    moved = comparison.moved_canaries
    if not moved:
        return ""
    first = moved[0]
    assert first.current is not None and first.baseline is not None
    interval = _noise_interval(first, locale)
    canary_key = (
        "fact.canary.beyond.mean"
        if first.noise_width is not None
        else "fact.canary.beyond"
    )
    beyond = phrase(locale, canary_key, interval=interval) if interval else ""
    where = first.case_id or first.assertion
    key = "fact.canary.one" if len(moved) == 1 else "fact.canary.many"
    return phrase(
        locale,
        key,
        count=len(moved),
        case=where,
        before=_canary_side(first.baseline, locale),
        after=_canary_side(first.current, locale),
        beyond=beyond,
        # And what it means for the numbers around it: it exits 1, and it is
        # the measure that is in question, not the system that got worse.
    ) + phrase(locale, "fact.canary.unreliable")


def echoed_model(deltas: Sequence[ConfigDelta]) -> str | None:
    """The sent id, where the run being compared recorded it as what answered.

    Read off the current side of the comparison — the run, not the reference —
    and only where the answering model is in clear. A withheld one never reaches
    here as a value (`config_deltas` reduced it first), so the equality is never
    computed over something a boundary kept back: behind a named endpoint the
    headline says *withheld*, and *echoed* would disclose it. Literal string
    equality, and nothing normalised. (ADR 0020 §3, row 7)
    """
    by_field = {delta.field: delta for delta in deltas}
    answered = by_field.get("resolved_model")
    model = by_field.get("model")
    if answered is None or model is None or answered.withheld:
        return None
    if answered.after is None or model.after is None:
        return None
    return str(model.after) if str(answered.after) == str(model.after) else None


def _config_fact(deltas: Sequence[ConfigDelta], locale: Locale, *, key: str) -> str:
    """The headline clause about one configuration, or nothing to say.

    Nothing at all when neither side recorded one — a plain-function target, or
    two runs that predate ADR 0005. `unknown` is not a change and never renders
    as one: a run compared against a baseline that predates the record says so,
    which is a different sentence from "it moved" and from "it did not".

    **Nor is a withheld field an unchanged one.** A perimeter field is withheld
    inside the comparison, so every declared field can match while what is
    behind it changed: the answering model at a named endpoint, the endpoint
    itself, a fingerprint. "The same configuration" there was a withheld field
    read as confirmation; the sentence says what is known and what is not, and
    reveals nothing about the withheld values in doing so.

    **It counts the withheld fields and does not name them**, and that is what
    makes it true on a projected document as well as in clear. It used to say
    "the answering model is withheld", chosen by finding a withheld field in
    `OBSERVED_FIELDS`. Projected, the key is a token, the lookup missed, and a
    model that changed behind a named endpoint read as "the same
    configuration" (#275). In clear the same lookup was wrong twice: a moved
    `base_url` is not in the set, so "the same configuration" was said over it,
    and a withheld `fingerprint` is, so "the answering model is withheld" was
    said with the answering model in clear beside it. **The price** is in clear
    at a named endpoint: a count where the answering model used to be named.
    """
    if not deltas:
        return ""
    changes = config_changes(deltas, locale)
    if changes:
        return phrase(locale, f"fact.{key}.changed", changes=changes)
    if all(delta.outcome == "unknown" for delta in deltas):
        return phrase(locale, f"fact.{key}.unknown")
    withheld = sum(1 for delta in deltas if delta.withheld)
    if key == "target_config" and withheld == 1:
        return phrase(locale, f"fact.{key}.withheld.one")
    if key == "target_config" and withheld:
        return phrase(locale, f"fact.{key}.withheld.many", count=withheld)
    return phrase(locale, f"fact.{key}.unchanged")


def check_line(delta: AssertionDelta, *, locale: Locale, coincides: str = "") -> str:
    """What happened to one check, in one sentence, for a reader.

    Public rather than new: this is the sentence that already filled the
    report's "what happened" column and `compare`'s summary lines, given a name
    so that a third front end can ask for it instead of composing its own. The
    release it became public in is recorded once, in `test_plugin_floors.py`'s
    `INTRODUCED`, which is where a floor is computed from — a second copy here
    would be a version claim nothing gates.

    `pytest-digline` prints it on a failing row (ADR 0013 §6), and the
    alternative — a plugin building the sentence out of
    `delta.current.score`, `delta.threshold` and the interval — would be a
    fourth prose rendering of one comparison with nothing binding it to the
    other three.

    `locale` is keyword-only and mandatory, like every entry point of this
    package: a document string has a recipient who did not choose English.

    Compose the explanation from the structured facts.

    `coincides` is the sentence ADR 0005 exists for: where a drop and a
    configuration change land in the same comparison, the report says so beside
    the drop — *"this drop coincides with temperature 0.3 → 0.7"* — instead of
    leaving a reviewer to blame the prompt for something the temperature did.
    "Coincides" is the strongest word the data supports: two facts in one
    comparison are not a cause, and claiming one would be a finding nobody
    established.

    `AssertionDelta.reason` is deliberately not echoed: it is English text
    generated by `compare()` for a developer, and reprinting it inside an
    Italian report would leak the engine's language into the document. Only the
    judge's own `reason` is quoted verbatim, because that is content rather than
    interface.
    """
    text = _detail_text(delta, locale)
    if coincides and _pointed_down(delta):
        text += phrase(locale, "config.coincides", changes=coincides)
    # Beside whatever the row says, because it qualifies the comparison rather
    # than the movement: the check is the same and what it was held to is not.
    # (ADR 0069 §2)
    if delta.expectation_changed:
        text += phrase(locale, "detail.expectation_changed")
    # Last, after the coincidence: it qualifies the number the whole sentence
    # is about, where the coincidence qualifies only the drop. This run's side,
    # because that is the figure the sentence ends on.
    if delta.scope == "run" and delta.current is not None:
        # `delta.counted`, not `denominator(delta.current)`: the row already
        # carries the number checked against the run it came from, and a delta
        # holds no run of its own to check it against. This was the one of the
        # three surfaces that could not. (F-4, the second 0.17.0 delta-pass)
        counted = denominator_sentence(delta.counted, locale=locale, whole=False)
        if counted:
            text += f" {counted}"
    return text


def _detail_text(delta: AssertionDelta, locale: Locale) -> str:
    now, before = delta.current, delta.baseline
    errored_now = now is not None and now.status == "error"
    if delta.outcome == "new":
        # A case added to the suite that fails to run on its first day is `new`
        # by rule 1 of `compare()`, which classifies an absent counterpart
        # before rule 2 can call it `errored`. Saying only "new" would hide the
        # part that needs fixing.
        if now is not None and now.status == "not_applicable":
            return phrase(locale, "detail.new.not_applicable")
        return phrase(locale, "detail.new.errored" if errored_now else "detail.new")
    if delta.outcome == "missing":
        return phrase(locale, "detail.missing")
    if delta.outcome == "errored":
        return phrase(locale, "detail.errored") + _three_way(now, locale)

    assert now is not None and before is not None
    if _unapplied(delta):
        return _unapplied_text(delta, now, before, locale)
    assert now.score.score is not None and before.score.score is not None
    was, is_now = fmt_score(before.score.score), fmt_score(now.score.score)

    # Before every branch below, because every one of them describes a movement
    # and there is no movement here: the two scores were computed over different
    # numbers of cases. It states both numbers and no verb — "rose", "dropped"
    # and "moved within" are all claims this comparison cannot support. The
    # numbers themselves are already in the document, under every aggregate,
    # which is what makes printing them here a second reading of one fact rather
    # than a disclosure. (ADR 0012 §3; the delta-pass over 0.15.1)
    # Compared on the cases both runs judged: the figure that decided the
    # outcome, then both whole runs, then what moved the count. (ADR 0078 §5)
    # A flip from `pass` to `fail` is said as a flip, below.
    flipped_down = before.status == "pass" and now.status == "fail"
    if delta.common is not None and not flipped_down:
        return common_text(delta, locale) + causes_text(delta.causes, locale)

    if delta.denominator_moved:
        return (
            phrase(
                locale,
                "detail.incomparable",
                before=was,
                now=is_now,
                considered=counted_cases(now),
                reference_considered=counted_cases(before),
            )
            + (
                causes_text(delta.causes, locale)
                if delta.causes is not None
                else errored_clause(now, before, locale)
            )
            + uncounted_text(delta.uncounted, locale)
        )

    if now.status != before.status:
        key = (
            "detail.flipped.worse"
            if before.status == "pass"
            else "detail.flipped.better"
        )
        text = phrase(locale, key, before=was, now=is_now)
        if now.threshold != before.threshold:
            # "Rather than of behaviour" is true only where the score held, read
            # by the rule `compare()` reads a movement with: within the check's
            # tolerance. Beyond it, the rule and the behaviour both changed, and
            # the sentence says both. (#642)
            held = within(
                abs(now.score.score - before.score.score),
                tolerance_or_zero(now.tolerance),
            )
            text += phrase(
                locale,
                "detail.threshold_moved"
                if held
                else "detail.threshold_moved.score_moved",
                before_threshold=fmt_score(before.threshold),
                now_threshold=fmt_score(now.threshold),
            )
        # A flip from `pass` to `fail` over a moved count keeps its rule, and
        # says the figure on the cases both runs judged beside it. (ADR 0078
        # §4)
        if delta.common is not None:
            text += " " + common_text(delta, locale)
        return text + causes_text(delta.causes, locale)

    # The measured floor, where there is one. Three sentences rather than a
    # clause appended to the existing three: "outside the range" changes what
    # the sentence claims, and a reader has to see it inside the statement rather
    # than trailing it. (ADR 0006 §10)
    noise = _noise_interval(delta, locale)
    # A floor from the mean is named as one, and printed with its inputs; the
    # range an aggregate carries keeps its own words. (ADR 0050)
    mean = ".mean" if delta.noise_width is not None else ""

    over_budget = _exceedances(now, locale)

    if delta.within_noise:
        return (
            phrase(
                locale,
                f"detail.within_noise{mean}",
                before=was,
                now=is_now,
                noise=noise,
            )
            + over_budget
        )
    if delta.outcome == "regressed":
        key = f"detail.dropped.beyond_noise{mean}" if noise else "detail.dropped"
        return phrase(locale, key, before=was, now=is_now, noise=noise) + over_budget
    if delta.outcome == "improved":
        key = f"detail.rose.beyond_noise{mean}" if noise else "detail.rose"
        return phrase(locale, key, before=was, now=is_now, noise=noise) + over_budget
    return phrase(locale, "detail.unchanged", now=is_now) + over_budget


def _unapplied_text(
    delta: AssertionDelta, now: Verdict, before: Verdict, locale: Locale
) -> str:
    """A row whose check does not apply on at least one side: the table of ADR
    0092 §7, in words. No verb of movement in any of them."""
    if now.status == before.status:
        return phrase(locale, "detail.not_applicable.both")
    was = None if before.score.score is None else fmt_score(before.score.score)
    is_now = None if now.score.score is None else fmt_score(now.score.score)
    if delta.scope == "run":
        side = "run" if now.status == "not_applicable" else "reference"
        return phrase(
            locale, f"detail.not_compared.not_applicable.{side}", before=was, now=is_now
        ) + causes_text(delta.causes, locale)
    if now.status == "not_applicable":
        return phrase(locale, f"detail.stopped_applying.{before.status}", before=was)
    return phrase(locale, f"detail.started_applying.{now.status}", now=is_now)


def _three_way(verdict: Verdict | None, locale: Locale) -> str:
    """Why a check that could not be judged could not be judged, where the
    answer is that its samples went three ways.

    Silent on two directions, which is ordinary disagreement and is what
    `agreement` already reports. Three — some passed, some failed, and some
    could not be judged at all — is a different statement: the check did not
    merely wobble across its bar, the instrument answered in a vocabulary
    wider than the bar has sides. `spread`, being max minus min, prints the
    same figure for both. (ADR 0018 §8)
    """
    if verdict is None:
        return ""
    passed, failed, errored = directions(verdict)
    if not (passed and failed and errored):
        return ""
    return phrase(
        locale, "detail.three_way", passed=passed, failed=failed, errored=errored
    )


def _exceedances(verdict: Verdict, locale: Locale) -> str:
    """The per-call truth behind a budget that passed on the fold.

    A cap is declared **per call** and the fold judges the mean, so five calls
    averaging under a ceiling can hide three that went over it. Silent unless
    some did, and silent on an unsampled check, where there is one call and the
    score already is the per-call answer.

    The worst figure is recovered by inverting the score, which the clamp makes
    exact everywhere except within a storage step of the cap — so where the
    clamp chose the number, the sentence says *at the cap* instead of printing
    it. (ADR 0018 §8)
    """
    found = budget_exceedances(verdict)
    if found is None:
        return ""
    over, judged, worst, pinned = found
    # Narrowed rather than cast: `Score.metadata` is a bag of `object` written
    # by whoever measured it, and every other reader in this codebase checks
    # what it found instead of asserting it. `budget_exceedances` only answers
    # at all when one of these two is a positive number, so the fallback is
    # unreachable — and it is a value rather than a raise for that reason.
    declared = verdict.score.metadata
    cap = next(
        (
            float(value)
            for key_name in ("max_usd", "max_ms")
            if isinstance(value := declared.get(key_name), int | float)
            and not isinstance(value, bool)
        ),
        0.0,
    )
    key = "detail.exceedances.pinned" if pinned else "detail.exceedances"
    return phrase(
        locale,
        key,
        over=over,
        judged=judged,
        cap=fmt_score(cap),
        worst=fmt_score(worst),
    )


def on_the_line_count(run: Run) -> int:
    """How many of this run's checks measured a band covering their threshold.

    Cases and aggregates alike: an aggregate sits on the line the same way a
    per-case check does.

    Defined here rather than in the reading, and read by both: `Headline`
    carries the number the document prints and `_tallies` states the same one,
    so the two cannot drift into disagreeing about how firm a run was. The
    reading imports the report's arithmetic for the reason it imports
    `SECTIONS` — one definition, two renderings. (ADR 0018 §8)
    """
    return sum(
        1
        for verdict in (
            # A calibration case's threshold is read against an answer nobody
            # generated, so which side of it the draw landed on says nothing
            # about the system. Its gate is the band. (ADR 0024 §4.4)
            *(
                v
                for case in run.results
                if case.calibration is None and case.reviewed is None
                for v in case.verdicts
            ),
            *run.aggregate,
        )
        if on_the_line(verdict)
    )


# What a check's noise floor says about its own false alarms, in words: one
# rendering for the report, the page `digline view` serves, which is the
# report, and `explain`, so the numbers in `--json` and the sentence a person
# reads cannot drift apart. (ADR 0090)
def _per_hundred(rate: float) -> int:
    """A rate as a whole number of times in 100. In prose and never to three
    digits, so it is not read as a measured property of this run: the figure to
    six decimals is in `--json` and beside the floor's inputs. (ADR 0090 §6)"""
    return round(rate * 100)


def false_worse_sentence(reading: FalseWorse, *, locale: Locale) -> str:
    """The rate at which this check is reported worse when nothing changed,
    and the smallest drop it reports, with what neither says in the same
    sentences; or why nothing is said. (ADR 0090, decisions a to c; §3)"""
    if reading.absent is not None:
        return phrase(locale, f"false_worse.absent.{reading.absent}")
    assert reading.rate is not None and reading.smallest_drop is not None
    times = _per_hundred(reading.rate)
    bound = ".bound" if reading.bound else ""
    rare = ".rare" if times < 1 else ""
    text = phrase(locale, f"false_worse.rate{bound}{rare}", rate=times)
    if reading.replayed:
        text += phrase(locale, "false_worse.replayed")
    # The rate assumes a run as noisy as the reference, so both spreads are
    # said where it is. Which is noisier is the run's to say, not one check's.
    # (ADR 0090 §4, as amended 2026-12-17)
    if reading.reference_sd is not None and reading.run_sd is not None:
        text += phrase(
            locale,
            "false_worse.spreads",
            reference=fmt_score(reading.reference_sd),
            run=fmt_score(reading.run_sd),
        )
    text += phrase(locale, "false_worse.flips")
    text += phrase(
        locale,
        f"false_worse.drop.{reading.drop_from}",
        drop=fmt_score(reading.smallest_drop),
    )
    if reading.flips_at is not None:
        text += phrase(
            locale, "false_worse.drop.flips_at", gap=fmt_score(reading.flips_at)
        )
    return text


def _expected_count(count: float) -> str:
    """The expected count with one decimal, two below one: a count of 0.04
    read as 0.0 would say none is expected, which is not what was summed."""
    return f"{count:.1f}" if count >= 1 else f"{count:.2f}"


def expected_false_worse_sentence(
    expected: ExpectedFalseWorse, *, locale: Locale
) -> str:
    """How many of the checks with a noise floor a clean run is expected to
    report worse: the sum of their rates. Never the probability that one is,
    and no bound on it. Then whether the run was noisier than the reference,
    which the rates assume it was not: said where it was, and where it cannot
    be told, with why. Nothing where it was not detected, which is not a
    finding that the noise is the same. (ADR 0090, decision d; §4, as amended
    2026-12-17)"""
    noise = expected.noise
    varied = (
        phrase(
            locale,
            "false_worse.run.varied",
            run=noise.only_in_run,
            reference=noise.only_in_reference,
        )
        if noise.only_in_run or noise.only_in_reference
        else ""
    )
    if noise.unequal_samples:
        varied += phrase(
            locale, "false_worse.run.unequal_samples", checks=noise.unequal_samples
        )
    if expected.of == 0:
        return phrase(locale, "false_worse.run.none") + varied
    text = phrase(
        locale, "false_worse.run", count=_expected_count(expected.count), of=expected.of
    )
    if expected.bounded:
        text += phrase(locale, "false_worse.run.bounded", bounded=expected.bounded)
    if expected.replayed:
        text += phrase(locale, "false_worse.run.replayed")
    if noise.state == "noisier":
        text += phrase(locale, "false_worse.run.noisier", cases=noise.cases)
    elif noise.reason is not None:
        text += phrase(
            locale,
            f"false_worse.run.noise.{noise.reason}",
            cases=noise.cases,
            fewest=FEWEST_CASES,
        )
    return text + varied


def _noise_interval(delta: AssertionDelta, locale: Locale) -> str:
    """`0.850000–0.950000 across 5 samples`, or nothing at all.

    Nothing where the baseline recorded no interval — a run at `samples=1`, or a
    baseline promoted before ADR 0006. The report then says what it always said,
    rather than a sentence about a measurement nobody has: "the noise of this
    check is not known" is what silence means here, and inventing a phrase for
    it would put an absent fact on the page. (ADR 0006 §5)
    """
    if delta.noise_min is None or delta.noise_max is None:
        return ""
    if delta.noise_width is not None and delta.noise_sd is not None:
        # What it was computed from, beside it, or the floor is a number the
        # reader takes on trust. (ADR 0050, the fourth item)
        mean_se, movement_se = Noise(
            sd=delta.noise_sd, count=delta.noise_samples
        ).standard_errors()
        # The count asked for only where it differs from the judged one (#656).
        asked = delta.noise_asked
        return phrase(
            locale,
            "noise.mean"
            if asked is None or asked == delta.noise_samples
            else "noise.mean.asked",
            asked=asked,
            low=fmt_score(delta.noise_min),
            high=fmt_score(delta.noise_max),
            width=f"{delta.noise_width:g}",
            sd=fmt_score(delta.noise_sd),
            count=delta.noise_samples,
            values=", ".join(f"{value:g}" for value in delta.noise_judged),
            mean_se=fmt_score(mean_se),
            movement_se=fmt_score(movement_se),
        )
    return phrase(
        locale,
        "noise.interval",
        low=fmt_score(delta.noise_min),
        high=fmt_score(delta.noise_max),
        count=delta.noise_samples,
    )


#: What separates the three fields of a summary line. Not a tab: the columns
#: have wildly different widths and aligning them would make the short lines
#: unreadable to buy neatness for the long ones.
SUMMARY_SEPARATOR = " · "

#: Which outcomes a terminal summary reports, in reading order. The rest is
#: noise on a command line — it belongs in the document, where it can be folded.
SUMMARY_OUTCOMES: Sequence[Outcome] = ("regressed", "errored")


def _summarized(comparison: Comparison) -> Sequence[AssertionDelta]:
    """Regressions first, then what could not be compared, then what could not
    run, then what improved.

    The last group is *not* simply the `errored` outcome. A case added to the
    suite that fails on its first day is classified `new`, because rule 1 of
    `compare()` looks at presence before rule 2 looks at status — so selecting
    on the outcome alone would let the headline say "1 case could not be judged"
    while the list below it named nothing. The two must agree.

    The middle group is selected by the **flag and never by an outcome**, which
    is the whole of why it is a group: an incomparable delta keeps whichever
    direction its arithmetic pointed, and neither direction may be read as a
    finding. Before this it was invisible where the arithmetic pointed up — the
    terminal named regressions only — and wrong where it pointed down, where it
    was named as a drop. Second and not last, because a gate that was not
    compared is a stronger fact about a *comparison* than a case that did not
    run, and this list is read from the top. (the delta-pass over 0.15.1)
    """
    regressed = [
        d
        for d in comparison.deltas
        if d.outcome == "regressed" and not d.instrument and not d.incomparable
    ]
    # And an aggregate compared on the cases both runs judged and found
    # unchanged there: the figure is the reading its reader asked for, and a
    # line that left it out would say nothing of a count that moved. (ADR 0078
    # §5, *Consequences*)
    incomparable = [
        d
        for d in comparison.deltas
        if not d.instrument
        and (d.incomparable or (d.common is not None and d.outcome == "unchanged"))
    ]
    unjudged = [
        d
        for d in comparison.deltas
        if d.outcome != "regressed"
        and not d.incomparable
        and d.current is not None
        and d.current.status == "error"
    ]
    # Selected as the regressions are, by the same three conditions with the
    # other direction: a headline that counts "1 check improved" names it
    # below, as it names the one that got worse. Last, because the list is
    # read from the top and nothing here needs fixing. (P-1793)
    improved = [
        d
        for d in comparison.deltas
        if d.outcome == "improved" and not d.instrument and not d.incomparable
    ]
    return (*regressed, *incomparable, *unjudged, *improved)


def artifact_lines(comparison: Comparison, *, locale: Locale) -> Sequence[str]:
    """One compact line per changed file, for the terminal.

    `prompt.md · +3 −1 lines`. The tally, not the diff: a terminal summary that
    unrolled a prompt would bury the regressions it exists to point at, and the
    document is one command away.

    Nothing at all when an artifact was withheld — the count is in the headline
    sentence, and a path is payload.
    """
    if any(delta.withheld for delta in comparison.artifact_deltas):
        return ()
    lines: list[str] = []
    for delta in comparison.artifact_deltas:
        if delta.outcome in ("same", "unknown"):
            continue
        tally = diff_tally(diff_lines(delta))
        detail = (
            phrase(locale, "artifacts.tally", added=tally[0], removed=tally[1])
            if any(tally)
            else phrase(locale, f"artifacts.outcome.{delta.outcome}")
        )
        # A pinned file that moved says so on its own line. The terminal's
        # withheld case returns nothing at all two lines up, where the count is
        # the headline sentence's job — so this marker is only ever printed
        # beside a path the reader is already allowed to see.
        if delta.pinned and delta.outcome == "changed":
            detail += " · " + phrase(locale, "artifacts.pinned.marker")
        # And the two rows ADR 0051 names, which said nothing about a pin
        # before: a pinned path with no reference value, and a path the
        # reference pinned that this run does not. A rename of a pinned file is
        # one of each, and both lines now say so. (ADR 0051 §1, §2)
        elif delta.pinned and delta.outcome == "new":
            detail += " · " + phrase(locale, "artifacts.pinned.marker.unreferenced")
        elif delta.reference_pinned and not delta.pinned:
            detail += " · " + phrase(locale, "artifacts.pinned.marker.withdrawn")
        lines.append(f"{delta.path} · {detail}")
    return tuple(lines)


def module_lines(run: Run, *, locale: Locale) -> Sequence[str]:
    """One line per module the judged run found already loaded elsewhere, for
    the terminal, where the pin markers are.

    The names on the terminal and in the run document, the count in the page,
    whose rule is that a path is never named there. Nothing when the run
    records none, or records nothing. (ADR 0052, decision 2)
    """
    names = run.modules_unchecked or ()
    if not names:
        return ()
    marker = phrase(locale, "modules_unchecked.marker")
    return tuple(f"{name} · {marker}" for name in names)


def against_line(baseline: Run, *, locale: Locale) -> str:
    """The reference a comparison was made against, by the key a promotion has
    to name to replace it.

    Printed because nothing else on a comparison's surface carried it: the key
    appeared only in `list`, and a person asked to promote with
    `--replacing <key>` would have had to find it somewhere they were not
    looking. (ADR 0031 §2)

    It leads with the tenant, because this is the line under the verdict — the
    one a reader actually reads — and a comparison held in the wrong perimeter
    said nothing about it anywhere a terminal shows (friction 64). A comparison
    never crosses tenants (`compare()` raises), so the reference's tenant is the
    run's too.

    A comma and not ` · `: in `compare`'s output ` · ` is the separator of a
    per-check line (`case · check · detail`), and anything that finds those lines
    by it — three tests did — would read this one as a check.
    """
    return phrase(
        locale,
        "summary.against",
        tenant=repr(baseline.tenant),
        reference=key_of(baseline.created_at, baseline.config_hash),
    )


def summary_lines(
    comparison: Comparison,
    run: Run,
    baseline: Run,
    *,
    locale: Locale,
    limit: int | None = None,
) -> Sequence[str]:
    """One line per regression, per check not compared, per unjudged check
    and per improvement: what to fix, in order, then what got better.

    The third field is produced by the **same** `check_line()` that fills the
    report's "what happened" column, so a terminal and a document can never
    describe one delta in two ways. That is the same reason `Headline.sentence`
    exists: two renderings of one fact drift apart the moment they have two
    sources.

    `limit` truncates, and when it does the last line **says so**. A silent
    "first twenty" reads exactly like "all twenty", which is the difference
    between a developer who fixes three regressions and one who fixes two.

    `run` and `baseline` are taken for symmetry with `headline()` and
    `render_html()` — the three entry points of this module accept the same
    three arguments — and are not read: a summary line is composed entirely
    from the delta, so it says the same thing whether or not the run is
    redacted.
    """
    strings(locale)  # fail here rather than halfway down a list
    chosen = _summarized(comparison)
    shown = chosen if limit is None else chosen[:limit]
    # The same coincidence the document prints, from the same function: a
    # terminal that omitted it would send the developer looking at the prompt
    # while the report told the customer about the temperature.
    coincides = config_changes(comparison.config_changes, locale)
    lines = [
        SUMMARY_SEPARATOR.join(
            (
                # A run-level verdict belongs to no case, so it says so rather
                # than opening the line with an empty field.
                d.case_id if d.scope == "case" else phrase(locale, "scope.run"),
                d.assertion,
                check_line(d, locale=locale, coincides=coincides),
            )
        )
        for d in shown
    ]
    if len(shown) < len(chosen):
        lines.append(
            phrase(locale, "summary.truncated", shown=len(shown), total=len(chosen))
        )
    return tuple(lines)


def _withheld_reason(locale: Locale, error_kind: ErrorKind | None) -> str:
    """What stands where a reason was removed: that it is not included, and,
    on a case that errored at the target or the mapper, of what kind the error
    was. The kind is digline's own word and crosses where the sentence does
    not, so a reader of a redacted or served page still learns whether to look
    at an endpoint or at the code that calls it. (#425)"""
    unavailable = phrase(locale, "reason.unavailable")
    if error_kind is None:
        return unavailable
    return f"{unavailable} {phrase(locale, f'reason.error_kind.{error_kind}')}"


def _reason(
    delta: AssertionDelta,
    locale: Locale,
    *,
    available: bool,
    error_kind: ErrorKind | None = None,
) -> str:
    """The judge's own words, when this report is allowed to carry them."""
    if not available:
        errored = delta.current is not None and delta.current.status == "error"
        return _withheld_reason(locale, error_kind if errored else None)
    source = delta.current if delta.current is not None else delta.baseline
    return "" if source is None else source.reason


def _row(
    delta: AssertionDelta,
    locale: Locale,
    *,
    reasons: bool,
    coincides: str = "",
    error_kind: ErrorKind | None = None,
    after: str = "",
) -> str:
    """`after` follows `check_line`'s sentence in this document only: the
    sentence is shared with `compare`'s summary and `pytest-digline`, which
    stay as they are."""
    reason = _reason(delta, locale, available=reasons, error_kind=error_kind)
    detail = check_line(delta, locale=locale, coincides=coincides) + after
    return (
        "<tr>"
        f'<td><code class="case">{escape(delta.case_id)}</code></td>'
        f"<td><code>{escape(delta.assertion)}</code></td>"
        f"<td>{escape(detail)}</td>"
        f"<td>{escape(reason)}</td>"
        "</tr>"
    )


def _suspended_row(case: CaseResult, locale: Locale, *, reasons: bool) -> str:
    stated = case.suspended if reasons else phrase(locale, "reason.unavailable")
    return (
        "<tr>"
        f'<td><code class="case">{escape(case.case_id)}</code></td>'
        f"<td>{escape(stated or '')}</td>"
        "</tr>"
    )


def _table(head_keys: Sequence[str], rows: Sequence[str], locale: Locale) -> str:
    head = "".join(f"<th>{escape(phrase(locale, k))}</th>" for k in head_keys)
    return (
        f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )


def _section(
    section: Section,
    comparison: Comparison,
    run: Run,
    locale: Locale,
    *,
    reasons: bool,
    coincides: str = "",
    uncertain: Collection[tuple[str, str]] = (),
) -> str:
    """`uncertain` is the case and check of each uncertain verdict, read for
    the rows of *What got worse*, which say so and point to that section."""
    title = escape(phrase(locale, f"section.{section.key}"))
    empty = f'<p class="empty">{escape(phrase(locale, "section.empty"))}</p>'
    open_attr = " open" if section.open_by_default else ""

    if section.source == "suspended":
        # Read from the run, not from the comparison: a suspended case produces
        # no verdicts, so it produces no deltas, so the comparison cannot report
        # it at all — and a coverage gap nobody sees is the reason suspension
        # had to be declared in the first place.
        cases = [c for c in run.results if c.suspended is not None]
        body = (
            empty
            if not cases
            else _table(
                ("column.case", "column.reason"),
                [_suspended_row(c, locale, reasons=reasons) for c in cases],
                locale,
            )
        )
        count = len(cases)
    else:
        # A calibration delta is not a statement about the system, so it has no
        # place under what got worse or better; its own section reads it against
        # its band. An unjudged one stays where unjudged checks are.
        # (ADR 0024 §4.4)
        #
        # An incomparable one is kept out of both for the reason it is kept out
        # of `counts`: it is filed by its arithmetic, and "What got better" is a
        # finding this comparison cannot make. It has a block of its own, above
        # the sections, and this is the line that stopped the document from
        # reporting a gate as improved on a score that never moved.
        # (the delta-pass over 0.15.1)
        rows = _rows(section, comparison)
        # Read from the run, which is where a case says of what kind it errored:
        # a delta carries verdicts and not the case they sat on. (#425)
        kinds: dict[str, ErrorKind | None] = {
            c.case_id: c.error_kind for c in run.results
        }
        body = (
            empty
            if not rows
            else _table(
                ("column.case", "column.check", "column.detail", "column.reason"),
                [
                    _row(
                        d,
                        locale,
                        reasons=reasons,
                        coincides=coincides,
                        error_kind=kinds.get(d.case_id) if d.scope == "case" else None,
                        after=(
                            _worse_after(d, locale, uncertain=uncertain)
                            if section.key == "regressions"
                            else ""
                        ),
                    )
                    for d in rows
                ],
                locale,
            )
        )
        count = len(rows)

    return f"<details{open_attr}><summary>{title} ({count})</summary>{body}</details>"


def _rows(section: Section, comparison: Comparison) -> list[AssertionDelta]:
    """The deltas a section of outcomes lists, in the comparison's order. One
    filter, read by the section and by what refers to its rows."""
    wanted = frozenset(section.outcomes)
    # A calibration delta is not a statement about the system, so it has no
    # place under what got worse or better; its own section reads it against
    # its band. An unjudged one stays where unjudged checks are.
    # (ADR 0024 §4.4)
    #
    # An incomparable one is kept out of both for the reason it is kept out
    # of `counts`: it is filed by its arithmetic, and "What got better" is a
    # finding this comparison cannot make. It has a block of its own, above
    # the sections, and this is the line that stopped the document from
    # reporting a gate as improved on a score that never moved.
    # (the delta-pass over 0.15.1)
    return [
        d
        for d in comparison.deltas
        if d.outcome in wanted
        and not d.incomparable
        and (not d.instrument or _errored_now(d))
    ]


def _worse_checks(comparison: Comparison) -> frozenset[tuple[str, str]]:
    """The case and check of each row of *What got worse* that is about one
    case: what an uncertain verdict is matched against."""
    regressions = next(s for s in SECTIONS if s.key == "regressions")
    return frozenset(
        (d.case_id, d.assertion)
        for d in _rows(regressions, comparison)
        if d.scope == "case"
    )


def _worse_after(
    delta: AssertionDelta,
    locale: Locale,
    *,
    uncertain: Collection[tuple[str, str]],
) -> str:
    """After the sentence of a row of *What got worse*: whether the check
    passes or fails now, read from the verdict the run recorded and never
    computed here, and, where its verdict is also uncertain, a pointer to
    that section."""
    said = ""
    now = delta.current
    if now is not None and now.status in ("pass", "fail"):
        said += phrase(locale, f"detail.now.{now.status}")
    if delta.scope == "case" and (delta.case_id, delta.assertion) in uncertain:
        said += phrase(
            locale,
            "detail.also_uncertain",
            section=phrase(locale, "section.uncertain"),
        )
    return said


def _errored_now(delta: AssertionDelta) -> bool:
    return delta.current is not None and delta.current.status == "error"


def _aggregates(
    run: Run, locale: Locale, *, reasons: bool, worse: bool, comparative: bool = True
) -> str:
    """The run-level verdicts, above the cases.

    They come first because they are what gates a release: four runs of one
    unchanged prompt agreed with the human mark on 14, 14, 15, 15 of 21 cases
    while individual cases moved by three votes. The aggregate is the answer,
    the cases are the diagnosis.

    The exclusions are printed **beside** every figure, never under it.
    `suspended_excluded` is the one number in this product that improves by
    doing less work — setting aside a failing case raises the ratio without
    anyone lying — so it travels with the ratio wherever the ratio goes.
    """
    if not run.aggregate:
        return ""

    rows: list[str] = []
    # Read once off the run, and handed to every figure that claims a share of
    # it: this cell is where "All 20 cases counted." was printed over a run
    # holding five that nobody judged. (F-4, the second 0.17.0 delta-pass)
    cases = case_count(run)
    for verdict in run.aggregate:
        score = verdict.score.score
        result = unscored_text(verdict, locale) if score is None else fmt_score(score)
        # A sentence, not three counts: the old cell printed "0 suspended · 0
        # not judged" on every clean figure and still left the canary and the
        # calibration case out of the sum. A verdict with no recorded matrix
        # gets the dash, not a zero nobody measured — and neither does one whose
        # matrix the run disproves.
        counted = (
            denominator_sentence(
                checked_denominator(verdict, cases), locale=locale, whole=True
            )
            or ABSENT
        )
        why = verdict.reason if reasons else phrase(locale, "reason.unavailable")
        rows.append(
            "<tr>"
            f"<td><code>{escape(verdict.score.name)}</code></td>"
            f"<td><b>{escape(result)}</b> / {fmt_score(verdict.threshold)}</td>"
            f"<td>{escape(counted)}</td>"
            f"<td>{escape(why)}</td>"
            "</tr>"
        )

    table = _table(
        ("column.measure", "column.result", "column.detail", "column.reason"),
        rows,
        locale,
    )
    # A failing measure beside an answer of "no" is a combination this document
    # can now show often — a group can be under its threshold in this run and
    # have been under it in the reference, which is `unchanged` and gates
    # nothing. Left unexplained it reads as a defect in the report, so it is
    # said in words, here, under the figures that raise the question rather
    # than in a note somebody has to go and find. (ADR 0010 §10)
    #
    # `comparative` is what turns it off. Without a reference there is no
    # "not worse" to contrast a failing measure with, so the sentence would be
    # a comparison claim in a document that makes none — and a failing figure
    # in a single-run document raises no question to answer: it says the run
    # is under the bar, which is all it says.
    note = ""
    if comparative and not worse and any(v.status == "fail" for v in run.aggregate):
        told = escape(phrase(locale, "aggregates.failing_not_worse"))
        note = f'<p class="note">{told}</p>'
    title = escape(phrase(locale, "aggregates.title"))
    return f'<section class="aggregates"><h2>{title}</h2>{table}{note}</section>'


def _cost(run: Run, locale: Locale) -> str:
    """What the run spent, the target's line and the judge's, in USD, or
    *unknown* where the run does not know it.

    In the header, beside the code version, because what a run cost is read
    before deciding what to do with it, and the report said nothing of it: the
    bill was printed by `run` on a terminal and nowhere a person reading the
    document would meet it. A line is *unknown* where the run recorded no bill,
    or where not every call on it was priced: a partial sum would read as the
    cost, and it is less. (ADR 0025 §2)
    """
    usage = run.usage

    def line(totals: CallTotals | None) -> str:
        # No call on the line and no word on whether every call was seen: a
        # side digline cannot read, a judge or target written as a function.
        # Said, where "unknown" left a newcomer guessing. (`usage_lines`, #569)
        if totals is not None and not totals.calls and totals.every_call_seen is None:
            return phrase(locale, "header.cost.unrecorded")
        if totals is None or totals.every_cost_known is not True:
            return phrase(locale, "header.cost.unknown")
        # At the bill's precision, six places, with the trailing zeros
        # dropped: `0.01 USD`, not `0.010000 USD`. A decimal point and never a
        # comma, in every locale, as every figure in the report.
        usd = f"{totals.spent_usd:.6f}".rstrip("0").rstrip(".")
        # Calls were made and are on no line: a call that raised, or a
        # resumed run's judge calls of the legs before the resume, which the
        # journal does not record. The figure is a lower bound, and said so,
        # where it read as the whole. (#1208)
        if totals.every_call_seen is False:
            return phrase(locale, "header.cost.at_least", usd=usd)
        # Calls on the line and no word on whether they were all of them: a
        # resumed run whose reused cases show no judge answering, where the
        # earlier legs' judge calls are not known to be none. Not the whole
        # either, so a lower bound too, with the reason that is its own.
        if totals.every_call_seen is None:
            return phrase(locale, "header.cost.at_least_unrecorded", usd=usd)
        return phrase(locale, "header.cost.usd", usd=usd)

    return phrase(
        locale,
        "header.cost.value",
        target=line(None if usage is None else usage.target),
        judge=line(None if usage is None else usage.judge),
    )


def _meta(comparison: Comparison, run: Run, baseline: Run, locale: Locale) -> str:
    """The header declares which two environments are being held against each
    other: comparing staging with a production reference is legitimate, and a
    reader must be able to see that is what they are looking at."""
    pairs = [
        ("header.tenant", comparison.tenant),
        ("header.suite", comparison.suite),
        ("header.environment", f"{comparison.environment} — {run.created_at}"),
        (
            "header.baseline_environment",
            f"{comparison.baseline_environment} — {baseline.created_at}",
        ),
    ]
    if run.git_commit is not None:
        commit = run.git_commit
        # A run produced from a dirty tree cannot be reproduced from the
        # repository, and a reader deciding whether to act on it deserves to
        # know that before the numbers, not after.
        if commit.endswith(DIRTY_SUFFIX):
            commit += phrase(locale, "header.dirty")
        pairs.append(("header.commit", commit))
    pairs.append(("header.cost", _cost(run, locale)))
    if baseline.promoted_at:
        # Beside the reference's own line, because it is a fact about *that*
        # document: when somebody read the run and signed it off, which is not
        # when it was measured. Absent where it was not recorded — a baseline
        # promoted before the field existed says nothing rather than guessing.
        pairs.append(("header.promoted", baseline.promoted_at))
    # Always, unlike the signature above: the key is derived from two fields
    # every document carries, so there is no reference without one. It is what
    # `promote --replacing` has to name. (ADR 0031 §2)
    pairs.append(
        ("header.baseline_key", key_of(baseline.created_at, baseline.config_hash))
    )
    if run.rejudged_from is not None:
        pairs.append(("header.rejudged", replayed_run(run, locale)))
    if run.redacted or baseline.redacted:
        pairs.append(("header.redacted", phrase(locale, "header.redacted.value")))
    # Read beside `redacted`, never folded into it: a projected document is
    # redacted too, and "redacted data" does not say that its names are
    # strings standing for names kept elsewhere. (#313)
    if run.projected or baseline.projected:
        pairs.append(("header.projected", phrase(locale, "header.projected.value")))
    return "".join(
        f"<dt>{escape(phrase(locale, key))}</dt><dd>{escape(value)}</dd>"
        for key, value in pairs
    )


def _artifacts(comparison: Comparison, locale: Locale) -> str:
    """What changed in the files under test, before what it did to the scores.

    Above the deltas because it is the cause and they are the effect: a reader
    who sees the prompt changed reads the regressions differently, and finding
    that out afterwards is finding it out too late. A suite that declares no
    artifact renders nothing at all — an empty section would be a question the
    reader did not ask.

    The diff is not rendered here, only what moved and the texts themselves. A
    line-level diff belongs where there is room for it; the document's job is to
    say that the thing under test is not the thing that was approved.
    """
    if not comparison.artifact_deltas:
        return ""
    changed = [
        d for d in comparison.artifact_deltas if d.outcome not in ("same", "unknown")
    ]
    unknown = [d for d in comparison.artifact_deltas if d.outcome == "unknown"]
    if unknown and not changed:
        note = phrase(locale, "artifacts.withheld")
    elif not changed:
        note = phrase(locale, "artifacts.unchanged")
    elif len(changed) == 1:
        note = phrase(locale, "artifacts.changed.one")
    else:
        note = phrase(locale, "artifacts.changed.many", count=len(changed))

    # The pin clauses, added to the note in both branches below. A path is
    # deliberately never named here: the withheld branch drops the whole table
    # because a list of paths describes a customer, and a clause that named one
    # would put back exactly what that branch removes. Counts only, and read
    # off the comparison like the three below, never filtered again here: the
    # page and the gate are one fact. (#483)
    drifted = comparison.pinned_changed_count
    if drifted:
        note += " " + phrase(
            locale,
            f"artifacts.pinned.{'one' if drifted == 1 else 'many'}",
            count=drifted,
        )
    unchecked = comparison.pinned_unchecked_count
    if unchecked:
        note += " " + phrase(
            locale,
            f"artifacts.pinned.unchecked.{'one' if unchecked == 1 else 'many'}",
            count=unchecked,
        )
    # The three of ADR 0051, in the order the headline gives them and by the
    # same rule: counts, never a path. §8 named the document beside the sentence
    # and the wire, and these are the same kind of fact.
    unreferenced = comparison.pinned_unreferenced_count
    if unreferenced:
        note += " " + phrase(
            locale,
            f"artifacts.pinned.unreferenced.{'one' if unreferenced == 1 else 'many'}",
            count=unreferenced,
        )
    withdrawn = comparison.pinned_withdrawn_count
    if withdrawn:
        note += " " + phrase(
            locale,
            f"artifacts.pinned.withdrawn.{'one' if withdrawn == 1 else 'many'}",
            count=withdrawn,
        )
    if comparison.pinned_lost:
        note += " " + phrase(locale, "artifacts.pinned.lost")

    rows = "".join(
        "<tr>"
        f"<td><code>{escape(delta.path)}</code></td>"
        f"<td>{escape(_artifact_detail(delta, locale))}</td>"
        "</tr>"
        for delta in (*changed, *unknown)
    )
    table = (
        "<table><thead><tr>"
        f"<th>{escape(phrase(locale, 'artifacts.column.file'))}</th>"
        f"<th>{escape(phrase(locale, 'artifacts.column.what'))}</th>"
        "</tr></thead>"
        f"<tbody>{rows}</tbody></table>\n"
        if rows
        else ""
    )
    # Withheld: the count and nothing else. Not the diff, not the digest, and
    # not the table either — a path is `prompts/acme-underwriting-rules.md`
    # often enough that a list of them is a description of the customer. The
    # sentence above is a measurement; everything below it is payload.
    if any(delta.withheld for delta in comparison.artifact_deltas):
        return (
            '<section class="artifacts">\n'
            f"<h2>{escape(phrase(locale, 'artifacts.title'))}</h2>\n"
            f"<p>{escape(note)}</p>\n"
            "</section>"
        )

    # The diffs come after the table and before the score deltas: what changed,
    # then how, then what it did.
    diffs = "".join(_diff_html(delta, locale) for delta in changed)
    return (
        '<section class="artifacts">\n'
        f"<h2>{escape(phrase(locale, 'artifacts.title'))}</h2>\n"
        f"<p>{escape(note)}</p>\n"
        f"{table}"
        f"{diffs}"
        "</section>"
    )


def _config_table(
    deltas: Sequence[ConfigDelta], locale: Locale, *, key: str, note: str
) -> str:
    """One side's configuration, this run beside the reference.

    Every recorded parameter, not only the ones that moved: a reader in world 3
    wants to know what answered, and a table that showed only the differences
    would answer a question they did not ask while leaving the one they did.

    A withheld value says so in both columns. The parameter *names* are not
    payload — `temperature` describes nobody — so unlike a withheld artifact,
    whose very path can name a customer, the row survives with its value gone.
    """
    if not deltas:
        return ""
    rows = "".join(_config_row(delta, locale) for delta in deltas)
    heads = "".join(
        f"<th>{escape(phrase(locale, column))}</th>"
        for column in (
            "config.column.parameter",
            "config.column.value",
            "config.column.reference",
        )
    )
    return (
        f'<section class="config">\n'
        f"<h2>{escape(phrase(locale, key))}</h2>\n"
        f"<p>{escape(note)}</p>\n"
        f"<table><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table>\n"
        "</section>"
    )


def _config_row(delta: ConfigDelta, locale: Locale) -> str:
    now = _config_cell(delta.after, locale, withheld=delta.withheld)
    before = _config_cell(delta.before, locale, withheld=delta.withheld)
    return (
        "<tr>"
        f"<td><code>{escape(delta.field)}</code></td>"
        f"<td>{escape(now)}</td>"
        f"<td>{escape(before)}</td>"
        "</tr>"
    )


def _config_cell(value: ConfigValue, locale: Locale, *, withheld: bool) -> str:
    return phrase(locale, "config.value.withheld") if withheld else fmt_value(value)


def _config_note(deltas: Sequence[ConfigDelta], locale: Locale) -> str:
    changed = [d for d in deltas if d.outcome in ("changed", "new", "missing")]
    if changed:
        key = "config.changed.one" if len(changed) == 1 else "config.changed.many"
        return phrase(locale, key, count=len(changed))
    if all(delta.outcome == "unknown" for delta in deltas):
        return phrase(locale, "config.unknown")
    return phrase(locale, "config.unchanged")


def _configs(run: Run, comparison: Comparison, locale: Locale) -> str:
    """What answered and what judged, above the scores that came out of them.

    Beside the artifact diff and for its reason (ADR 0003 §5): what changed
    comes before what it did. The judge's table carries the stronger note, since
    a moved instrument makes every number below it less comparable rather than
    explaining it.
    """
    review = review_text(run.target_config.reviewed, locale)
    target = _config_table(
        comparison.target_config_deltas,
        locale,
        key="config.title",
        note=" ".join(
            part
            for part in (
                _config_note(comparison.target_config_deltas, locale),
                # This run's, as the table's first column is.
                _sentence(review) if review else "",
            )
            if part
        ),
    )
    judge_note = (
        phrase(locale, "config.judge.reduced")
        if comparison.comparability_reduced
        else _config_note(comparison.judge_config_deltas, locale)
    )
    judge = _config_table(
        comparison.judge_config_deltas,
        locale,
        key="config.judge.title",
        note=judge_note,
    )
    return "\n".join(
        part for part in (target, judge, _rules(comparison, locale)) if part
    )


def _rules(comparison: Comparison, locale: Locale) -> str:
    """The rules that moved, under what answered and what judged.

    **Only the ones that moved**, which is where this parts company with the
    configuration tables above it. Those print every recorded parameter, because
    a reader in world 3 wants to know what answered; a suite prints tens of
    checks and a table of every bar would bury the one that moved under the
    ninety that did not. What moved is the finding here; what is in force is in
    the run's own document.

    Nothing in it is ever withheld, so there is no withheld column and no
    `unknown` from redaction: a threshold and a tolerance survive `redact()`
    whole. The `unknown` that does appear is the agreement floor, which no
    document records at all. (ADR 0028 §1, §5)
    """
    deltas = sorted(comparison.suite_deltas, key=lambda d: (not d.loosened, d.rule))
    if not deltas:
        return ""
    rows = "".join(_rule_row(delta, locale) for delta in deltas)
    heads = "".join(
        f"<th>{escape(phrase(locale, column))}</th>"
        for column in (
            "rules.column.rule",
            "rules.column.moved",
            "rules.column.direction",
        )
    )
    return (
        f'<section class="config rules">\n'
        f"<h2>{escape(phrase(locale, 'rules.title'))}</h2>\n"
        f"<p>{escape(phrase(locale, 'rules.note'))}</p>\n"
        f"<table><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table>\n"
        "</section>"
    )


def _rule_row(delta: SuiteDelta, locale: Locale) -> str:
    """One rule: what it is, what moved, and which way.

    The direction gets a column of its own rather than a word inside the middle
    cell, so that a reader scanning the table sees the verbs in a line. An empty
    cell there is a row whose movement has no direction — `samples` on a
    run-level aggregate — and it is empty because no verb is true of it, not by
    oversight. (ADR 0028 §4, as amended 2026-10-15)

    An `unknown` row with a field is read before the field, as the terminal's
    line is: the rule cell carries the field, and the middle cell says it was
    not recorded rather than drawing an arrow to nothing. (#671)
    """
    if delta.outcome == "unknown" and delta.field:
        cell = _unknown_key("rules.cell.unknown", delta)
        return (
            "<tr>"
            f"<td><code>{escape(_with_field(delta))}</code></td>"
            f"<td>{escape(phrase(locale, cell))}</td>"
            "<td></td>"
            "</tr>"
        )
    moved = (
        phrase(
            locale,
            "rules.cell.moved",
            field=phrase(locale, f"rules.field.{delta.field}"),
            before=fmt_value(delta.before),
            after=fmt_value(delta.after),
        )
        if delta.field
        else phrase(
            locale,
            "rules.cell.unnameable"
            if delta.rule == AGREEMENT_FIELD
            else f"rules.cell.{delta.outcome}",
        )
    )
    direction = (
        phrase(locale, f"rules.direction.{delta.direction}") if delta.direction else ""
    )
    return (
        "<tr>"
        f"<td><code>{escape(delta.rule)}</code></td>"
        f"<td>{escape(moved)}</td>"
        f"<td>{escape(direction)}</td>"
        "</tr>"
    )


#: Above this many changed lines the diff opens closed. A prompt rewritten from
#: scratch is not read line by line in a report; a prompt with one clause moved
#: is exactly what the reader came for, and making them click for it is making
#: them miss it.
DIFF_OPEN_LIMIT = 30

#: Lines of context either side, `diff -U3` and every review tool since.
DIFF_CONTEXT = 3


def diff_lines(delta: ArtifactDelta) -> list[str]:
    """The unified diff of one artifact, or nothing to show.

    Empty whenever a side is missing — withheld, added or removed — because a
    diff against nothing is the whole file, and printing a whole withheld file
    is the one thing this must never do.
    """
    if delta.withheld or delta.before is None or delta.after is None:
        return []
    return list(
        difflib.unified_diff(
            delta.before.splitlines(),
            delta.after.splitlines(),
            fromfile=f"a/{delta.path}",
            tofile=f"b/{delta.path}",
            lineterm="",
            n=DIFF_CONTEXT,
        )
    )


def diff_tally(lines: Sequence[str]) -> tuple[int, int]:
    """Added and removed, not counting the `+++`/`---` file headers."""
    added = sum(1 for x in lines if x.startswith("+") and not x.startswith("+++"))
    removed = sum(1 for x in lines if x.startswith("-") and not x.startswith("---"))
    return added, removed


def _diff_html(delta: ArtifactDelta, locale: Locale) -> str:
    lines = diff_lines(delta)
    if not lines:
        return ""
    added, removed = diff_tally(lines)
    body = "".join(
        f'<span class="{_diff_class(line)}">{escape(line)}</span>\n' for line in lines
    )
    tally = phrase(locale, "artifacts.tally", added=added, removed=removed)
    opened = " open" if added + removed < DIFF_OPEN_LIMIT else ""
    return (
        f"<details{opened}><summary><code>{escape(delta.path)}</code> "
        f"{escape(tally)}</summary>\n"
        f'<pre class="diff">{body}</pre>\n'
        "</details>\n"
    )


def _diff_class(line: str) -> str:
    if line.startswith(("+++", "---", "@@")):
        return "d-meta"
    if line.startswith("+"):
        return "d-add"
    if line.startswith("-"):
        return "d-del"
    return "d-ctx"


def _artifact_detail(delta: ArtifactDelta, locale: Locale) -> str:
    detail = phrase(locale, f"artifacts.outcome.{delta.outcome}")
    if delta.withheld:
        return f"{detail} — {phrase(locale, 'artifacts.withheld')}"
    return detail


def render_html(
    comparison: Comparison,
    run: Run,
    baseline: Run,
    *,
    locale: Locale,
    declared: Declared | None,
    composites: Sequence[Composite] = (),
    rubrics: RubricComparison | None = None,
    stability: Stability | None = None,
    exit_code: int | None = None,
) -> str:
    """A self-contained HTML document, deterministic byte for byte.

    One inline stylesheet, no external asset, no script: collapsing uses
    `<details>`, which is markup rather than behaviour, so the report reads with
    JavaScript disabled and prints with every section open.

    Complete or redacted is not a parameter — it follows from `run.redacted` and
    `baseline.redacted`. When either side is redacted the document says so and
    states that the reasons are not included, rather than printing the marker.

    `locale` is mandatory and has no default: the language of a document with a
    recipient is not something to settle by omission.

    `composites` is the suite's `criteria`, resolved, for the agreement
    section: a run does not record it. `()` reads no composite. (ADR 0067 §5)

    `rubrics` is a re-judge read against the run it was made from, which the
    front end reads by `rejudged_from` and compares: `None` renders no such
    section. (ADR 0067 §1 (d))

    `stability` is the reviewed answers' stability read across the suite's
    other runs, which the front end reads from the store: `None` reads this
    run's samples alone. (ADR 0067 §3)

    `exit_code` is the code `digline compare` returns for this pair, which
    the front end computes with `digline.wire.exit_code`: this package cannot
    import that one, which imports it. Given, the page says it under its
    answer, with what decides it. `None`, the default, says neither, and the
    document is what it was.
    """
    head = headline(comparison, run, baseline, locale=locale, declared=declared)
    # *Did it get worse? No* beside a check that measures the judge and went
    # from pass to fail would deny what the sentence under it says. `worse`
    # stays the system's, as the key is. (P-1929)
    got_worse = head.worse or _judge_flips(comparison, run) > 0
    answer = phrase(locale, "answer.yes" if got_worse else "answer.no")
    # A canary that moved leaves the answer *No*: it says the model may have
    # changed, not that the system got worse (ADR 0016 §5). But the pair exits
    # 1, so the block is never the fine one: with neither modifier it makes
    # no claim, and the cause is said in it. (ADR 0012 §2, as amended
    # 2026-12-17)
    causes = causes_of_one(head)
    style = " worse" if got_worse else "" if causes else " fine"
    tally = "".join(
        f"<li>{escape(phrase(locale, f'tally.{outcome}'))} "
        f"<b>{head.counts[outcome]}</b></li>"
        for outcome in OUTCOME_ORDER
    )
    coincides = config_changes(comparison.config_changes, locale)
    unsure = frozenset((item.case_id, item.check) for item in uncertain_cases(run))
    worse = _worse_checks(comparison)
    sections = "".join(
        _section(
            s,
            comparison,
            run,
            locale,
            reasons=head.reasons_available,
            coincides=coincides,
            uncertain=unsure,
        )
        for s in SECTIONS
    )
    code = "" if exit_code is None else _exit_lines(exit_code, head, locale)
    dropped = any(d.outcome == "regressed" for d in comparison.moved_canaries)
    why = "".join(
        f"<p>{escape(line)}</p>\n"
        for line in _cause_lines(causes, locale, canary_dropped=dropped)
    )
    # The judge against a person has a count of its own, and only where
    # there is one: the tally beside it is the system's checks.
    disagreed = contradicted_answers(contradicted(run))
    judge_tally = (
        f"<p>{escape(phrase(locale, 'answer.tally.judge'))}</p>\n"
        f'<ul class="tally judge"><li>'
        f"{escape(phrase(locale, 'tally.contradicted'))} "
        f"<b>{disagreed}</b></li></ul>\n"
        if disagreed
        else ""
    )
    title = phrase(locale, "document.title", suite=comparison.suite)
    aggregates = _aggregates(
        run, locale, reasons=head.reasons_available, worse=head.worse
    )

    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{escape(locale)}">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(title)}</title>\n"
        f"<style>\n{SHEET}</style>\n"
        "</head>\n"
        "<body>\n"
        f"<h1>{escape(title)}</h1>\n"
        f'<dl class="meta">{_meta(comparison, run, baseline, locale)}</dl>\n'
        f'<section class="answer{style}">\n'
        f'<p class="verdict">{escape(phrase(locale, "answer.question"))} '
        f"{escape(answer)}</p>\n"
        f"{code}"
        f"{why}"
        f"<p>{escape(head.sentence)}</p>\n"
        f"<p>{escape(phrase(locale, 'answer.tally.system'))}</p>\n"
        f'<ul class="tally">{tally}</ul>\n'
        f"{judge_tally}"
        "</section>\n"
        f"{aggregates}\n"
        # Directly under the aggregates, because it is about them: the reader
        # has just been shown a score with its `counted / not judged` line, and
        # this says which of those scores may not be held against the reference
        # at all. Nothing when every denominator held. (the delta-pass over
        # 0.15.1)
        f"{_incomparable_block(comparison, locale, reasons=head.reasons_available)}"
        f"{_artifacts(comparison, locale)}\n"
        f"{_configs(run, comparison, locale)}\n"
        f"{sections}\n"
        f"{
            _calibration_block(
                run,
                locale,
                reasons=head.reasons_available,
                composites=composites,
                rubrics=rubrics,
                stability=stability,
            )
        }"
        f"{_uncertain_block(run, locale, worse=worse)}"
        f"{_unfailed_block(run, locale)}"
        # After the readings of this run, because it is a reading of the
        # checks against the reference: how often each says *worse* when
        # nothing changed. Nothing where no check was sampled. (ADR 0090)
        f"{_false_alarm_block(comparison, locale)}"
        f"{_timings_block(run, locale)}"
        f"{_case_time_block(run, locale)}"
        "</body>\n"
        "</html>\n"
    )


def _exit_lines(code: int, head: Headline, locale: Locale) -> str:
    """The exit code under the answer, and what decides it. Where checks got
    worse they are what decides it, and the line names their section; every
    other code is said by the sentence that follows, which is the one
    `compare` prints. Neither a check's pass or fail now nor an uncertain
    verdict decides it, and the line says so. A 1 that no check got worse
    for has its causes said under it, by `_cause_lines`."""
    worse = head.counts.get("regressed", 0) > 0 and code == 1
    decides = (
        phrase(
            locale,
            "answer.decides.worse",
            section=phrase(locale, "section.regressions"),
            uncertain=phrase(locale, "section.uncertain"),
        )
        if worse
        else phrase(
            locale,
            "answer.decides.other",
            uncertain=phrase(locale, "section.uncertain"),
        )
    )
    return (
        f'<p class="exit">{escape(phrase(locale, "answer.exit", code=code))}</p>\n'
        f"<p>{escape(decides)}</p>\n"
    )


def _cause_lines(
    causes: Sequence[CauseOfOne], locale: Locale, *, canary_dropped: bool
) -> list[str]:
    """What exits 1 beside or without a check that got worse, a sentence
    each, for the report's answer: a canary that moved, and a judge that
    contradicted a person. Said with or without the code, because the answer
    above may read *No*. (ADR 0012 §2, as amended 2026-12-17)

    `canary_dropped` is whether a canary's own check is among those that got
    worse: a canary is counted in the tally (ADR 0016 §2), so one whose score
    dropped makes the answer *Yes*, and the line says where that comes from."""
    lines: list[str] = []
    if "canary_moved" in causes:
        dropped = phrase(locale, "answer.cause.canary_dropped")
        lines.append(
            phrase(locale, "answer.cause.canary_moved")
            + (dropped if canary_dropped else "")
        )
    if "reviewed_passed_no" in causes or "reviewed_failed_yes" in causes:
        lines.append(phrase(locale, "answer.cause.contradicted"))
    return lines


# --------------------------------------------------------------------------- #
# The single-run document: what was measured, with nothing held against it
# --------------------------------------------------------------------------- #

#: Reading order for a run judged on its own. The comparison groups by what a
#: verdict *did* — regressed, improved — which is a question about two runs.
#: With one run the only thing a verdict can be grouped by is what it *is*, so
#: these are statuses. Worst first and the first three open, the same rule
#: `SECTIONS` follows, so a reader who knows one document can read the other.
RUN_SECTIONS: Sequence[tuple[str, bool, Status | None]] = (
    ("failed", True, "fail"),
    ("unjudged", True, "error"),
    ("suspended", True, None),
    # Closed, like what passed, and only in a document that has one.
    # (ADR 0092)
    ("not_applicable", False, "not_applicable"),
    ("passed", False, "pass"),
)


def _run_meta(run: Run, locale: Locale) -> str:
    """The header, without the row that names a reference.

    Absent rather than empty: a "Reference" line reading "—" would invite the
    reader to wonder which reference produced nothing, when the answer is that
    there is none.
    """
    pairs = [
        ("header.tenant", run.tenant),
        ("header.suite", run.suite),
        ("header.environment", f"{run.environment} — {run.created_at}"),
    ]
    if run.git_commit is not None:
        commit = run.git_commit
        if commit.endswith(DIRTY_SUFFIX):
            commit += phrase(locale, "header.dirty")
        pairs.append(("header.commit", commit))
    pairs.append(("header.cost", _cost(run, locale)))
    if run.rejudged_from is not None:
        pairs.append(("header.rejudged", replayed_run(run, locale)))
    if run.redacted:
        pairs.append(("header.redacted", phrase(locale, "header.redacted.value")))
    # As in `_meta`, for the same reason. (#313)
    if run.projected:
        pairs.append(("header.projected", phrase(locale, "header.projected.value")))
    return "".join(
        f"<dt>{escape(phrase(locale, key))}</dt><dd>{escape(value)}</dd>"
        for key, value in pairs
    )


def _run_answer(run: Run, locale: Locale, *, unpaired: Unpairable | None = None) -> str:
    """The slot the verdict occupies in a comparison, saying why there is none.

    `class="answer"` with no modifier, which is the whole of the styling
    decision: `worse` is red and `fine` is green, and either would be a claim.
    The neutral state is the absence of the claim, so it is the absence of the
    modifier — and it costs the stylesheet nothing, which keeps every existing
    report byte for byte what it was.

    The tally beside it counts the run's own facts. The comparison tally counts
    outcomes, and an outcome is a relation between two runs: printing it here
    with six zeroes would say "nothing regressed", which is exactly the thing
    this document must not say.
    """
    tally_of = run_tally(run)
    counted = (
        ("runtally.cases", tally_of.cases),
        ("runtally.checks", tally_of.checks),
        ("runtally.unjudged", tally_of.unjudged),
        ("runtally.suspended", tally_of.suspended),
        # Only where there is one, so a run with none reads as it always did.
        *(
            (("runtally.asked_nothing", tally_of.asked_nothing),)
            if tally_of.asked_nothing
            else ()
        ),
        *(
            (("runtally.not_applicable", tally_of.not_applicable),)
            if tally_of.not_applicable
            else ()
        ),
    )
    tally = "".join(
        f"<li>{escape(phrase(locale, key))} <b>{value}</b></li>"
        for key, value in counted
    )
    # The one verdict a run can carry with no reference, and it leads: it says
    # the numbers below are not measurements. Absent otherwise, so this block
    # is byte for byte what it was for every run whose calibration held or
    # that declares none. (ADR 0024 §4.5)
    lost = calibration_fact(scale_lost(run), locale)
    lost_line = f"<p>{escape(lost)}</p>\n" if lost else ""
    # Beside it, for its reason, and absent on a run whose judge agreed with
    # every person or that declares no reviewed answer. (ADR 0059 §1)
    against = reviewed_fact(contradicted(run), locale)
    lost_line += f"<p>{escape(against)}</p>\n" if against else ""
    # Above the calibration line, for the headline's reason. Absent on a run
    # that reconciles, which is every run the shipped driver produced before
    # it, so those documents are byte for byte what they were. (ADR 0027 §7)
    gaps = unreconciled_fact(unreconciled(run), locale)
    lost_line = (f"<p>{escape(gaps)}</p>\n" if gaps else "") + lost_line
    # The headline's clause, where the tally below would otherwise leave the
    # reader to divide "Could not be judged 7" by "Cases 50" themselves. Silent
    # on a run that judged every case, so that document is byte for byte what
    # it was.
    unjudged = (
        unjudged_sentence(
            tally_of.cases,
            tally_of.unjudged,
            tally_of.suspended,
            locale=locale,
            key="fact.unjudged",
        )
        if tally_of.unjudged
        else ""
    )
    unjudged_line = f"<p>{escape(unjudged)}</p>\n" if unjudged else ""
    # Before it, as in the headline: it says why. Absent on a run that refused
    # nothing, so that document is byte for byte what it was. (ADR 0027 §6,
    # amended 2026-09-28)
    refused = misnamed_fact(misnamed(run), locale)
    unjudged_line = (f"<p>{escape(refused)}</p>\n" if refused else "") + unjudged_line
    # A partial measurement is read alone because it is partial, whether or
    # not a reference stands: "no reference" beside a promoted baseline gave
    # the wrong reason, and so the wrong next step.
    # A round on the reviewed answers is read alone whether or not a reference
    # stands, and a run of the other kind where one does. (ADR 0089 §4)
    which = (
        "partialalone"
        if run.partial is not None
        else "roundalone"
        if run.rejudged_only is not None
        else "kindalone"
        if unpaired is not None
        else "noreference"
    )
    # Above every other line: it says what the numbers are a measurement of.
    # Absent on a run that asked the system.
    given = given_before_fact(run, locale)
    lost_line = (f"<p>{escape(given)}</p>\n" if given else "") + lost_line
    return (
        '<section class="answer">\n'
        f'<p class="verdict">{escape(phrase(locale, f"{which}.title"))}</p>\n'
        f"{lost_line}"
        f"<p>{escape(phrase(locale, f'{which}.sentence'))}</p>\n"
        f"{unjudged_line}"
        f'<ul class="tally">{tally}</ul>\n'
        "</section>"
    )


def _run_artifacts(run: Run, locale: Locale) -> str:
    """The files that were under test, by path and fingerprint.

    No diff and no outcome column: both are statements about a second version
    that does not exist here. What is left is what ADR 0003 says a run records
    — which files were the thing under test, and what they were.

    The text follows the same rule it does everywhere: present when the run
    carries it, absent when the suite withheld it. Nothing is decided here; the
    run already had the decision applied to it.
    """
    if not run.artifacts:
        return ""
    rows: list[str] = []
    bodies: list[str] = []
    for path, artifact in sorted(run.artifacts.items()):
        mark = (
            phrase(locale, "artifacts.withheld")
            if artifact.withheld
            else artifact.sha[:12]
        )
        rows.append(
            "<tr>"
            f"<td><code>{escape(path)}</code></td>"
            f"<td><code>{escape(mark)}</code></td>"
            "</tr>"
        )
        if artifact.text is not None:
            bodies.append(
                f"<details><summary>{escape(path)}</summary>"
                f"<pre>{escape(artifact.text)}</pre></details>"
            )
    table = _table(
        ("artifacts.column.file", "artifacts.column.fingerprint"), rows, locale
    )
    title = escape(phrase(locale, "artifacts.title"))
    return (
        f'<section class="artifacts"><h2>{title}</h2>{table}{"".join(bodies)}</section>'
    )


def source_said(key: str, suite: str | None, locale: Locale) -> str:
    """The run a re-judge's answers came from: its key, and the suite it is of
    where that is another's. (ADR 0083 §5)"""
    if suite is None:
        return key
    return phrase(locale, "rejudged.source", run=key, suite=suite)


def replayed_run(run: Run, locale: Locale) -> str:
    """`source_said` of a run, `""` where it measured."""
    other = run.rejudged_from_suite
    return source_said(
        run.rejudged_from or "", None if other is None else other.suite, locale
    )


def identity_fact(source: SourceSuite, locale: Locale) -> str:
    """What was checked of the target a re-judge and the other suite's run
    share, and what is the person's word. Never silent about the second, and one
    sentence for `rejudge`, `compare`, `explain` and the report. (ADR 0083 §5)"""
    which = "both" if len(source.verified) > 1 else "".join(source.verified) or "none"
    return phrase(locale, f"fact.rejudged.identity.{which}")


def given_before_fact(run: Run, locale: Locale) -> str:
    """That every answer of the run was given before it, `""` where it asked the
    system. One sentence, whichever fact says it: the target's declaration, or
    a suite with no case that asks one. (ADR 0089 §3, §5)"""
    if measured_the_system(run).answers_from == "system":
        return ""
    return phrase(locale, "fact.given_before")


def unpaired_said(why: Unpairable, locale: Locale) -> str:
    """Why a run is read alone beside a reference `compare` does not pair it
    with. One sentence for the report, `explain` and `where`."""
    key = "roundalone" if why == "reviewed_round" else "kindalone"
    return phrase(locale, f"{key}.sentence")


def rejudged_fact(run: Run, locale: Locale) -> str:
    """That the answers were replayed, and from where; `""` on a run that
    measured. (ADR 0015 §8; ADR 0083 §5)"""
    if run.rejudged_from is None:
        return ""
    other = run.rejudged_from_suite
    if other is None:
        return phrase(locale, "fact.rejudged")
    said = phrase(locale, "fact.rejudged.suite", suite=other.suite)
    return f"{said} {identity_fact(other, locale)}"


def review_text(reviewed: tuple[str, ...] | None, locale: Locale) -> str:
    """That the application reported the configuration, and which of its keys
    the suite had declared, or `""` where there is nothing to say. One sentence
    for the report and for `digline log`. (ADR 0084 §4)"""
    if reviewed is None:
        return ""
    if not reviewed:
        return phrase(locale, "config.reviewed.none")
    return phrase(locale, "config.reviewed.keys", keys=", ".join(reviewed))


def _run_config_table(config: SystemConfig, locale: Locale, *, key: str) -> str:
    """One system's configuration as values, where the comparison shows deltas.

    Through `SystemConfig` as recorded: a withheld parameter is named and its
    value is not, which is the same shape ADR 0005 gives the delta table — the
    reader is owed the fact that a parameter exists even when its value stays
    inside the perimeter.
    """
    if not config.values and not config.withheld:
        return ""
    rows = [
        f"<tr><td><code>{escape(name)}</code></td><td>{escape(str(value))}</td></tr>"
        for name, value in sorted(config.values.items())
    ]
    rows += [
        "<tr>"
        f"<td><code>{escape(name)}</code></td>"
        f"<td>{escape(phrase(locale, 'config.value.withheld'))}</td>"
        "</tr>"
        for name in sorted(config.withheld)
    ]
    table = _table(("config.column.parameter", "config.column.value"), rows, locale)
    title = escape(phrase(locale, key))
    review = review_text(config.reviewed, locale)
    said = f"<p>{escape(_sentence(review))}</p>" if review else ""
    return f'<section class="config"><h2>{title}</h2>{said}{table}</section>'


def _sentence(clause: str) -> str:
    """A clause `digline log` writes between brackets, as a sentence."""
    return f"{clause[:1].upper()}{clause[1:]}."


def _run_configs(run: Run, locale: Locale) -> str:
    parts = (
        _run_config_table(run.target_config, locale, key="config.title"),
        _run_config_table(run.judge_config, locale, key="config.judge.title"),
    )
    return "\n".join(part for part in parts if part)


def _run_verdict_row(
    case: CaseResult, verdict: Verdict, locale: Locale, *, reasons: bool
) -> str:
    case_id = case.case_id
    score = verdict.score.score
    result = unscored_text(verdict, locale) if score is None else fmt_score(score)
    counted = judgements_said(verdict, locale)
    why = (
        verdict.reason
        if reasons
        else _withheld_reason(
            locale, case.error_kind if verdict.status == "error" else None
        )
    )
    return (
        "<tr>"
        f'<td><code class="case">{escape(case_id)}</code></td>'
        f"<td><code>{escape(verdict.score.name)}</code></td>"
        f"<td><b>{escape(result)}</b> / {fmt_score(verdict.threshold)}"
        f"{'' if not counted else ' · ' + escape(counted)}</td>"
        f"<td>{escape(why)}</td>"
        "</tr>"
    )


def judgements_said(verdict: Verdict, locale: Locale) -> str:
    """*6 judgements, 4 in favour*: how many single judgements a folded score
    rests on and how many passed, or nothing where it rests on one. Read off
    the counts the fold wrote (`JUDGEMENTS_KEY`), never recomputed from
    `scores`, which after an outer fold are the inner means."""
    count = verdict.score.metadata.get(JUDGEMENTS_KEY)
    favour = verdict.score.metadata.get(IN_FAVOUR_KEY)
    if (
        not isinstance(count, int)
        or isinstance(count, bool)
        or not isinstance(favour, int)
        or count <= 1
    ):
        return ""
    said = phrase(locale, "detail.judgements", count=count, favour=favour)
    mean = verdict.score.metadata.get(MEAN_SCORE_KEY)
    if isinstance(mean, int | float) and not isinstance(mean, bool):
        # On a check that declares `at_least` the score is the count, and the
        # mean it replaced is said beside it. (ADR 0067 §7, P-1719)
        said += " · " + phrase(locale, "detail.mean", mean=fmt_score(float(mean)))
    return said


def _run_section(
    key: str,
    open_by_default: bool,
    status: Status | None,
    run: Run,
    locale: Locale,
    *,
    reasons: bool,
) -> str:
    title = escape(phrase(locale, f"section.{key}"))
    empty = f'<p class="empty">{escape(phrase(locale, "section.empty"))}</p>'
    open_attr = " open" if open_by_default else ""

    if status is None:
        cases = [c for c in run.results if c.suspended is not None]
        body = (
            empty
            if not cases
            else _table(
                ("column.case", "column.reason"),
                [_suspended_row(c, locale, reasons=reasons) for c in cases],
                locale,
            )
        )
        count = len(cases)
    else:
        rows = [
            _run_verdict_row(case, verdict, locale, reasons=reasons)
            for case in run.results
            for verdict in case.verdicts
            if verdict.status == status
            # Read in its own section, against its band, unless it could not be
            # judged at all. (ADR 0024 §4.4)
            and (
                (case.calibration is None and case.reviewed is None)
                or status == "error"
            )
        ]
        body = (
            empty
            if not rows
            else _table(
                ("column.case", "column.check", "column.result", "column.reason"),
                rows,
                locale,
            )
        )
        count = len(rows)
        if status == "not_applicable" and not rows:
            # A document with none reads as it always did. (ADR 0092)
            return ""

    return f"<details{open_attr}><summary>{title} ({count})</summary>{body}</details>"


def _recorded_answers(run: Run, locale: Locale) -> str:
    """What the target actually said, where the document is allowed to show it.

    Rendered only from a complete run. A redacted one carries nothing but the
    count — `redact()` removed the text, and no `Disclosure` can put it back —
    so the rule needs no flag here: there is simply nothing to render, and the
    section does not appear. (ADR 0015 §4, §8)

    Collapsed by default and last, because it is evidence rather than a finding:
    a reader opens it when a verdict surprises them.
    """
    rows: list[str] = []
    for case in run.results:
        for index, response in enumerate(case.responses, start=1):
            if response.output is None:
                continue
            label = (
                escape(case.case_id)
                if len(case.responses) == 1
                else f"{escape(case.case_id)} · {index}"
            )
            question = "" if response.input is None else response.input
            # The target's time for this answer, as the answer recorded it:
            # said as not recorded where it carries none, never as a zero.
            took = (
                phrase(locale, "answers.latency.unrecorded")
                if response.latency_ms is None
                else f"{response.latency_ms:.1f}"
            )
            rows.append(
                "<tr>"
                f"<td><code>{label}</code></td>"
                f"<td><pre>{escape(question)}</pre></td>"
                f"<td><pre>{escape(response.output)}</pre></td>"
                f"<td>{escape(took)}</td>"
                "</tr>"
            )
    if not rows:
        return ""
    table = _table(
        (
            "answers.column.case",
            "answers.column.input",
            "answers.column.output",
            "answers.column.latency",
        ),
        rows,
        locale,
    )
    title = escape(phrase(locale, "answers.title"))
    return (
        f"<details><summary>{title} ({len(rows)})</summary>"
        f'<p class="empty">{escape(phrase(locale, "answers.note"))}</p>'
        f"{table}</details>"
    )


def render_run_html(
    run: Run,
    *,
    locale: Locale,
    composites: Sequence[Composite] = (),
    rubrics: RubricComparison | None = None,
    stability: Stability | None = None,
    unpaired: Unpairable | None = None,
) -> str:
    """One run, rendered on its own, because there is no reference yet.

    The same document as `render_html` wherever a section is a statement about
    the run — the header, the aggregates, the files under test, what answered
    and what judged — and a different one wherever a section was a statement
    about two runs. The verdict block says there is no reference instead of
    answering a question it cannot ask, and the cases are grouped by what each
    verdict *is* rather than by what it did.

    It exists because the refusal it replaces was circular: `digline report`
    told a first-time reader to look at the result and then promote, and was
    itself the only way to look. A command that names looking as the
    prerequisite for looking is a command that has to be fixed, not documented.

    Not a verdict, and the exit code says so: `digline report` on a run with no
    baseline never exits 1, because "worse" is a relation and there is nothing
    to be worse than.

    `unpaired` is why a suite that has a reference is read alone, `None` where
    it has none. (ADR 0089 §4)

    `locale` is mandatory here for the reason it is there: the language of a
    document with a recipient is not something to settle by omission.
    """
    strings(locale)  # fail here, not halfway through a document
    title = phrase(locale, "document.title", suite=run.suite)
    reasons = not run.redacted
    sections = "".join(
        _run_section(key, open_by_default, status, run, locale, reasons=reasons)
        for key, open_by_default, status in RUN_SECTIONS
    )
    aggregates = _aggregates(
        run, locale, reasons=reasons, worse=False, comparative=False
    )

    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{escape(locale)}">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(title)}</title>\n"
        f"<style>\n{SHEET}</style>\n"
        "</head>\n"
        "<body>\n"
        f"<h1>{escape(title)}</h1>\n"
        f"{_partial_block(run, locale)}"
        f'<dl class="meta">{_run_meta(run, locale)}</dl>\n'
        f"{_run_answer(run, locale, unpaired=unpaired)}\n"
        f"{aggregates}\n"
        f"{_run_artifacts(run, locale)}\n"
        f"{_run_configs(run, locale)}\n"
        f"{sections}\n"
        f"{
            _calibration_block(
                run,
                locale,
                reasons=reasons,
                composites=composites,
                rubrics=rubrics,
                stability=stability,
            )
        }"
        f"{_uncertain_block(run, locale)}"
        f"{_unfailed_block(run, locale)}"
        f"{_timings_block(run, locale)}"
        f"{_case_time_block(run, locale)}"
        f"{_recorded_answers(run, locale)}\n"
        "</body>\n"
        "</html>\n"
    )


def _partial_block(run: Run, locale: Locale) -> str:
    """The first line of a partial measurement's document, under its title,
    or nothing for a run of the suite. The suite's case count is not in the
    document, so the line says how many cases were chosen. (ADR 0076 §3)"""
    if run.partial is None:
        return ""
    # Its own configuration, said where it is read: the estimate and a refused
    # diff both name it, and nothing said why it is not the suite's.
    config = phrase(
        locale,
        "partial.config",
        config=run.config_hash,
        suite_config=run.partial.suite_config_hash,
    )
    return (
        f'<p class="partial">{escape(partial_line(run.partial, None, locale))}</p>\n'
        f'<p class="note">{escape(config)}</p>\n'
    )


def _pointed_down(delta: AssertionDelta) -> bool:
    """Whether the delta read `regressed` before 1.6: a regression, or a
    movement down over a moved denominator, which now reads `not_compared`.
    A flip from `fail` to `pass` read `improved` whatever its arithmetic, so
    it never did. (ADR 0012 §3, as amended 2026-12-07)"""
    if delta.outcome == "regressed":
        return True
    flip_up = (
        delta.baseline is not None
        and delta.current is not None
        and delta.baseline.status == "fail"
        and delta.current.status == "pass"
    )
    return (
        delta.outcome == "not_compared"
        and not flip_up
        and delta.delta is not None
        and delta.delta < 0
    )


def common_text(delta: AssertionDelta, locale: Locale) -> str:
    """The figure on the cases both runs judged and both whole-run figures,
    or `""` where the delta carries no `common`. (ADR 0078 §5)"""
    common, now, before = delta.common, delta.current, delta.baseline
    if common is None or now is None or before is None:
        return ""
    assert now.score.score is not None and before.score.score is not None
    return phrase(
        locale,
        "detail.common",
        cases=common.cases,
        before=fmt_score(common.score_before),
        now=fmt_score(common.score_now),
        whole_before=fmt_score(before.score.score),
        whole_now=fmt_score(now.score.score),
        reference_considered=counted_cases(before),
        considered=counted_cases(now),
    )


def causes_text(causes: Causes | None, locale: Locale) -> str:
    """What moved the count, or `""` where it did not move. (ADR 0078 §5)

    The cases left out because the check did not apply are said only where
    there are some, and so are the cases a figure written before schema 27
    counted as passed where it did not: that is what moves a pass rate with no
    change in the system. (ADR 0092 §2, §9)"""
    if causes is None:
        return ""
    said = phrase(
        locale,
        "detail.causes",
        added=causes.added,
        removed=causes.removed,
        errored_now=causes.errored_now,
        errored_before=causes.errored_before,
    )
    if causes.not_applicable_now or causes.not_applicable_before:
        said += phrase(
            locale,
            "detail.causes.not_applicable",
            now=causes.not_applicable_now,
            before=causes.not_applicable_before,
        )
    for side, count in (
        ("reference", causes.unapplied_before),
        ("run", causes.unapplied_now),
    ):
        if count:
            said += phrase(
                locale, f"detail.causes.unapplied.{side}.{_many(count)}", count=count
            )
    return said


def uncounted_text(uncounted: str | None, locale: Locale) -> str:
    """Why a moved count was not recounted, or `""`. (ADR 0078 §3)"""
    if uncounted is None:
        return ""
    return phrase(locale, f"detail.uncounted.{uncounted}")


def errored_clause(now: Verdict, before: Verdict, locale: Locale) -> str:
    """The clause `errored_counts` gives the numbers of, or `""`."""
    counts = errored_counts(now, before)
    if counts is None:
        return ""
    return phrase(
        locale, "detail.incomparable.unjudged", now=counts[0], before=counts[1]
    )


def errored_counts(now: Verdict, before: Verdict) -> tuple[int, int] | None:
    """Where two aggregates counted a different number of cases only because
    the judge could not judge a different number on each side, how many it
    could not judge here and in the reference; `None` otherwise. *Measured
    over 3 cases here and 5 in the reference* read as a suite that had
    changed, when the cases were the same and two had errored. Read from the
    two verdicts' counts: what they counted plus what they left out for an
    error is the same on both sides, and the errors differ. Recomputing the
    figure over the cases both sides judged is not this function's; it would
    be a decision of its own. (P-1790)
    """
    here, there = counted_cases(now), counted_cases(before)
    err_here = _count(now.score.metadata.get("errored_excluded"))
    err_there = _count(before.score.metadata.get("errored_excluded"))
    if here is None or there is None or err_here is None or err_there is None:
        return None
    if here + err_here != there + err_there or err_here == err_there:
        return None
    return err_here, err_there


def _count(value: object) -> int | None:
    """A count from a verdict's metadata, or `None` where it is not one."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value
