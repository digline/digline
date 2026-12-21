"""Every visible string of the report, in one place, per locale.

This is the declared exception to the English-everywhere rule. The rule is about
code and runtime strings; the report is a *document with a recipient*, and the
recipient — an end company that does not read code — did not choose English.

Two things are deliberately **not** localized, and the reason is the same for
both: a report is a committed artifact, and two reports of the same run in two
languages must remain comparable line by line.

- **Dates** stay ISO 8601, exactly as they were recorded.
- **Numbers** keep the dot as decimal separator, and a measured interval is
  rendered at `FLOAT_PRECISION` like every other score (ADR 0006 §10).

Localizing either would produce documents that say the same thing and cannot be
diffed against each other.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from digline.core.refused import RefusedError

__all__ = ["LOCALES", "MONTHS", "TEXT", "Locale", "phrase", "strings"]

type Locale = Literal["en", "it"]

LOCALES: tuple[Locale, ...] = ("en", "it")

#: Abbreviated month names, per locale, for the *view* only.
#:
#: The report keeps ISO dates and always will: it is a committed artifact and two
#: renderings of one run must diff line by line. A screen is not that. `26 ago
#: 08:51` is what a developer reads at a glance, and the full key underneath —
#: which begins with the ISO instant — is still the fact.
#:
#: A table rather than the `locale` module: `locale.setlocale` is process-global,
#: depends on what the operating system has installed, and would make one
#: function's output depend on state nothing here set.
MONTHS: Mapping[Locale, tuple[str, ...]] = {
    "en": (
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ),
    "it": (
        "gen", "feb", "mar", "apr", "mag", "giu",
        "lug", "ago", "set", "ott", "nov", "dic",
    ),
}  # fmt: skip

TEXT: Mapping[Locale, Mapping[str, str]] = {
    "en": {
        "document.title": "Evaluation report — {suite}",
        "header.tenant": "Customer",
        "header.suite": "Suite",
        "header.environment": "This run",
        "header.baseline_environment": "Reference",
        "header.commit": "Code version",
        "header.cost": "Cost of this run",
        "header.cost.value": "target {target} · judge {judge}",
        "header.cost.usd": "{usd} USD",
        "header.cost.unknown": "unknown",
        "header.cost.at_least": "at least {usd} USD: not every call was seen",
        "header.cost.at_least_unrecorded": (
            "at least {usd} USD: whether every call was seen was not recorded"
        ),
        "header.cost.unrecorded": (
            "not recorded: written as a function, it reports no calls or "
            "cost to digline"
        ),
        "header.dirty": (
            " — uncommitted changes were present, so this run cannot be "
            "reproduced from the repository"
        ),
        "header.redacted": "Contents omitted",
        "header.redacted.value": "This report was produced from redacted data.",
        # Beside the line above, not instead of it: a projected document is
        # redacted too. This one says what the 22-character strings are, to a
        # reader who has never met a token, and where the names are, which is
        # what tells them what to do. It does not say that one name is one
        # string across documents: that holds only while the data owner keeps
        # one table, and nothing checks it (ADR 0036). (#313)
        "header.projected": "Names replaced",
        "header.projected.value": (
            "The names in this report (of cases, checks, groups, files, "
            "configuration parameters and their text values, and the judge) "
            "are replaced by strings of 22 characters. Numbers, outcomes and "
            "dates are as measured. The names are kept by the data owner, and "
            "only there can a string be turned back into the name it stands "
            "for: to learn one, ask the data owner."
        ),
        # Named in the header rather than only in the sentence: a reader who
        # scrolls past the first screen must still be able to see that the
        # answers came from a stored run, and which one.
        "header.promoted": "Reference approved",
        # The key a promotion has to name to replace this reference, printed
        # where a reader of the comparison can copy it from (ADR 0031 §2).
        "header.baseline_key": "Reference key",
        "summary.against": "tenant {tenant}, against baseline {reference}",
        "header.rejudged": "Answers replayed from",
        # The evidence block: shown only where the document carries it, which
        # is never at a boundary (ADR 0015 §4).
        "answers.title": "What the system answered",
        "answers.note": (
            "Recorded because this suite asked for it. It stays in this "
            "repository: a document produced for anyone outside it carries the "
            "verdicts and not the answers."
        ),
        "answers.column.case": "Case",
        "answers.column.input": "Question",
        "answers.column.output": "Answer",
        "answers.column.latency": "Target time, ms",
        "answers.latency.unrecorded": "not recorded",
        # The third state of the answer block: a run with no approved
        # reference. Not a verdict and not an empty box — the fact, stated.
        "noreference.title": "No reference to compare against",
        "noreference.sentence": (
            "This is the run as measured. Whether it got worse is a question "
            "that needs an approved reference; nothing in this document "
            "answers it."
        ),
        "partialalone.title": "Not compared with the reference",
        "partialalone.sentence": (
            "This is a partial measurement, so it is read alone: compare "
            "refuses it, because the reference measures the whole suite. To "
            "compare, run the suite whole, digline run without --case and "
            "--samples, and compare that run."
        ),
        # The other two runs `compare` refuses, said where each is read alone:
        # the report, `explain` and `where`. (ADR 0067 §1 (d), ADR 0089 §4)
        "roundalone.title": "Not compared with the reference",
        "roundalone.sentence": (
            "This is a round on the reviewed answers, so it is read alone: it "
            "says whether the judge agrees with the person, and compare refuses "
            "it, because the reference measures the suite."
        ),
        "kindalone.title": "Not compared with the reference",
        "kindalone.sentence": (
            "The reference is of another kind, so this run is read alone: "
            "one of the two asked the system for its answers, and the other "
            "judged answers given before the run. compare refuses the pair."
        ),
        # The comparison's tally, one word per outcome, in the sections'
        # own words below it: the identifiers are for `--json`.
        "tally.regressed": "got worse",
        "tally.not_compared": "not compared",
        "tally.errored": "could not be judged",
        "tally.new": "added",
        "tally.missing": "removed",
        "tally.improved": "got better",
        "tally.unchanged": "stayed the same",
        "runtally.cases": "cases",
        "runtally.checks": "checks",
        # The unit is in the label. The sections below count verdicts —
        # one errored case can carry three — and the headline slot counts
        # cases, the way every sentence in this document does. Two true
        # numbers that differ need to say what they are counting.
        "runtally.unjudged": "cases not judged",
        "runtally.suspended": "cases set aside",
        "runtally.asked_nothing": "cases asked no check",
        "runtally.not_applicable": "checks that did not apply",
        "answer.question": "Did it get worse?",
        "answer.yes": "Yes",
        "answer.no": "No",
        # Under the answer, where the front end passed the exit code: the code
        # `compare` returns for the pair, and what decides it. Neither a
        # check's pass or fail now nor an uncertain verdict does.
        "answer.exit": (
            "Exit code {code}: what digline compare and digline report return "
            "for this pair."
        ),
        "answer.decides.worse": (
            "What decides it: the checks under {section}. Whether each passes "
            "now is said on its row, and the uncertain verdicts are read under "
            "{uncertain}. Neither moves the exit code."
        ),
        "answer.decides.other": (
            "What decides it: what the sentence below says. Whether a check "
            "passes now, and the verdicts under {uncertain}, move no exit code."
        ),
        # Under the answer, where a pair exits 1 for something other than a check
        # that got worse: the answer may read *No*, and the reason is never
        # elsewhere. The canary's says the measure is in question, not that the
        # system got worse. (ADR 0016 §5; ADR 0012 §2, as amended 2026-12-17)
        "answer.cause.canary_moved": (
            "A canary moved, and that exits 1 whichever way it moved: this "
            "measure is not reliable, because the model that answered may not be "
            "the one the reference was measured with. It does not say the system "
            "got worse."
        ),
        "answer.cause.canary_dropped": (
            " Its score dropped, so it is counted among the checks that got worse."
        ),
        "answer.cause.contradicted": (
            "The judge contradicted a person, and that exits 1: the person's "
            "verdict is the expected one, so what this judge says is not reliable "
            "until the disagreement is read."
        ),
        # Over the two counts of the answer's block: the system's checks, and,
        # only where there is one, the judge's disagreements with a person,
        # which are counted in none of the others.
        "answer.tally.system": "The checks of the system, canaries included:",
        "answer.tally.judge": "The judge, counted apart:",
        "tally.contradicted": "reviewed answers where it contradicted a person",
        # Why a run exits 1, beside the number wherever a line prints the number
        # and not the sentence. (`exit_one_why`)
        "exit_one.said": "{code} ({why})",
        "exit_one.worse": "a check got worse",
        "exit_one.canary_moved": "a canary moved, so the measure is not reliable",
        "exit_one.contradicted": "the judge contradicted a person",
        "exit_one.unrecorded": "the reason was not recorded",
        # After the sentence of a row of what got worse, in the report only.
        "detail.now.pass": " It passes now.",
        "detail.now.fail": " It fails now.",
        "detail.also_uncertain": " Its verdict is also uncertain: see {section}.",
        "fact.worse.none": "Nothing got worse compared with the reference.",
        "fact.worse.one": "1 check got worse compared with the reference.",
        "fact.worse.many": "{count} checks got worse compared with the reference.",
        # Said in place of *Nothing got worse* where no check of the system got
        # worse and a check on a reviewed answer or a calibration case went
        # from pass to fail: that check measures the judge, and is counted
        # apart, but *nothing* would deny it. `beside` where checks of the
        # system were compared, `alone` where none was. (P-1929)
        "fact.worse.judge.beside.one": (
            "No check of the system got worse compared with the reference, but "
            "1 check that measures the judge went from pass to fail."
        ),
        "fact.worse.judge.beside.many": (
            "No check of the system got worse compared with the reference, but "
            "{count} checks that measure the judge went from pass to fail."
        ),
        "fact.worse.judge.alone.one": (
            "1 check that measures the judge went from pass to fail compared "
            "with the reference; no check of the system was compared."
        ),
        "fact.worse.judge.alone.many": (
            "{count} checks that measure the judge went from pass to fail "
            "compared with the reference; no check of the system was compared."
        ),
        "fact.tolerance_fraction": (
            "{check}: tolerance {written} over {counted} counted cases. Written "
            "as a fraction of {cases} cases, it allows {allows} of these "
            "{counted}, not {count}."
        ),
        "fact.improved.one": "1 check improved.",
        "fact.improved.many": "{count} checks improved.",
        "fact.commits": (
            "The two runs were made at different commits ({reference} → {run})."
        ),
        # Straight after the `worse` clauses, on `fact.denominator_moved`'s
        # precedent: these checks were not compared, so the count above is not
        # about them. Each pair names both sides with their scores, because
        # nowhere else does a fall between them show, and the clause ends on
        # what two documents cannot say. A cause of exit 2. (#642)
        "fact.unpaired.one": (
            "1 check was not compared, because the reference and this run "
            "hold a different check under its name: {pairs}. Whether it was "
            "changed or replaced, the two documents cannot say."
        ),
        # One pair to a line, `{pairs}` already joined that way by the
        # renderer: three pairs on one line were a paragraph nobody could
        # scan. The report's paragraph keeps the breaks (`.answer p`).
        "fact.unpaired.many": (
            "{count} checks were not compared, because the reference and this "
            "run hold a different check under each name:\n{pairs}\nWhether "
            "each was changed or replaced, the two documents cannot say."
        ),
        # The way back in line, after what the two documents cannot say: the
        # run made the reference, which `promote` does not refuse for this.
        "fact.unpaired.step": (
            "If the change was meant, make this run the reference to compare "
            "them again: digline promote --suite <suite> --run {run} "
            "--replacing {reference}."
        ),
        # The same way back for a re-judge, which `promote` refuses (ADR 0015
        # §7): a run that measures the suite with these checks, made the
        # reference. Never the re-judge's own key. (P-1919)
        "fact.unpaired.step.rejudged": (
            "If the change was meant, run the suite with these checks and make "
            "that run the reference to compare them again: this run is a "
            "re-judge, which cannot be. digline run --suite <suite>, then "
            "digline promote --suite <suite> --run KEY --replacing {reference}, "
            "with KEY the key that run prints."
        ),
        "fact.unpaired.pair": (
            "{case} · {check}, {before} in the reference and {after} here"
        ),
        "fact.unpaired.moved": ", {field} {before} → {after}",
        "fact.unpaired.field.threshold": "threshold",
        "fact.unpaired.field.tolerance": "tolerance",
        "fact.unpaired.state.pass": "passing at {score}",
        "fact.unpaired.state.fail": "failing at {score}",
        "fact.unpaired.state.error": "in error at {score}",
        "fact.unpaired.state.pass.unscored": "passing with no score",
        "fact.unpaired.state.fail.unscored": "failing with no score",
        "fact.unpaired.state.error.unscored": "in error with no score",
        "fact.unpaired.state.not_applicable.unscored": "not applicable",
        # Straight after the `worse` clauses, because it qualifies them: a
        # gate measured over a different number of cases was not compared at
        # all, so "Nothing got worse" is an answer about the checks that
        # were. Silent at zero. (the delta-pass over 0.15.1)
        "fact.denominator_moved.one": (
            "1 run-level check was measured over a different number of cases "
            "than the reference, so it is not a comparison."
        ),
        "fact.denominator_moved.many": (
            "{count} run-level checks were measured over a different number "
            "of cases than the reference, so they are not comparisons."
        ),
        "fact.noise.one": "1 check moved within noise.",
        "fact.noise.many": "{count} checks moved within noise.",
        # Before every count, because it is what they would be counts of: no
        # case the suite measures was judged, so "nothing got worse" beside it
        # is not a measurement. (ADR 0049 §3, §4)
        "fact.nothing_judged": (
            "None of the cases this suite measures was judged, so this run "
            "cannot say whether anything got worse."
        ),
        # Its reason, where it is that every case awaits a person's verdict:
        # the judge judged them, and no gate reads that. (ADR 0067 §1 (a))
        "fact.nothing_judged.awaiting": (
            "Every case this suite measures is an answer awaiting a person's "
            "verdict, and none of those is in a gate, so nothing was judged and "
            "this run cannot say whether anything got worse."
        ),
        # And where it is that no check applied: each one read its answer and
        # found nothing its rule is about. (ADR 0092 §5)
        "fact.nothing_judged.not_applicable": (
            "No check applied to any of the cases this suite measures, so "
            "nothing was judged and this run cannot say whether anything got "
            "worse."
        ),
        # The line a pytest session prints for a suite digline did not say green
        # for, named the way the session names that suite's rows. The code is
        # `exit_code()`'s; its cause is in the suite's own sentence, which this
        # line does not repeat. (ADR 0049 §7)
        "fact.session_not_green": (
            "{suite}: digline exits {code}, so this session does not end green."
        ),
        # Why a pytest row reads SKIPPED when the baseline judged its check and
        # the run did not. A suspension carries the reason the suite declares;
        # these are the other three, the last being whatever none of the named
        # causes explains. (#574)
        "fact.row_missing.case": "the suite no longer declares this case",
        "fact.row_missing.check": "the suite no longer declares this check",
        "fact.row_missing.unrecorded": (
            "the stored run has no verdict for this check: run it again, or "
            "pass --digline-run"
        ),
        # What `digline run` says on stderr when checks could not run: the
        # count of `errored_verdicts`, case checks and aggregates. Said only
        # above zero; `run --json` carries the number always. (#654)
        "fact.errored_checks.one": "1 check could not run.",
        "fact.errored_checks.many": "{count} checks could not run.",
        # Said by `digline run` beside the bill, as the errored checks are: a
        # contradiction exits 1 from report, explain and compare, and the
        # person who ran the command should not learn it there first.
        # (ADR 0059 §1)
        # The halves of `contradicted_said`, which joins them: who contradicted
        # a person, the judge or a check on the steps, named with its case.
        # Lower case and with no full stop; the caller closes the line.
        # (ADR 0059 §1, amended 2026-11-05)
        "fact.contradicted.one": (
            "the judge contradicted a person on 1 reviewed answer"
        ),
        "fact.contradicted.many": (
            "the judge contradicted a person on {count} reviewed answers"
        ),
        "fact.contradicted.steps.one": (
            "a check on the steps contradicted a person on {answers}: {checks}"
        ),
        "fact.contradicted.steps.many": (
            "checks on the steps contradicted a person on {answers}: {checks}"
        ),
        "fact.contradicted.answers.one": "1 reviewed answer",
        "fact.contradicted.answers.many": "{count} reviewed answers",
        "fact.contradicted.step_check": "{check}, on case {case}",
        "fact.unjudged.none": "Every case could be judged.",
        "fact.unjudged.one": "1 case could not be judged.",
        # The same count with the denominator it is a count of, and the form
        # every run with more than one case takes: "7 cases could not be
        # judged" leaves the reader to find the 50 somewhere else, which is the
        # disclosure that existed and was never where anybody read it.
        "fact.unjudged.of.one": "{judged} of {total} cases judged, 1 could not be.",
        "fact.unjudged.of.many": (
            "{judged} of {total} cases judged, {count} could not be."
        ),
        "fact.suspended.none": "No case is suspended.",
        "fact.suspended.one": "1 case is suspended.",
        "fact.suspended.many": "{count} cases are suspended.",
        "fact.config.changed": (
            "The suite changed since the reference, so these numbers compare "
            "different rules."
        ),
        "fact.config.unchanged": (
            "The suite's checks are unchanged from the reference."
        ),
        "fact.artifacts.unchanged": (
            "The files under test are the same as the reference."
        ),
        "fact.artifacts.one": "1 file under test changed since the reference.",
        "fact.artifacts.unknown": (
            "The files under test are not included, so whether they changed "
            "is not known."
        ),
        "fact.artifacts.many": (
            "{count} files under test changed since the reference."
        ),
        # Declared must-not-drift, and moved. Worded as what the author asked
        # for rather than as a verdict on it: the run is not worse, the thing it
        # measured is not the thing that was approved.
        "fact.pinned.one": ("1 of them was declared not to change, and it changed."),
        "fact.pinned.many": (
            "{count} of them were declared not to change, and they changed."
        ),
        # Not a pass and not a failure. The sentence says what is missing and
        # who can supply it, because a reader told only "not known" has nothing
        # to do next.
        "fact.pinned.unchecked.one": (
            "1 file declared not to change is not included here, so whether it "
            "changed was not checked."
        ),
        "fact.pinned.unchecked.many": (
            "{count} files declared not to change are not included here, so "
            "whether they changed was not checked."
        ),
        # A pinned file the reference never recorded: included, and with nothing
        # to be compared with. Not the unchecked sentence, whose "not included
        # here" would be false for it. (ADR 0051 §1)
        "fact.pinned.unreferenced.one": (
            "1 file declared not to change has no reference to compare with, so "
            "whether it changed was not checked."
        ),
        "fact.pinned.unreferenced.many": (
            "{count} files declared not to change have no reference to compare "
            "with, so whether they changed was not checked."
        ),
        # A pin the reference held and this run does not: the file may be gone
        # or still here, and the sentence says only what is known. (ADR 0051 §2)
        "fact.pinned.withdrawn.one": (
            "1 file the reference declared not to change is not declared here."
        ),
        "fact.pinned.withdrawn.many": (
            "{count} files the reference declared not to change are not declared here."
        ),
        # The two together, and the reason this exits 2: the readings cannot be
        # told apart. One form, because it is a single fact about the
        # comparison and the counts are in the two clauses before it.
        # (ADR 0051 §3)
        "fact.pinned.lost": (
            "A file the reference declared not to change is gone, and a file "
            "declared not to change here has no reference, so whether one became "
            "the other could not be judged."
        ),
        # Three states of the judged run: a count, or *not recorded*; zero is
        # silent. One clause they end on, the consequence; only the cause
        # differs. (ADR 0052, decision 3)
        "fact.modules_unchecked.one": (
            "1 module was already loaded elsewhere in this process, so whether "
            "it matches the file on disk is not known."
        ),
        "fact.modules_unchecked.many": (
            "{count} modules were already loaded elsewhere in this process, so "
            "whether they match the files on disk is not known."
        ),
        "fact.modules_unchecked.unrecorded": (
            "This run does not record whether the modules it measured were read "
            "from source, so whether they match the files on disk is not known."
        ),
        "fact.rejudged": (
            "The answers in this run were replayed from a stored run, not "
            "measured: the target was not asked anything."
        ),
        # The same, of another suite's answers, with what was checked of the
        # target after it. (ADR 0083 §5)
        # Whichever fact says it, the target's declaration or a suite with no
        # case that asks one. (ADR 0089 §3)
        "fact.given_before": (
            "This run asked the system nothing: every answer it judged was "
            "given before the run. It measures the checks and the judge, not "
            "the system."
        ),
        "fact.rejudged.suite": (
            "The answers in this run were replayed from a run of suite "
            "'{suite}', paired by case id, not measured: the target was not "
            "asked anything."
        ),
        "fact.rejudged.identity.both": (
            "The target's configuration and files were checked against that run's."
        ),
        "fact.rejudged.identity.artifacts": (
            "The files under test were checked against that run's. That the "
            "target's configuration is the same is declared, not verified."
        ),
        "fact.rejudged.identity.target_config": (
            "The target's configuration was checked against that run's. That the "
            "files under test are the same is declared, not verified."
        ),
        "fact.rejudged.identity.none": (
            "That the target is the same is declared, not verified."
        ),
        "rejudged.source": "{run} of suite '{suite}'",
        "fact.on_the_line.one": (
            "1 check is on the line: the band it measured covers its threshold."
        ),
        "fact.on_the_line.many": (
            "{count} checks are on the line: the bands they measured cover "
            "their thresholds."
        ),
        # *Likely*, and the word is chosen: the canary observes behaviour and
        # cannot read a model id, so a suite whose canary moved because the
        # shared prompt was edited has told the truth about a change with the
        # wrong cause. The report states the observation and stops short of the
        # diagnosis. (ADR 0016 §7)
        "fact.canary.one": (
            "The model under this alias likely changed: the canary {case} "
            "moved from {before} to {after}{beyond}."
        ),
        "fact.canary.many": (
            "The model under this alias likely changed: {count} canary checks "
            "moved, including {case} from {before} to {after}{beyond}."
        ),
        "fact.canary.beyond": (
            ", outside the range of the reference's individual samples ({interval})"
        ),
        "fact.canary.beyond.mean": ", outside the reference's noise floor ({interval})",
        # After either, and in the terms the report's answer uses: a canary that
        # moved exits 1, and a reader of a 1 looks for what got worse.
        # (ADR 0012 §2, as amended 2026-12-17)
        "fact.canary.unreliable": (
            " Until that is settled this measure is not reliable; a canary that "
            "moved does not say the system got worse."
        ),
        # No *likely*, and the absence is chosen: that word is the canary's,
        # which infers a model from behaviour. Here nothing is inferred — the
        # band was declared and the score was observed. (ADR 0024 §4.6)
        "fact.calibration.one": (
            "The calibration case {case} scored {score}{across}, outside its "
            "declared band {low}–{high}: the judged scores in this run are not "
            "placed on the scale they are compared on."
        ),
        "fact.calibration.many": (
            "{count} calibration cases scored outside their declared bands, "
            "including {case} at {score}{across} against {low}–{high}: the "
            "judged scores in this run are not placed on the scale they are "
            "compared on."
        ),
        "fact.calibration.across": " across {count} samples ({values})",
        # Beside the calibration clause, and as plain: who contradicted a
        # person, in `contradicted_said`'s words, which `run` and `explain` say
        # too, then each contradiction with its direction, because a judge too
        # lenient and one too strict are two faults. One and many count
        # answers, not checks. (ADR 0059 §1, amended 2026-11-05)
        "fact.reviewed.one": "{said}, and the case fails: {cases}.",
        "fact.reviewed.many": "{said}, and each of those cases fails: {cases}.",
        "fact.awaiting.one": (
            "1 reviewed answer awaits a person's verdict and is in no gate."
        ),
        "fact.awaiting.many": (
            "{count} reviewed answers await a person's verdict and are in no gate."
        ),
        "fact.awaiting.unjudged.one": "1 awaiting answer was not judged.",
        "fact.awaiting.unjudged.many": "{count} awaiting answers were not judged.",
        # First in the sentence, before any count: a run that does not know what
        # it measured qualifies every number after it. Named, because "1 check
        # short" sends somebody hunting and the name ends the question.
        # (ADR 0027 §3)
        "fact.unreconciled.one": (
            "The run does not reconcile with what the suite asked, at 1 check: "
            "{gaps}. This is not a regression: what the run measured is not "
            "known."
        ),
        "fact.unreconciled.many": (
            "The run does not reconcile with what the suite asked, at {count} "
            "checks: {gaps}. This is not a regression: what the run measured is "
            "not known."
        ),
        # More gaps than a sentence can carry. "including" is the word
        # `fact.calibration.many` uses for the same job, and every one of them
        # is in the run file. (F-5, the second 0.17.0 delta-pass)
        "fact.unreconciled.capped": (
            "The run does not reconcile with what the suite asked, at {count} "
            "checks, including {gaps}. This is not a regression: what the run "
            "measured is not known."
        ),
        # The reference's own gaps, and a clause of their own: a run that does
        # not reconcile is re-run, a reference that does not is re-promoted.
        # (F-10, the second 0.17.0 delta-pass)
        "fact.reference_unreconciled.one": (
            "The reference does not reconcile with what its suite asked, at 1 "
            "check: {gaps}. What the reference measured is not known, and this "
            "comparison is made against it."
        ),
        "fact.reference_unreconciled.many": (
            "The reference does not reconcile with what its suite asked, at "
            "{count} checks: {gaps}. What the reference measured is not known, "
            "and this comparison is made against it."
        ),
        "fact.reference_unreconciled.capped": (
            "The reference does not reconcile with what its suite asked, at "
            "{count} checks, including {gaps}. What the reference measured is "
            "not known, and this comparison is made against it."
        ),
        # The cases a person left out of the reference at its promotion, by
        # name, and the cases on one side only. Neither moves an exit code.
        # (ADR 0065)
        "fact.excluded.one": (
            "1 case was excluded at promotion from the reference: {cases}."
        ),
        "fact.excluded.many": (
            "{count} cases were excluded at promotion from the reference: {cases}."
        ),
        "fact.excluded.case": "{case}, by {by}",
        # An excluded case the suite still declares, which this run measured:
        # said here and not among the cases added. (ADR 0072 §3)
        "fact.excluded.case.measured": (
            "{case}, by {by}, measured in this run and not in the reference"
        ),
        # The contradictions a person accepted by name at the reference's
        # promotion: said while it stands, moving no exit code. (ADR 0067 §6)
        "fact.accepted.one": "1 contradiction accepted at promotion: {cases}.",
        "fact.accepted.many": (
            "{count} contradictions accepted at promotion: {cases}."
        ),
        "fact.accepted.case": (
            "{case}, `{check}`, {went}, {against} of {judgements} judgements, by {by}"
        ),
        "fact.accepted.passed_no": "passed where the person said no",
        "fact.accepted.failed_yes": "failed where the person said yes",
        "fact.cases_changed": (
            "The cases changed since the reference: {changes}. The cases both "
            "hold are compared as before."
        ),
        "fact.cases_changed.added": "{count} added ({names})",
        # A case the suite declares and the run does not carry: not judged,
        # and not a regression, so said and never counted. (P-1915)
        "fact.absent.one": (
            "1 case the suite declares is not in this run: {names}. It was not "
            "judged, and it is not counted as worse."
        ),
        "fact.absent.many": (
            "{count} cases the suite declares are not in this run: {names}. "
            "They were not judged, and they are not counted as worse."
        ),
        # What the reference itself does not pass: a failure that stays a
        # failure is no movement, so said as a fact on every comparison. The
        # cases named; the run-level checks counted, and named by the report's
        # own table. (ADR 0072 §6)
        "fact.reference_failing": (
            "The reference itself does not pass {cases} and {run_level}{names}."
        ),
        "fact.reference_failing.names": ": {names}",
        "fact.reference_failing.cases.one": "1 case",
        "fact.reference_failing.cases.many": "{count} cases",
        "fact.reference_failing.run_level.one": "1 run-level check",
        "fact.reference_failing.run_level.many": "{count} run-level checks",
        # The cases added since the reference that this run fails: no
        # reference holds a verdict for them. (ADR 0072 §6)
        "fact.added_failing.one": (
            "1 of the cases added since the reference fails in this run: {names}."
        ),
        "fact.added_failing.many": (
            "{count} of the cases added since the reference fail in this run: {names}."
        ),
        # What a case expects of a check that reads it by key, moved since the
        # other side: the same check, held to another text. (ADR 0069 §2)
        "fact.expectations_changed.reference.one": (
            "The case's expectation changed since the reference for 1 check: "
            "{names}. It is compared as the same check, which reads the "
            "expectation by its key."
        ),
        "fact.expectations_changed.reference.many": (
            "The case's expectation changed since the reference for {count} "
            "checks: {names}. Each is compared as the same check, which reads "
            "the expectation by its key."
        ),
        "fact.expectations_changed.other.one": (
            "The case's expectation changed between the two runs for 1 check: {names}."
        ),
        "fact.expectations_changed.other.many": (
            "The case's expectation changed between the two runs for {count} "
            "checks: {names}."
        ),
        "fact.expectations_unread.reference": (
            "Whether a case's expectation changed since the reference cannot "
            "be read: one side is redacted, and a redacted run carries nothing "
            "of what its cases expected."
        ),
        "fact.expectations_unread.other": (
            "Whether a case's expectation changed between the two runs cannot "
            "be read: one of them is redacted, and a redacted run carries "
            "nothing of what its cases expected."
        ),
        "detail.expectation_changed": " The case's expectation changed.",
        # A check judged in the reference that does not apply in this run: it
        # checked nothing here, and where it failed in the reference the
        # failure is gone and not mended, so the name says it failed. And the
        # inverse. (ADR 0091 §5, ADR 0092 §7)
        "fact.stopped_applying.one": (
            "1 check stopped applying: {names}. It was judged in the reference, "
            "and checked nothing in this run."
        ),
        "fact.stopped_applying.many": (
            "{count} checks stopped applying: {names}. They were judged in the "
            "reference, and checked nothing in this run."
        ),
        "fact.stopped_applying.failed": "{name} (failed in the reference)",
        "fact.started_applying.one": (
            "1 check started applying: {names}. It did not apply in the reference."
        ),
        "fact.started_applying.many": (
            "{count} checks started applying: {names}. They did not apply in the "
            "reference."
        ),
        "detail.not_applicable": "Not applicable.",
        "detail.not_applicable.both": "Does not apply, here or in the reference.",
        "detail.stopped_applying.pass": (
            "Stopped applying: it passed in the reference at {before}, and does "
            "not apply here."
        ),
        "detail.stopped_applying.fail": (
            "Stopped applying: it failed in the reference at {before}, and does "
            "not apply here. The failure is gone because the case no longer "
            "reaches the rule, not because the rule is kept."
        ),
        "detail.started_applying.pass": (
            "Started applying: it did not apply in the reference, and passes "
            "here at {now}."
        ),
        "detail.started_applying.fail": (
            "Started applying: it did not apply in the reference, and fails here "
            "at {now}."
        ),
        "detail.new.not_applicable": "New here, and it does not apply.",
        # An aggregate with a figure on one side alone. (ADR 0092 §7)
        "detail.not_compared.not_applicable.run": (
            "Not compared: the check it counts applied to no case in this run, "
            "and the reference's figure is {before}."
        ),
        "detail.not_compared.not_applicable.reference": (
            "Not compared: the check it counts applied to no case in the "
            "reference, and this run's figure is {now}."
        ),
        "diff.detail.expectation_changed": (
            " The case's expectation changed between the two runs."
        ),
        "fact.cases_changed.removed": "{count} removed ({names})",
        "fact.names.more": "{names} and {count} more",
        # A verdict named otherwise than its assertion was refused, and each is
        # one of the checks the unjudged clause counts: this says why, so it
        # sits directly before that clause. (ADR 0027 §6, amended 2026-09-28)
        "fact.misnamed.one": (
            "1 check returned a verdict under a name that is not its "
            "assertion's, and it was refused: {gaps}. The assertion is at "
            "fault, not the system under test."
        ),
        "fact.misnamed.many": (
            "{count} checks returned a verdict under a name that is not their "
            "assertion's, and they were refused: {gaps}. The assertion is at "
            "fault, not the system under test."
        ),
        "fact.misnamed.capped": (
            "{count} checks returned a verdict under a name that is not their "
            "assertion's, and they were refused, including {gaps}. The "
            "assertion is at fault, not the system under test."
        ),
        "fact.target_config.changed": (
            "The system under test answered under a different configuration: {changes}."
        ),
        "fact.target_config.unchanged": (
            "The system under test answered under the same configuration as "
            "the reference."
        ),
        "fact.target_config.unknown": (
            "The configuration of the system under test is not recorded on "
            "both sides, so whether it changed is not known."
        ),
        # Never "the same configuration" over a field that was withheld: a
        # withheld field is not an unchanged one, and saying so would be the
        # report asserting what it does not know. Counted and not named, because
        # a count is true in clear and on a projected document alike, where the
        # name is a token and which field it is cannot be told. (#275)
        "fact.target_config.withheld.one": (
            "The system under test answered under the same declared "
            "configuration; 1 of its fields is withheld, so whether it changed "
            "is not known."
        ),
        "fact.target_config.withheld.many": (
            "The system under test answered under the same declared "
            "configuration; {count} of its fields are withheld, so whether they "
            "changed is not known."
        ),
        # An absence disguised as a presence, stated as a fact: the endpoint
        # returned the id it was sent. Not a diagnosis. (ADR 0020 §3, row 7)
        "fact.target_config.echoed": (
            "The endpoint returned the requested id, {model}, as the model that "
            "answered, so which model answered is not identified; only a canary "
            "sees whether its behaviour changed."
        ),
        "explain.tally.echoed": (
            "The endpoint returned the requested id as the model that answered, "
            "so which model answered is not identified."
        ),
        # Shape (ADR 0024 §6): the shares side by side, and nothing that says
        # which is more. That sentence waits for a threshold sized on data.
        "explain.tally.shape": (
            "{check}: {share} of {scores} judged scores at 0 or 1, against "
            "{reference_share} of {reference_scores} in the reference."
        ),
        "explain.tally.shape.noreference": (
            "{check}: {share} of {scores} judged scores at 0 or 1; the reference "
            "records no judged score of it to set beside that."
        ),
        "explain.tally.shape.none": (
            "{check}: no judged score of it could be read in this run."
        ),
        # A fold of folds (ADR 0024 §6.5): left out, counted, and said to be an
        # absence rather than a score.
        "explain.tally.shape.sample_means.one": (
            " 1 verdict is left out: its per-judgement scores were not recorded, "
            "only their means."
        ),
        "explain.tally.shape.sample_means.many": (
            " {count} verdicts are left out: their per-judgement scores were not "
            "recorded, only their means."
        ),
        "explain.tally.shape.reference_sample_means.one": (
            " In the reference, 1 verdict is left out: its per-judgement scores "
            "were not recorded, or cannot be told from means."
        ),
        "explain.tally.shape.reference_sample_means.many": (
            " In the reference, {count} verdicts are left out: their per-judgement "
            "scores were not recorded, or cannot be told from means."
        ),
        "explain.tally.shape.single_claim.one": (
            " 1 verdict with a single claim is left out: it can only score 0 or 1."
        ),
        "explain.tally.shape.single_claim.many": (
            " {count} verdicts with a single claim are left out: they can only "
            "score 0 or 1."
        ),
        "explain.tally.shape.claims_unrecorded.one": (
            " 1 sampled verdict is read whose claim count per sample was not recorded."
        ),
        "explain.tally.shape.claims_unrecorded.many": (
            " {count} sampled verdicts are read whose claim counts per sample were "
            "not recorded."
        ),
        "fact.judge_config.changed": (
            "The judging changed ({changes}), so these scores are less "
            "comparable with the reference: what moved is the measuring "
            "instrument, not only what it measured."
        ),
        "config.title": "How it was set up",
        "config.reviewed.none": "reported by the application, not reviewed",
        "config.reviewed.keys": "reported by the application; reviewed: {keys}",
        "config.judge.title": "How the judge was set up",
        "config.column.parameter": "Parameter",
        "config.column.value": "This run",
        "config.column.reference": "Reference",
        "config.value.withheld": "not included",
        "config.unchanged": "Configured as in the reference.",
        "config.changed.one": "1 parameter changed since the reference.",
        "config.changed.many": "{count} parameters changed since the reference.",
        "config.unknown": (
            "The reference does not record its configuration, so whether it "
            "changed is not known."
        ),
        "config.judge.reduced": (
            "The judge is not the one that produced the reference, so these "
            "scores are less comparable than their difference suggests."
        ),
        "config.change.changed": "{field} {before} → {after}",
        "config.change.new": "{field} {after}, not sent for the reference",
        "config.change.missing": "{field} {before}, no longer sent",
        # An observed field was never *sent* — not by this run and not by the
        # reference — so the two sentences above would state something false
        # about it. Which fields these are is `OBSERVED_FIELDS`. (ADR 0005 §9)
        "config.change.new.observed": (
            "{field} {after}, not reported for the reference"
        ),
        "config.change.missing.observed": "{field} {before}, no longer reported",
        # A token's field may have been either, so the verb is the one true of
        # both: on a projected document every key is a token. (#275)
        "config.change.new.recorded": (
            "{field} {after}, not recorded for the reference"
        ),
        "config.change.missing.recorded": "{field} {before}, no longer recorded",
        "config.judge.added": "{judge} was added as a judge",
        "config.judge.removed": "{judge} no longer judges",
        "config.coincides": " This drop coincides with {changes}.",
        # The rules, for the terminal. `rules` and not `suite`, because the
        # line stands beside `system` and `judge` and names the same grain: what
        # this run was held to. (ADR 0028 §8)
        "rules.title": "What the rules were",
        "rules.note": (
            "Only the rules that moved. A looser bar lets a run pass where the "
            "reference would not have; the rules in force are in the run's own "
            "document."
        ),
        "rules.column.rule": "Rule",
        "rules.column.moved": "What moved",
        "rules.column.direction": "Which way",
        "rules.cell.moved": "{field} {before} → {after}",
        "rules.cell.new": "added",
        "rules.cell.missing": "removed",
        "rules.cell.unknown": (
            "no single value on one side, so whether it moved is not known"
        ),
        # A width reaches `unknown` where the cases of one side or of both
        # declare different widths, so both sides have values and the row does
        # not say which of the two it is. (F-2, the delta-pass over 1.0.2)
        "rules.cell.unknown.width": (
            "declared differently by the cases of one side or of both, so "
            "whether it moved is not known"
        ),
        "rules.direction.loosened": "looser",
        "rules.direction.tightened": "stricter",
        "rules.terminal": "rules",
        "rules.field.threshold": "threshold of",
        "rules.field.tolerance": "tolerance of",
        "rules.field.samples": "samples of",
        "rules.field.floor_standard_errors": "floor width of",
        "rules.moved.loosened": "{field} {name} {before} → {after} (looser)",
        "rules.moved.tightened": "{field} {name} {before} → {after} (stricter)",
        # No parenthesis, for a row whose movement has no direction: `samples`
        # on a run-level aggregate, whose floor is outside ADR 0050. A case's
        # `samples` and the floor's width take the parenthesis above. (ADR 0028
        # §4, as amended 2026-10-15; ADR 0050, the passenger rule, amended
        # 2026-10-21)
        "rules.moved": "{field} {name} {before} → {after}",
        "rules.new": "{name} added",
        "rules.new.new_group": "{name} added, over a group the reference lacked",
        "rules.new.now_grouped": "{name} added, this aggregate is now per group",
        "rules.missing": "{name} removed",
        "rules.unknown": (
            "{name} has no single value on one side, so whether it moved is not known"
        ),
        "rules.unknown.width": (
            "{name} is declared differently by the cases of one side or of both, "
            "so whether it moved is not known"
        ),
        "rules.unnameable": (
            "the agreement floor is not recorded, so it cannot be compared"
        ),
        "rules.unnameable.named": (
            "the agreement floor of {checks} is recorded in neither this run nor "
            "the reference, so it cannot be compared"
        ),
        "rules.cell.unnameable": "not recorded in a run, so it cannot be compared",
        "config.terminal.target": "system",
        "config.terminal.judge": "judge",
        "artifacts.title": "What was under test",
        "artifacts.unchanged": "The files under test are the same as the reference.",
        "artifacts.changed.one": "1 file under test changed.",
        "artifacts.changed.many": "{count} files under test changed.",
        "artifacts.outcome.changed": "changed",
        "artifacts.outcome.new": "added since the reference",
        "artifacts.outcome.missing": "no longer declared",
        "artifacts.outcome.unknown": "not included, so whether it changed is not known",
        "artifacts.withheld": "The contents are not included in this report.",
        # Counts and never a path: the withheld branch of `artifact_lines` drops
        # the table because a list of paths describes a customer, and a clause
        # naming one would put back what that branch removes.
        "artifacts.pinned.marker": "declared not to change",
        "artifacts.pinned.one": "1 of them was declared not to change.",
        "artifacts.pinned.many": "{count} of them were declared not to change.",
        "artifacts.pinned.unchecked.one": (
            "1 file declared not to change is not included, so whether it "
            "changed was not checked."
        ),
        "artifacts.pinned.unchecked.many": (
            "{count} files declared not to change are not included, so whether "
            "they changed was not checked."
        ),
        # ADR 0051's three, as the headline gives them. "In this run" where the
        # headline says "here": a document is read apart from the command that
        # printed it, and "here" would point at the page.
        "artifacts.pinned.unreferenced.one": (
            "1 file declared not to change has no reference to compare with, so "
            "whether it changed was not checked."
        ),
        "artifacts.pinned.unreferenced.many": (
            "{count} files declared not to change have no reference to compare "
            "with, so whether they changed was not checked."
        ),
        "artifacts.pinned.withdrawn.one": (
            "1 file the reference declared not to change is not declared so in "
            "this run."
        ),
        "artifacts.pinned.withdrawn.many": (
            "{count} files the reference declared not to change are not declared "
            "so in this run."
        ),
        "artifacts.pinned.lost": (
            "A file the reference declared not to change is gone, and a file "
            "declared not to change in this run has no reference, so whether one "
            "became the other could not be judged."
        ),
        # Beside a file's line on the terminal, as `artifacts.pinned.marker` is.
        "artifacts.pinned.marker.unreferenced": (
            "declared not to change, no reference to compare with"
        ),
        "artifacts.pinned.marker.withdrawn": "was declared not to change",
        # Beside a module's name on the terminal, in the form of the pin markers.
        # (ADR 0052, decision 2)
        "modules_unchecked.marker": "already loaded, not read from source",
        "artifacts.tally": "+{added} −{removed} lines",
        "artifacts.column.file": "File",
        "artifacts.column.fingerprint": "Fingerprint",
        "artifacts.column.what": "What happened",
        "aggregates.title": "Overall",
        "aggregates.failing_not_worse": (
            "Some measures are below their threshold and are still not reported "
            "as having got worse: they were below it in the reference too. The "
            "threshold says the system does not meet the bar; the comparison "
            "says it has not moved. Both are true, and only movement decides "
            "the answer above."
        ),
        # The denominator as a sentence, beside every figure computed over one
        # and never as a column of zeros: "43 of 50 cases counted; 7 could not
        # be judged" rather than a bare 0.860000. Every exclusion is named, the
        # ones a suite declares on purpose too, so the two numbers always add
        # up; a figure that left nothing out says so in four words where there
        # is a cell to fill, and says nothing inside a sentence.
        "denominator.whole.none": "No case to count.",
        "denominator.whole.one": "The only case was counted.",
        "denominator.whole.many": "All {seen} cases counted.",
        "denominator.partial.one": "{considered} of 1 case counted; {excluded}.",
        "denominator.partial.many": (
            "{considered} of {seen} cases counted; {excluded}."
        ),
        "denominator.errored_excluded.one": "1 could not be judged",
        "denominator.errored_excluded.many": "{count} could not be judged",
        "denominator.suspended_excluded.one": "1 suspended",
        "denominator.suspended_excluded.many": "{count} suspended",
        "denominator.unlabelled_excluded.one": "1 without a label",
        "denominator.unlabelled_excluded.many": "{count} without a label",
        "denominator.canary_excluded.one": "1 canary",
        "denominator.canary_excluded.many": "{count} canaries",
        "denominator.calibration_excluded.one": "1 calibration case",
        "denominator.calibration_excluded.many": "{count} calibration cases",
        "denominator.reviewed_excluded.one": "1 reviewed answer",
        "denominator.reviewed_excluded.many": "{count} reviewed answers",
        "denominator.not_asked_excluded.one": "1 case not asked this check",
        "denominator.not_asked_excluded.many": "{count} cases not asked this check",
        "denominator.not_applicable_excluded.one": "1 not applicable",
        "denominator.not_applicable_excluded.many": "{count} not applicable",
        "denominator.errored_counted.one": (
            "1 could not be judged and counts as not passed."
        ),
        "denominator.errored_counted.many": (
            "{count} could not be judged and count as not passed."
        ),
        "column.measure": "Measure",
        "column.result": "Result",
        "scope.run": "whole run",
        # The single-run document groups by what a verdict *is*, where the
        # comparison groups by what it did. `unjudged` and `suspended` are
        # shared: they mean the same thing with or without a reference.
        "section.failed": "What did not meet its threshold",
        "section.passed": "What met its threshold",
        "section.not_applicable": "What did not apply",
        "section.regressions": "What got worse",
        "section.unjudged": "What could not be judged",
        "section.suspended": "What is set aside",
        "section.changes": "What was added or removed",
        "section.improvements": "What got better",
        "section.unchanged": "What stayed the same",
        "section.calibration": "Where the judge placed the calibration answers",
        "section.reviewed": "What the judge said of the reviewed answers",
        "section.incomparable": (
            "What was not compared: measured over a different number of cases"
        ),
        "section.empty": "Nothing in this section.",
        "summary.truncated": (
            "showing the first {shown} of {total}; the full list is in the report"
        ),
        "column.case": "Case",
        "column.check": "Check",
        "column.band": "Declared band",
        "calibration.inside": "inside",
        "calibration.outside": "outside",
        "column.person": "The person said",
        "reviewed.yes": "yes",
        "reviewed.no": "no",
        "reviewed.agrees": "agrees",
        "reviewed.contradicts": "contradicts the person",
        # The agreement reading, in `explain` and in the report: per judged
        # check and per role, blind and after review. (ADR 0067 §1 (c), (e),
        # §2, §5)
        "section.agreement": "How the judge agrees with the person",
        "agreement.role.in": "held in",
        "agreement.role.out": "held out",
        "agreement.row": "{check}, {role}: blind, {blind}; after review, {after}.",
        "agreement.tally": "{agree} of {judged} agree",
        "agreement.tally.against": (
            "{agree} of {judged} agree ({passed_no} passed a no, "
            "{failed_yes} failed a yes)"
        ),
        "agreement.revised.one": " 1 answer was revised between the two.",
        "agreement.revised.many": " {count} answers were revised between the two.",
        "agreement.unjudged.one": " 1 answer could not be judged on it.",
        "agreement.unjudged.many": " {count} answers could not be judged on it.",
        "agreement.not_applicable.one": " It did not apply to 1 answer.",
        "agreement.not_applicable.many": " It did not apply to {count} answers.",
        "agreement.ready.one": (
            "Held out: {agree} of {judged} verdicts agree after review, check by "
            "check; 1 held-in answer served the tuning and is not counted here."
        ),
        "agreement.ready.many": (
            "Held out: {agree} of {judged} verdicts agree after review, check by "
            "check; {held_in} held-in answers served the tuning and are not "
            "counted here."
        ),
        "agreement.ready.none_in": (
            "Held out: {agree} of {judged} verdicts agree after review, check by check."
        ),
        "agreement.no_held_out": (
            "No reviewed answer is held out: the agreement above was measured "
            "on the answers the rubric was tuned on."
        ),
        # Stability at a fixed rubric, read across the suite's runs, and the
        # held-out answers named only on request. (ADR 0067 §3, §1 (e))
        "agreement.stability.alone": (
            "Stability across runs was not measured: no other run of this suite "
            "holds these answers under these checks, so only a verdict whose "
            "samples split is set apart."
        ),
        "agreement.stability.measured": (
            "Stability was read across {runs} runs of this suite with these checks."
        ),
        "agreement.stability.held": (
            "Stability was read across {runs} runs of this suite with these "
            "checks: every verdict held."
        ),
        # The runs a scan passed over for their schema, said beside the count
        # read. (ADR 0067 §3, P-1719)
        "agreement.stability.unread.one": (
            "1 run not read: schema unknown to this version."
        ),
        "agreement.stability.unread.many": (
            "{count} runs not read: schema unknown to this version."
        ),
        "agreement.unstable.one": (
            "1 verdict is unstable and counted in neither figure: {cases}."
        ),
        "agreement.unstable.many": (
            "{count} verdicts are unstable and counted in neither figure: {cases}."
        ),
        "agreement.unstable.case": "{case}, {check} ({why})",
        "agreement.unstable.why.runs": "the runs read disagree",
        "agreement.unstable.why.samples": "its samples split",
        "agreement.unstable.why.judge_samples": (
            "its judgements under --judge-samples split"
        ),
        "agreement.unstable.held_out.one": (
            "1 held-out verdict is unstable, counted in neither figure and not named."
        ),
        "agreement.unstable.held_out.many": (
            "{count} held-out verdicts are unstable, counted in neither figure "
            "and not named."
        ),
        "agreement.unstable.held_out.named.one": (
            "1 held-out verdict is unstable and counted in neither figure: {cases}."
        ),
        "agreement.unstable.held_out.named.many": (
            "{count} held-out verdicts are unstable and counted in neither "
            "figure: {cases}."
        ),
        "agreement.held_out.hidden.one": (
            "1 held-out verdict disagrees with the person, counted and not "
            "named: digline explain --show-held-out names it."
        ),
        "agreement.held_out.hidden.many": (
            "{count} held-out verdicts disagree with the person, counted and not "
            "named: digline explain --show-held-out names them."
        ),
        "agreement.held_out.shown": (
            "The held-out answers, shown on request: read before the rubric is "
            "frozen, these answers are no longer held out."
        ),
        "agreement.held_out.disagreement": (
            "{case}, {check}, held out: {went}. The judge said: {reason}"
        ),
        "agreement.composite.held_out.named.one": (
            "1 held-out answer on which a composite is not the conjunction of "
            "its criteria: {cases}."
        ),
        "agreement.composite.held_out.named.many": (
            "{count} held-out answers on which a composite is not the "
            "conjunction of its criteria: {cases}."
        ),
        "reviewed.held_out.one": (
            "1 held-out answer is counted here and not shown: digline explain "
            "--show-held-out shows it."
        ),
        "reviewed.held_out.many": (
            "{count} held-out answers are counted here and not shown: digline "
            "explain --show-held-out shows them."
        ),
        "agreement.composite.passed": "{case}: {composite} passed, {failed} failed",
        "agreement.composite.failed": (
            "{case}: {composite} failed, and each of its criteria passed"
        ),
        "agreement.composite.one": (
            "1 answer on which a composite is not the conjunction of its "
            "criteria: {cases}."
        ),
        "agreement.composite.many": (
            "{count} answers on which a composite is not the conjunction of its "
            "criteria: {cases}."
        ),
        "agreement.composite.held_out.one": (
            "1 held-out answer on which a composite is not the conjunction of its "
            "criteria, counted and not named."
        ),
        "agreement.composite.held_out.many": (
            "{count} held-out answers on which a composite is not the conjunction "
            "of its criteria, counted and not named."
        ),
        "agreement.rule": "What a yes means, in this suite's words: {rule}",
        "agreement.no_rule": "This suite does not say what a yes means.",
        "section.rubric": "What the re-judge changed, against the run it was made from",
        "rubric.source.one": (
            "Read against {source}, the run this was re-judged from, on 1 "
            "reviewed answer in both."
        ),
        "rubric.source.many": (
            "Read against {source}, the run this was re-judged from, on {count} "
            "reviewed answers in both."
        ),
        "rubric.changed": (
            "{check} changed since that run, its rubric or another of its "
            "settings; verdicts paired by name."
        ),
        "rubric.unchanged": "{check} is unchanged; verdicts paired by name.",
        "rubric.type_changed": (
            "{check} is not paired: its type changed, {before} → {after}."
        ),
        "rubric.type_unnamed": "a type digline has no word for",
        "rubric.type_not_recorded": (
            "{check} is not paired: the type of the run it was re-judged from is "
            "not recorded."
        ),
        "rubric.name_shared": (
            "{check} is not paired: two checks carry that name on one answer."
        ),
        "rubric.change.toward": (
            "{case} · {check}: {before} → {after}, toward the person."
        ),
        "rubric.change.away": (
            "{case} · {check}: {before} → {after}, away from the person."
        ),
        "rubric.change.neither": (
            "{case} · {check}: {before} → {after}, toward neither: one side could "
            "not be judged."
        ),
        "rubric.change.neither.not_applicable": (
            "{case} · {check}: {before} → {after}, toward neither: on one side "
            "the check did not apply."
        ),
        "rubric.status.not_applicable": "not applicable",
        "rubric.status.pass": "passed",
        "rubric.status.fail": "failed",
        "rubric.status.error": "could not be judged",
        "rubric.none": "No reviewed answer changed verdict on a paired check.",
        "rubric.held_out.one": (
            "1 held-out answer changed verdict on a paired check, counted and "
            "not named."
        ),
        "rubric.held_out.many": (
            "{count} held-out answers changed verdict on a paired check, counted "
            "and not named."
        ),
        "rubric.unread": (
            "{source}, the run this was re-judged from, could not be read: its "
            "verdicts are not compared."
        ),
        "column.detail": "What happened",
        "column.reason": "Why",
        "detail.dropped": "Score fell from {before} to {now}.",
        "detail.rose": "Score rose from {before} to {now}.",
        "detail.unchanged": "Score unchanged at {now}.",
        # No verb of movement, and both numbers: "rose", "fell" and "moved
        # within" are each a claim about one measurement taken twice, which
        # this is not. (the delta-pass over 0.15.1)
        "detail.incomparable": (
            "Measured over {considered} cases here and {reference_considered} "
            "in the reference, so {before} and {now} are not a movement of one "
            "another."
        ),
        "detail.incomparable.unjudged": (
            " The difference is cases the judge could not judge: {now} here, "
            "{before} in the reference."
        ),
        # The aggregate recounted on the cases both runs judged, then both
        # whole-run figures with what each counted. (ADR 0078 §5)
        "detail.common": (
            "On the {cases} cases both runs judged: {before} → {now} (whole "
            "runs: {whole_before} over {reference_considered} → {whole_now} "
            "over {considered})."
        ),
        # What moved a count, said wherever it moved. (ADR 0078 §5)
        "detail.causes": (
            " Cases: {added} added, {removed} removed, {errored_now} not judged "
            "in this run, {errored_before} not judged in the reference."
        ),
        "detail.causes.not_applicable": (
            " Not applicable: {now} in this run, {before} in the reference."
        ),
        # A pass a run before 1.11 recorded where the rule applied to no step:
        # its figure counted it, and it is read as not applicable. (ADR 0092 §9)
        "detail.causes.unapplied.reference.one": (
            " The reference's figure counted as passed 1 case the check did not "
            "apply to, as digline recorded it before 1.11."
        ),
        "detail.causes.unapplied.reference.many": (
            " The reference's figure counted as passed {count} cases the check "
            "did not apply to, as digline recorded them before 1.11."
        ),
        "detail.causes.unapplied.run.one": (
            " This run's figure counted as passed 1 case the check did not apply "
            "to, as digline recorded it before 1.11."
        ),
        "detail.causes.unapplied.run.many": (
            " This run's figure counted as passed {count} cases the check did "
            "not apply to, as digline recorded them before 1.11."
        ),
        # Why a moved count was not recounted. (ADR 0078 §3)
        "detail.uncounted.unlabelled_reference": (
            " The reference records no labels, so the cases both runs judged "
            "are not recounted."
        ),
        "detail.uncounted.unlabelled_run": (
            " This run records no labels, so the cases both runs judged are not "
            "recounted."
        ),
        "detail.uncounted.own": (
            " The check is the suite's own: its figure on the cases both runs "
            "judged is said, not computed."
        ),
        "noise.interval": "{low}–{high} across {count} samples",
        # A floor from the mean, printed with what it was computed from: a
        # declared width cannot be checked by eye otherwise. (ADR 0050)
        "noise.mean": (
            "{low}–{high}, {width} standard errors of the movement either side "
            "of the reference's score: standard deviation {sd} over {count} "
            "judged samples ({values}), a standard error of the mean of "
            "{mean_se}, and √2 times that, {movement_se}, for the movement"
        ),
        # The same, where a sample the suite asked for never voted: the count
        # asked for beside the judged one, so the floor says what it rests on.
        # (#656)
        "noise.mean.asked": (
            "{low}–{high}, {width} standard errors of the movement either side "
            "of the reference's score: standard deviation {sd} over {count} "
            "judged samples of the {asked} asked for ({values}), a standard "
            "error of the mean of {mean_se}, and √2 times that, {movement_se}, "
            "for the movement"
        ),
        # What a check's noise floor says about its own false alarms, in
        # words a reader who knows no statistics cannot take for a promise:
        # an expectation, for this check alone, under an assumption said in
        # the same breath. (ADR 0090 §3)
        "false_worse.title": "How often these checks raise a false alarm",
        "false_worse.rate": (
            "If nothing changed, a run would report this check worse about "
            "{rate} times in 100. That is a rough expectation for this check "
            "alone, not for the whole run, and it assumes the check's samples "
            "vary in a run the way they varied in the reference."
        ),
        "false_worse.rate.rare": (
            "If nothing changed, a run would report this check worse fewer "
            "than once in 100 runs. That is a rough expectation for this check "
            "alone, not for the whole run, and it assumes the check's samples "
            "vary in a run the way they varied in the reference."
        ),
        "false_worse.rate.bound": (
            "If nothing changed, a run would report this check worse at most "
            "about {rate} times in 100: its tolerance is wider than its noise "
            "floor, and can only make that rarer. That is a rough expectation "
            "for this check alone, not for the whole run, and it assumes the "
            "check's samples vary in a run the way they varied in the reference."
        ),
        "false_worse.rate.bound.rare": (
            "If nothing changed, a run would report this check worse fewer "
            "than once in 100 runs, and its tolerance, wider than its noise "
            "floor, can only make that rarer. That is a rough expectation for "
            "this check alone, not for the whole run, and it assumes the "
            "check's samples vary in a run the way they varied in the reference."
        ),
        "false_worse.replayed": (
            " The reference's samples were judged again over stored answers, "
            "which vary less than a live run, so the real rate is higher than "
            "this."
        ),
        "false_worse.flips": (
            " A drop from pass to fail is reported whatever this number says."
        ),
        # The two spreads, as numbers. Which side is noisier is said once, for
        # the run, under `false_worse.run`. (ADR 0090 §4, as amended
        # 2026-12-17)
        "false_worse.spreads": (
            " The standard deviation of its judged samples is {reference} in the "
            "reference and {run} in this run."
        ),
        "false_worse.drop.floor": (
            " The check is reported worse when its score falls more than "
            "{drop} below the reference's (its noise floor). A run's score is noisy "
            "too, so a real worsening of about that size is reported only about "
            "half the time."
        ),
        "false_worse.drop.tolerance": (
            " The check is reported worse when its score falls more than "
            "{drop} below the reference's (its tolerance). A run's score is noisy "
            "too, so a real worsening of about that size is reported only about "
            "half the time."
        ),
        "false_worse.drop.flips_at": (
            " A smaller drop, of more than {gap}, takes it below its threshold "
            "and is reported as a failure."
        ),
        "false_worse.absent.undeclared": (
            "No false-alarm rate is stated for this check: it declares no "
            "noise floor, so its tolerance alone decides."
        ),
        "false_worse.absent.fewer_than_two": (
            "No false-alarm rate is stated for this check: fewer than two of "
            "the reference's samples were judged, so its tolerance alone "
            "decides."
        ),
        "false_worse.absent.binary": (
            "No false-alarm rate is stated for this check: its samples are all "
            "0 or 1, and such a check is decided by its tolerance alone."
        ),
        "false_worse.absent.tied": (
            "No false-alarm rate is stated for this check: the reference's "
            "samples are all equal, so its tolerance alone decides."
        ),
        "false_worse.run": (
            "In a run where nothing changed, expect about {count} of the {of} "
            "checks with a noise floor to be reported worse. That is the sum "
            "of each check's own rate, a rough expectation and not a promise, "
            "and it leaves out drops from pass to fail and checks with no "
            "noise floor."
        ),
        "false_worse.run.bounded": (
            " {bounded} of those rates are upper bounds, so this count is one too."
        ),
        "false_worse.run.replayed": (
            " Some of the reference's samples were judged again over stored "
            "answers, so the real count is higher."
        ),
        "false_worse.run.noisier": (
            " This run's samples varied more than the reference's, read over "
            "{cases} cases, so this count and the rates below understate. Where "
            "nothing changed, this sentence appears in at most about 5 runs in "
            "100."
        ),
        "false_worse.run.noise.too_few_cases": (
            " There were not enough cases to say whether this run's samples "
            "varied more than the reference's: {cases} could be read, and it "
            "takes {fewest}."
        ),
        "false_worse.run.varied": (
            " Checks whose samples varied in this run and were all equal in the "
            "reference: {run}; the other way round: {reference}. A small "
            "difference between the two happens by chance."
        ),
        "false_worse.run.unequal_samples": (
            " Checks left out of this comparison of the two spreads, because "
            "they were not judged the same number of times in both: {checks}."
        ),
        "false_worse.run.none": (
            "No check in this comparison has a noise floor, so no count of "
            "false alarms is stated."
        ),
        # What `promote` says, one line per check, where a check met its
        # agreement with a sample that never voted. It does not refuse:
        # `min_agreement` is the suite author's declaration of how many samples
        # are enough. (#656)
        "promote.unjudged_samples": (
            "{case} · {check}: {judged} of {asked} samples were judged, so the "
            "reference rests on fewer samples than the suite asked for"
        ),
        # What `promote` says where the reference it signs does not pass its
        # own checks: the cases that measure the system and the run-level
        # checks, each by name. A warning, not a refusal, and on standard
        # error. (ADR 0072 §2)
        "promote.not_passing": (
            "the reference does not pass {cases} and {run_level}: {names}. "
            "From its promotion on, compare reads these failures as the norm: "
            "a failure that stays a failure is not a movement"
        ),
        "promote.not_passing.cases.one": "1 case",
        "promote.not_passing.cases.many": "{count} cases",
        "promote.not_passing.run_level.one": "1 run-level check",
        "promote.not_passing.run_level.many": "{count} run-level checks",
        "promote.not_passing.case": "{case} ({checks})",
        "promote.not_passing.aggregate": "run-level: {names}",
        "detail.within_noise": (
            "Score moved from {before} to {now} — inside the range of the "
            "reference's individual samples ({noise}); not counted as a "
            "regression."
        ),
        "detail.within_noise.mean": (
            "Score moved from {before} to {now} — inside the reference's "
            "noise floor ({noise}); not counted as a regression."
        ),
        "detail.dropped.beyond_noise": (
            "Score fell from {before} to {now} — outside the range of the "
            "reference's individual samples ({noise})."
        ),
        "detail.dropped.beyond_noise.mean": (
            "Score fell from {before} to {now} — outside the reference's "
            "noise floor ({noise})."
        ),
        "detail.rose.beyond_noise": (
            "Score rose from {before} to {now} — outside the range of the "
            "reference's individual samples ({noise})."
        ),
        "detail.rose.beyond_noise.mean": (
            "Score rose from {before} to {now} — outside the reference's "
            "noise floor ({noise})."
        ),
        "detail.flipped.worse": "Went from passing to failing ({before} → {now}).",
        "detail.flipped.better": "Went from failing to passing ({before} → {now}).",
        "detail.threshold_moved": (
            " The bar moved from {before_threshold} to {now_threshold}, so this is "
            "a change of rule rather than of behaviour."
        ),
        # Where the score moved beyond the check's tolerance as well, the sentence
        # above would say the behaviour did not change, and it did: both are
        # named, and neither is said to exclude the other. (#642)
        "detail.threshold_moved.score_moved": (
            " The bar moved from {before_threshold} to {now_threshold}, and the "
            "score moved beyond the check's tolerance too, so both the rule and "
            "the behaviour changed."
        ),
        "detail.new": "Checked here, not present in the reference.",
        # A reviewed answer's failing row, in pytest: the contradiction, which
        # is what fails it, and not the movement. (ADR 0059 §1)
        "detail.reviewed.passed_no": "{check} passed where the person said no.",
        "detail.reviewed.failed_yes": "{check} failed where the person said yes.",
        "detail.new.errored": ("New here, and the check could not run."),
        "detail.missing": "Present in the reference, not checked here.",
        "detail.errored": "The check could not run.",
        # Beside a folded score, the single judgements it rests on: a mean of
        # 0.67 over 6 is 4 in favour, and the mean alone does not say it.
        "detail.judgements": "{count} judgements, {favour} in favour",
        "detail.mean": "mean {mean}",
        "detail.three_way": (
            " The samples went three ways: {passed} passed, {failed} failed, "
            "{errored} could not be judged."
        ),
        "detail.exceedances": (
            " {over} of {judged} calls went over the {cap} cap on their own, "
            "the largest at {worst}."
        ),
        "detail.exceedances.pinned": (
            " {over} of {judged} calls went over the {cap} cap on their own; "
            "the largest sits at the cap."
        ),
        "reason.unavailable": "Not included in this report.",
        # Said after `reason.unavailable` on an errored case, where the reason
        # that says what failed was removed: digline's own word for the kind of
        # error, which crosses where the sentence does not. (#425)
        "reason.error_kind.raised": (
            "The case could not be measured: the code that asks the system "
            "under test, or the code that reads its answer, raised an error."
        ),
        "reason.error_kind.shape": (
            "The case could not be measured: the code that asks the system "
            "under test returned something that is not an answer."
        ),
        "diff.title": "Two runs compared — {suite}",
        "diff.column.run": "Run",
        "diff.column.check": "Check",
        "diff.column.case": "Case",
        "diff.column.what": "What the two runs said",
        "diff.systems.same": (
            "The two runs answered under the same recorded configuration."
        ),
        "diff.systems.differ": "The systems differ: {changes}.",
        "diff.systems.unknown": (
            "The configuration is not recorded on both sides, so whether the "
            "systems differ is not known."
        ),
        "diff.judge.same": "Both runs were graded by {judges}.",
        "diff.commits": (
            "The two runs were made at different commits ({left} vs {right})."
        ),
        "diff.change.pair": "{field} {left} vs {right}",
        "diff.artifacts.same": "The files under test are the same in both runs.",
        "diff.artifacts.one": "1 file under test differs between the two runs.",
        "diff.artifacts.many": (
            "{count} files under test differ between the two runs."
        ),
        "diff.artifacts.unknown": (
            "The files under test are not included, so whether they differ is "
            "not known."
        ),
        "diff.artifacts.outcome.differs": "differs",
        "diff.artifacts.outcome.only": "declared in {run} only",
        "diff.artifacts.outcome.unknown": (
            "not included, so whether it differs is not known"
        ),
        "diff.count.none": "No check differs, out of {total}.",
        "diff.count.one": "1 of {total} checks differs: {breakdown}.",
        "diff.count.many": "{differing} of {total} checks differ: {breakdown}.",
        "diff.breakdown.favours.one": "1 favours {run}",
        "diff.breakdown.favours.many": "{count} favour {run}",
        "diff.breakdown.tolerance.one": "1 within tolerance",
        "diff.breakdown.tolerance.many": "{count} within tolerance",
        "diff.breakdown.unchanged.one": "1 unchanged",
        "diff.breakdown.unchanged.many": "{count} unchanged",
        "diff.breakdown.one_side.one": "1 present in only one run",
        "diff.breakdown.one_side.many": "{count} present in only one run",
        "diff.breakdown.errored.one": "1 could not be judged",
        "diff.breakdown.errored.many": "{count} could not be judged",
        "diff.breakdown.not_applicable.one": "1 did not apply in one run",
        "diff.breakdown.not_applicable.many": "{count} did not apply in one run",
        "diff.overlap.one": (
            "1 difference sits inside both runs' observed intervals, so no "
            "claim can be made about it."
        ),
        "diff.overlap.many": (
            "{count} differences sit inside both runs' observed intervals, so "
            "no claim can be made about them."
        ),
        "diff.flips.one": (
            "1 difference is a pass against a fail, which no interval was "
            "compared with."
        ),
        "diff.flips.many": (
            "{count} differences are a pass against a fail, which no interval "
            "was compared with."
        ),
        "diff.exceeds.one": (
            "1 of {run}'s advantages exceeds both runs' observed intervals."
        ),
        "diff.exceeds.many": (
            "{count} of {run}'s advantages exceed both runs' observed intervals."
        ),
        "diff.detail.scores": "{left_run} {left_score}, {right_run} {right_score}.",
        "diff.detail.flipped": " {pass_run} passes this check and {fail_run} does not.",
        "diff.detail.flipped.sampled": (
            " Neither run's observed interval is compared with it: digline has "
            "no floor for a change of outcome, so this says the two differ, not "
            "whether the change goes beyond what either run does on its own."
        ),
        "diff.detail.flipped.unsampled": (
            " No interval was measured for it on both sides, and digline has no "
            "floor for a change of outcome: this says the two differ, not "
            "whether the change goes beyond what either run does on its own."
        ),
        "diff.detail.tolerance": " Within the declared tolerance {tolerance}.",
        "diff.detail.overlap": (
            " Observed intervals {left_noise} and {right_noise} overlap, so "
            "these two are not distinguishable by this check."
        ),
        "diff.detail.disjoint": (
            " Observed intervals {left_noise} and {right_noise} do not overlap."
        ),
        "diff.detail.only": "Checked in {run} only.",
        "diff.detail.errored": "The check could not run in {run}.",
        "diff.detail.errored.both": "The check could not run in either run.",
        "diff.detail.not_applicable": (
            "Does not apply in {run}; {other_run} {word} it at {score}."
        ),
        "diff.detail.not_applicable.both": "Does not apply in either run.",
        "diff.detail.word.pass": "passes",
        "diff.detail.word.fail": "fails",
        "diff.section.differ": "What the two runs answered differently",
        "diff.section.same": "What the two runs agree on",
        "view.title.runs": "Runs — {suite}",
        "view.title.case": "Case {case_id} — {suite}",
        "view.title.suspend": "Suspend {case_id} — {suite}",
        "view.nav.where": "Where you are",
        "view.title.where_tenant": "Where you are — tenant {tenant}",
        "view.where.tenant_label": "tenant {tenant}",
        "view.where.nothing_recorded.tenant": (
            "digline holds no recording of tenant {tenant}. Record what the "
            "application asks the model, from its own language, and the calls "
            "become the material a suite is made of."
        ),
        "view.where.unassigned.declare": (
            "First declare where the suite's captured cases go, a [capture] "
            "table or capture=: the import refuses --from _unassigned for a "
            "suite that declares none."
        ),
        "view.where.suites": "The suites tenant {tenant} holds",
        "view.where.suite_found": "{suite}: {recordings} recording(s), {runs} run(s)",
        "view.title.where": "Where you are — {suite}",
        # The state of a suite, whole: what each command says of it, side by
        # side. (ADR 0066 §1)
        "view.nav.state": "The suite",
        "view.title.state": "The suite — {suite}",
        "view.state.heading": "The state of suite {suite}",
        "view.state.cases": "The cases it declares",
        "view.state.cases.count": (
            "{count} case(s), each with the checks a run asks of it."
        ),
        "view.state.cases.none": "The suite declares no case.",
        "view.state.column.case": "Case",
        "view.state.column.checks": "The checks it is asked",
        "view.state.case.asked_nothing": "none: it is suspended",
        "view.state.reviewed": "The answers a person reviewed",
        "view.state.reviewed.count": "{good} said good, {bad} said bad.",
        "view.state.newest": "The newest run",
        "view.state.newest.none": "The suite has never run.",
        "view.state.newest.run": "{run}, exit code {exit_code}.",
        "view.state.reference": "The reference in force",
        "view.state.reference.none": "No reference yet: no run has been promoted.",
        "view.state.reference.key": "{reference}, promoted {at}.",
        "view.state.unknown": "at a time it does not record",
        "view.state.recordings": "The recordings waiting",
        "view.state.recordings.none": (
            "Tenant {tenant} holds no recording of this suite."
        ),
        "view.state.recordings.not_read": (
            "Since the last import: not read, because the suite declares no "
            "capture source."
        ),
        "view.state.recordings.since": "{count} recorded since the last import.",
        "view.state.recordings.never": "Never imported: {count} recorded in all.",
        "view.state.next": "The next step",
        "view.state.where": "Where you are says more",
        "view.runs.state": "The state of this suite, whole",
        "view.state.review": "Review them one at a time: {count} not yet reviewed",
        # The review, one answer at a time. (ADR 0066 §2, §3)
        "view.nav.review": "Review",
        "view.title.review": "Review — {suite}",
        "view.review.waiting": (
            "{count} answer(s) not yet reviewed, in the listing's order."
        ),
        "view.review.done": (
            "No answer is waiting: each one is in the file, or says why it cannot be."
        ),
        "view.review.by": ", by {by}",
        "view.review.written": "Written: {answer}, {flag}, by {by}.",
        "view.review.nobody": "nobody the file names",
        "view.review.not_written": ("The answer the address names is not in the file."),
        "view.review.case": "Case",
        "view.review.question": "The question, and its context",
        "view.review.answer": "The answer, whole",
        "view.review.steps": "The steps it took",
        "view.review.arguments": "Arguments",
        "view.review.result": "Result",
        "view.review.no_result": "The recording holds no result for this call.",
        "view.review.documents": (
            "A document the answer cites is shown where the recording carries "
            "it: in the question, or as a tool's result in a step."
        ),
        "view.review.actor.model": "{index} · the model",
        "view.review.actor.tool": "{index} · a tool",
        "view.review.as": (
            "Reviewing as {by}. Change the name below for a press of your own."
        ),
        "view.review.next": "Next, without writing",
        "view.review.rule": "What a yes means, in this suite's words",
        "view.review.no_rule": (
            "This suite does not say what a yes means: review_rule in its "
            "[suite] would say it here, above every verdict."
        ),
        "view.review.failing": (
            "On a no about the whole answer, tick the checks that failed: every "
            "other judged check is expected to pass."
        ),
        "view.review.revise": (
            "Change the verdict, after reading the disagreements: written "
            "beside the one given blind, never in its place"
        ),
        "view.review.revised": "Revised to {flag}: the gate holds this one.",
        "view.review.state": "The state of the suite",
        "view.where.idle_checks": "Checks that judge no case: {checks}",
        # A series of runs and what it spent, beside whichever state holds,
        # with what the sum cannot see. (ADR 0073 §3)
        "series.said.one": (
            "Series {name}: 1 run, {usd} USD measured, the target's calls and "
            "the judges' together"
        ),
        "series.said.many": (
            "Series {name}: {runs} runs, {usd} USD measured, the target's "
            "calls and the judges' together"
        ),
        "series.at_least.unpriced": "at least: a run of it did not price every call",
        "series.at_least.unrecorded": (
            "at least: a run of it did not record whether it priced every call"
        ),
        "series.counted.one": (
            "1 run of it did not finish, and is counted on the cases it recorded"
        ),
        "series.counted.many": (
            "{count} runs of it did not finish, and are counted on the cases they "
            "recorded"
        ),
        "series.unread.one": (
            "1 run of this suite that did not finish left a journal this digline "
            "cannot read, and is not counted"
        ),
        "series.unread.many": (
            "{count} runs of this suite that did not finish left journals this "
            "digline cannot read, and are not counted"
        ),
        "view.where.command": "The command",
        "view.where.root": "In {root}, one of the roots {file} declares:",
        "view.where.docs": "The page that says more",
        "view.where.open": "Open it here",
        "view.where.language": "Recording, in the language of the application",
        "view.where.lines": "Three lines from {page}, as they stand there.",
        "view.where.shapes": "The recordings, by the shape of their output",
        "view.where.never": "no import yet",
        "view.where.nothing_recorded.title": "Nothing recorded yet",
        "view.where.nothing_recorded.say": (
            "digline holds no recording of tenant {tenant}, and this suite has "
            "never run. Record what the application asks the model, from its own "
            "language, and the calls become the material a suite is made of."
        ),
        "view.where.reference_only.title": "A reference, and no run here",
        "view.where.reference_only.say": (
            "Suite {suite} has no run in this store, and its reference is "
            "committed: a clone holds baselines/ and not runs/, which git "
            "ignores. digline reference says whether the reference still "
            "stands for the suite in force; digline run, then digline compare, "
            "measures the target against it."
        ),
        "view.where.reference_only.reference": (
            "The reference is {reference}, promoted at {promoted_at}."
        ),
        "view.where.reference_only.undated": (
            "The reference is {reference}; its document records no time of promotion."
        ),
        "view.where.recording_off.title": "Recording is off",
        "view.where.recording_off.say": (
            "The switch of tenant {tenant} says off, and the {count} recording(s) "
            "it holds have all been through an import. Switch it on to keep the "
            "calls the application makes from now on."
        ),
        "view.where.unassigned.title": "{count} call(s) named no suite",
        "view.where.unassigned.say": (
            "Every recording of tenant {tenant} was made by a call that named no "
            "suite, so no suite reads it. Name the suite where the call is made, "
            "or list these calls as a suite's with --from _unassigned."
        ),
        "view.where.no_suite_yet.title": (
            "{count} recording(s) in {suite}, no suite yet"
        ),
        "view.where.no_suite_yet.say": (
            "The recordings name suite {suite}, and no suite declares where its "
            "captured cases go, so nothing reads them as cases. Write the suite "
            "with a capture declaration, or let an agent propose one by "
            "digline's method."
        ),
        "view.where.to_import.title": "{count} since the last import",
        "view.where.to_import.say": (
            "Suite {suite} has {count} recording(s) no import has read yet. List "
            "them, and name the answers you would say yes or no to."
        ),
        "view.where.never_run.title": "The suite has never run",
        "view.where.never_run.unread.title": (
            "The suite's runs are not at this version's schema"
        ),
        "view.where.never_run.unread.say": (
            "Suite {suite} has {count} stored run(s), {held}, and this version "
            "reads schema {schema}, so none of them is read here."
        ),
        "view.where.unread.held": "{count} at schema {version}",
        "per_sample.this_run": "this run",
        "timing.both": (
            "{name}: median {before_median} ms → {now_median} ms, worst "
            "{before_max} → {now_max} ms ({before_samples} and {now_samples} "
            "samples)"
        ),
        "timing.one": (
            "{name}: median {median} ms, worst {max} ms ({samples} samples)"
        ),
        "timing.alone": (
            "{name}: median {median} ms, worst {max} ms ({samples} samples), in "
            "{side} alone"
        ),
        "timing.no_reference": "the reference records no timings",
        "timing.reference": "the reference",
        "timing.heading": "Timings",
        "timing.heading.replayed": "Timings, as recorded by the run replayed",
        # The target's time for each case, from its recorded answers.
        "case_time.heading": "Time per case, the target's",
        "case_time.heading.replayed": (
            "Time per case, the target's, as recorded by the run replayed"
        ),
        "case_time.one": (
            "{case}: median {median} ms, worst {max} ms ({samples} samples)"
        ),
        "case_time.unrecorded": "{case}: not recorded, no answer of it carries a time",
        "case_time.none": (
            "Not recorded: this document carries no recorded answers. A run of "
            "a suite that sets record_responses keeps the target's time with "
            "each answer, in that run's own document and in no other."
        ),
        # How long the run took and its judges, read and never judged. (ADR 0088)
        "duration.heading": "How long the run took",
        "duration.none": "Not recorded: this document carries no duration.",
        "duration.ms": "{ms} ms",
        "duration.at_least.one": (
            "at least {ms} ms; 1 of {legs} legs did not record its time"
        ),
        "duration.at_least.many": (
            "at least {ms} ms; {missing} of {legs} legs did not record their time"
        ),
        "duration.run": "the run: {wall}",
        "duration.target": "the target's calls: {ms} ms",
        "duration.target.none": "the target's calls: none",
        "duration.judges": "the judges' calls: {ms} ms",
        "duration.judges.unrecorded": (
            "the judges' calls: not recorded, a judge of this run kept no time"
        ),
        "duration.left_out.one": (
            "1 call's time was not a time, and is in none of these"
        ),
        "duration.left_out.many": (
            "{count} calls' times were not a time, and are in none of these"
        ),
        "duration.leg": "leg {leg} of {legs} began at {at}",
        "judge_time.heading": "Time per case, the judges'",
        "judge_time.none": "Not recorded: this document carries no judges' time.",
        "judge_time.no_call.any": "No case called a judge.",
        "judge_time.no_call": "{case}: no judge call",
        "judge_time.unrecorded": "{case}: not recorded",
        "judge_time.one.one": "{case}: {median} ms (1 call)",
        "judge_time.one.many": (
            "{case}: median {median} ms, worst {max} ms ({samples} calls)"
        ),
        "compare.judges": (
            "judges: the median case {before_median} ms → {now_median} ms, worst "
            "call {before_max} → {now_max} ms (calls: {before_calls} and {now_calls})"
        ),
        "compare.judges.alone": (
            "judges: the median case {median} ms, worst call {max} ms (calls: "
            "{calls}); {why}"
        ),
        "compare.judges.unrecorded": "the reference records no judges' time",
        "compare.judges.no_call": "the reference called no judge",
        "compare.duration": "the run took: {before} → {now}",
        "compare.duration.unrecorded": (
            "the run took: {now}; the reference records no duration"
        ),
        "partial.cases.of": "{count} of {declared} cases",
        "partial.side": (
            "{side} is a partial measurement: {cases} × {samples} samples, "
            "where the suite asks {suite_samples}"
        ),
        "partial.side.aggregate": (
            "{side} is a partial measurement: {cases} × {samples} samples, "
            "where the suite asks {suite_samples}. An aggregate is read on the "
            "cases both runs judged"
        ),
        "partial.config": (
            "Its configuration is {config}, not the suite's {suite_config}: the "
            "samples and the floor it was launched with are among the rules it "
            "was measured under, so it is compared only with a measurement "
            "taken the same way."
        ),
        "partial.cases.one": "1 case",
        "partial.cases.many": "{count} cases",
        "partial.line.proposal": (
            "A partial measurement of a proposal's checks: {checks} of "
            "suite.proposed.toml as it stood at {digest}, on {cases} × {samples} "
            "samples, with the suite's target and judge. None of these checks is "
            "the suite's: promote and compare refuse it"
        ),
        "partial.line": (
            "A partial measurement: {cases} × {samples} samples, where the "
            "suite asks {suite_samples}. It is not a run of the suite: promote "
            "and compare refuse it, and diff reads it beside another partial "
            "measurement at {samples} samples"
        ),
        "partial.line.suite_samples": (
            "A partial measurement: {cases} × {samples} samples, as the suite "
            "asks. It is not a run of the suite: promote and compare refuse "
            "it, and diff reads it beside another partial measurement at "
            "{samples} samples, or beside a run of the suite where it kept the "
            "suite's floor"
        ),
        "per_sample.cost": "cost mean {mean}, median {median}",
        "per_sample.time": "time mean {mean}, median {median}",
        # The time read from fewer answers than the line counts: those with no
        # time, or with one that is not a time, are left out. (P-1915)
        "per_sample.time.of.one": ("time mean {mean}, median {median} from 1 of them"),
        "per_sample.time.of.many": (
            "time mean {mean}, median {median} from {timed} of them"
        ),
        "per_sample.time.left_out.one": "no time: 1 recorded is not a time",
        "per_sample.time.left_out.many": (
            "no time: the {count} recorded are not times"
        ),
        "per_sample.recorded.one": (
            "Per sample, {label}: {figures}, over 1 recorded answer."
        ),
        "per_sample.recorded.many": (
            "Per sample, {label}: {figures}, over {count} recorded answers."
        ),
        "per_sample.billed.one": (
            "Per sample, {label}: cost mean {mean} from its bill, over 1 call; no "
            "median and no time, because it recorded no answers."
        ),
        "per_sample.billed.many": (
            "Per sample, {label}: cost mean {mean} from its bill, over {calls} "
            "calls; no median and no time, because it recorded no answers."
        ),
        "per_sample.reference.one": (
            "The reference: cost mean {mean} from its bill, over 1 call, and only "
            "the mean: a reference keeps no recorded answer, so it has no median "
            "and no time."
        ),
        "per_sample.reference.many": (
            "The reference: cost mean {mean} from its bill, over {calls} calls, and "
            "only the mean: a reference keeps no recorded answer, so it has no "
            "median and no time."
        ),
        "per_sample.moved": "Moved: {what}.",
        "per_sample.moved.mean_usd": "cost mean {by}",
        "per_sample.moved.billed_usd": "cost mean {by}, bill against bill",
        "per_sample.moved.median_usd": "cost median {by}",
        "per_sample.moved.mean_ms": "time mean {by}",
        "per_sample.moved.median_ms": "time median {by}",
        "compare.config_moved": (
            "latest is {run}, made under configuration {run_hash}; the suite "
            "in force here, with its own target, is {now}. Its figures were "
            "measured under other checks, judge or prices than these: digline "
            "run measures under these."
        ),
        "view.where.unread.older": (
            "digline migrate brings the older ones up to date."
        ),
        "view.where.unread.newer": "A newer digline reads the newer ones.",
        "view.where.replay": (
            "The newest run is a replay of {source}, which asked the target "
            "nothing; the newest run that did, {measured}, exits {exit_code}."
        ),
        "view.where.replay.compared": (
            "The newest run is a replay of {source}, which asked the target "
            "nothing; the newest run that did, {measured}, exits {exit_code} "
            "compared with the reference."
        ),
        "view.where.replay.alone": (
            "The newest run is a replay of {source}, which asked the target "
            "nothing, and no run of this suite that did is read here."
        ),
        "view.where.never_run.say": (
            "Suite {suite} holds {count} reviewed answer(s) and no run. Run it "
            "to read what its checks say: this page shows the command and never "
            "runs it."
        ),
        "view.where.cases_changed.title": ("The newest run was made with other cases"),
        "view.where.cases_changed.say": (
            "The newest run of suite {suite} differs from the cases the suite "
            "declares now by {count} case(s): it holds a case the suite no "
            "longer declares, or lacks one the suite added. Run the suite "
            "again; or, for a case the suite dropped, leave it out at the "
            "promotion with digline promote --exclude CASE --by NAME."
        ),
        "view.where.judge_disagrees.title": (
            "The judge disagrees with a person on {count}"
        ),
        "view.where.judge_disagrees.say": (
            "The newest run has {count} reviewed answer(s) the judge contradicted "
            "or calibration case(s) outside their band. Read them before any "
            "other number: a person's yes or no is the expected verdict."
        ),
        "view.where.green_without_red.title": "Green without a red",
        "view.where.green_without_red.say": (
            "The newest run exits 0, and no run of suite {suite} has ever failed "
            "a check. A suite that cannot fail measures nothing: add a case it "
            "must fail on."
        ),
        "view.where.new_setup.title": "{count} answer(s) from a new setup",
        "view.where.new_setup.say": (
            "The setup in force first answered after the newest run, and {count} "
            "of its answers are to cases an earlier setup answered too. Read them "
            "side by side before the suite runs again."
        ),
        "view.where.no_reference.title": "No reference yet",
        "view.where.no_reference.say": (
            "Suite {suite} has {count} run(s), the newest exits 0, and no "
            "reference was promoted, so nothing later is held to anything. Read "
            "the runs, pick the one at the median, and promote it with digline "
            "promote --run KEY --replacing none."
        ),
        "view.where.cases.added": (
            "Declared by the suite and not in the newest run: {cases}."
        ),
        "view.where.cases.removed": (
            "In the newest run and no longer declared by the suite: {cases}."
        ),
        "view.where.worse_than_reference.title": "Worse than the reference",
        # The same state where no check got worse: a canary moved, or the
        # comparison exits 2.
        "view.where.worse_than_reference.none.title": (
            "Not green against the reference"
        ),
        "view.where.worse_than_reference.say": (
            "The newest run of suite {suite} exits 0, and the newest run, "
            "compared with the reference, exits {compared_exit_code}: {count} "
            "check(s) worse. digline compare says which."
        ),
        "view.where.suites_ran.title": "Runs, and no recording",
        "view.where.suites_ran.say": (
            "digline holds no recording of tenant {tenant}, and {count} of its "
            "suite(s) have runs. Name a suite's file with --suite to read where "
            "it is."
        ),
        "view.where.suites_ran.compared": (
            "Suite {suite}: {runs} run(s), the newest exits {exit_code}, and "
            "compared with the reference it exits {compared_exit_code}."
        ),
        "view.where.suites_ran.unpaired": (
            "Suite {suite}: {runs} run(s), the newest exits {exit_code}, and "
            "compare does not pair it with the reference: digline explain reads "
            "it alone."
        ),
        "view.where.suites_ran.unreferenced": (
            "Suite {suite}: {runs} run(s), the newest exits {exit_code}, and no "
            "reference was promoted."
        ),
        "view.where.nothing_to_do.title": "Nothing to do",
        "view.where.nothing_to_do.say": (
            "{count} case(s), the newest run exits 0, and the last import read "
            "the recordings up to {last_import}. Come back when the application "
            "changes."
        ),
        "view.where.nothing_to_do.never_imported": (
            "{count} case(s), and the newest run exits 0. Come back when the "
            "application changes."
        ),
        "view.where.last_run_red.title": "The newest run exits {exit_code}",
        "view.where.last_run_red.say": (
            "The newest run of suite {suite} exits {exit_code}, for a reason none "
            "of the states before this one names. digline explain says which."
        ),
        "view.nav.runs": "Runs",
        "view.nav.report": "Report",
        # The recorder's three views (ADR 0061 §1). What the host says about
        # the recordings is printed as the command prints it, in English; the
        # frame around it is the page's.
        "view.nav.recordings": "Recordings",
        "view.nav.setups": "Across setups",
        "view.nav.recorder": "Recorder",
        "view.nav.proposal": "Proposal",
        "view.title.proposal": "Proposal — {suite}",
        "view.where.no_suite_yet.proposal": (
            "digline suggest wrote a proposal for it, not adopted yet: {proposal}."
        ),
        "view.where.proposal.open": "Read the proposal",
        "view.proposal.heading": "The proposal digline suggest wrote for {suite}",
        "view.proposal.lead": (
            "A proposal, not a suite: no command of digline reads it, nothing in "
            "it is a verdict, and no answer was marked. This page reads the file "
            "and writes nothing; adopting its lines into your suite is yours."
        ),
        "view.proposal.lead.bench": (
            "A proposal, not a suite: nothing in it is a verdict, and no answer "
            "was marked. This page writes the numbers of a check the file holds, "
            "and the digest beside them, and nothing else in it; adopting its "
            "lines into your suite is yours."
        ),
        "view.bench.write": "Write these numbers",
        "view.bench.write.note": (
            "Into the file, beside your suite. No command does this: you can edit "
            "the file yourself. The comment beside a value stays as it was."
        ),
        "view.bench.rejected.as_it_stands": (
            "You rejected this check as it stands, in suite.rejected.toml."
        ),
        "view.bench.rejected.other_numbers": (
            "You rejected this check with other parameters, in "
            "suite.rejected.toml. That rejection does not cover it as it stands."
        ),
        "view.bench.memo": ("Which checks you rejected could not be read: {error}"),
        "view.bench.title": "Measure some of these checks",
        "view.bench.intro": (
            "The checks you choose, on the cases you choose, with the suite's "
            "target and its judge: the judge the proposal names is a "
            "placeholder. The suite's own checks are not asked. It is a partial "
            "measurement, so promote and compare refuse it. Nothing is called "
            "before the next page, which asks you to type back the count of "
            "calls."
        ),
        "view.bench.checks": "Checks of the proposal",
        "view.bench.command": (
            "No command measures a proposal. This one measures the same cases "
            "with the suite's own checks, and the proposal's numbers are not in "
            "it:"
        ),
        "view.bench.no_check": ("refused: the form names no check of the proposal."),
        "view.proposal.file": "The file",
        "view.proposal.declaration": "What it declares",
        "view.proposal.notes": "What the file says beside it",
        "view.proposal.checks": "The checks, in the file's order",
        "view.proposal.key": "Key",
        "view.proposal.value": "Value",
        "view.proposal.mark": "Marked",
        "view.proposal.mark.placeholder": "a placeholder: yours to write",
        "view.proposal.mark.assistant": "from the assistant, not measured",
        "view.proposal.mark.draft": "from the assistant: a draft, yours to read",
        "view.proposal.said": "The assistant said",
        "view.proposal.counterexample": "The counterexample",
        "view.proposal.calibration": "The calibration skeleton",
        "view.proposal.unread": "Lines this page could not place, as they stand",
        "view.proposal.none": (
            "No proposal for {suite} where digline suggest writes one. This page "
            "looked in:"
        ),
        "view.proposal.invalid": "The file is there and could not be read: {error}",
        "view.proposal.commands": (
            "The command that writes one, without an assistant and with one. A "
            "model [suggest] names in the suite.toml is asked only with --assist, "
            "and --model wins over it. It is shown and never run here: what a "
            "model costs is said before its call."
        ),
        "view.proposal.overwrite": (
            "digline suggest does not overwrite a proposal: move or delete {path} "
            "first."
        ),
        "view.writes.behind": (
            "This page writes nothing: the import and the recorder's switch "
            "are served only by digline view --allow-record."
        ),
        "view.title.recordings": "Recordings — {suite}",
        "view.nocapture.lead": (
            "Suite {suite} declares no capture source, so there are no "
            "recorded answers to list or to review here."
        ),
        "view.nocapture.need": (
            "This page reads what your application answered in production or "
            "in testing, recorded by digline record, and the file the suite "
            "names for the cases it takes from them: Suite.capture in a "
            "suite.py, or a [capture] table in a suite.toml. digline suggest "
            "proposes one from the recordings."
        ),
        "view.nocapture.more": "How it is declared:",
        "view.recordings.column.id": "Answer",
        "view.recordings.column.when": "First recorded",
        "view.recordings.column.setup": "Setup",
        "view.recordings.column.answer": "Response",
        "view.recordings.column.times": "Same answer",
        "view.recordings.column.state": "State",
        "view.recordings.whole": "show all",
        "view.recordings.earlier": "earlier",
        "view.recordings.undated": "undated",
        "view.recordings.attached": "{count} call(s) attached",
        "view.recordings.from_first_call": "case from the first call",
        "view.title.answer": "Answer {answer} — {suite}",
        "view.answer.input": "Input",
        "view.answer.response": "Response",
        "view.answer.back": "Back to the recordings",
        "view.answer.missing": (
            "{answer} is not an answer the recordings of suite {suite} hold."
        ),
        "view.title.setups": "Across setups — {suite}",
        "view.setups.lead": (
            "The answers recorded for suite {suite} in tenant {tenant}, by case "
            "and by setup, oldest first. Shown, never judged."
        ),
        "view.setups.setups": "Setups, in the order of their first answer",
        "view.setups.pick": "Side by side",
        "view.setups.and": "and",
        "view.setups.go": "Show",
        "view.setups.side": "A {a}, B {b}",
        "view.setups.keys": "Keys the two setups differ on ({same} the same)",
        "view.setups.keys.none": "The two setups hold the same {same} keys.",
        "view.setups.absent": "not in {side}",
        "view.setups.chars": "{chars} characters",
        "view.setups.messages.one": "{count} message",
        "view.setups.messages.many": "{count} messages",
        "view.setups.episode": "model calls per episode: {calls} · models: {models}",
        "view.setups.unrecorded": "not recorded",
        "view.setups.case": "Case {case_id} · {kind}",
        "view.setups.digest": (
            "setup {digest}: shown by its first 8 characters, as digline record "
            "compare prints it; the cases file holds it whole"
        ),
        "view.setups.over_time": "this case alone, over time",
        "view.setups.every_case": "every case",
        "view.setups.column.when": "Recorded",
        "view.setups.column.setup": "Setup",
        "view.setups.column.digest": "Digest",
        "view.setups.column.answer": "Answer",
        "view.setups.column.times": "Times",
        "view.setups.through": "through {last}",
        "view.setups.nothing": "nothing recorded",
        "view.setups.chart": (
            "The length of each recorded answer, in characters, by setup, over "
            "time. The same answer recorded again is a point at the same height; "
            "the table says what each answer was."
        ),
        "view.setups.chart.label": "characters",
        "view.setups.empty": "Nothing recorded for suite {suite} in tenant {tenant}.",
        "view.setups.only": "Only: {filters}",
        "view.not_shown.orphans": "orphans",
        "view.not_shown.detached": "calls whose episode is not among the files",
        "view.not_shown.interrupted": "interrupted episodes",
        "view.not_shown.oversize": "over the ceiling of a recording",
        "view.not_shown.unreadable": "files that are not readable recordings",
        "view.not_shown.undated": "with no recorded_at",
        "view.not_shown": "Not shown",
        "view.title.recorder": "Recorder — {tenant}",
        "view.recorder.size": "Recordings, as written",
        "view.recorder.size.note": "bytes; disk use is higher",
        "view.recorder.ceiling": "Ceiling",
        "view.recorder.ceiling.none": "none read",
        "view.recorder.held": "Recordings held",
        "view.recorder.held.note": "calls {calls} · episodes {episodes}",
        "view.recorder.to_import": "To import",
        "view.recorder.to_import.since": "suite {suite}, since the last import",
        "view.recorder.to_import.never": "suite {suite}, never imported: all of them",
        "view.recorder.not_read": "not read",
        "view.recorder.not_read.note": (
            "read for a suite whose capture file is declared"
        ),
        "view.recorder.state.absent": "no switch file",
        "view.recorder.state.invalid": "switch file invalid",
        "view.recorder.state.on": "recording on",
        "view.recorder.state.off": "recording off",
        "view.recorder.switch": "Switch",
        "view.recorder.writes_to": "Writes to",
        "view.recorder.values": "Values",
        "view.recorder.default": "default",
        "view.recorder.declared": "declared",
        "view.recorder.refused": "Refused",
        "view.recorder.absent": (
            "Without a file, an application records only with DIGLINE_RECORD=1, "
            "and only in development."
        ),
        "view.recorder.stopped": "The recorder stopped at the ceiling.",
        "view.recorder.unreadable": "{count} file(s) that are not recordings",
        # `digline record status`'s sentence, with the suite it is printed
        # under (ADR 0058, 2026-11-05).
        "view.recorder.from_gate": (
            "suite {suite}: {count} from gate runs, kept apart: not listed, "
            "imported or compared"
        ),
        "view.recorder.uncounted": (
            "Not counted: {count} process(es) keep recordings and no counts, so "
            "what was not recorded there is not known."
        ),
        "view.recorder.column.suite": "Suite",
        "view.recorder.column.calls": "Calls",
        "view.recorder.column.inside": "In an episode",
        "view.recorder.column.orphans": "Orphans",
        "view.recorder.column.episodes": "Episodes",
        "view.recorder.column.interrupted": "Interrupted",
        "view.recorder.column.since": "Since the last import",
        "view.recorder.column.not_recorded": "Not recorded",
        "view.recorder.never": "never imported, {count} in all",
        "view.recorder.no_suite": "No suite has recordings in this tenant.",
        # The two writes (ADR 0061 §2). A flag is not translated: it is what the
        # command takes, and the line under the button carries it.
        "view.recordings.column.elect": "Name it",
        "view.import.by": "Your name, the mark each case carries (--by)",
        "view.import.button": "Write the answers named",
        # A partial measurement launched from the page, under --allow-run: the
        # form, the probe, the state, and the marks a partial measurement
        # carries in the lists. (ADR 0081 §1-§7, ADR 0076 §3)
        "view.mark.partial": (
            "a partial measurement, {samples} samples of the cases chosen at "
            "launch: not a run of the suite"
        ),
        "view.case.not_chosen": "not chosen in this partial measurement",
        "view.read_only.runs": (
            "promotes nothing — restart with --allow-promote to promote"
        ),
        "view.read_only.runs.why": (
            "This server launches partial measurements, under --allow-run, and "
            "does not promote: no button on any row, and POST /promote is not a "
            "route on it."
        ),
        "view.launch.title": "Measure a few cases",
        "view.launch.intro": (
            "A partial measurement: the cases you choose, at the samples you "
            "choose. It is not a run of the suite, so promote and compare "
            "refuse it and diff reads it. Nothing is called before the next "
            "page, which says what the run will be and asks you to type back "
            "its count of calls."
        ),
        "view.launch.cases": "Cases",
        "view.launch.samples": "Samples, where the suite asks {samples}",
        "view.launch.min_agreement": (
            "Floor of agreement, only where these samples cannot reach the "
            "suite's (for example 7/10)"
        ),
        "view.launch.button": "Plan the run",
        "view.launch.ceiling": (
            "Every run this page launches stops above {usd} USD, the --max-cost "
            "this server was started with. The form cannot raise it."
        ),
        "view.probe.title": "What this run will be",
        "view.probe.plan": "The calls it plans:",
        "view.probe.estimate": "What it is likely to cost, an estimate, not a ceiling:",
        "view.probe.ceiling": (
            "The ceiling is this server's: the run stops between two cases once "
            "it has measured it spent more than {usd} USD."
        ),
        "view.probe.count": (
            "Type the number of calls to the target, from the line above, to start it"
        ),
        "view.probe.button": "Run it",
        "view.run.title": "The run launched from this page",
        "view.run.none": "No run has been launched from this page since it started.",
        "view.run.running": (
            "Running: {cases} × {samples} samples. Reload this page to read its state."
        ),
        "view.run.done": "Finished: run {run_key}.",
        "view.run.alone": "Read it alone",
        "view.run.diff": (
            "Diff it against {run_key}, the newest partial measurement at the "
            "same samples"
        ),
        "view.run.no_diff": (
            "No other partial measurement at these samples, under this "
            "configuration, to diff it against."
        ),
        "view.run.stopped": "Stopped by the ceiling: {said}.",
        "view.run.resume": (
            "The command that finishes it, which this page does not run:"
        ),
        "view.run.failed": "It did not finish: {why}",
        "view.run.note": (
            "No verdict and no exit code: a partial measurement decides nothing."
        ),
        "view.run.busy": (
            "refused: a run launched from this page is in flight, and the page "
            "launches one at a time. Its state is at /run."
        ),
        "view.run.no_cases": (
            "refused: choose the cases to measure. The page measures a few "
            "cases and never the whole suite."
        ),
        "view.run.whole": (
            "refused: every case at the suite's samples is a run of the suite, "
            "which this page never launches: digline run does it, and promote "
            "reads it."
        ),
        "view.run.ceiling_field": (
            "refused: the ceiling is this server's --max-cost, {usd} USD, and a "
            "form cannot set one."
        ),
        "view.run.samples": (
            "refused: samples is a whole number, and the form carries {value!r}."
        ),
        "view.run.calls": (
            "refused: the count of calls is a whole number, and the form "
            "carries {value!r}."
        ),
        "view.register.title": "Record what you decided about this comparison",
        "view.register.optional": (
            "Optional: the verdict above stands without it. The register keeps "
            "what a person decided about a comparison, and why, in git:"
        ),
        "view.register.note": (
            "A disposition is a person's, and this page writes none. Run one of "
            "these where you commit: it adds a line to the register, which you "
            "commit, and the reason belongs in that commit's message."
        ),
        "view.command.note": (
            "The command that does what the button does. It follows the form as "
            "you fill it in where the page's script runs, and otherwise shows the "
            "form as it was served."
        ),
        "view.switch.title": "Switch the recorder",
        "view.switch.on": "Switch on",
        "view.switch.off": "Switch off",
        "view.switch.production": "production (--production)",
        "view.switch.sample": "sample (--sample)",
        "view.switch.redact": "redact (--redact)",
        "view.switch.ceiling": "ceiling, bytes (--ceiling)",
        "view.switch.interval": "interval, seconds (--interval)",
        "view.write.refused": "Nothing was written. {why}",
        "view.baseline": "baseline",
        "view.column.key": "Run",
        "view.column.aggregate_note": "change against the baseline",
        "view.commit.dirty": "uncommitted changes",
        "view.commit.none": "no commit recorded",
        "view.promote.errored": (
            "{count} case(s) could not be judged, so this run cannot become a "
            "baseline: an error is not a reference."
        ),
        "view.promote.older": (
            "This run was produced under an earlier version of the suite, so it "
            "cannot become a baseline: its scores were obtained under rules "
            "other than the ones in force. It can still be compared."
        ),
        "view.chip.errored": "{count} not judged",
        "view.chip.older_config": "older suite",
        "view.chip.crossing": "artifact held",
        "view.promote.crossing": (
            "A file this suite declares may not leave the perimeter, and a "
            "baseline carries every artifact's text into baselines/, which is "
            "versioned. Change the suite before promoting."
        ),
        "view.chip.nothing_judged": "nothing judged",
        "view.promote.nothing_judged": (
            "This run judged none of the cases its suite measures: it measured "
            "nothing, so it cannot become a baseline."
        ),
        "view.chip.unmeasured": "not measured",
        "view.promote.unmeasured": (
            "What this run measured cannot be stated: a check does not reconcile "
            "with its suite, or a run-level check could not be computed. An error "
            "is not a reference."
        ),
        "view.chip.uncalibrated": "scale lost",
        "view.promote.uncalibrated": (
            "A calibration case fell outside its declared band, so the judge lost "
            "its scale in this run and it cannot become a baseline. Promote a run "
            "whose calibration held."
        ),
        "view.chip.cases_changed": "other cases than the suite's",
        "view.promote.cases_changed": (
            "This run was made with other cases than the suite declares now: "
            "it holds a case the suite no longer declares, or lacks one the "
            "suite added, so it cannot become a baseline as it is. A case the "
            "suite dropped can be left out by name with digline promote "
            "--exclude CASE --by NAME; a case it added needs a new run."
        ),
        "view.chip.contradicted": "contradicts a person",
        "view.promote.contradicted": (
            "The judge contradicted a person's yes or no on a reviewed answer, "
            "and the person's answer is the expected verdict, so this run cannot "
            "become a baseline. Promote a run whose judge agreed with every person."
        ),
        "view.chip.pinned": "pin moved",
        "view.promote.pinned": (
            "A file declared not to change moved, or lost its path, since the "
            "baseline. This page carries no authorisation: compare the run, and "
            "if the change was meant, promote it from the command line, naming "
            "each path with --accepting-pin."
        ),
        "view.chip.refused": "refused",
        "view.promote.unnamed": (
            "The store would refuse to promote this run, for a reason this page "
            "has no marker for yet: digline promote names it."
        ),
        "view.chip.partial": "partial",
        "view.promote.partial": (
            "This run is a partial measurement, the cases and the samples "
            "chosen at launch, so it cannot become a baseline: a reference is "
            "a measurement of the suite. Run the suite."
        ),
        "view.chip.replayed": "replay",
        "view.promote.replayed": (
            "This run judged again the recorded answers of {run_key}, and never "
            "asked the target, so it cannot become a baseline: its interval is "
            "the judge's wobble alone. Promote a run that measured."
        ),
        # The header marker, and the only line in the product that has to teach
        # `--allow-promote`. The flag itself is not localised, for the reason an
        # ISO date is not: the sentence around it is the document, the eight
        # characters are the product. (ADR 0032 §2)
        "view.read_only": "read-only — restart with --allow-promote to promote",
        "view.read_only.why": (
            "This server does not promote: no button on any row, and "
            "POST /promote is not a route on it. Stop it and start "
            "digline view --allow-promote to enable promotion for every run in "
            "the store, for as long as the server is up."
        ),
        "view.action.compare": "Compare",
        "view.action.compare.title": "compare this run with the baseline",
        "view.action.open": "Open",
        "view.action.open.title": (
            "this run on its own: there is no baseline to compare it with yet"
        ),
        "view.action.read": "Read alone",
        "view.action.read.title": (
            "this partial measurement on its own: compare refuses it, because "
            "the baseline measures the whole suite"
        ),
        "view.copy_snippet": "click the line to select it",
        "view.column.created": "Recorded",
        "view.column.env": "Environment",
        "view.column.commit": "Code version",
        "view.column.cases": "Cases",
        "view.column.actions": "Actions",
        # Each run held against the reference, as `digline compare` reads the
        # pair: the code, how many checks got worse beside a 1, `reference`
        # on the baseline's own row, and a comparison that was refused.
        "view.column.against": "Against the reference",
        "view.against.exit": "exits {code}",
        "view.against.worse": "exits 1 · {count} got worse",
        "view.against.reference": "reference",
        "view.against.refused": "not comparable",
        "view.artifacts.stamp": "prompt {sha}",
        "view.artifacts.title": "digest of the {count} file(s) under test in this run",
        "view.column.run": "Run",
        "view.column.votes": "Votes",
        "view.no_runs": "No run has been recorded yet.",
        "view.no_aggregates": "This suite declares no aggregate.",
        # What a list of runs left out (`digline.host.left_out`, #339). True
        # beside a list and beside one case's history alike.
        "left_out.ignored": "ignored: {parts}",
        "left_out.schema": "{count} run(s) at schema {version}",
        "left_out.unreadable": "{count} unreadable file(s)",
        "left_out.migrate": "run `digline migrate` to bring them up to date",
        "left_out.upgrade": "upgrade digline to read the newer ones",
        "left_out.refused": "refused: {count} run(s): {keys}",
        "left_out.more": "and {count} more",
        "left_out.unnamed": (
            "left out without a name: {count} file(s) whose name is not a run key"
        ),
        "left_out.misfiled": (
            "left out for their name: {count} file(s) whose name is not their run's key"
        ),
        "left_out.baseline_refused": "the baseline could not be read: {why}",
        "left_out.baseline_missing": (
            "the run the baseline was promoted from, {run_key}, is not among the "
            "runs read"
        ),
        "view.compare.pick": "Compare",
        "view.compare.against": "against",
        "view.compare.go": "Show",
        "view.compare.same": "A run compared with itself has nothing to report.",
        "view.case.absent": "not in this run",
        "view.case.suspended": "set aside",
        "view.case.title": "How {case_id} was judged, oldest first",
        "view.case.votes_note": (
            "For a sampled check the raw votes are shown beneath the combined "
            "score: that is where judge noise is visible."
        ),
        "view.promote.button": "Keep as reference",
        "view.promote.refused": "Refused: {why}",
        # The runs page when its list cannot be drawn: the baseline, read from
        # the store on its own, still has to reach a person who has just
        # promoted, whom the 303 brings here (friction 59).
        "view.list.unavailable": "The list of runs could not be drawn: {why}",
        "view.baseline.promoted": (
            "The baseline is {run_key}, promoted at {promoted_at}."
        ),
        "view.baseline.is": "The baseline is {run_key}.",
        "view.baseline.none": "This suite has no baseline yet.",
        "view.baseline.unreadable": "The baseline could not be read either: {why}",
        "view.suspend.title": "Set {case_id} aside",
        "view.suspend.reason": "Why is it set aside?",
        "view.suspend.show": "Show the edit",
        "view.suspend.explain": (
            "A suspension lives in the suite, which is code. This page writes "
            "nothing: it produces the line to add, and you commit it — so the "
            "reason travels with the case in the same review as everything else."
        ),
        "view.suspend.needs_reason": (
            "A suspension without a stated reason is a case that disappears "
            "quietly. Write why."
        ),
        # --- the reading (`digline explain`, ADR 0012) ----------------------
        #
        # Every string here is a statement, never an instruction. No modal verb
        # aimed at the reader, and no word about a second run: a reading is of
        # one run and its reference, so "again", "repeats" and "drift" are
        # measurements nobody took here. Both are gates, not conventions.
        "explain.heading.tally": "What ran",
        "explain.heading.settings.compared": "What differed underneath",
        "explain.heading.settings.alone": "How it was set up",
        "explain.heading.checks.compared": "What moved",
        "explain.heading.checks.alone": "What it found",
        # After the facts, in the terminal alone: the judge's words where its
        # samples disagreed or one could not judge. (ADR 0012 §4, amended)
        "explain.heading.judge": "What the judge said, where its samples disagreed",
        # And under it the target's answer, where the run recorded it; then
        # the cases a judged check failed in every sample. (ADR 0012 §4, as
        # amended 2026-12-01)
        "explain.heading.judge.failed": (
            "What the judge said, where it failed every sample"
        ),
        "explain.judge.answer.one": "the answer:",
        "explain.judge.answer.sample": "the answer in sample {sample}:",
        "explain.judge.answer.more": (
            "… ({count} chars more; the whole answer: {command})"
        ),
        "explain.judge.answer.unrecorded": (
            "the answer is not recorded; run with record_responses to read it here"
        ),
        "explain.judge.answer.oversize": (
            "not kept: it was over the recorder's ceiling"
        ),
        "explain.judge.answer.unaligned": "which sample disagreed is not recorded",
        "explain.tally.cases.none": "No case ran.",
        "explain.tally.cases.one": "1 case ran.",
        "explain.tally.cases.many": "{count} cases ran.",
        "explain.tally.checks.none": "No check ran.",
        "explain.tally.checks.one": "1 check ran.",
        "explain.tally.checks.many": "{count} checks ran.",
        "explain.tally.unjudged.none": "Every case could be judged.",
        "explain.tally.unjudged.one": "1 case could not be judged.",
        "explain.tally.unjudged.of.one": (
            "{judged} of {total} cases judged, 1 could not be."
        ),
        "explain.tally.unjudged.of.many": (
            "{judged} of {total} cases judged, {count} could not be."
        ),
        "explain.tally.suspended.none": "No case is suspended.",
        "explain.tally.suspended.one": "1 case is suspended.",
        "explain.tally.suspended.many": "{count} cases are suspended.",
        "explain.tally.within_noise.one": (
            "1 check moved, and the interval its reference measured covers "
            "the movement."
        ),
        "explain.tally.within_noise.many": (
            "{count} checks moved, and the intervals their reference measured "
            "cover the movement."
        ),
        "explain.tally.suite_config.changed": (
            "The suite changed since the reference, so these numbers compare "
            "different rules."
        ),
        "explain.tally.suite_config.unchanged": (
            "The suite's checks are unchanged from the reference."
        ),
        "explain.tally.comparability": (
            "The judge changed: these scores are not comparable with the "
            "reference. The instrument that graded is not the one that graded "
            "the reference, so every difference below is measured on two "
            "scales."
        ),
        "explain.tally.rejudged": (
            "The answers judged here were replayed from a stored run: the "
            "target was not asked anything, so what these numbers measure is "
            "the judging."
        ),
        "explain.tally.rejudged.reviewed": (
            "This is a round on the reviewed answers alone: the judge judged the "
            "ones a stored run holds, and what it says is whether the judge "
            "agrees with the person."
        ),
        "explain.tally.rejudged.suite": (
            "The answers judged here were replayed from a run of suite "
            "'{suite}', paired by case id: the target was not asked anything, so "
            "what these numbers measure is the judging."
        ),
        "explain.tally.canary": (
            "A canary check moved. It is counted in no aggregate, and what its "
            "movement is about is which model answered rather than how well it "
            "answered."
        ),
        # `digline rejudge --judge-samples` (ADR 0024 §5.4). A terminal line,
        # printed after `digline: ` like the planned-calls line, so it starts
        # lower-case and has no full stop. The range never goes without the
        # calibration: a collapsed judge is perfectly repeatable.
        "judged.range": (
            "the judge's own range on these answers is at most {range} across "
            "{count} judgements ({check}, answer {answer} of case {case})"
        ),
        "judged.range.none": (
            "the judge's own range on these answers was not measured: no judged "
            "answer returned two scores"
        ),
        "judged.errored.one": ", and 1 judgement returned no score",
        "judged.errored.many": ", and {count} judgements returned no score",
        "judged.floor": (
            "; measured on recorded answers, which are not a sample of what a "
            "live run produces, so this is a lower bound on the judge's range "
            "in production"
        ),
        "judged.calibration.inside": (
            "; the calibration case {case} scored {score}, inside its declared "
            "band {low}–{high}"
        ),
        "judged.calibration.outside": (
            "; the calibration case {case} scored {score}, outside its declared "
            "band {low}–{high}"
        ),
        "judged.calibration.unjudged": (
            "; the calibration case {case} could not be judged"
        ),
        "judged.calibration.not_applicable": (
            "; the check does not apply to the calibration case {case}"
        ),
        "judged.calibration.none": (
            "; this suite declares no calibration case, and a judge that has "
            "lost its scale reads as perfectly repeatable"
        ),
        "explain.tally.unreconciled.one": (
            "1 check does not reconcile with what the suite asked. This is not "
            "a regression: what the run measured is not known. It is named "
            "below, among the checks that could not be judged."
        ),
        "explain.tally.unreconciled.many": (
            "{count} checks do not reconcile with what the suite asked. This is "
            "not a regression: what the run measured is not known. They are "
            "named below, among the checks that could not be judged."
        ),
        "explain.tally.reference_unreconciled.one": (
            "1 check of the reference does not reconcile with what its suite "
            "asked. What the reference measured is not known, and this "
            "comparison is made against it."
        ),
        "explain.tally.reference_unreconciled.many": (
            "{count} checks of the reference do not reconcile with what its "
            "suite asked. What the reference measured is not known, and this "
            "comparison is made against it."
        ),
        "explain.tally.misnamed.one": (
            "1 check returned a verdict under a name that is not its "
            "assertion's, and it was refused. The assertion is at fault, not "
            "the system under test. It is named below, among the checks that "
            "could not be judged."
        ),
        "explain.tally.misnamed.many": (
            "{count} checks returned a verdict under a name that is not their "
            "assertion's, and they were refused. The assertion is at fault, not "
            "the system under test. They are named below, among the checks "
            "that could not be judged."
        ),
        "explain.tally.calibration.one": (
            "1 calibration case scored outside its declared band: {cases}. The "
            "judged scores in this run are not placed on the scale they are "
            "compared on. It is counted in no aggregate, and the target was not "
            "asked for it."
        ),
        "explain.tally.calibration.many": (
            "{count} calibration cases scored outside their declared bands: "
            "{cases}. The judged scores in this run are not placed on the scale "
            "they are compared on. They are counted in no aggregate, and the "
            "target was not asked for them."
        ),
        # The report's section, in a clause: the case, the check, the score,
        # and which side of which band. (ADR 0024 §4.5)
        "explain.tally.calibration.case": (
            "{case} for {check} at {score}, {side} {low}–{high}"
        ),
        "explain.side.above": "above",
        "explain.side.below": "below",
        "explain.tally.reviewed.one": (
            "{said}, and the case fails: {cases}. It is counted in no "
            "aggregate, and the target was not asked for it."
        ),
        "explain.tally.reviewed.many": (
            "{said}, and each fails: {cases}. They are counted in no "
            "aggregate, and the target was not asked for them."
        ),
        "explain.tally.reviewed.passed_no": (
            "{case} for {check}, passed where the person said no"
        ),
        "explain.tally.reviewed.failed_yes": (
            "{case} for {check}, failed where the person said yes"
        ),
        "explain.tally.on_the_line.one": (
            "1 check measured a band that covers its own threshold, so which "
            "side it landed on is a property of the samples that were drawn."
        ),
        "explain.tally.on_the_line.many": (
            "{count} checks measured a band that covers their own threshold, so "
            "which side they landed on is a property of the samples that were "
            "drawn."
        ),
        # A judged check on a case whose verdict is not firm: its samples
        # split, or its mean within a margin of its threshold. (P-1685)
        "explain.tally.uncertain.one": (
            "1 judged check on a case is uncertain, and its verdict could have "
            "gone the other way: {cases}."
        ),
        "explain.tally.uncertain.many": (
            "{count} judged checks on cases are uncertain, and their verdicts "
            "could have gone the other way: {cases}."
        ),
        "explain.uncertain.case": "{case} · {check}: {why}",
        "explain.uncertain.split": (
            "the samples did not all agree, {agreement} of them on the majority verdict"
        ),
        "explain.uncertain.split.errored": (
            "the samples did not all agree, {agreement} of them on the majority "
            "verdict and {errored} that could not judge"
        ),
        "explain.uncertain.near": (
            "the mean {score} is within {margin} of the threshold {threshold}, {source}"
        ),
        "explain.uncertain.margin.declared": "the check's tolerance",
        "explain.uncertain.margin.default": (
            "a margin of {margin}, because the check declares no tolerance"
        ),
        "explain.uncertain.and": "; and ",
        "section.uncertain": "Uncertain verdicts",
        "uncertain.moves_nothing": (
            "These verdicts move no exit code and change no verdict."
        ),
        "uncertain.also_worse": (
            ". This check also got worse compared with the reference, and that, "
            "not the uncertainty, is what exits 1: see {section}."
        ),
        "section.unfailed": "What passing every sample does not rule out",
        "unfailed.run": (
            "{total} of {total} samples passed: that does not rule out a "
            "per-sample failure rate up to {rate} % at 95 %."
        ),
        "unfailed.cases.one": (
            "{cases} passed {samples} of {samples} sample(s): that does not rule "
            "out a per-sample failure rate up to {rate} % at 95 % for it."
        ),
        "unfailed.cases.many": (
            "{count} cases passed {samples} of {samples} sample(s) each ({cases}): "
            "for any one of them that does not rule out a per-sample failure "
            "rate up to {rate} % at 95 %."
        ),
        "explain.tally.denominator_moved.one": (
            "1 run-level check was measured over a different number of cases "
            "than the reference it is set beside, so the two are not the same "
            "measurement and neither is a movement of the other."
        ),
        "explain.tally.denominator_moved.many": (
            "{count} run-level checks were measured over a different number of "
            "cases than the reference they are set beside, so the two are not "
            "the same measurement and neither is a movement of the other."
        ),
        "explain.check.on_the_line": (
            " The band this run measured covers the threshold, so which side it "
            "landed on is a property of the samples that were drawn."
        ),
        # `{name}` is a configuration field, and outside `OBSERVED_FIELDS` it
        # is what this run **sent**. "Answered with" made an execution claim
        # out of it — the one ADR 0020 §3 row 7 forbids, since a sent id says
        # what was asked for and not what answered. The `.observed` variants
        # carry the fields a provider reported, where "reported" is the verb
        # `config.change.*.observed` already uses for the same reason.
        "explain.setting.target.changed": (
            "The system under test was configured with {name} {after}; the "
            "reference with {before}."
        ),
        "explain.setting.target.changed.observed": (
            "The system under test reported {name} {after}; the reference "
            "reported {before}."
        ),
        # `.recorded`: the name is a token, so whether it was sent or reported
        # cannot be told, and "recorded" is true of both. (#275)
        "explain.setting.target.changed.recorded": (
            "The system under test recorded {name} {after}; the reference "
            "recorded {before}."
        ),
        "explain.setting.target.new": (
            "The system under test recorded {name} {after}, which the "
            "reference did not record."
        ),
        "explain.setting.target.missing": (
            "The reference recorded {name} {before}; this run recorded none."
        ),
        "explain.setting.target.unknown": (
            "Whether {name} changed is not known: one side did not record it, "
            "or it was withheld."
        ),
        "explain.setting.judge.changed": (
            "The judge was configured with {name} {after}; the reference's "
            "judge with {before}."
        ),
        "explain.setting.judge.changed.observed": (
            "The judge reported {name} {after}; the reference's judge "
            "reported {before}."
        ),
        "explain.setting.judge.changed.recorded": (
            "The judge recorded {name} {after}; the reference's judge "
            "recorded {before}."
        ),
        "explain.setting.judge.new": (
            "The judge recorded {name} {after}, which the reference did not record."
        ),
        "explain.setting.judge.missing": (
            "The reference's judge recorded {name} {before}; this run recorded none."
        ),
        "explain.setting.judge.unknown": (
            "Whether the judge's {name} changed is not known: one side did not "
            "record it, or it was withheld."
        ),
        "explain.setting.judge.added": (
            "{after} graded this run and did not grade the reference."
        ),
        "explain.setting.judge.removed": (
            "{before} graded the reference and did not grade this run."
        ),
        # The rules that moved, beside the things under test. ADR 0028 §4: the
        # direction is in the sentence, because a reader who is shown
        # `0.6 -> 0.5` and no verb has been shown a number and not a fact.
        "explain.setting.rule.changed.loosened": (
            "{name} moved from {before} to {after}, which is a looser bar than "
            "the reference was approved under."
        ),
        "explain.setting.rule.changed.tightened": (
            "{name} moved from {before} to {after}, which is a stricter bar "
            "than the reference was approved under."
        ),
        # No verb, for a rule whose movement has no direction: `samples` on a
        # run-level aggregate, whose floor is outside ADR 0050. A case's
        # `samples` and the floor's width take `.tightened` or `.loosened`
        # above. (ADR 0028 §4, as amended 2026-10-15; ADR 0050, the passenger
        # rule, amended 2026-10-21)
        "explain.setting.rule.changed": "{name} moved from {before} to {after}.",
        "explain.setting.rule.new.tightened": (
            "{name} is a check this run was held to and the reference was not."
        ),
        "explain.setting.rule.new.new_group": (
            "{name} gates a group the reference did not have. The aggregate was "
            "already gated per group, so a case was labelled rather than a rule "
            "rewritten."
        ),
        "explain.setting.rule.new.now_grouped": (
            "{name} is here because this aggregate is now gated per group, "
            "which the reference was not."
        ),
        "explain.setting.rule.missing.loosened": (
            "{name} no longer applies; the reference was held to it."
        ),
        "explain.setting.rule.unknown": (
            "Whether {name} changed is not known: one side did not record it."
        ),
        "explain.setting.rule.unnameable": (
            "The agreement floor is not recorded in a run, so whether it moved "
            "cannot be told from these two."
        ),
        "explain.setting.artifact.changed": "{name} changed: {tally}.",
        "explain.setting.artifact.changed.untallied": "{name} changed.",
        "explain.setting.artifact.new": (
            "{name} is under test in this run and was not in the reference."
        ),
        "explain.setting.artifact.missing": (
            "{name} was under test in the reference and is not in this run."
        ),
        "explain.setting.artifact.unknown": (
            "{name} is under test; its contents are not included, so whether "
            "it changed is not known."
        ),
        "explain.setting.target.alone": (
            "The system under test was configured with {name} {after}."
        ),
        "explain.setting.target.alone.observed": (
            "The system under test reported {name} {after}."
        ),
        "explain.setting.judge.alone": (
            "The judge was configured with {name} {after}."
        ),
        "explain.setting.judge.alone.observed": ("The judge reported {name} {after}."),
        "explain.setting.target.alone.recorded": (
            "The system under test recorded {name} {after}."
        ),
        "explain.setting.judge.alone.recorded": ("The judge recorded {name} {after}."),
        "explain.setting.target.alone.withheld": (
            "The system under test recorded {name}; the value is not included."
        ),
        "explain.setting.judge.alone.withheld": (
            "The judge recorded {name}; the value is not included."
        ),
        "explain.setting.artifact.alone": "{name} was under test.",
        "explain.setting.artifact.alone.withheld": (
            "{name} was under test; its contents are not included."
        ),
        "explain.check.regressed": (
            "{where} got worse: {before} to {now}, a drop of {delta}."
        ),
        "explain.check.improved": (
            "{where} got better: {before} to {now}, a rise of {delta}."
        ),
        # The line the tally above it was contradicting: this one says the
        # same thing about the same check, so a reader is not asked to decide
        # which of two sentences to believe. (the delta-pass over 0.15.1)
        "explain.check.incomparable": (
            "{where}: measured over {considered} cases here and "
            "{reference_considered} in the reference, so {before} and {now} "
            "are not a movement of one another."
        ),
        # (ADR 0078 §5)
        "explain.check.common": (
            "{where}, on the {cases} cases both runs judged: {before} → {now} "
            "(whole runs: {whole_before} over {reference_considered} → "
            "{whole_now} over {considered})."
        ),
        "explain.check.unchanged": (
            "{where} moved from {before} to {now}, inside the tolerance the "
            "suite declares."
        ),
        "explain.check.within_noise": (
            "{where} moved from {before} to {now}, inside the interval its "
            "reference measured."
        ),
        "explain.check.within_noise.mean": (
            "{where} moved from {before} to {now}, inside the noise floor "
            "its reference's samples give, {noise}."
        ),
        "explain.check.new": (
            "{where} was checked here and is not in the reference, so there is "
            "nothing to hold it against."
        ),
        "explain.check.missing": (
            "{where} is in the reference and was not checked here."
        ),
        "explain.check.errored": "{where} could not be judged.",
        "explain.check.not_applicable": (
            "{where} does not apply, so it checked nothing there."
        ),
        "explain.check.stopped_applying.pass": (
            "{where} stopped applying: it passed in the reference at {before}, "
            "and does not apply here."
        ),
        "explain.check.stopped_applying.fail": (
            "{where} stopped applying: it failed in the reference at {before}, "
            "and does not apply here. The failure is gone because the case no "
            "longer reaches the rule, not because the rule is kept."
        ),
        "explain.check.started_applying.pass": (
            "{where} started applying: it did not apply in the reference, and "
            "passes here at {now}."
        ),
        "explain.check.started_applying.fail": (
            "{where} got worse: it did not apply in the reference, and fails "
            "here at {now}."
        ),
        "explain.check.not_compared.run": (
            "{where} was not compared: the check it counts applied to no case in "
            "this run, and the reference's figure is {before}."
        ),
        "explain.check.not_compared.reference": (
            "{where} was not compared: the check it counts applied to no case in "
            "the reference, and this run's figure is {now}."
        ),
        "explain.tally.not_applicable.one": (
            "1 check did not apply to its case. It neither passed nor failed."
        ),
        "explain.tally.not_applicable.many": (
            "{count} checks did not apply to their cases. They neither passed "
            "nor failed."
        ),
        "explain.tally.not_applicable.all": (
            "No check applied to any case, so nothing was judged."
        ),
        "explain.check.failing": "{where} is under its bar at {now}.",
        "explain.check.contradicted.no": (
            "{where} passed at {now}, and a person said no to the answer: the "
            "judge contradicts the person, and the case fails."
        ),
        "explain.check.contradicted.yes": (
            "{where} failed at {now}, and a person said yes to the answer: the "
            "judge contradicts the person, and the case fails."
        ),
        "explain.check.contradicted.steps": (
            "{where} failed at {now}, and a person said yes to the turn: its "
            "steps contradict the person, and the case fails."
        ),
        "explain.check.suspended": (
            "The case {case} was set aside, so nothing was measured on it. The "
            "stated reason is not carried here."
        ),
        "explain.check.suspended.stated": (
            "The case {case} was set aside, so nothing was measured on it. The "
            "suite states why: {reason}"
        ),
        "explain.where.run": "the whole run",
        "explain.bar": " The bar is {threshold}.",
        "explain.noise.beyond": (
            " That is outside the interval its reference measured, {noise}."
        ),
        "explain.noise.beyond.mean": (
            " That is outside the noise floor its reference's samples give, {noise}."
        ),
        "explain.nothing": "Nothing in this group.",
        # `digline log` (ADR 0020). The multi-run vocabulary is this reading's
        # whole subject, so it is allowed here; advice is not, and neither is
        # "likely", which belongs to the canary.
        "log.heading": (
            "tenant {tenant} · {suite} · {count} run(s) read in this store, "
            "{first} to {last}"
        ),
        "log.empty": (
            "tenant {tenant} · {suite} · no run read in this store, in this window."
        ),
        "log.window": "Window: {since} to {until}.",
        "log.window.open": "…",
        "log.not_read.schema": "{count} run(s) at schema {version} were not read.",
        "log.not_read.unreadable": "{count} file(s) could not be read.",
        # A run the scan passed and the store refused. `digline list` names
        # each one and why; this reading only counts them. (#314)
        "log.not_read.refused": (
            "{count} run(s) were refused by the store and not read: "
            "`digline list` names them."
        ),
        # A run the baseline or the register names, and the scan did not read:
        # absent or unreadable, never said to be removed. Only said where one
        # of the two records it — a run neither names leaves no trace. (#287)
        "log.not_read.on_record": (
            "{count} run(s) named by the baseline or the register were not read "
            "here: {before} before the first run read, {after} after the last."
        ),
        "log.not_read.on_record.none_read": (
            "{count} run(s) named by the baseline or the register were not read here."
        ),
        "log.span.unread": "; {count} run(s) on record inside it were not read",
        "log.roll.unread": (
            "{count} run(s) on record between them were not read, so what they "
            "recorded is not known."
        ),
        "log.side.target": "Target",
        "log.side.judge": "Judge",
        "log.span": "  {sighting} — {first} to {last}, {runs} run(s){environments}",
        "log.environments": " ({environments})",
        # `reported as`, never `answered as`. `resolved_model` is in
        # `OBSERVED_FIELDS` — what a provider **reported** rather than what
        # the target **sent** — and `config.change.*.observed` has said
        # "reported" about that same field since ADR 0005 §9. This surface
        # said "answered" about it, so one field had two verbs in two
        # renderings. An id that differs from the one we sent is more than
        # an echo and still only what the provider told us.
        "log.sighting.answered": "{who}, reported as {answered}",
        "log.sighting.absent": "{who}: {absence}",
        "log.absence.declared_nothing": "declared no configuration",
        "log.absence.no_instrument": "no judge",
        "log.absence.several_judges": "several judges; no single answering model",
        # Row 8: names no token. A token tells a terminal's reader nothing, and
        # two printed side by side invite matching them by eye. (ADR 0020 §3,
        # amended 2026-10-03)
        "log.absence.projected": (
            "the configuration is projected, so who was asked and what answered "
            "are tokens that only the name table can read"
        ),
        "log.absence.withheld": ("the answering model is withheld at a named endpoint"),
        "log.absence.not_reported": "no answering model was reported",
        "log.absence.not_recorded": (
            "not recorded: the document does not name its writer"
        ),
        # Row 7, stated as a fact and never as a diagnosis: an honest provider
        # may return the id it was sent. (ADR 0020 §3)
        "log.absence.echoed": (
            "the endpoint echoed the requested id, so what answered is not identified"
        ),
        "log.canary_only": (
            "Where what answered is not identified, only a canary sees whether "
            "the model's behaviour changed."
        ),
        "log.replay": (
            "{run} re-judged {source} and asked the target nothing; it is not "
            "counted as a sighting of the target."
        ),
        "log.rolls.none": "No roll recorded.",
        "log.roll": (
            "{side}: {sent} reported {before} last at {last_before}, and "
            "{after} first at {first_after}."
        ),
        "log.roll.silence": (
            "{count} run(s) between them recorded no answering model."
        ),
        "log.reference": (
            "Reference {run}, recorded {created_at}, approved {promoted_at}."
        ),
        "log.reference.undated": (
            "Reference {run}, recorded {created_at}; when it was approved was "
            "not recorded."
        ),
        "log.reference.none": "No reference is approved for this suite.",
        "log.reference.side": "  {side}: {sighting}",
        # The spread: how much the suite moved between runs (ADR 0024 §7).
        # *Across* and *runs* are multi-run words, which this reading alone is
        # permitted. No advice word, and no *likely*.
        "log.spread.heading": "Run-to-run spread",
        "log.spread.none": (
            "  This suite declares no run-level check, so there is nothing to "
            "read across runs."
        ),
        # Read off the runs, so with none it says that and stops. The sentence
        # above is a claim about the *suite*, and against an empty store it was
        # false — `scout-judge` declares four run-level checks and the reading
        # said it declared none. (ADR 0024 §7.1)
        "log.spread.no_runs": (
            "  No run was read in this store, in this window, so there is "
            "nothing to read across runs. Whether this suite declares a "
            "run-level check is not something this reading can say: it reads "
            "the runs, and there are none."
        ),
        # The other two causes, and neither is a statement about the suite.
        # "Silent on a flip" is *do not report a range*, not print nothing:
        # naming the flip is not printing an interval.
        # (ADR 0024 §7.5, amended 2026-09-22)
        "log.spread.flipped": (
            "  {count} run-level check(s) changed status against the "
            "reference, so no range is read for them: a changed status carries "
            "no interval."
        ),
        "log.spread.scoreless": (
            "  {count} run-level check(s) recorded no score, so there is no "
            "range to read for them."
        ),
        # A flip that cannot be ruled out carries no interval either: the
        # reference names its checks by tokens. (ADR 0024 §7.5, amended
        # 2026-10-03)
        "log.spread.projected": (
            "  The reference is projected, so its run-level checks are named by "
            "tokens and cannot be paired with these {count}. Whether one "
            "changed status against it is not known, so no range is read for "
            "them: a changed status carries no interval."
        ),
        "log.spread.set": (
            "  Across {count} comparable run(s) in this store, in this window — "
            "the latest not among them{excluded}."
        ),
        # The verb is carried **once, by the clause**, and every reason after
        # it is a bare counted phrase. It used to sit on `rejudged` alone, so a
        # reading whose exclusions began with any other reason ended in a
        # verbless fragment — "; 3 as not fully judged." — which is what
        # scout's store printed. (ADR 0024 §7.4, amended 2026-09-22)
        "log.spread.excluded": "; excluded: {excluded}",
        "log.spread.excluded.rejudged": "{count} re-judged",
        "log.spread.excluded.partial": "{count} partial measurements",
        "log.spread.excluded.unjudged": "{count} not fully judged",
        "log.spread.excluded.scale_lost": "{count} uncalibrated",
        "log.spread.excluded.config_hash": "{count} measuring other rules",
        "log.spread.excluded.population": "{count} counting other cases",
        "log.spread.excluded.artifacts": "{count} testing another prompt",
        "log.spread.excluded.target_config": "{count} asking another system",
        "log.spread.excluded.judge_config": ("{count} grading with another instrument"),
        "log.spread.excluded.config_unrecorded": (
            "{count} where only one of the two runs recorded its configuration"
        ),
        "log.spread.excluded.identity": ("{count} where another model was reported"),
        "log.spread.unidentified": (
            "  {count} of the {total} run(s) did not identify the answering model."
        ),
        "log.spread.commits": "  The counted runs were written at {count} commit(s).",
        "log.spread.versions": "  Written by digline {versions}.",
        "log.spread.range": (
            "  {name}: the latest run scored {latest} against the reference's "
            "{reference}, a difference of {difference}. {name} ranged {low} to "
            "{high} across the counted runs."
        ),
        "log.spread.range.alone": (
            "  {name}: the latest run scored {latest}. {name} ranged {low} to "
            "{high} across the counted runs."
        ),
        "log.spread.no_comparable": (
            "  {name}: no run in this store was measured the same way, so there "
            "is no range to read."
        ),
        "log.spread.within": (
            "    Within the latest run, the same aggregate per sample ranged "
            "{low} to {high} — a different measurement, not comparable with the "
            "range above."
        ),
        # Withheld because the statistic cannot carry it, never pending a
        # number: a min-max range is monotone in N, so it cannot converge and
        # falling outside it names a value not seen before. The sentence says
        # what the range is instead of what it lacks.
        # (ADR 0024 §7.4, amended 2026-09-22)
        "log.spread.floor": (
            "  Whether the latest score is inside this spread is not stated: a "
            "range describes the runs it read and cannot carry that clause. A "
            "value under the low or over the high widens the range, so falling "
            "outside it names a score not seen before, not a change."
        ),
        # The register's section of the same reading (ADR 0021 §8).
        "log.register.heading": "Dispositions recorded",
        "log.register.none": "  No disposition is recorded for this suite.",
        "log.register.unreadable": (
            "  The register could not be read, so no disposition is shown."
        ),
        "log.register.torn": (
            "  The register's last line is incomplete and was not read."
        ),
        "log.register.reference": "  Against reference {run}:",
        "log.register.entry": (
            "    {recorded_at} · {disposition}: {run}, exit {exit_code} — "
            "{regressed} worse, {improved} better, {unjudged} not judged"
        ),
        "log.disposition.accepted": "accepted",
        "log.disposition.rejected": "rejected",
        "log.disposition.unsure": "unsure",
    },
    "it": {
        "document.title": "Rapporto di valutazione — {suite}",
        "header.tenant": "Cliente",
        "header.suite": "Suite",
        "header.environment": "Questa esecuzione",
        "header.baseline_environment": "Riferimento",
        "header.commit": "Versione del codice",
        "header.cost": "Costo di questa esecuzione",
        "header.cost.value": "target {target} · giudice {judge}",
        "header.cost.usd": "{usd} USD",
        "header.cost.unknown": "non noto",
        "header.cost.at_least": "almeno {usd} USD: non ogni chiamata è stata vista",
        "header.cost.at_least_unrecorded": (
            "almeno {usd} USD: non è registrato se ogni chiamata sia stata vista"
        ),
        "header.cost.unrecorded": (
            "non registrato: scritto come funzione, non riporta a digline né "
            "chiamate né costo"
        ),
        "header.dirty": (
            " — erano presenti modifiche non committate, quindi questa "
            "esecuzione non è riproducibile dal repository"
        ),
        "header.redacted": "Contenuti omessi",
        "header.redacted.value": "Questo rapporto è prodotto da dati redatti.",
        "header.projected": "Nomi sostituiti",
        "header.projected.value": (
            "I nomi in questo rapporto (di casi, controlli, gruppi, file, "
            "parametri di configurazione e loro valori testuali, e del giudice) "
            "sono sostituiti da stringhe di 22 caratteri. Numeri, esiti e date "
            "sono come misurati. I nomi sono conservati dal titolare dei dati, "
            "e solo lì una stringa può tornare al nome che rappresenta: per "
            "conoscerne uno, va chiesto al titolare dei dati."
        ),
        "header.promoted": "Riferimento approvato",
        "header.baseline_key": "Chiave del riferimento",
        "summary.against": "tenant {tenant}, rispetto alla baseline {reference}",
        "header.rejudged": "Risposte riascoltate da",
        "answers.title": "Che cosa ha risposto il sistema",
        "answers.note": (
            "Registrate perché questa suite lo ha chiesto. Restano in questo "
            "repository: un documento prodotto per chi sta fuori porta i "
            "verdetti, non le risposte."
        ),
        "answers.column.case": "Caso",
        "answers.column.input": "Domanda",
        "answers.column.output": "Risposta",
        "answers.column.latency": "Tempo del target, ms",
        "answers.latency.unrecorded": "non registrato",
        "noreference.title": "Nessun riferimento con cui confrontare",
        "noreference.sentence": (
            "Questa è l'esecuzione così come è stata misurata. Se sia "
            "peggiorata è una domanda che richiede un riferimento approvato: "
            "questo documento non risponde a quella domanda."
        ),
        "partialalone.title": "Non confrontata con il riferimento",
        "partialalone.sentence": (
            "Questa è una misura parziale, quindi è letta da sola: compare la "
            "rifiuta, perché il riferimento misura la suite intera. Per "
            "confrontare, esegui la suite intera, digline run senza --case e "
            "--samples, e confronta quell'esecuzione."
        ),
        "roundalone.title": "Non confrontata con il riferimento",
        "roundalone.sentence": (
            "Questo è un giro sulle risposte riviste, quindi è letto da solo: "
            "dice se il giudice è d'accordo con la persona, e compare lo "
            "rifiuta, perché il riferimento misura la suite."
        ),
        "kindalone.title": "Non confrontata con il riferimento",
        "kindalone.sentence": (
            "Il riferimento è di un altro tipo, quindi questa esecuzione è letta "
            "da sola: una delle due ha chiesto le risposte al sistema, l'altra "
            "ha giudicato risposte date prima dell'esecuzione. compare rifiuta "
            "la coppia."
        ),
        "tally.regressed": "peggiorati",
        "tally.not_compared": "non confrontati",
        "tally.errored": "non giudicabili",
        "tally.new": "aggiunti",
        "tally.missing": "rimossi",
        "tally.improved": "migliorati",
        "tally.unchanged": "invariati",
        "runtally.cases": "casi",
        "runtally.checks": "controlli",
        "runtally.unjudged": "casi non giudicati",
        "runtally.suspended": "casi messi da parte",
        "runtally.asked_nothing": "casi a cui nessun controllo è posto",
        "runtally.not_applicable": "controlli che non si applicano",
        "answer.question": "È peggiorato?",
        "answer.yes": "Sì",
        "answer.no": "No",
        "answer.exit": (
            "Codice di uscita {code}: quello che digline compare e digline "
            "report restituiscono per questa coppia."
        ),
        "answer.decides.worse": (
            "Che cosa lo decide: i controlli sotto {section}. Se ciascuno passa "
            "adesso è detto sulla sua riga, e i verdetti incerti si leggono "
            "sotto {uncertain}. Nessuno dei due muove il codice di uscita."
        ),
        "answer.decides.other": (
            "Che cosa lo decide: quello che dice la frase qui sotto. Se un "
            "controllo passa adesso, e i verdetti sotto {uncertain}, non "
            "muovono nessun codice di uscita."
        ),
        "answer.cause.canary_moved": (
            "Una sentinella si è mossa, e questo fa uscire con 1 in qualunque "
            "direzione si sia mossa: questa misura non è affidabile, perché il "
            "modello che ha risposto può non essere quello con cui è stato "
            "misurato il riferimento. Non dice che il sistema è peggiorato."
        ),
        "answer.cause.canary_dropped": (
            " Il suo punteggio è sceso, quindi è contata fra i controlli peggiorati."
        ),
        "answer.cause.contradicted": (
            "Il giudice ha contraddetto una persona, e questo fa uscire con 1: il "
            "verdetto della persona è quello atteso, quindi quello che dice questo "
            "giudice non è affidabile finché il disaccordo non è stato letto."
        ),
        "answer.tally.system": "I controlli del sistema, sentinelle comprese:",
        "answer.tally.judge": "Il giudice, contato a parte:",
        "tally.contradicted": "risposte riviste in cui ha contraddetto una persona",
        "exit_one.said": "{code} ({why})",
        "exit_one.worse": "un controllo è peggiorato",
        "exit_one.canary_moved": (
            "una sentinella si è mossa, quindi la misura non è affidabile"
        ),
        "exit_one.contradicted": "il giudice ha contraddetto una persona",
        "exit_one.unrecorded": "il motivo non è stato registrato",
        "detail.now.pass": " Adesso passa.",
        "detail.now.fail": " Adesso fallisce.",
        "detail.also_uncertain": " Il suo verdetto è anche incerto: vedi {section}.",
        "fact.worse.none": "Nulla è peggiorato rispetto al riferimento.",
        "fact.worse.one": "1 controllo è peggiorato rispetto al riferimento.",
        "fact.worse.many": "{count} controlli sono peggiorati rispetto al riferimento.",
        "fact.worse.judge.beside.one": (
            "Nessun controllo del sistema è peggiorato rispetto al riferimento, "
            "ma 1 controllo che misura il giudice è passato da superato a "
            "fallito."
        ),
        "fact.worse.judge.beside.many": (
            "Nessun controllo del sistema è peggiorato rispetto al riferimento, "
            "ma {count} controlli che misurano il giudice sono passati da "
            "superato a fallito."
        ),
        "fact.worse.judge.alone.one": (
            "1 controllo che misura il giudice è passato da superato a fallito "
            "rispetto al riferimento; nessun controllo del sistema è stato "
            "confrontato."
        ),
        "fact.worse.judge.alone.many": (
            "{count} controlli che misurano il giudice sono passati da superato "
            "a fallito rispetto al riferimento; nessun controllo del sistema è "
            "stato confrontato."
        ),
        "fact.tolerance_fraction": (
            "{check}: tolleranza {written} su {counted} casi contati. Scritta "
            "come frazione di {cases} casi, ne ammette {allows} di questi "
            "{counted}, non {count}."
        ),
        "fact.improved.one": "1 controllo è migliorato.",
        "fact.improved.many": "{count} controlli sono migliorati.",
        "fact.commits": (
            "Le due esecuzioni sono state fatte a commit diversi ({reference} → {run})."
        ),
        "fact.unpaired.one": (
            "1 controllo non è stato confrontato, perché il riferimento e questa "
            "esecuzione hanno un controllo diverso sotto il suo nome: {pairs}. "
            "Se sia stato modificato o sostituito, i due documenti non possono "
            "dirlo."
        ),
        "fact.unpaired.many": (
            "{count} controlli non sono stati confrontati, perché il riferimento "
            "e questa esecuzione hanno un controllo diverso sotto ciascun "
            "nome:\n{pairs}\nSe ciascuno sia stato modificato o sostituito, i "
            "due documenti non possono dirlo."
        ),
        "fact.unpaired.step": (
            "Se il cambiamento era voluto, rendi questa esecuzione il riferimento "
            "per confrontarli di nuovo: digline promote --suite <suite> --run "
            "{run} --replacing {reference}."
        ),
        "fact.unpaired.step.rejudged": (
            "Se il cambiamento era voluto, esegui la suite con queste verifiche e "
            "rendi quell'esecuzione il riferimento per confrontarli di nuovo: "
            "questa esecuzione è un nuovo giudizio, che non può esserlo. digline "
            "run --suite <suite>, poi digline promote --suite <suite> --run "
            "CHIAVE --replacing {reference}, con CHIAVE la chiave che quella "
            "esecuzione stampa."
        ),
        "fact.unpaired.pair": (
            "{case} · {check}, {before} nel riferimento e {after} qui"
        ),
        "fact.unpaired.moved": ", {field} {before} → {after}",
        "fact.unpaired.field.threshold": "soglia",
        "fact.unpaired.field.tolerance": "tolleranza",
        "fact.unpaired.state.pass": "superato a {score}",
        "fact.unpaired.state.fail": "non superato a {score}",
        "fact.unpaired.state.error": "in errore a {score}",
        "fact.unpaired.state.pass.unscored": "superato senza punteggio",
        "fact.unpaired.state.fail.unscored": "non superato senza punteggio",
        "fact.unpaired.state.error.unscored": "in errore senza punteggio",
        "fact.unpaired.state.not_applicable.unscored": "non applicabile",
        "fact.denominator_moved.one": (
            "1 controllo di run è stato misurato su un numero di casi diverso "
            "dal riferimento: non è un confronto."
        ),
        "fact.denominator_moved.many": (
            "{count} controlli di run sono stati misurati su un numero di casi "
            "diverso dal riferimento: non sono confronti."
        ),
        "fact.noise.one": "1 controllo si è mosso entro il rumore.",
        "fact.noise.many": "{count} controlli si sono mossi entro il rumore.",
        "fact.nothing_judged": (
            "Nessuno dei casi che questa suite misura è stato giudicato: questa "
            "run non può dire se qualcosa è peggiorato."
        ),
        "fact.nothing_judged.awaiting": (
            "Ogni caso che questa suite misura è una risposta in attesa del "
            "verdetto di una persona, e nessuna è in un gate: nulla è stato "
            "giudicato e questa run non può dire se qualcosa è peggiorato."
        ),
        "fact.nothing_judged.not_applicable": (
            "Nessun controllo si applica ai casi che questa suite misura: nulla "
            "è stato giudicato e questa run non può dire se qualcosa è "
            "peggiorato."
        ),
        "fact.session_not_green": (
            "{suite}: digline esce con {code}, quindi questa sessione non "
            "finisce verde."
        ),
        "fact.row_missing.case": "la suite non dichiara più questo caso",
        "fact.row_missing.check": "la suite non dichiara più questo controllo",
        "fact.row_missing.unrecorded": (
            "l'esecuzione archiviata non ha un verdetto per questo controllo: "
            "ripeti l'esecuzione, o passa --digline-run"
        ),
        "fact.errored_checks.one": "1 controllo non ha potuto essere eseguito.",
        "fact.errored_checks.many": (
            "{count} controlli non hanno potuto essere eseguiti."
        ),
        "fact.contradicted.one": (
            "il giudice ha contraddetto una persona su 1 risposta rivista"
        ),
        "fact.contradicted.many": (
            "il giudice ha contraddetto una persona su {count} risposte riviste"
        ),
        "fact.contradicted.steps.one": (
            "un controllo sui passi ha contraddetto una persona su {answers}: {checks}"
        ),
        "fact.contradicted.steps.many": (
            "dei controlli sui passi hanno contraddetto una persona su "
            "{answers}: {checks}"
        ),
        "fact.contradicted.answers.one": "1 risposta rivista",
        "fact.contradicted.answers.many": "{count} risposte riviste",
        "fact.contradicted.step_check": "{check}, sul caso {case}",
        "fact.unjudged.none": "Tutti i casi sono stati giudicati.",
        "fact.unjudged.one": "1 caso non è stato possibile giudicarlo.",
        # A label and a colon rather than "{judged} casi giudicati": the
        # participle would have to agree with the number, and "1 casi" is the
        # sort of thing a reader stops trusting the rest of the page for.
        "fact.unjudged.of.one": (
            "Casi giudicati: {judged} su {total}; 1 non è stato possibile giudicarlo."
        ),
        "fact.unjudged.of.many": (
            "Casi giudicati: {judged} su {total}; {count} non è stato possibile "
            "giudicarli."
        ),
        "fact.suspended.none": "Nessun caso è sospeso.",
        "fact.suspended.one": "1 caso è sospeso.",
        "fact.suspended.many": "{count} casi sono sospesi.",
        "fact.config.changed": (
            "La suite è cambiata rispetto al riferimento, quindi questi numeri "
            "confrontano regole diverse."
        ),
        "fact.config.unchanged": (
            "I controlli della suite sono invariati rispetto al riferimento."
        ),
        "fact.artifacts.unchanged": (
            "I file in prova sono gli stessi del riferimento."
        ),
        "fact.artifacts.one": "1 file in prova è cambiato rispetto al riferimento.",
        "fact.artifacts.unknown": (
            "I file in prova non sono inclusi, quindi non si sa se siano cambiati."
        ),
        "fact.artifacts.many": (
            "{count} file in prova sono cambiati rispetto al riferimento."
        ),
        "fact.pinned.one": ("Di questi, 1 era dichiarato immutabile, ed è cambiato."),
        "fact.pinned.many": (
            "Di questi, {count} erano dichiarati immutabili, e sono cambiati."
        ),
        "fact.pinned.unchecked.one": (
            "1 file dichiarato immutabile non è incluso qui, quindi non è "
            "stato verificato se sia cambiato."
        ),
        "fact.pinned.unchecked.many": (
            "{count} file dichiarati immutabili non sono inclusi qui, quindi "
            "non è stato verificato se siano cambiati."
        ),
        "fact.pinned.unreferenced.one": (
            "1 file dichiarato immutabile non ha un riferimento con cui "
            "confrontarlo, quindi non è stato verificato se sia cambiato."
        ),
        "fact.pinned.unreferenced.many": (
            "{count} file dichiarati immutabili non hanno un riferimento con cui "
            "confrontarli, quindi non è stato verificato se siano cambiati."
        ),
        "fact.pinned.withdrawn.one": (
            "1 file che il riferimento dichiarava immutabile qui non è dichiarato tale."
        ),
        "fact.pinned.withdrawn.many": (
            "{count} file che il riferimento dichiarava immutabili qui non sono "
            "dichiarati tali."
        ),
        "fact.pinned.lost": (
            "Un file che il riferimento dichiarava immutabile non c'è più, e un "
            "file dichiarato immutabile qui non ha un riferimento, quindi non si "
            "è potuto stabilire se l'uno sia diventato l'altro."
        ),
        "fact.modules_unchecked.one": (
            "1 modulo era già caricato altrove in questo processo, quindi non si "
            "sa se corrisponda al file su disco."
        ),
        "fact.modules_unchecked.many": (
            "{count} moduli erano già caricati altrove in questo processo, quindi "
            "non si sa se corrispondano ai file su disco."
        ),
        "fact.modules_unchecked.unrecorded": (
            "Questa esecuzione non registra la lettura da sorgente dei moduli che "
            "ha misurato, quindi non si sa se corrispondano ai file su disco."
        ),
        "fact.rejudged": (
            "Le risposte di questa esecuzione sono state riascoltate da una "
            "esecuzione archiviata, non misurate: al sistema in prova non è "
            "stato chiesto nulla."
        ),
        "fact.given_before": (
            "Questa esecuzione non ha chiesto nulla al sistema: ogni risposta "
            "che ha giudicato era stata data prima. Misura i controlli e il "
            "giudice, non il sistema."
        ),
        "fact.rejudged.suite": (
            "Le risposte di questa esecuzione sono state riascoltate da una "
            "esecuzione della suite '{suite}', abbinate per id del caso, non "
            "misurate: al sistema in prova non è stato chiesto nulla."
        ),
        "fact.rejudged.identity.both": (
            "La configurazione e i file del sistema in prova sono stati "
            "confrontati con quelli di quell'esecuzione."
        ),
        "fact.rejudged.identity.artifacts": (
            "I file in prova sono stati confrontati con quelli di "
            "quell'esecuzione. Che la configurazione del sistema in prova sia la "
            "stessa è dichiarato, non verificato."
        ),
        "fact.rejudged.identity.target_config": (
            "La configurazione del sistema in prova è stata confrontata con "
            "quella di quell'esecuzione. Che i file in prova siano gli stessi è "
            "dichiarato, non verificato."
        ),
        "fact.rejudged.identity.none": (
            "Che il sistema in prova sia lo stesso è dichiarato, non verificato."
        ),
        "rejudged.source": "{run} della suite '{suite}'",
        "fact.on_the_line.one": (
            "1 controllo è sul filo: la banda misurata copre la sua soglia."
        ),
        "fact.on_the_line.many": (
            "{count} controlli sono sul filo: le bande misurate coprono le loro soglie."
        ),
        "fact.canary.one": (
            "Il modello dietro questo alias è probabilmente cambiato: la "
            "sentinella {case} si è mossa da {before} a {after}{beyond}."
        ),
        "fact.canary.many": (
            "Il modello dietro questo alias è probabilmente cambiato: {count} "
            "controlli sentinella si sono mossi, fra cui {case} da {before} a "
            "{after}{beyond}."
        ),
        "fact.canary.beyond": (
            ", fuori dall'intervallo dei singoli campioni del riferimento ({interval})"
        ),
        "fact.canary.beyond.mean": (
            ", fuori dal pavimento di rumore del riferimento ({interval})"
        ),
        "fact.canary.unreliable": (
            " Finché non è chiarito questa misura non è affidabile; una sentinella "
            "che si muove non dice che il sistema è peggiorato."
        ),
        "fact.calibration.one": (
            "Il caso di calibrazione {case} ha ottenuto {score}{across}, fuori "
            "dalla banda dichiarata {low}–{high}: i punteggi giudicati in questa "
            "esecuzione non stanno sulla scala su cui vengono confrontati."
        ),
        "fact.calibration.many": (
            "{count} casi di calibrazione sono fuori dalla banda dichiarata, fra "
            "cui {case} con {score}{across} rispetto a {low}–{high}: i punteggi "
            "giudicati in questa esecuzione non stanno sulla scala su cui "
            "vengono confrontati."
        ),
        "fact.calibration.across": " su {count} campioni ({values})",
        "fact.reviewed.one": "{said}, e il caso fallisce: {cases}.",
        "fact.reviewed.many": "{said}, e ciascuno di quei casi fallisce: {cases}.",
        "fact.awaiting.one": (
            "1 risposta rivista attende il verdetto di una persona e non è in "
            "nessun gate."
        ),
        "fact.awaiting.many": (
            "{count} risposte riviste attendono il verdetto di una persona e non "
            "sono in nessun gate."
        ),
        "fact.awaiting.unjudged.one": "1 risposta in attesa non è stata giudicata.",
        "fact.awaiting.unjudged.many": (
            "{count} risposte in attesa non sono state giudicate."
        ),
        "fact.unreconciled.one": (
            "L'esecuzione non torna con ciò che la suite ha chiesto, in 1 "
            "controllo: {gaps}. Non è una regressione: non si sa che cosa "
            "l'esecuzione abbia misurato."
        ),
        "fact.unreconciled.many": (
            "L'esecuzione non torna con ciò che la suite ha chiesto, in {count} "
            "controlli: {gaps}. Non è una regressione: non si sa che cosa "
            "l'esecuzione abbia misurato."
        ),
        "fact.unreconciled.capped": (
            "L'esecuzione non torna con ciò che la suite ha chiesto, in {count} "
            "controlli, fra cui {gaps}. Non è una regressione: non si sa che "
            "cosa l'esecuzione abbia misurato."
        ),
        "fact.reference_unreconciled.one": (
            "Il riferimento non torna con ciò che la sua suite ha chiesto, in 1 "
            "controllo: {gaps}. Non si sa che cosa il riferimento abbia "
            "misurato, e questo confronto è fatto contro di esso."
        ),
        "fact.reference_unreconciled.many": (
            "Il riferimento non torna con ciò che la sua suite ha chiesto, in "
            "{count} controlli: {gaps}. Non si sa che cosa il riferimento abbia "
            "misurato, e questo confronto è fatto contro di esso."
        ),
        "fact.reference_unreconciled.capped": (
            "Il riferimento non torna con ciò che la sua suite ha chiesto, in "
            "{count} controlli, fra cui {gaps}. Non si sa che cosa il "
            "riferimento abbia misurato, e questo confronto è fatto contro di esso."
        ),
        "fact.excluded.one": (
            "1 caso è stato escluso alla promozione dal riferimento: {cases}."
        ),
        "fact.excluded.many": (
            "{count} casi sono stati esclusi alla promozione dal riferimento: {cases}."
        ),
        "fact.excluded.case": "{case}, da {by}",
        "fact.excluded.case.measured": (
            "{case}, da {by}, misurato in questa esecuzione e non nel riferimento"
        ),
        "fact.accepted.one": ("1 contraddizione accettata alla promozione: {cases}."),
        "fact.accepted.many": (
            "{count} contraddizioni accettate alla promozione: {cases}."
        ),
        "fact.accepted.case": (
            "{case}, `{check}`, {went}, {against} giudizi su {judgements} "
            "contro la persona, da {by}"
        ),
        "fact.accepted.passed_no": "promossa dove la persona ha detto no",
        "fact.accepted.failed_yes": "bocciata dove la persona ha detto sì",
        "fact.cases_changed": (
            "I casi sono cambiati rispetto al riferimento: {changes}. I casi "
            "presenti in entrambi sono confrontati come prima."
        ),
        "fact.cases_changed.added": "{count} aggiunti ({names})",
        "fact.absent.one": (
            "1 caso che la suite dichiara non è in questa esecuzione: {names}. "
            "Non è stato giudicato, e non è contato come peggiorato."
        ),
        "fact.absent.many": (
            "{count} casi che la suite dichiara non sono in questa esecuzione: "
            "{names}. Non sono stati giudicati, e non sono contati come "
            "peggiorati."
        ),
        "fact.reference_failing": (
            "Il riferimento stesso non supera {cases} e {run_level}{names}."
        ),
        "fact.reference_failing.names": ": {names}",
        "fact.reference_failing.cases.one": "1 caso",
        "fact.reference_failing.cases.many": "{count} casi",
        "fact.reference_failing.run_level.one": "1 controllo di run",
        "fact.reference_failing.run_level.many": "{count} controlli di run",
        "fact.added_failing.one": (
            "1 dei casi aggiunti dal riferimento non passa in questa esecuzione: "
            "{names}."
        ),
        "fact.added_failing.many": (
            "{count} dei casi aggiunti dal riferimento non passano in questa "
            "esecuzione: {names}."
        ),
        "fact.expectations_changed.reference.one": (
            "L'attesa del caso è cambiata rispetto al riferimento per 1 "
            "controllo: {names}. È confrontato come lo stesso controllo, che "
            "legge l'attesa per chiave."
        ),
        "fact.expectations_changed.reference.many": (
            "L'attesa del caso è cambiata rispetto al riferimento per {count} "
            "controlli: {names}. Ciascuno è confrontato come lo stesso "
            "controllo, che legge l'attesa per chiave."
        ),
        "fact.expectations_changed.other.one": (
            "L'attesa del caso è cambiata fra i due run per 1 controllo: {names}."
        ),
        "fact.expectations_changed.other.many": (
            "L'attesa del caso è cambiata fra i due run per {count} controlli: {names}."
        ),
        "fact.expectations_unread.reference": (
            "Non si può dire se l'attesa di un caso sia cambiata rispetto al "
            "riferimento: uno dei due lati è redatto, e un run redatto non "
            "porta nulla di ciò che i suoi casi attendevano."
        ),
        "fact.expectations_unread.other": (
            "Non si può dire se l'attesa di un caso sia cambiata fra i due run: "
            "uno dei due è redatto, e un run redatto non porta nulla di ciò che "
            "i suoi casi attendevano."
        ),
        "detail.expectation_changed": " L'attesa del caso è cambiata.",
        "fact.stopped_applying.one": (
            "1 controllo ha smesso di applicarsi: {names}. Nel riferimento era "
            "giudicato, e in questa esecuzione non ha controllato nulla."
        ),
        "fact.stopped_applying.many": (
            "{count} controlli hanno smesso di applicarsi: {names}. Nel "
            "riferimento erano giudicati, e in questa esecuzione non hanno "
            "controllato nulla."
        ),
        "fact.stopped_applying.failed": "{name} (fallito nel riferimento)",
        "fact.started_applying.one": (
            "1 controllo ha cominciato ad applicarsi: {names}. Nel riferimento "
            "non si applicava."
        ),
        "fact.started_applying.many": (
            "{count} controlli hanno cominciato ad applicarsi: {names}. Nel "
            "riferimento non si applicavano."
        ),
        "detail.not_applicable": "Non applicabile.",
        "detail.not_applicable.both": "Non si applica, né qui né nel riferimento.",
        "detail.stopped_applying.pass": (
            "Ha smesso di applicarsi: nel riferimento passava a {before}, e qui "
            "non si applica."
        ),
        "detail.stopped_applying.fail": (
            "Ha smesso di applicarsi: nel riferimento falliva a {before}, e qui "
            "non si applica. Il fallimento non c'è più perché il caso non "
            "raggiunge più la regola, non perché la regola sia rispettata."
        ),
        "detail.started_applying.pass": (
            "Ha cominciato ad applicarsi: nel riferimento non si applicava, e "
            "qui passa a {now}."
        ),
        "detail.started_applying.fail": (
            "Ha cominciato ad applicarsi: nel riferimento non si applicava, e "
            "qui fallisce a {now}."
        ),
        "detail.new.not_applicable": "Nuovo qui, e non si applica.",
        "detail.not_compared.not_applicable.run": (
            "Non confrontato: il controllo che conta non si applica a nessun "
            "caso in questa esecuzione, e la cifra del riferimento è {before}."
        ),
        "detail.not_compared.not_applicable.reference": (
            "Non confrontato: il controllo che conta non si applicava a nessun "
            "caso nel riferimento, e la cifra di questa esecuzione è {now}."
        ),
        "diff.detail.expectation_changed": (
            " L'attesa del caso è cambiata fra i due run."
        ),
        "fact.cases_changed.removed": "{count} tolti ({names})",
        "fact.names.more": "{names} e altri {count}",
        "fact.misnamed.one": (
            "1 controllo ha restituito un verdetto con un nome che non è quello "
            "della sua asserzione, ed è stato rifiutato: {gaps}. Il difetto è "
            "dell'asserzione, non del sistema sotto esame."
        ),
        "fact.misnamed.many": (
            "{count} controlli hanno restituito un verdetto con un nome che non "
            "è quello della loro asserzione, e sono stati rifiutati: {gaps}. Il "
            "difetto è dell'asserzione, non del sistema sotto esame."
        ),
        "fact.misnamed.capped": (
            "{count} controlli hanno restituito un verdetto con un nome che non "
            "è quello della loro asserzione, e sono stati rifiutati, fra cui "
            "{gaps}. Il difetto è dell'asserzione, non del sistema sotto esame."
        ),
        "fact.target_config.changed": (
            "Il sistema in prova ha risposto con una configurazione diversa: {changes}."
        ),
        "fact.target_config.unchanged": (
            "Il sistema in prova ha risposto con la stessa configurazione del "
            "riferimento."
        ),
        "fact.target_config.unknown": (
            "La configurazione del sistema in prova non è registrata da "
            "entrambe le parti, quindi non si sa se sia cambiata."
        ),
        "fact.target_config.withheld.one": (
            "Il sistema in prova ha risposto con la stessa configurazione "
            "dichiarata; 1 dei suoi campi è trattenuto, quindi non si sa se sia "
            "cambiato."
        ),
        "fact.target_config.withheld.many": (
            "Il sistema in prova ha risposto con la stessa configurazione "
            "dichiarata; {count} dei suoi campi sono trattenuti, quindi non si "
            "sa se siano cambiati."
        ),
        "fact.target_config.echoed": (
            "L'endpoint ha restituito l'id richiesto, {model}, come modello che "
            "ha risposto, quindi quale modello abbia risposto non è "
            "identificato; solo un canary vede se il suo comportamento è "
            "cambiato."
        ),
        "explain.tally.echoed": (
            "L'endpoint ha restituito l'id richiesto come modello che ha "
            "risposto, quindi quale modello abbia risposto non è identificato."
        ),
        "explain.tally.shape": (
            "{check}: {share} di {scores} punteggi giudicati a 0 o 1, rispetto a "
            "{reference_share} di {reference_scores} nel riferimento."
        ),
        "explain.tally.shape.noreference": (
            "{check}: {share} di {scores} punteggi giudicati a 0 o 1; il "
            "riferimento non registra punteggi giudicati da affiancare."
        ),
        "explain.tally.shape.none": (
            "{check}: nessun suo punteggio giudicato è leggibile in questa esecuzione."
        ),
        "explain.tally.shape.sample_means.one": (
            " 1 verdetto è escluso: i suoi punteggi per giudizio non sono stati "
            "registrati, solo le loro medie."
        ),
        "explain.tally.shape.sample_means.many": (
            " {count} verdetti sono esclusi: i loro punteggi per giudizio non sono "
            "stati registrati, solo le loro medie."
        ),
        "explain.tally.shape.reference_sample_means.one": (
            " Nel riferimento, 1 verdetto è escluso: i suoi punteggi per giudizio "
            "non sono stati registrati, o non si distinguono da medie."
        ),
        "explain.tally.shape.reference_sample_means.many": (
            " Nel riferimento, {count} verdetti sono esclusi: i loro punteggi per "
            "giudizio non sono stati registrati, o non si distinguono da medie."
        ),
        "explain.tally.shape.single_claim.one": (
            " 1 verdetto con una sola affermazione è escluso: può valere solo 0 o 1."
        ),
        "explain.tally.shape.single_claim.many": (
            " {count} verdetti con una sola affermazione sono esclusi: possono "
            "valere solo 0 o 1."
        ),
        "explain.tally.shape.claims_unrecorded.one": (
            " 1 verdetto campionato è letto senza che il numero di affermazioni "
            "per campione sia registrato."
        ),
        "explain.tally.shape.claims_unrecorded.many": (
            " {count} verdetti campionati sono letti senza che il numero di "
            "affermazioni per campione sia registrato."
        ),
        "fact.judge_config.changed": (
            "Il modo di giudicare è cambiato ({changes}), quindi questi "
            "punteggi sono meno confrontabili con il riferimento: a spostarsi "
            "è lo strumento di misura, non solo ciò che misura."
        ),
        "config.title": "Com'era configurato",
        "config.reviewed.none": "riportata dall'applicazione, non rivista",
        "config.reviewed.keys": "riportata dall'applicazione; riviste: {keys}",
        "config.judge.title": "Com'era configurato il giudice",
        "config.column.parameter": "Parametro",
        "config.column.value": "Questa esecuzione",
        "config.column.reference": "Riferimento",
        "config.value.withheld": "non incluso",
        "config.unchanged": "Configurato come nel riferimento.",
        "config.changed.one": "1 parametro è cambiato rispetto al riferimento.",
        "config.changed.many": (
            "{count} parametri sono cambiati rispetto al riferimento."
        ),
        "config.unknown": (
            "Il riferimento non registra la propria configurazione, quindi "
            "non si sa se sia cambiata."
        ),
        "config.judge.reduced": (
            "Il giudice non è quello che ha prodotto il riferimento, quindi "
            "questi punteggi sono meno confrontabili di quanto la loro "
            "differenza suggerisca."
        ),
        "config.change.changed": "{field} {before} → {after}",
        "config.change.new": "{field} {after}, non inviato per il riferimento",
        "config.change.missing": "{field} {before}, non più inviato",
        "config.change.new.observed": (
            "{field} {after}, non riportato per il riferimento"
        ),
        "config.change.missing.observed": "{field} {before}, non più riportato",
        "config.change.new.recorded": (
            "{field} {after}, non registrato per il riferimento"
        ),
        "config.change.missing.recorded": "{field} {before}, non più registrato",
        "config.judge.added": "{judge} è stato aggiunto come giudice",
        "config.judge.removed": "{judge} non giudica più",
        "config.coincides": " Questo calo coincide con {changes}.",
        "rules.title": "Quali erano le regole",
        "rules.note": (
            "Solo le regole che si sono mosse. Un'asticella più bassa lascia "
            "passare un'esecuzione dove il riferimento non sarebbe passato; le "
            "regole in vigore sono nel documento dell'esecuzione."
        ),
        "rules.column.rule": "Regola",
        "rules.column.moved": "Che cosa si è mosso",
        "rules.column.direction": "In che direzione",
        "rules.cell.moved": "{field} {before} → {after}",
        "rules.cell.new": "aggiunta",
        "rules.cell.missing": "rimossa",
        "rules.cell.unknown": (
            "nessun valore unico su uno dei due lati, quindi non si sa se si sia mosso"
        ),
        "rules.cell.unknown.width": (
            "dichiarato in modo diverso dai casi di un lato o di entrambi, quindi "
            "non si sa se si sia mosso"
        ),
        "rules.direction.loosened": "più larga",
        "rules.direction.tightened": "più stretta",
        "rules.terminal": "regole",
        "rules.field.threshold": "soglia di",
        "rules.field.tolerance": "tolleranza di",
        "rules.field.samples": "campioni di",
        "rules.field.floor_standard_errors": "larghezza del pavimento di",
        "rules.moved.loosened": "{field} {name} {before} → {after} (più larga)",
        "rules.moved.tightened": "{field} {name} {before} → {after} (più stretta)",
        "rules.moved": "{field} {name} {before} → {after}",
        "rules.new": "{name} aggiunta",
        "rules.new.new_group": (
            "{name} aggiunta, su un gruppo che il riferimento non aveva"
        ),
        "rules.new.now_grouped": ("{name} aggiunta, questo aggregato ora è per gruppo"),
        "rules.missing": "{name} rimossa",
        "rules.unknown": (
            "{name} non ha un valore unico su uno dei due lati, quindi non si sa "
            "se si sia mosso"
        ),
        "rules.unknown.width": (
            "{name} è dichiarato in modo diverso dai casi di un lato o di "
            "entrambi, quindi non si sa se si sia mosso"
        ),
        "rules.unnameable": (
            "la soglia di accordo non è registrata, quindi non è confrontabile"
        ),
        "rules.unnameable.named": (
            "la soglia di accordo di {checks} non è registrata né in questa "
            "esecuzione né nel riferimento, quindi non è confrontabile"
        ),
        "rules.cell.unnameable": (
            "non registrata in un'esecuzione, quindi non confrontabile"
        ),
        "config.terminal.target": "sistema",
        "config.terminal.judge": "giudice",
        "artifacts.title": "Che cosa era in prova",
        "artifacts.unchanged": "I file in prova sono gli stessi del riferimento.",
        "artifacts.changed.one": "1 file in prova è cambiato.",
        "artifacts.changed.many": "{count} file in prova sono cambiati.",
        "artifacts.outcome.changed": "cambiato",
        "artifacts.outcome.new": "aggiunto rispetto al riferimento",
        "artifacts.outcome.missing": "non più dichiarato",
        "artifacts.outcome.unknown": ("non incluso, quindi non si sa se sia cambiato"),
        "artifacts.withheld": "Il contenuto non è incluso in questo rapporto.",
        "artifacts.pinned.marker": "dichiarato immutabile",
        "artifacts.pinned.one": "Di questi, 1 era dichiarato immutabile.",
        "artifacts.pinned.many": "Di questi, {count} erano dichiarati immutabili.",
        "artifacts.pinned.unchecked.one": (
            "1 file dichiarato immutabile non è incluso, quindi non è "
            "stato verificato se sia cambiato."
        ),
        "artifacts.pinned.unchecked.many": (
            "{count} file dichiarati immutabili non sono inclusi, quindi non "
            "è stato verificato se siano cambiati."
        ),
        "artifacts.pinned.unreferenced.one": (
            "1 file dichiarato immutabile non ha un riferimento con cui "
            "confrontarlo, quindi non è stato verificato se sia cambiato."
        ),
        "artifacts.pinned.unreferenced.many": (
            "{count} file dichiarati immutabili non hanno un riferimento con cui "
            "confrontarli, quindi non è stato verificato se siano cambiati."
        ),
        "artifacts.pinned.withdrawn.one": (
            "1 file che il riferimento dichiarava immutabile non è dichiarato "
            "tale in questa esecuzione."
        ),
        "artifacts.pinned.withdrawn.many": (
            "{count} file che il riferimento dichiarava immutabili non sono "
            "dichiarati tali in questa esecuzione."
        ),
        "artifacts.pinned.lost": (
            "Un file che il riferimento dichiarava immutabile non c'è più, e un "
            "file dichiarato immutabile in questa esecuzione non ha un "
            "riferimento, quindi non si è potuto stabilire se l'uno sia "
            "diventato l'altro."
        ),
        "artifacts.pinned.marker.unreferenced": (
            "dichiarato immutabile, senza riferimento con cui confrontarlo"
        ),
        "artifacts.pinned.marker.withdrawn": "era dichiarato immutabile",
        "modules_unchecked.marker": "già caricato, non letto da sorgente",
        "artifacts.tally": "+{added} −{removed} righe",
        "artifacts.column.file": "File",
        "artifacts.column.fingerprint": "Impronta",
        "artifacts.column.what": "Che cosa è successo",
        "aggregates.title": "Nel complesso",
        "aggregates.failing_not_worse": (
            "Alcune misure sono sotto la loro soglia e non sono comunque "
            "segnalate come peggiorate: erano sotto anche nel riferimento. La "
            "soglia dice che il sistema non raggiunge l'asticella; il confronto "
            "dice che non si è spostato. Sono vere entrambe, e la risposta qui "
            "sopra la decide solo lo spostamento."
        ),
        "denominator.whole.none": "Nessun caso da contare.",
        "denominator.whole.one": "L'unico caso è stato contato.",
        "denominator.whole.many": "Contati tutti i {seen} casi.",
        "denominator.partial.one": "Casi contati: {considered} su 1; {excluded}.",
        "denominator.partial.many": (
            "Casi contati: {considered} su {seen}; {excluded}."
        ),
        "denominator.errored_excluded.one": "1 non giudicabile",
        "denominator.errored_excluded.many": "{count} non giudicabili",
        "denominator.suspended_excluded.one": "1 sospeso",
        "denominator.suspended_excluded.many": "{count} sospesi",
        "denominator.unlabelled_excluded.one": "1 senza etichetta",
        "denominator.unlabelled_excluded.many": "{count} senza etichetta",
        "denominator.canary_excluded.one": "1 canary",
        "denominator.canary_excluded.many": "{count} canary",
        "denominator.calibration_excluded.one": "1 caso di calibrazione",
        "denominator.calibration_excluded.many": "{count} casi di calibrazione",
        "denominator.reviewed_excluded.one": "1 risposta rivista",
        "denominator.reviewed_excluded.many": "{count} risposte riviste",
        "denominator.not_asked_excluded.one": "1 caso a cui il controllo non è posto",
        "denominator.not_asked_excluded.many": (
            "{count} casi a cui il controllo non è posto"
        ),
        "denominator.not_applicable_excluded.one": "1 non applicabile",
        "denominator.not_applicable_excluded.many": "{count} non applicabili",
        "denominator.errored_counted.one": (
            "1 non giudicabile, contato come non passato."
        ),
        "denominator.errored_counted.many": (
            "{count} non giudicabili, contati come non passati."
        ),
        "column.measure": "Misura",
        "column.result": "Risultato",
        "scope.run": "intera esecuzione",
        "section.failed": "Che cosa non ha raggiunto la soglia",
        "section.passed": "Che cosa ha raggiunto la soglia",
        "section.not_applicable": "Che cosa non si applica",
        "section.regressions": "Che cosa è peggiorato",
        "section.unjudged": "Che cosa non è stato possibile giudicare",
        "section.suspended": "Che cosa è messo da parte",
        "section.changes": "Che cosa è stato aggiunto o tolto",
        "section.improvements": "Che cosa è migliorato",
        "section.unchanged": "Che cosa è rimasto uguale",
        "section.calibration": (
            "Dove il giudice ha collocato le risposte di calibrazione"
        ),
        "section.reviewed": "Che cosa ha detto il giudice delle risposte riviste",
        "section.incomparable": (
            "Che cosa non è stato confrontato: misurato su un numero di casi diverso"
        ),
        "section.empty": "Niente in questa sezione.",
        "summary.truncated": (
            "mostrate le prime {shown} di {total}; l'elenco completo è nel rapporto"
        ),
        "column.case": "Caso",
        "column.check": "Controllo",
        "column.band": "Banda dichiarata",
        "calibration.inside": "dentro",
        "calibration.outside": "fuori",
        "column.person": "La persona ha detto",
        "reviewed.yes": "sì",
        "reviewed.no": "no",
        "reviewed.agrees": "d'accordo",
        "reviewed.contradicts": "contraddice la persona",
        "section.agreement": "Quanto il giudice è d'accordo con la persona",
        "agreement.role.in": "usate per la messa a punto",
        "agreement.role.out": "tenute da parte",
        "agreement.row": (
            "{check}, {role}: alla cieca, {blind}; dopo la revisione, {after}."
        ),
        "agreement.tally": "{agree} su {judged} d'accordo",
        "agreement.tally.against": (
            "{agree} su {judged} d'accordo ({passed_no} promosse dove la persona "
            "ha detto no, {failed_yes} bocciate dove ha detto sì)"
        ),
        "agreement.revised.one": " 1 risposta è stata rivista tra le due.",
        "agreement.revised.many": " {count} risposte sono state riviste tra le due.",
        "agreement.unjudged.one": " 1 risposta non ha potuto essere giudicata.",
        "agreement.unjudged.many": (
            " {count} risposte non hanno potuto essere giudicate."
        ),
        "agreement.not_applicable.one": " Non si applica a 1 risposta.",
        "agreement.not_applicable.many": " Non si applica a {count} risposte.",
        "agreement.ready.one": (
            "Tenute da parte: {agree} verdetti su {judged} d'accordo dopo la "
            "revisione, controllo per controllo; 1 risposta usata per la messa a "
            "punto non è contata qui."
        ),
        "agreement.ready.many": (
            "Tenute da parte: {agree} verdetti su {judged} d'accordo dopo la "
            "revisione, controllo per controllo; {held_in} risposte usate per la "
            "messa a punto non sono contate qui."
        ),
        "agreement.ready.none_in": (
            "Tenute da parte: {agree} verdetti su {judged} d'accordo dopo la "
            "revisione, controllo per controllo."
        ),
        "agreement.no_held_out": (
            "Nessuna risposta rivista è tenuta da parte: l'accordo qui sopra è "
            "misurato sulle risposte su cui la rubrica è stata messa a punto."
        ),
        "agreement.stability.alone": (
            "La stabilità fra run non è stata misurata: nessun altro run di "
            "questa suite contiene queste risposte con questi controlli, quindi "
            "è messo da parte solo un verdetto i cui campioni si sono divisi."
        ),
        "agreement.stability.measured": (
            "La stabilità è stata letta su {runs} run di questa suite con questi "
            "controlli."
        ),
        "agreement.stability.held": (
            "La stabilità è stata letta su {runs} run di questa suite con questi "
            "controlli: ogni verdetto ha tenuto."
        ),
        "agreement.stability.unread.one": (
            "1 run non letto: schema sconosciuto a questa versione."
        ),
        "agreement.stability.unread.many": (
            "{count} run non letti: schema sconosciuto a questa versione."
        ),
        "agreement.unstable.one": (
            "1 verdetto è instabile e non è contato in nessuna delle due cifre: "
            "{cases}."
        ),
        "agreement.unstable.many": (
            "{count} verdetti sono instabili e non sono contati in nessuna delle "
            "due cifre: {cases}."
        ),
        "agreement.unstable.case": "{case}, {check} ({why})",
        "agreement.unstable.why.runs": "i run letti non concordano",
        "agreement.unstable.why.samples": "i suoi campioni si sono divisi",
        "agreement.unstable.why.judge_samples": (
            "i suoi giudizi con --judge-samples si sono divisi"
        ),
        "agreement.unstable.held_out.one": (
            "1 verdetto tenuto da parte è instabile, non contato in nessuna delle "
            "due cifre e non nominato."
        ),
        "agreement.unstable.held_out.many": (
            "{count} verdetti tenuti da parte sono instabili, non contati in "
            "nessuna delle due cifre e non nominati."
        ),
        "agreement.unstable.held_out.named.one": (
            "1 verdetto tenuto da parte è instabile e non è contato in nessuna "
            "delle due cifre: {cases}."
        ),
        "agreement.unstable.held_out.named.many": (
            "{count} verdetti tenuti da parte sono instabili e non sono contati "
            "in nessuna delle due cifre: {cases}."
        ),
        "agreement.held_out.hidden.one": (
            "1 verdetto tenuto da parte non è d'accordo con la persona, contato e "
            "non nominato: digline explain --show-held-out lo nomina."
        ),
        "agreement.held_out.hidden.many": (
            "{count} verdetti tenuti da parte non sono d'accordo con la persona, "
            "contati e non nominati: digline explain --show-held-out li nomina."
        ),
        "agreement.held_out.shown": (
            "Le risposte tenute da parte, mostrate a richiesta: lette prima che "
            "la rubrica sia fissata, queste risposte non sono più tenute da parte."
        ),
        "agreement.held_out.disagreement": (
            "{case}, {check}, tenuta da parte: {went}. Il giudice ha detto: {reason}"
        ),
        "agreement.composite.held_out.named.one": (
            "1 risposta tenuta da parte su cui un controllo composto non è la "
            "congiunzione dei suoi criteri: {cases}."
        ),
        "agreement.composite.held_out.named.many": (
            "{count} risposte tenute da parte su cui un controllo composto non è "
            "la congiunzione dei suoi criteri: {cases}."
        ),
        "reviewed.held_out.one": (
            "1 risposta tenuta da parte è contata qui e non mostrata: digline "
            "explain --show-held-out la mostra."
        ),
        "reviewed.held_out.many": (
            "{count} risposte tenute da parte sono contate qui e non mostrate: "
            "digline explain --show-held-out le mostra."
        ),
        "agreement.composite.passed": (
            "{case}: {composite} promossa, {failed} bocciata"
        ),
        "agreement.composite.failed": (
            "{case}: {composite} bocciata, e ciascuno dei suoi criteri promosso"
        ),
        "agreement.composite.one": (
            "1 risposta su cui un controllo composto non è la congiunzione dei "
            "suoi criteri: {cases}."
        ),
        "agreement.composite.many": (
            "{count} risposte su cui un controllo composto non è la congiunzione "
            "dei suoi criteri: {cases}."
        ),
        "agreement.composite.held_out.one": (
            "1 risposta tenuta da parte su cui un controllo composto non è la "
            "congiunzione dei suoi criteri, contata e non nominata."
        ),
        "agreement.composite.held_out.many": (
            "{count} risposte tenute da parte su cui un controllo composto non è "
            "la congiunzione dei suoi criteri, contate e non nominate."
        ),
        "agreement.rule": (
            "Che cosa vuol dire un sì, con le parole di questa suite: {rule}"
        ),
        "agreement.no_rule": "Questa suite non dice che cosa vuol dire un sì.",
        "section.rubric": (
            "Che cosa ha cambiato il nuovo giudizio, rispetto al run da cui è "
            "stato fatto"
        ),
        "rubric.source.one": (
            "Letto rispetto a {source}, il run da cui è stato rigiudicato, su 1 "
            "risposta rivista presente in entrambi."
        ),
        "rubric.source.many": (
            "Letto rispetto a {source}, il run da cui è stato rigiudicato, su "
            "{count} risposte riviste presenti in entrambi."
        ),
        "rubric.changed": (
            "{check} è cambiato da quel run, nella rubrica o in un'altra delle "
            "sue impostazioni; verdetti accoppiati per nome."
        ),
        "rubric.unchanged": "{check} non è cambiato; verdetti accoppiati per nome.",
        "rubric.type_changed": (
            "{check} non è accoppiato: il suo tipo è cambiato, {before} → {after}."
        ),
        "rubric.type_unnamed": "un tipo per cui digline non ha una parola",
        "rubric.type_not_recorded": (
            "{check} non è accoppiato: il tipo del run di partenza non è registrato."
        ),
        "rubric.name_shared": (
            "{check} non è accoppiato: due controlli portano quel nome sulla "
            "stessa risposta."
        ),
        "rubric.change.toward": (
            "{case} · {check}: {before} → {after}, verso la persona."
        ),
        "rubric.change.away": (
            "{case} · {check}: {before} → {after}, lontano dalla persona."
        ),
        "rubric.change.neither": (
            "{case} · {check}: {before} → {after}, verso nessuna delle due: un "
            "lato non ha potuto essere giudicato."
        ),
        "rubric.change.neither.not_applicable": (
            "{case} · {check}: {before} → {after}, verso nessuna delle due: su un "
            "lato il controllo non si applica."
        ),
        "rubric.status.not_applicable": "non applicabile",
        "rubric.status.pass": "passato",
        "rubric.status.fail": "fallito",
        "rubric.status.error": "non giudicato",
        "rubric.none": (
            "Nessuna risposta rivista ha cambiato verdetto su un controllo accoppiato."
        ),
        "rubric.held_out.one": (
            "1 risposta tenuta da parte ha cambiato verdetto su un controllo "
            "accoppiato, contata e non nominata."
        ),
        "rubric.held_out.many": (
            "{count} risposte tenute da parte hanno cambiato verdetto su un "
            "controllo accoppiato, contate e non nominate."
        ),
        "rubric.unread": (
            "{source}, il run da cui è stato rigiudicato, non si è potuto "
            "leggere: i suoi verdetti non sono confrontati."
        ),
        "column.detail": "Che cosa è successo",
        "column.reason": "Perché",
        "detail.dropped": "Il punteggio è sceso da {before} a {now}.",
        "detail.rose": "Il punteggio è salito da {before} a {now}.",
        "detail.unchanged": "Punteggio invariato a {now}.",
        "detail.incomparable": (
            "Misurato su {considered} casi qui e {reference_considered} nel "
            "riferimento: {before} e {now} non sono un movimento l'uno "
            "dell'altro."
        ),
        "detail.incomparable.unjudged": (
            " La differenza sono i casi che il giudice non ha potuto giudicare: "
            "{now} qui, {before} nel riferimento."
        ),
        "detail.common": (
            "Sui {cases} casi giudicati da entrambe le esecuzioni: {before} → "
            "{now} (esecuzioni intere: {whole_before} su {reference_considered} "
            "→ {whole_now} su {considered})."
        ),
        "detail.causes": (
            " Casi: {added} aggiunti, {removed} tolti, {errored_now} non "
            "giudicati in questa esecuzione, {errored_before} non giudicati nel "
            "riferimento."
        ),
        "detail.causes.not_applicable": (
            " Non applicabili: {now} in questa esecuzione, {before} nel riferimento."
        ),
        "detail.causes.unapplied.reference.one": (
            " La cifra del riferimento contava come passato 1 caso a cui il "
            "controllo non si applica, come digline lo registrava prima della 1.11."
        ),
        "detail.causes.unapplied.reference.many": (
            " La cifra del riferimento contava come passati {count} casi a cui il "
            "controllo non si applica, come digline li registrava prima della 1.11."
        ),
        "detail.causes.unapplied.run.one": (
            " La cifra di questa esecuzione contava come passato 1 caso a cui il "
            "controllo non si applica, come digline lo registrava prima della 1.11."
        ),
        "detail.causes.unapplied.run.many": (
            " La cifra di questa esecuzione contava come passati {count} casi a "
            "cui il controllo non si applica, come digline li registrava prima "
            "della 1.11."
        ),
        "detail.uncounted.unlabelled_reference": (
            " Il riferimento non registra etichette, quindi i casi giudicati da "
            "entrambe le esecuzioni non sono ricontati."
        ),
        "detail.uncounted.unlabelled_run": (
            " Questa esecuzione non registra etichette, quindi i casi giudicati "
            "da entrambe le esecuzioni non sono ricontati."
        ),
        "detail.uncounted.own": (
            " Il controllo è della suite: la sua cifra sui casi giudicati da "
            "entrambe le esecuzioni è detta, non calcolata."
        ),
        "noise.interval": "{low}–{high} su {count} campioni",
        "noise.mean": (
            "{low}–{high}, {width} errori standard del movimento attorno al "
            "punteggio del riferimento: deviazione standard {sd} su {count} "
            "campioni giudicati ({values}), un errore standard della media di "
            "{mean_se}, e √2 volte quello, {movement_se}, per il movimento"
        ),
        "noise.mean.asked": (
            "{low}–{high}, {width} errori standard del movimento attorno al "
            "punteggio del riferimento: deviazione standard {sd} su {count} "
            "campioni giudicati dei {asked} chiesti ({values}), un errore "
            "standard della media di {mean_se}, e √2 volte quello, "
            "{movement_se}, per il movimento"
        ),
        # Cosa dice il pavimento di rumore di un controllo sui suoi falsi
        # allarmi, con parole che chi non conosce la statistica non può
        # prendere per una promessa. (ADR 0090 §3)
        "false_worse.title": "Quanto spesso questi controlli danno un falso allarme",
        "false_worse.rate": (
            "Se non è cambiato niente, un'esecuzione riporterebbe questo "
            "controllo peggiorato circa {rate} volte su 100. È una stima "
            "approssimativa per questo controllo da solo, non per tutta "
            "l'esecuzione, e presuppone che i campioni del controllo varino in "
            "un'esecuzione come hanno variato nel riferimento."
        ),
        "false_worse.rate.rare": (
            "Se non è cambiato niente, un'esecuzione riporterebbe questo "
            "controllo peggiorato meno di una volta su 100. È una stima "
            "approssimativa per questo controllo da solo, non per tutta "
            "l'esecuzione, e presuppone che i campioni del controllo varino in "
            "un'esecuzione come hanno variato nel riferimento."
        ),
        "false_worse.rate.bound": (
            "Se non è cambiato niente, un'esecuzione riporterebbe questo "
            "controllo peggiorato al massimo circa {rate} volte su 100: la sua "
            "tolleranza è più larga del pavimento di rumore, e può solo "
            "renderlo più raro. È una stima approssimativa per questo controllo "
            "da solo, non per tutta l'esecuzione, e presuppone che i campioni "
            "del controllo varino in un'esecuzione come hanno variato nel "
            "riferimento."
        ),
        "false_worse.rate.bound.rare": (
            "Se non è cambiato niente, un'esecuzione riporterebbe questo "
            "controllo peggiorato meno di una volta su 100, e la sua "
            "tolleranza, più larga del pavimento di rumore, può solo renderlo "
            "più raro. È una stima approssimativa per questo controllo da "
            "solo, non per tutta l'esecuzione, e presuppone che i campioni del "
            "controllo varino in un'esecuzione come hanno variato nel "
            "riferimento."
        ),
        "false_worse.replayed": (
            " I campioni del riferimento sono stati giudicati di nuovo su "
            "risposte salvate, che variano meno di un'esecuzione dal vivo: il "
            "tasso vero è più alto di questo."
        ),
        "false_worse.flips": (
            " Un calo da superato a fallito è riportato qualunque cosa dica "
            "questo numero."
        ),
        "false_worse.spreads": (
            " La deviazione standard dei suoi campioni giudicati è {reference} "
            "nel riferimento e {run} in questa esecuzione."
        ),
        "false_worse.drop.floor": (
            " Il controllo è riportato peggiorato quando il suo punteggio "
            "scende più di {drop} sotto quello del riferimento (il suo "
            "pavimento di rumore). Anche il punteggio di un'esecuzione è "
            "rumoroso, quindi un peggioramento vero di circa quella misura è "
            "riportato solo circa metà delle volte."
        ),
        "false_worse.drop.tolerance": (
            " Il controllo è riportato peggiorato quando il suo punteggio "
            "scende più di {drop} sotto quello del riferimento (la sua "
            "tolleranza). Anche il punteggio di un'esecuzione è rumoroso, "
            "quindi un "
            "peggioramento vero di circa quella misura è riportato solo circa "
            "metà delle volte."
        ),
        "false_worse.drop.flips_at": (
            " Un calo più piccolo, di più di {gap}, lo porta sotto la sua "
            "soglia ed è riportato come un fallimento."
        ),
        "false_worse.absent.undeclared": (
            "Per questo controllo non si dice un tasso di falsi allarmi: non "
            "dichiara un pavimento di rumore, quindi decide la sua tolleranza "
            "da sola."
        ),
        "false_worse.absent.fewer_than_two": (
            "Per questo controllo non si dice un tasso di falsi allarmi: meno "
            "di due campioni del riferimento sono stati giudicati, quindi "
            "decide la sua tolleranza da sola."
        ),
        "false_worse.absent.binary": (
            "Per questo controllo non si dice un tasso di falsi allarmi: i suoi "
            "campioni sono tutti 0 o 1, e un controllo così lo decide la sua "
            "tolleranza da sola."
        ),
        "false_worse.absent.tied": (
            "Per questo controllo non si dice un tasso di falsi allarmi: i "
            "campioni del riferimento sono tutti uguali, quindi decide la sua "
            "tolleranza da sola."
        ),
        "false_worse.run": (
            "In un'esecuzione in cui non è cambiato niente, aspettati circa "
            "{count} dei {of} controlli con un pavimento di rumore riportati "
            "peggiorati. È la somma dei tassi di ciascun controllo, una stima "
            "approssimativa e non una promessa, e lascia fuori i cali da "
            "superato a fallito e i controlli senza pavimento di rumore."
        ),
        "false_worse.run.bounded": (
            " {bounded} di quei tassi sono limiti superiori, quindi lo è anche "
            "questo conteggio."
        ),
        "false_worse.run.replayed": (
            " Alcuni campioni del riferimento sono stati giudicati di nuovo su "
            "risposte salvate: il conteggio vero è più alto."
        ),
        "false_worse.run.noisier": (
            " I campioni di questa esecuzione hanno variato più di quelli del "
            "riferimento, letti su {cases} casi: questo conteggio e i tassi qui "
            "sotto sono sottostimati. Dove non è cambiato niente, questa frase "
            "compare in al massimo circa 5 esecuzioni su 100."
        ),
        "false_worse.run.noise.too_few_cases": (
            " Non c'erano abbastanza casi per dire se i campioni di questa "
            "esecuzione hanno variato più di quelli del riferimento: casi "
            "leggibili {cases}, e ne servono {fewest}."
        ),
        "false_worse.run.varied": (
            " Controlli con campioni che hanno variato in questa esecuzione ed "
            "erano tutti uguali nel riferimento: {run}; al contrario: "
            "{reference}. Una piccola differenza fra i due capita per caso."
        ),
        "false_worse.run.unequal_samples": (
            " Controlli lasciati fuori da questo confronto, perché non sono "
            "stati giudicati lo stesso numero di volte nei due: {checks}."
        ),
        "false_worse.run.none": (
            "Nessun controllo di questo confronto ha un pavimento di rumore, "
            "quindi non si dice un conteggio di falsi allarmi."
        ),
        "promote.unjudged_samples": (
            "{case} · {check}: giudicati {judged} campioni su {asked}, quindi il "
            "riferimento poggia su meno campioni di quelli che la suite ha chiesto"
        ),
        "promote.not_passing": (
            "il riferimento non supera {cases} e {run_level}: {names}. Dalla "
            "sua promozione in poi, compare legge questi fallimenti come la "
            "norma: un fallimento che resta un fallimento non è un movimento"
        ),
        "promote.not_passing.cases.one": "1 caso",
        "promote.not_passing.cases.many": "{count} casi",
        "promote.not_passing.run_level.one": "1 controllo di run",
        "promote.not_passing.run_level.many": "{count} controlli di run",
        "promote.not_passing.case": "{case} ({checks})",
        "promote.not_passing.aggregate": "di run: {names}",
        "detail.within_noise": (
            "Il punteggio si è spostato da {before} a {now} — dentro "
            "l'intervallo dei singoli campioni del riferimento ({noise}); non "
            "conta come peggioramento."
        ),
        "detail.within_noise.mean": (
            "Il punteggio si è spostato da {before} a {now} — dentro il "
            "pavimento di rumore del riferimento ({noise}); non conta come "
            "peggioramento."
        ),
        "detail.dropped.beyond_noise": (
            "Il punteggio è sceso da {before} a {now} — fuori dall'intervallo "
            "dei singoli campioni del riferimento ({noise})."
        ),
        "detail.dropped.beyond_noise.mean": (
            "Il punteggio è sceso da {before} a {now} — fuori dal pavimento "
            "di rumore del riferimento ({noise})."
        ),
        "detail.rose.beyond_noise": (
            "Il punteggio è salito da {before} a {now} — fuori "
            "dall'intervallo dei singoli campioni del riferimento ({noise})."
        ),
        "detail.rose.beyond_noise.mean": (
            "Il punteggio è salito da {before} a {now} — fuori dal pavimento "
            "di rumore del riferimento ({noise})."
        ),
        "detail.flipped.worse": "Da superato a non superato ({before} → {now}).",
        "detail.flipped.better": "Da non superato a superato ({before} → {now}).",
        "detail.threshold_moved": (
            " La soglia si è spostata da {before_threshold} a {now_threshold}, "
            "quindi è un cambio di regola e non di comportamento."
        ),
        "detail.threshold_moved.score_moved": (
            " La soglia si è spostata da {before_threshold} a {now_threshold}, e "
            "anche il punteggio si è mosso oltre la tolleranza del controllo, "
            "quindi sono cambiati sia la regola sia il comportamento."
        ),
        "detail.new": "Controllato qui, assente nel riferimento.",
        "detail.reviewed.passed_no": (
            "{check} ha promosso la risposta a cui la persona ha detto no."
        ),
        "detail.reviewed.failed_yes": (
            "{check} ha bocciato la risposta a cui la persona ha detto sì."
        ),
        "detail.new.errored": (
            "Nuovo qui, e il controllo non ha potuto essere eseguito."
        ),
        "detail.missing": "Presente nel riferimento, non controllato qui.",
        "detail.errored": "Il controllo non ha potuto essere eseguito.",
        "detail.judgements": "{count} giudizi, {favour} a favore",
        "detail.mean": "media {mean}",
        "detail.three_way": (
            " I campioni sono andati in tre direzioni: {passed} superati, "
            "{failed} falliti, {errored} non giudicabili."
        ),
        "detail.exceedances": (
            " {over} chiamate su {judged} hanno superato da sole il tetto di "
            "{cap}, la maggiore a {worst}."
        ),
        "detail.exceedances.pinned": (
            " {over} chiamate su {judged} hanno superato da sole il tetto di "
            "{cap}; la maggiore si ferma sul tetto."
        ),
        "reason.unavailable": "Non inclusa in questo rapporto.",
        "reason.error_kind.raised": (
            "Il caso non ha potuto essere misurato: il codice che interroga il "
            "sistema in prova, o quello che ne legge la risposta, ha sollevato "
            "un errore."
        ),
        "reason.error_kind.shape": (
            "Il caso non ha potuto essere misurato: il codice che interroga il "
            "sistema in prova ha restituito qualcosa che non è una risposta."
        ),
        "diff.title": "Due esecuzioni a confronto — {suite}",
        "diff.column.run": "Esecuzione",
        "diff.column.check": "Controllo",
        "diff.column.case": "Caso",
        "diff.column.what": "Che cosa hanno detto le due esecuzioni",
        "diff.systems.same": (
            "Le due esecuzioni hanno risposto con la stessa configurazione registrata."
        ),
        "diff.systems.differ": "I sistemi sono diversi: {changes}.",
        "diff.systems.unknown": (
            "La configurazione non è registrata da entrambe le parti, quindi "
            "non si sa se i sistemi siano diversi."
        ),
        "diff.judge.same": "Entrambe le esecuzioni sono state giudicate da {judges}.",
        "diff.commits": (
            "Le due esecuzioni sono state fatte a commit diversi ({left} vs {right})."
        ),
        "diff.change.pair": "{field} {left} contro {right}",
        "diff.artifacts.same": (
            "I file in prova sono gli stessi nelle due esecuzioni."
        ),
        "diff.artifacts.one": ("1 file in prova è diverso fra le due esecuzioni."),
        "diff.artifacts.many": (
            "{count} file in prova sono diversi fra le due esecuzioni."
        ),
        "diff.artifacts.unknown": (
            "I file in prova non sono inclusi, quindi non si sa se siano diversi."
        ),
        "diff.artifacts.outcome.differs": "diverso",
        "diff.artifacts.outcome.only": "dichiarato solo in {run}",
        "diff.artifacts.outcome.unknown": (
            "non incluso, quindi non si sa se sia diverso"
        ),
        "diff.count.none": "Nessun controllo è diverso, su {total}.",
        "diff.count.one": "1 controllo su {total} è diverso: {breakdown}.",
        "diff.count.many": (
            "{differing} controlli su {total} sono diversi: {breakdown}."
        ),
        "diff.breakdown.favours.one": "1 va a {run}",
        "diff.breakdown.favours.many": "{count} vanno a {run}",
        "diff.breakdown.tolerance.one": "1 entro la tolleranza",
        "diff.breakdown.tolerance.many": "{count} entro la tolleranza",
        "diff.breakdown.unchanged.one": "1 invariato",
        "diff.breakdown.unchanged.many": "{count} invariati",
        "diff.breakdown.one_side.one": "1 presente in una sola esecuzione",
        "diff.breakdown.one_side.many": ("{count} presenti in una sola esecuzione"),
        "diff.breakdown.errored.one": "1 non è stato possibile giudicarlo",
        "diff.breakdown.errored.many": ("{count} non è stato possibile giudicarli"),
        "diff.breakdown.not_applicable.one": "1 non si applica in una delle due",
        "diff.breakdown.not_applicable.many": (
            "{count} non si applicano in una delle due"
        ),
        "diff.overlap.one": (
            "1 differenza ricade dentro gli intervalli osservati di entrambe "
            "le esecuzioni: non se ne può affermare nulla."
        ),
        "diff.overlap.many": (
            "{count} differenze ricadono dentro gli intervalli osservati di "
            "entrambe le esecuzioni: non se ne può affermare nulla."
        ),
        "diff.flips.one": (
            "1 differenza è un superato contro un non superato, che nessun "
            "intervallo ha confrontato."
        ),
        "diff.flips.many": (
            "{count} differenze sono un superato contro un non superato, che "
            "nessun intervallo ha confrontato."
        ),
        "diff.exceeds.one": (
            "1 dei vantaggi di {run} supera gli intervalli osservati di "
            "entrambe le esecuzioni."
        ),
        "diff.exceeds.many": (
            "{count} dei vantaggi di {run} superano gli intervalli osservati "
            "di entrambe le esecuzioni."
        ),
        "diff.detail.scores": "{left_run} {left_score}, {right_run} {right_score}.",
        "diff.detail.flipped": (" {pass_run} supera questo controllo e {fail_run} no."),
        "diff.detail.flipped.sampled": (
            " Non è confrontato con l'intervallo osservato di nessuna delle due "
            "esecuzioni: digline non ha una soglia per un cambio di esito, quindi "
            "dice che le due sono diverse, non se il cambio va oltre ciò che "
            "ciascuna esecuzione fa da sola."
        ),
        "diff.detail.flipped.unsampled": (
            " Nessun intervallo è stato misurato su entrambe le parti, e digline "
            "non ha una soglia per un cambio di esito: dice che le due sono "
            "diverse, non se il cambio va oltre ciò che ciascuna esecuzione fa "
            "da sola."
        ),
        "diff.detail.tolerance": " Entro la tolleranza dichiarata {tolerance}.",
        "diff.detail.overlap": (
            " Gli intervalli osservati {left_noise} e {right_noise} si "
            "sovrappongono, quindi le due non sono distinguibili da questo "
            "controllo."
        ),
        "diff.detail.disjoint": (
            " Gli intervalli osservati {left_noise} e {right_noise} non si "
            "sovrappongono."
        ),
        "diff.detail.only": "Controllato solo in {run}.",
        "diff.detail.errored": "Il controllo non ha potuto essere eseguito in {run}.",
        "diff.detail.errored.both": (
            "Il controllo non ha potuto essere eseguito in nessuna delle due."
        ),
        "diff.detail.not_applicable": (
            "Non si applica in {run}; in {other_run} {word} a {score}."
        ),
        "diff.detail.not_applicable.both": "Non si applica in nessuna delle due.",
        "diff.detail.word.pass": "passa",
        "diff.detail.word.fail": "fallisce",
        "diff.section.differ": (
            "Che cosa le due esecuzioni hanno risposto in modo diverso"
        ),
        "diff.section.same": "Su che cosa le due esecuzioni concordano",
        "view.title.runs": "Esecuzioni — {suite}",
        "view.title.case": "Caso {case_id} — {suite}",
        "view.title.suspend": "Sospendi {case_id} — {suite}",
        "view.nav.where": "Dove sei",
        "view.title.where_tenant": "Dove sei — tenant {tenant}",
        "view.where.tenant_label": "tenant {tenant}",
        "view.where.nothing_recorded.tenant": (
            "digline non ha registrazioni del tenant {tenant}. Registra quello "
            "che l'applicazione chiede al modello, dal suo linguaggio, e le "
            "chiamate diventano il materiale di una suite."
        ),
        "view.where.unassigned.declare": (
            "Prima dichiara dove vanno i casi catturati della suite, una tabella "
            "[capture] o capture=: l'import rifiuta --from _unassigned per una "
            "suite che non ne dichiara."
        ),
        "view.where.suites": "Le suite del tenant {tenant}",
        "view.where.suite_found": (
            "{suite}: {recordings} registrazione/i, {runs} esecuzione/i"
        ),
        "view.title.where": "Dove sei — {suite}",
        "view.nav.state": "La suite",
        "view.title.state": "La suite — {suite}",
        "view.state.heading": "Lo stato della suite {suite}",
        "view.state.cases": "I casi che dichiara",
        "view.state.cases.count": (
            "{count} caso/i, ciascuno con i controlli che un'esecuzione gli chiede."
        ),
        "view.state.cases.none": "La suite non dichiara nessun caso.",
        "view.state.column.case": "Caso",
        "view.state.column.checks": "I controlli che gli sono chiesti",
        "view.state.case.asked_nothing": "nessuno: è sospeso",
        "view.state.reviewed": "Le risposte riviste da una persona",
        "view.state.reviewed.count": "{good} dette buone, {bad} dette cattive.",
        "view.state.newest": "L'esecuzione più recente",
        "view.state.newest.none": "La suite non ha mai girato.",
        "view.state.newest.run": "{run}, codice di uscita {exit_code}.",
        "view.state.reference": "Il riferimento in vigore",
        "view.state.reference.none": (
            "Nessun riferimento ancora: nessuna esecuzione è stata promossa."
        ),
        "view.state.reference.key": "{reference}, promosso {at}.",
        "view.state.unknown": "in un momento che non registra",
        "view.state.recordings": "Le registrazioni in attesa",
        "view.state.recordings.none": (
            "Il tenant {tenant} non ha registrazioni di questa suite."
        ),
        "view.state.recordings.not_read": (
            "Dall'ultimo import: non letto, perché la suite non dichiara una "
            "fonte di cattura."
        ),
        "view.state.recordings.since": "{count} registrate dall'ultimo import.",
        "view.state.recordings.never": "Mai importata: {count} registrate in tutto.",
        "view.state.next": "Il passo dopo",
        "view.state.where": "Dove sei dice di più",
        "view.runs.state": "Lo stato di questa suite, intero",
        "view.state.review": "Rivedile una alla volta: {count} non ancora riviste",
        "view.nav.review": "Revisione",
        "view.title.review": "Revisione — {suite}",
        "view.review.waiting": (
            "{count} risposta/e non ancora rivista/e, nell'ordine dell'elenco."
        ),
        "view.review.done": (
            "Nessuna risposta in attesa: ciascuna è nel file, o dice perché non "
            "può esserci."
        ),
        "view.review.by": ", da {by}",
        "view.review.written": "Scritta: {answer}, {flag}, da {by}.",
        "view.review.nobody": "nessuno che il file nomini",
        "view.review.not_written": (
            "La risposta che l'indirizzo nomina non è nel file."
        ),
        "view.review.case": "Caso",
        "view.review.question": "La domanda, e il suo contesto",
        "view.review.answer": "La risposta, intera",
        "view.review.steps": "I passi che ha fatto",
        "view.review.arguments": "Argomenti",
        "view.review.result": "Risultato",
        "view.review.no_result": (
            "La registrazione non ha un risultato per questa chiamata."
        ),
        "view.review.documents": (
            "Un documento che la risposta cita è mostrato dove la registrazione "
            "lo porta: nella domanda, o come risultato di uno strumento in un "
            "passo."
        ),
        "view.review.actor.model": "{index} · il modello",
        "view.review.actor.tool": "{index} · uno strumento",
        "view.review.as": (
            "Rivedi come {by}. Cambia il nome qui sotto per una pressione tua."
        ),
        "view.review.next": "Avanti, senza scrivere",
        "view.review.rule": "Che cosa vuol dire un sì, con le parole di questa suite",
        "view.review.no_rule": (
            "Questa suite non dice che cosa vuol dire un sì: review_rule nel suo "
            "[suite] lo direbbe qui, sopra ogni verdetto."
        ),
        "view.review.failing": (
            "Su un no all'intera risposta, spunta i controlli che non sono "
            "passati: ogni altro controllo giudicato è atteso passare."
        ),
        "view.review.revise": (
            "Cambia il verdetto, dopo aver letto i disaccordi: scritto accanto "
            "a quello dato alla cieca, mai al suo posto"
        ),
        "view.review.revised": "Rivisto in {flag}: il gate tiene questo.",
        "view.review.state": "Lo stato della suite",
        "view.where.idle_checks": "Controlli che non giudicano nessun caso: {checks}",
        "series.said.one": (
            "Serie {name}: 1 run, {usd} USD misurati, le chiamate al target e "
            "quelle dei giudici insieme"
        ),
        "series.said.many": (
            "Serie {name}: {runs} run, {usd} USD misurati, le chiamate al "
            "target e quelle dei giudici insieme"
        ),
        "series.at_least.unpriced": (
            "almeno: un suo run non ha dato un prezzo a ogni chiamata"
        ),
        "series.at_least.unrecorded": (
            "almeno: un suo run non ha registrato se ha dato un prezzo a ogni chiamata"
        ),
        "series.counted.one": (
            "1 suo run non è finito, ed è contato sui casi che ha registrato"
        ),
        "series.counted.many": (
            "{count} suoi run non sono finiti, e sono contati sui casi che hanno "
            "registrato"
        ),
        "series.unread.one": (
            "1 run di questa suite non finito ha lasciato un journal che questo "
            "digline non sa leggere, e non è contato"
        ),
        "series.unread.many": (
            "{count} run di questa suite non finiti hanno lasciato journal che "
            "questo digline non sa leggere, e non sono contati"
        ),
        "view.where.command": "Il comando",
        "view.where.root": "In {root}, una delle radici che {file} dichiara:",
        "view.where.docs": "La pagina che dice di più",
        "view.where.open": "Aprila qui",
        "view.where.language": "Registrare, nel linguaggio dell'applicazione",
        "view.where.lines": "Tre righe da {page}, come stanno lì.",
        "view.where.shapes": "Le registrazioni, per forma dell'output",
        "view.where.never": "nessun import ancora",
        "view.where.nothing_recorded.title": "Ancora nessuna registrazione",
        "view.where.nothing_recorded.say": (
            "digline non ha registrazioni del tenant {tenant}, e questa suite non "
            "ha mai girato. Registra quello che l'applicazione chiede al modello, "
            "dal suo linguaggio, e le chiamate diventano il materiale di una suite."
        ),
        "view.where.reference_only.title": "Un riferimento, e nessuna esecuzione qui",
        "view.where.reference_only.say": (
            "La suite {suite} non ha esecuzioni in questo archivio, e il suo "
            "riferimento è committato: un clone contiene baselines/ e non "
            "runs/, che git ignora. digline reference dice se il riferimento "
            "vale ancora per la suite in vigore; digline run, poi digline "
            "compare, misura il target rispetto a esso."
        ),
        "view.where.reference_only.reference": (
            "Il riferimento è {reference}, impostato il {promoted_at}."
        ),
        "view.where.reference_only.undated": (
            "Il riferimento è {reference}; il suo documento non registra quando "
            "è stato impostato."
        ),
        "view.where.recording_off.title": "La registrazione è spenta",
        "view.where.recording_off.say": (
            "L'interruttore del tenant {tenant} dice spento, e le {count} "
            "registrazioni che tiene sono già passate tutte da un import. "
            "Accendilo per tenere le chiamate che l'applicazione fa da ora in poi."
        ),
        "view.where.unassigned.title": "{count} chiamata/e senza suite",
        "view.where.unassigned.say": (
            "Ogni registrazione del tenant {tenant} viene da una chiamata che non "
            "ha nominato una suite, quindi nessuna suite la legge. Nomina la suite "
            "dove la chiamata è fatta, o elenca queste chiamate come di una suite "
            "con --from _unassigned."
        ),
        "view.where.no_suite_yet.title": (
            "{count} registrazione/i in {suite}, nessuna suite ancora"
        ),
        "view.where.no_suite_yet.say": (
            "Le registrazioni nominano la suite {suite}, e nessuna suite dichiara "
            "dove vanno i suoi casi catturati, quindi niente le legge come casi. "
            "Scrivi la suite con una dichiarazione di capture, o lascia che un "
            "agente ne proponga una con il metodo di digline."
        ),
        "view.where.to_import.title": "{count} dall'ultimo import",
        "view.where.to_import.say": (
            "La suite {suite} ha {count} registrazione/i che nessun import ha "
            "ancora letto. Elencale, e nomina le risposte a cui diresti sì o no."
        ),
        "view.where.never_run.title": "La suite non ha mai girato",
        "view.where.never_run.unread.title": (
            "Le esecuzioni della suite non sono allo schema di questa versione"
        ),
        "view.where.never_run.unread.say": (
            "La suite {suite} ha {count} esecuzione/i registrata/e, {held}, e "
            "questa versione legge lo schema {schema}, quindi qui non ne è letta "
            "nessuna."
        ),
        "view.where.unread.held": "{count} allo schema {version}",
        "per_sample.this_run": "questa esecuzione",
        "timing.both": (
            "{name}: mediana {before_median} ms → {now_median} ms, peggiore "
            "{before_max} → {now_max} ms ({before_samples} e {now_samples} "
            "campioni)"
        ),
        "timing.one": (
            "{name}: mediana {median} ms, peggiore {max} ms ({samples} campioni)"
        ),
        "timing.alone": (
            "{name}: mediana {median} ms, peggiore {max} ms ({samples} campioni), "
            "solo in {side}"
        ),
        "timing.no_reference": "il riferimento non registra tempi",
        "timing.reference": "il riferimento",
        "timing.heading": "Tempi",
        "timing.heading.replayed": "Tempi, come li registrò l'esecuzione riprodotta",
        "case_time.heading": "Tempo per caso, del target",
        "case_time.heading.replayed": (
            "Tempo per caso, del target, come lo registrò l'esecuzione riprodotta"
        ),
        "case_time.one": (
            "{case}: mediana {median} ms, peggiore {max} ms ({samples} campioni)"
        ),
        "case_time.unrecorded": (
            "{case}: non registrato, nessuna sua risposta porta un tempo"
        ),
        "case_time.none": (
            "Non registrato: questo documento non porta risposte registrate. "
            "Un'esecuzione di una suite con record_responses tiene il tempo del "
            "target con ogni risposta, nel documento di quell'esecuzione e in "
            "nessun altro."
        ),
        "duration.heading": "Quanto è durata l'esecuzione",
        "duration.none": "Non registrato: questo documento non porta una durata.",
        "duration.ms": "{ms} ms",
        "duration.at_least.one": (
            "almeno {ms} ms; 1 tratta su {legs} non ha registrato il suo tempo"
        ),
        "duration.at_least.many": (
            "almeno {ms} ms; {missing} tratte su {legs} non hanno registrato il "
            "loro tempo"
        ),
        "duration.run": "l'esecuzione: {wall}",
        "duration.target": "le chiamate al target: {ms} ms",
        "duration.target.none": "le chiamate al target: nessuna",
        "duration.judges": "le chiamate ai giudici: {ms} ms",
        "duration.judges.unrecorded": (
            "le chiamate ai giudici: non registrato, un giudice di questa "
            "esecuzione non ha tenuto il tempo"
        ),
        "duration.left_out.one": (
            "il tempo di 1 chiamata non era un tempo, e non è in nessuno di questi"
        ),
        "duration.left_out.many": (
            "i tempi di {count} chiamate non erano tempi, e non sono in nessuno "
            "di questi"
        ),
        "duration.leg": "tratta {leg} di {legs}, iniziata alle {at}",
        "judge_time.heading": "Tempo per caso, dei giudici",
        "judge_time.none": (
            "Non registrato: questo documento non porta il tempo dei giudici."
        ),
        "judge_time.no_call.any": "Nessun caso ha chiamato un giudice.",
        "judge_time.no_call": "{case}: nessuna chiamata al giudice",
        "judge_time.unrecorded": "{case}: non registrato",
        "judge_time.one.one": "{case}: {median} ms (1 chiamata)",
        "judge_time.one.many": (
            "{case}: mediana {median} ms, peggiore {max} ms ({samples} chiamate)"
        ),
        "compare.judges": (
            "giudici: il caso mediano {before_median} ms → {now_median} ms, "
            "chiamata peggiore {before_max} → {now_max} ms (chiamate: "
            "{before_calls} e {now_calls})"
        ),
        "compare.judges.alone": (
            "giudici: il caso mediano {median} ms, chiamata peggiore {max} ms "
            "(chiamate: {calls}); {why}"
        ),
        "compare.judges.unrecorded": "il riferimento non registra tempo dei giudici",
        "compare.judges.no_call": "il riferimento non ha chiamato giudici",
        "compare.duration": "durata dell'esecuzione: {before} → {now}",
        "compare.duration.unrecorded": (
            "durata dell'esecuzione: {now}; il riferimento non registra una durata"
        ),
        "partial.cases.of": "{count} di {declared} casi",
        "partial.side": (
            "{side} è una misura parziale: {cases} × {samples} campioni, dove "
            "la suite ne chiede {suite_samples}"
        ),
        "partial.side.aggregate": (
            "{side} è una misura parziale: {cases} × {samples} campioni, dove "
            "la suite ne chiede {suite_samples}. Un aggregato è letto sui casi "
            "che entrambe le esecuzioni hanno giudicato"
        ),
        "partial.config": (
            "La sua configurazione è {config}, non quella della suite, "
            "{suite_config}: i campioni e la soglia con cui è stata lanciata "
            "sono tra le regole con cui è stata misurata, quindi si confronta "
            "solo con una misura presa allo stesso modo."
        ),
        "partial.cases.one": "1 caso",
        "partial.cases.many": "{count} casi",
        "partial.line.proposal": (
            "Una misura parziale dei check di una proposta: {checks} di "
            "suite.proposed.toml com'era a {digest}, su {cases} × {samples} "
            "campioni, con il target e il giudice della suite. Nessuno di questi "
            "check è della suite: promote e compare la rifiutano"
        ),
        "partial.line": (
            "Una misura parziale: {cases} × {samples} campioni, dove la suite "
            "ne chiede {suite_samples}. Non è un'esecuzione della suite: promote "
            "e compare la rifiutano, e diff la legge accanto a un'altra misura "
            "parziale a {samples} campioni"
        ),
        "partial.line.suite_samples": (
            "Una misura parziale: {cases} × {samples} campioni, quanti la suite "
            "ne chiede. Non è un'esecuzione della suite: promote e compare la "
            "rifiutano, e diff la legge accanto a un'altra misura parziale a "
            "{samples} campioni, o accanto a un'esecuzione della suite dove ha "
            "tenuto la soglia della suite"
        ),
        "per_sample.cost": "costo medio {mean}, mediano {median}",
        "per_sample.time": "tempo medio {mean}, mediano {median}",
        "per_sample.time.of.one": ("tempo medio {mean}, mediano {median} da 1 di esse"),
        "per_sample.time.of.many": (
            "tempo medio {mean}, mediano {median} da {timed} di esse"
        ),
        "per_sample.time.left_out.one": (
            "nessun tempo: quello registrato non è un tempo"
        ),
        "per_sample.time.left_out.many": (
            "nessun tempo: i {count} registrati non sono tempi"
        ),
        "per_sample.recorded.one": (
            "Per campione, {label}: {figures}, su 1 risposta registrata."
        ),
        "per_sample.recorded.many": (
            "Per campione, {label}: {figures}, su {count} risposte registrate."
        ),
        "per_sample.billed.one": (
            "Per campione, {label}: costo medio {mean} dal suo conto, su 1 "
            "chiamata; nessuna mediana e nessun tempo, perché non ha registrato "
            "le risposte."
        ),
        "per_sample.billed.many": (
            "Per campione, {label}: costo medio {mean} dal suo conto, su {calls} "
            "chiamate; nessuna mediana e nessun tempo, perché non ha registrato "
            "le risposte."
        ),
        "per_sample.reference.one": (
            "Il riferimento: costo medio {mean} dal suo conto, su 1 chiamata, e "
            "solo la media: un riferimento non tiene risposte registrate, quindi "
            "non ha mediana né tempo."
        ),
        "per_sample.reference.many": (
            "Il riferimento: costo medio {mean} dal suo conto, su {calls} "
            "chiamate, e solo la media: un riferimento non tiene risposte "
            "registrate, quindi non ha mediana né tempo."
        ),
        "per_sample.moved": "Variazione: {what}.",
        "per_sample.moved.mean_usd": "costo medio {by}",
        "per_sample.moved.billed_usd": "costo medio {by}, conto contro conto",
        "per_sample.moved.median_usd": "costo mediano {by}",
        "per_sample.moved.mean_ms": "tempo medio {by}",
        "per_sample.moved.median_ms": "tempo mediano {by}",
        "compare.config_moved": (
            "latest è {run}, fatta sotto la configurazione {run_hash}; la suite "
            "in vigore qui, con il suo target, è {now}. Le sue cifre sono "
            "misurate con controlli, giudice o prezzi diversi da questi: "
            "digline run misura con questi."
        ),
        "view.where.unread.older": (
            "digline migrate porta allo schema attuale quelle più vecchie."
        ),
        "view.where.unread.newer": "Quelle più nuove le legge un digline più nuovo.",
        "view.where.replay": (
            "L'esecuzione più recente è un ripasso di {source}, che non ha "
            "chiesto niente al target; la più recente che l'ha fatto, "
            "{measured}, esce {exit_code}."
        ),
        "view.where.replay.compared": (
            "L'esecuzione più recente è un ripasso di {source}, che non ha "
            "chiesto niente al target; la più recente che l'ha fatto, "
            "{measured}, esce {exit_code} rispetto al riferimento."
        ),
        "view.where.replay.alone": (
            "L'esecuzione più recente è un ripasso di {source}, che non ha "
            "chiesto niente al target, e qui non è letta nessuna esecuzione "
            "della suite che l'abbia fatto."
        ),
        "view.where.never_run.say": (
            "La suite {suite} tiene {count} risposta/e rivista/e e nessuna "
            "esecuzione. Falla girare per leggere che cosa dicono i suoi "
            "controlli: questa pagina mostra il comando e non lo lancia mai."
        ),
        "view.where.cases_changed.title": ("L'ultimo run è stato fatto con altri casi"),
        "view.where.cases_changed.say": (
            "L'ultimo run della suite {suite} si discosta dai casi che la suite "
            "dichiara ora per {count} caso/i: contiene un caso che la suite non "
            "dichiara più, o gliene manca uno che la suite ha aggiunto. Fai "
            "girare di nuovo la suite; oppure, per un caso tolto dalla suite, "
            "escludilo alla promozione con digline promote --exclude CASO --by "
            "NOME."
        ),
        "view.where.judge_disagrees.title": (
            "Il giudice non è d'accordo con una persona su {count}"
        ),
        "view.where.judge_disagrees.say": (
            "L'esecuzione più recente ha {count} risposta/e rivista/e che il "
            "giudice ha contraddetto o caso/i di calibrazione fuori dalla banda. "
            "Leggili prima di ogni altro numero: il sì o il no di una persona è "
            "il verdetto atteso."
        ),
        "view.where.green_without_red.title": "Verde senza un rosso",
        "view.where.green_without_red.say": (
            "L'esecuzione più recente esce 0, e nessuna esecuzione della suite "
            "{suite} ha mai fatto fallire un controllo. Una suite che non può "
            "fallire non misura niente: aggiungi un caso su cui deve fallire."
        ),
        "view.where.new_setup.title": "{count} risposta/e da un setup nuovo",
        "view.where.new_setup.say": (
            "Il setup in vigore ha risposto per la prima volta dopo l'esecuzione "
            "più recente, e {count} delle sue risposte sono a casi a cui ha "
            "risposto anche un setup precedente. Leggile fianco a fianco prima "
            "che la suite giri di nuovo."
        ),
        "view.where.no_reference.title": "Ancora nessun riferimento",
        "view.where.no_reference.say": (
            "La suite {suite} ha {count} esecuzione/i, la più recente esce 0, e "
            "nessun riferimento è stato promosso, quindi niente di successivo è "
            "confrontato con qualcosa. Leggi le esecuzioni, scegli quella alla "
            "mediana e promuovila con digline promote --run CHIAVE --replacing "
            "none."
        ),
        "view.where.cases.added": (
            "Dichiarati dalla suite e assenti dall'esecuzione più recente: {cases}."
        ),
        "view.where.cases.removed": (
            "Nell'esecuzione più recente e non più dichiarati dalla suite: {cases}."
        ),
        "view.where.worse_than_reference.title": "Peggio del riferimento",
        "view.where.worse_than_reference.none.title": (
            "Non verde rispetto al riferimento"
        ),
        "view.where.worse_than_reference.say": (
            "L'esecuzione più recente della suite {suite} esce 0, e "
            "l'esecuzione più recente, confrontata con il riferimento, esce "
            "{compared_exit_code}: {count} controllo/i peggiorato/i. digline "
            "compare dice quali."
        ),
        "view.where.suites_ran.title": "Esecuzioni, e nessuna registrazione",
        "view.where.suites_ran.say": (
            "digline non ha registrazioni del tenant {tenant}, e {count} delle "
            "sue suite hanno esecuzioni. Indica il file di una suite con --suite "
            "per leggere dove si trova."
        ),
        "view.where.suites_ran.compared": (
            "Suite {suite}: {runs} esecuzione/i, la più recente esce "
            "{exit_code}, e confrontata con il riferimento esce "
            "{compared_exit_code}."
        ),
        "view.where.suites_ran.unpaired": (
            "Suite {suite}: {runs} esecuzione/i, la più recente esce "
            "{exit_code}, e compare non la confronta con il riferimento: digline "
            "explain la legge da sola."
        ),
        "view.where.suites_ran.unreferenced": (
            "Suite {suite}: {runs} esecuzione/i, la più recente esce "
            "{exit_code}, e nessun riferimento è stato promosso."
        ),
        "view.where.nothing_to_do.title": "Niente da fare",
        "view.where.nothing_to_do.say": (
            "{count} caso/i, l'esecuzione più recente esce 0, e l'ultimo import "
            "ha letto le registrazioni fino a {last_import}. Torna quando "
            "l'applicazione cambia."
        ),
        "view.where.nothing_to_do.never_imported": (
            "{count} caso/i, e l'esecuzione più recente esce 0. Torna quando "
            "l'applicazione cambia."
        ),
        "view.where.last_run_red.title": "L'esecuzione più recente esce {exit_code}",
        "view.where.last_run_red.say": (
            "L'esecuzione più recente della suite {suite} esce {exit_code}, per "
            "un motivo che nessuno degli stati prima di questo nomina. digline "
            "explain dice quale."
        ),
        "view.nav.runs": "Esecuzioni",
        "view.nav.report": "Rapporto",
        "view.nav.recordings": "Registrazioni",
        "view.nav.setups": "Fra i setup",
        "view.nav.recorder": "Registratore",
        "view.nav.proposal": "Proposta",
        "view.title.proposal": "Proposta — {suite}",
        "view.where.no_suite_yet.proposal": (
            "digline suggest ha scritto una proposta, non ancora adottata: {proposal}."
        ),
        "view.where.proposal.open": "Leggi la proposta",
        "view.proposal.heading": (
            "La proposta che digline suggest ha scritto per {suite}"
        ),
        "view.proposal.lead": (
            "Una proposta, non una suite: nessun comando di digline la legge, "
            "niente in essa è un verdetto, e nessuna risposta è stata marcata. "
            "Questa pagina legge il file e non scrive niente; adottarne le righe "
            "nella tua suite tocca a te."
        ),
        "view.proposal.lead.bench": (
            "Una proposta, non una suite: niente in essa è un verdetto, e "
            "nessuna risposta è stata marcata. Questa pagina scrive i numeri di "
            "un check che il file contiene, e il digest accanto, e nient'altro; "
            "adottarne le righe nella tua suite tocca a te."
        ),
        "view.bench.write": "Scrivi questi numeri",
        "view.bench.write.note": (
            "Nel file, accanto alla tua suite. Nessun comando lo fa: puoi "
            "modificare il file tu. Il commento accanto a un valore resta com'era."
        ),
        "view.bench.rejected.as_it_stands": (
            "Hai rifiutato questo check così com'è, in suite.rejected.toml."
        ),
        "view.bench.rejected.other_numbers": (
            "Hai rifiutato questo check con altri parametri, in "
            "suite.rejected.toml. Quel rifiuto non lo copre così com'è."
        ),
        "view.bench.memo": (
            "Non si è potuto leggere quali check hai rifiutato: {error}"
        ),
        "view.bench.title": "Misura alcuni di questi check",
        "view.bench.intro": (
            "I check che scegli, sui casi che scegli, con il target e il "
            "giudice della suite: il giudice che la proposta nomina è un "
            "segnaposto. I check della suite non sono chiesti. È una misura "
            "parziale, quindi promote e compare la rifiutano. Niente è chiamato "
            "prima della pagina successiva, che chiede di riscrivere il numero "
            "di chiamate."
        ),
        "view.bench.checks": "Check della proposta",
        "view.bench.command": (
            "Nessun comando misura una proposta. Questo misura gli stessi casi "
            "con i check della suite, e i numeri della proposta non ci sono:"
        ),
        "view.bench.no_check": (
            "refused: il modulo non nomina nessun check della proposta."
        ),
        "view.proposal.file": "Il file",
        "view.proposal.declaration": "Cosa dichiara",
        "view.proposal.notes": "Cosa dice il file accanto",
        "view.proposal.checks": "I check, nell'ordine del file",
        "view.proposal.key": "Chiave",
        "view.proposal.value": "Valore",
        "view.proposal.mark": "Marcato",
        "view.proposal.mark.placeholder": "un segnaposto: tocca a te scriverlo",
        "view.proposal.mark.assistant": "dall'assistente, non misurato",
        "view.proposal.mark.draft": "dall'assistente: una bozza, da leggere",
        "view.proposal.said": "L'assistente ha detto",
        "view.proposal.counterexample": "Il controesempio",
        "view.proposal.calibration": "Lo scheletro di calibrazione",
        "view.proposal.unread": (
            "Righe che questa pagina non ha saputo collocare, così come stanno"
        ),
        "view.proposal.none": (
            "Nessuna proposta per {suite} dove digline suggest la scrive. Questa "
            "pagina ha guardato in:"
        ),
        "view.proposal.invalid": "Il file c'è e non si è potuto leggere: {error}",
        "view.proposal.commands": (
            "Il comando che la scrive, senza assistente e con. Un modello che "
            "[suggest] nomina nel suite.toml è chiamato solo con --assist, e "
            "--model vince su di esso. Qui è mostrato e mai eseguito: quanto "
            "costa un modello si dice prima della chiamata."
        ),
        "view.proposal.overwrite": (
            "digline suggest non sovrascrive una proposta: sposta o cancella "
            "{path} prima."
        ),
        "view.writes.behind": (
            "Questa pagina non scrive niente: l'import e l'interruttore del "
            "registratore li serve solo digline view --allow-record."
        ),
        "view.title.recordings": "Registrazioni — {suite}",
        "view.nocapture.lead": (
            "La suite {suite} non dichiara una sorgente di cattura, quindi qui "
            "non ci sono risposte registrate da elencare o da rivedere."
        ),
        "view.nocapture.need": (
            "Questa pagina legge che cosa ha risposto la tua applicazione in "
            "produzione o in prova, registrato da digline record, e il file che "
            "la suite indica per i casi che ne prende: Suite.capture in un "
            "suite.py, o una tabella [capture] in un suite.toml. digline "
            "suggest ne propone una dalle registrazioni."
        ),
        "view.nocapture.more": "Come si dichiara:",
        "view.recordings.column.id": "Risposta",
        "view.recordings.column.when": "Prima registrazione",
        "view.recordings.column.setup": "Setup",
        "view.recordings.column.answer": "Testo",
        "view.recordings.column.times": "Risposte uguali",
        "view.recordings.column.state": "Stato",
        "view.recordings.whole": "mostra tutto",
        "view.recordings.earlier": "precedente",
        "view.recordings.undated": "senza data",
        "view.recordings.attached": "{count} chiamata/e collegate",
        "view.recordings.from_first_call": "caso dalla prima chiamata",
        "view.title.answer": "Risposta {answer} — {suite}",
        "view.answer.input": "Input",
        "view.answer.response": "Testo",
        "view.answer.back": "Torna alle registrazioni",
        "view.answer.missing": (
            "{answer} non è una risposta che le registrazioni della suite "
            "{suite} contengono."
        ),
        "view.title.setups": "Fra i setup — {suite}",
        "view.setups.lead": (
            "Le risposte registrate per la suite {suite} nel tenant {tenant}, "
            "per caso e per setup, dalla più vecchia. Mostrate, mai giudicate."
        ),
        "view.setups.setups": "I setup, nell'ordine della loro prima risposta",
        "view.setups.pick": "Affianca",
        "view.setups.and": "e",
        "view.setups.go": "Mostra",
        "view.setups.side": "A {a}, B {b}",
        "view.setups.keys": "Chiavi in cui i due setup differiscono ({same} uguali)",
        "view.setups.keys.none": "I due setup hanno le stesse {same} chiavi.",
        "view.setups.absent": "assente in {side}",
        "view.setups.chars": "{chars} caratteri",
        "view.setups.messages.one": "{count} messaggio",
        "view.setups.messages.many": "{count} messaggi",
        "view.setups.episode": (
            "chiamate al modello per episodio: {calls} · modelli: {models}"
        ),
        "view.setups.unrecorded": "non registrati",
        "view.setups.case": "Caso {case_id} · {kind}",
        "view.setups.digest": (
            "setup {digest}: mostrato dai suoi primi 8 caratteri, come lo stampa "
            "digline record compare; il file dei casi lo tiene intero"
        ),
        "view.setups.over_time": "solo questo caso, nel tempo",
        "view.setups.every_case": "tutti i casi",
        "view.setups.column.when": "Registrata",
        "view.setups.column.setup": "Setup",
        "view.setups.column.digest": "Digest",
        "view.setups.column.answer": "Risposta",
        "view.setups.column.times": "Volte",
        "view.setups.through": "fino a {last}",
        "view.setups.nothing": "niente di registrato",
        "view.setups.chart": (
            "La lunghezza di ogni risposta registrata, in caratteri, per setup, "
            "nel tempo. La stessa risposta registrata di nuovo è un punto alla "
            "stessa altezza; la tabella dice quale risposta era."
        ),
        "view.setups.chart.label": "caratteri",
        "view.setups.empty": (
            "Niente di registrato per la suite {suite} nel tenant {tenant}."
        ),
        "view.setups.only": "Solo: {filters}",
        "view.not_shown.orphans": "orfane",
        "view.not_shown.detached": "chiamate il cui episodio non è fra i file",
        "view.not_shown.interrupted": "episodi interrotti",
        "view.not_shown.oversize": "oltre il tetto di una registrazione",
        "view.not_shown.unreadable": "file che non sono registrazioni leggibili",
        "view.not_shown.undated": "senza recorded_at",
        "view.not_shown": "Non mostrate",
        "view.title.recorder": "Registratore — {tenant}",
        "view.recorder.size": "Registrazioni, come scritte",
        "view.recorder.size.note": "byte; sul disco occupano di più",
        "view.recorder.ceiling": "Tetto",
        "view.recorder.ceiling.none": "nessuno letto",
        "view.recorder.held": "Registrazioni tenute",
        "view.recorder.held.note": "chiamate {calls} · episodi {episodes}",
        "view.recorder.to_import": "Da importare",
        "view.recorder.to_import.since": "suite {suite}, dall'ultimo import",
        "view.recorder.to_import.never": "suite {suite}, mai importata: tutte",
        "view.recorder.not_read": "non letto",
        "view.recorder.not_read.note": (
            "si legge per una suite che dichiara il suo file di cattura"
        ),
        "view.recorder.state.absent": "nessun file dell'interruttore",
        "view.recorder.state.invalid": "file dell'interruttore non valido",
        "view.recorder.state.on": "registrazione accesa",
        "view.recorder.state.off": "registrazione spenta",
        "view.recorder.switch": "Interruttore",
        "view.recorder.writes_to": "Scrive in",
        "view.recorder.values": "Valori",
        "view.recorder.default": "predefinito",
        "view.recorder.declared": "dichiarato",
        "view.recorder.refused": "Rifiutato",
        "view.recorder.absent": (
            "Senza file, un'applicazione registra solo con DIGLINE_RECORD=1, e "
            "solo in sviluppo."
        ),
        "view.recorder.stopped": "Il registratore si è fermato al tetto.",
        "view.recorder.unreadable": "{count} file che non sono registrazioni",
        "view.recorder.from_gate": (
            "suite {suite}: {count} da esecuzioni del gate, tenute a parte: non "
            "elencate, importate né confrontate"
        ),
        "view.recorder.uncounted": (
            "Non contato: {count} processo/i hanno registrazioni e nessun "
            "conteggio, quindi non si sa cosa non vi è stato registrato."
        ),
        "view.recorder.column.suite": "Suite",
        "view.recorder.column.calls": "Chiamate",
        "view.recorder.column.inside": "In un episodio",
        "view.recorder.column.orphans": "Orfane",
        "view.recorder.column.episodes": "Episodi",
        "view.recorder.column.interrupted": "Interrotti",
        "view.recorder.column.since": "Dall'ultimo import",
        "view.recorder.column.not_recorded": "Non registrate",
        "view.recorder.never": "mai importata, {count} in tutto",
        "view.recorder.no_suite": "Nessuna suite ha registrazioni in questo tenant.",
        "view.recordings.column.elect": "Nominala",
        "view.import.by": "Il tuo nome, il marchio di ogni caso (--by)",
        "view.import.button": "Scrivi le risposte nominate",
        "view.mark.partial": (
            "una misura parziale, {samples} campioni dei casi scelti al lancio: "
            "non è un'esecuzione della suite"
        ),
        "view.case.not_chosen": "non scelto in questa misura parziale",
        "view.read_only.runs": (
            "non promuove — riavvia con --allow-promote per promuovere"
        ),
        "view.read_only.runs.why": (
            "Questo server lancia misure parziali, con --allow-run, e non "
            "promuove: nessun pulsante su nessuna riga, e POST /promote non è "
            "una rotta."
        ),
        "view.launch.title": "Misura alcuni casi",
        "view.launch.intro": (
            "Una misura parziale: i casi che scegli, con i campioni che scegli. "
            "Non è un'esecuzione della suite, quindi promote e compare la "
            "rifiutano e diff la legge. Niente viene chiamato prima della "
            "pagina seguente, che dice cosa sarà l'esecuzione e ti chiede di "
            "riscrivere il suo numero di chiamate."
        ),
        "view.launch.cases": "Casi",
        "view.launch.samples": "Campioni, dove la suite ne chiede {samples}",
        "view.launch.min_agreement": (
            "Soglia di accordo, solo dove questi campioni non raggiungono quella "
            "della suite (per esempio 7/10)"
        ),
        "view.launch.button": "Pianifica l'esecuzione",
        "view.launch.ceiling": (
            "Ogni esecuzione lanciata da questa pagina si ferma sopra {usd} USD, "
            "il --max-cost con cui è stato avviato il server. Il form non può "
            "alzarlo."
        ),
        "view.probe.title": "Cosa sarà questa esecuzione",
        "view.probe.plan": "Le chiamate che pianifica:",
        "view.probe.estimate": (
            "Quanto è probabile che costi, una stima, non un tetto:"
        ),
        "view.probe.ceiling": (
            "Il tetto è del server: l'esecuzione si ferma tra due casi quando ha "
            "misurato di aver speso più di {usd} USD."
        ),
        "view.probe.count": (
            "Scrivi il numero di chiamate al target, dalla riga sopra, per avviarla"
        ),
        "view.probe.button": "Eseguila",
        "view.run.title": "L'esecuzione lanciata da questa pagina",
        "view.run.none": (
            "Nessuna esecuzione è stata lanciata da questa pagina da quando è partita."
        ),
        "view.run.running": (
            "In corso: {cases} × {samples} campioni. Ricarica la pagina per "
            "leggerne lo stato."
        ),
        "view.run.done": "Finita: esecuzione {run_key}.",
        "view.run.alone": "Leggila da sola",
        "view.run.diff": (
            "Confrontala con diff con {run_key}, la misura parziale più recente "
            "con gli stessi campioni"
        ),
        "view.run.no_diff": (
            "Nessun'altra misura parziale con questi campioni, con questa "
            "configurazione, con cui confrontarla con diff."
        ),
        "view.run.stopped": "Fermata dal tetto: {said}.",
        "view.run.resume": ("Il comando che la finisce, che questa pagina non esegue:"),
        "view.run.failed": "Non è finita: {why}",
        "view.run.note": (
            "Nessun verdetto e nessun codice d'uscita: una misura parziale non "
            "decide niente."
        ),
        "view.run.busy": (
            "rifiutato: un'esecuzione lanciata da questa pagina è in corso, e la "
            "pagina ne lancia una alla volta. Il suo stato è su /run."
        ),
        "view.run.no_cases": (
            "rifiutato: scegli i casi da misurare. La pagina misura alcuni casi "
            "e mai l'intera suite."
        ),
        "view.run.whole": (
            "rifiutato: ogni caso con i campioni della suite è un'esecuzione "
            "della suite, che questa pagina non lancia mai: la fa digline run, e "
            "promote la legge."
        ),
        "view.run.ceiling_field": (
            "rifiutato: il tetto è il --max-cost del server, {usd} USD, e un "
            "form non può fissarne uno."
        ),
        "view.run.samples": (
            "rifiutato: i campioni sono un numero intero, e il form porta {value!r}."
        ),
        "view.run.calls": (
            "rifiutato: il numero di chiamate è un intero, e il form porta {value!r}."
        ),
        "view.register.title": "Registra cosa hai deciso di questo confronto",
        "view.register.optional": (
            "Facoltativo: il verdetto qui sopra vale anche senza. Il registro "
            "tiene in git che cosa una persona ha deciso di un confronto, e "
            "perché:"
        ),
        "view.register.note": (
            "Una decisione è di una persona, e questa pagina non ne scrive "
            "nessuna. Lancia uno di questi comandi dove fai i commit: aggiunge "
            "una riga al registro, che committi tu, e la ragione va nel "
            "messaggio di quel commit."
        ),
        "view.command.note": (
            "Il comando che fa quello che fa il bottone. Segue il form mentre lo "
            "compili dove lo script della pagina gira, e altrimenti mostra il "
            "form come è stato servito."
        ),
        "view.switch.title": "Accendi o spegni il registratore",
        "view.switch.on": "Accendi",
        "view.switch.off": "Spegni",
        "view.switch.production": "produzione (--production)",
        "view.switch.sample": "campione (--sample)",
        "view.switch.redact": "redazione (--redact)",
        "view.switch.ceiling": "tetto, byte (--ceiling)",
        "view.switch.interval": "intervallo, secondi (--interval)",
        "view.write.refused": "Non è stato scritto niente. {why}",
        "view.baseline": "riferimento",
        "view.column.key": "Esecuzione",
        "view.column.aggregate_note": "variazione rispetto al riferimento",
        "view.commit.dirty": "modifiche non committate",
        "view.commit.none": "nessun commit registrato",
        "view.promote.errored": (
            "{count} caso/i non è stato possibile giudicarli, quindi questa "
            "esecuzione non può diventare un riferimento: un errore non è un "
            "riferimento."
        ),
        "view.promote.older": (
            "Questa esecuzione è stata prodotta con una versione precedente "
            "della suite, quindi non può diventare un riferimento: i suoi "
            "punteggi sono stati ottenuti con regole diverse da quelle in "
            "vigore. Resta confrontabile."
        ),
        "view.chip.errored": "{count} non giudicati",
        "view.chip.older_config": "suite precedente",
        "view.chip.crossing": "artefatto trattenuto",
        "view.promote.crossing": (
            "Un file che questa suite dichiara non può uscire dal perimetro, e un "
            "riferimento porta il testo di ogni artefatto in baselines/, che è "
            "versionata. Cambia la suite prima di promuovere."
        ),
        "view.chip.nothing_judged": "nulla giudicato",
        "view.promote.nothing_judged": (
            "Questo run non ha giudicato nessuno dei casi che la sua suite misura: "
            "non ha misurato niente, quindi non può diventare un riferimento."
        ),
        "view.chip.unmeasured": "non misurato",
        "view.promote.unmeasured": (
            "Non si può dire che cosa abbia misurato questo run: un controllo non "
            "si riconcilia con la sua suite, o un controllo sull'intero run non si "
            "è potuto calcolare. Un errore non è un riferimento."
        ),
        "view.chip.uncalibrated": "scala persa",
        "view.promote.uncalibrated": (
            "Un caso di calibrazione è uscito dalla sua banda dichiarata: in questo "
            "run il giudice ha perso la scala, quindi non può diventare un "
            "riferimento. Promuovi un run in cui la calibrazione ha tenuto."
        ),
        "view.chip.cases_changed": "casi diversi da quelli della suite",
        "view.promote.cases_changed": (
            "Questo run è stato fatto con casi diversi da quelli che la suite "
            "dichiara ora: contiene un caso che la suite non dichiara più, o "
            "gliene manca uno che la suite ha aggiunto, quindi così com'è non "
            "può diventare un riferimento. Un caso tolto dalla suite si può "
            "escludere per nome con digline promote --exclude CASO --by NOME; "
            "un caso aggiunto richiede un run nuovo."
        ),
        "view.chip.contradicted": "contraddice una persona",
        "view.promote.contradicted": (
            "Il giudice ha contraddetto il sì o il no di una persona su una "
            "risposta rivista, e la risposta della persona è il verdetto atteso, "
            "quindi questo run non può diventare un riferimento. Promuovi un run "
            "il cui giudice ha dato ragione a ogni persona."
        ),
        "view.chip.pinned": "pin spostato",
        "view.promote.pinned": (
            "Un file dichiarato immutabile si è spostato, o ha perso il suo "
            "percorso, rispetto al riferimento. Questa pagina non porta "
            "autorizzazioni: confronta il run e, se il cambiamento era voluto, "
            "promuovilo dalla riga di comando nominando ogni percorso con "
            "--accepting-pin."
        ),
        "view.chip.refused": "rifiutato",
        "view.promote.unnamed": (
            "Lo store rifiuterebbe di promuovere questo run, per un motivo per cui "
            "questa pagina non ha ancora un marcatore: digline promote lo nomina."
        ),
        "view.chip.partial": "parziale",
        "view.promote.partial": (
            "Questo run è una misura parziale, i casi e i campioni scelti al "
            "lancio, quindi non può diventare un riferimento: un riferimento è "
            "una misura della suite. Esegui la suite."
        ),
        "view.chip.replayed": "replay",
        "view.promote.replayed": (
            "Questo run ha giudicato di nuovo le risposte registrate di "
            "{run_key} e non ha interrogato il target, quindi non può diventare "
            "un riferimento: il suo intervallo è solo l'oscillazione del "
            "giudice. Promuovi un run che ha misurato."
        ),
        "view.read_only": ("sola lettura — riavvia con --allow-promote per promuovere"),
        "view.read_only.why": (
            "Questo server non promuove: nessun pulsante su nessuna riga, e "
            "POST /promote non è una rotta. Fermalo e avvia "
            "digline view --allow-promote per abilitare la promozione di ogni "
            "esecuzione nell'archivio, finché il server resta acceso."
        ),
        "view.action.compare": "Confronta",
        "view.action.compare.title": ("confronta questa esecuzione con il riferimento"),
        "view.action.open": "Apri",
        "view.action.open.title": (
            "questa esecuzione da sola: non c'è ancora un riferimento con cui "
            "confrontarla"
        ),
        "view.action.read": "Leggi da sola",
        "view.action.read.title": (
            "questa misura parziale da sola: compare la rifiuta, perché il "
            "riferimento misura la suite intera"
        ),
        "view.copy_snippet": "clicca la riga per selezionarla",
        "view.column.created": "Registrata",
        "view.column.env": "Ambiente",
        "view.column.commit": "Versione del codice",
        "view.column.cases": "Casi",
        "view.column.actions": "Azioni",
        "view.column.against": "Rispetto al riferimento",
        "view.against.exit": "esce con {code}",
        "view.against.worse": "esce con 1 · peggiorati: {count}",
        "view.against.reference": "riferimento",
        "view.against.refused": "non confrontabile",
        "view.artifacts.stamp": "prompt {sha}",
        "view.artifacts.title": (
            "impronta dei {count} file in prova in questa esecuzione"
        ),
        "view.column.run": "Esecuzione",
        "view.column.votes": "Voti",
        "view.no_runs": "Nessuna esecuzione registrata.",
        "view.no_aggregates": "Questa suite non dichiara aggregati.",
        "left_out.ignored": "ignorate: {parts}",
        "left_out.schema": "run allo schema {version}: {count}",
        "left_out.unreadable": "file illeggibili: {count}",
        "left_out.migrate": "esegui `digline migrate` per aggiornarle",
        "left_out.upgrade": "aggiorna digline per leggere le più recenti",
        "left_out.refused": "rifiutate: {count} run: {keys}",
        "left_out.more": "e altre {count}",
        "left_out.unnamed": (
            "lasciati fuori senza nome: {count} file il cui nome non è una "
            "chiave di run"
        ),
        "left_out.misfiled": (
            "lasciati fuori per il nome: {count} file il cui nome non è la "
            "chiave della loro run"
        ),
        "left_out.baseline_refused": "la baseline non si è potuta leggere: {why}",
        "left_out.baseline_missing": (
            "la run da cui è stata promossa la baseline, {run_key}, non è tra le run "
            "lette"
        ),
        "view.compare.pick": "Confronta",
        "view.compare.against": "con",
        "view.compare.go": "Mostra",
        "view.compare.same": "Una run confrontata con se stessa non ha nulla da dire.",
        "view.case.absent": "assente in questa run",
        "view.case.suspended": "messo da parte",
        "view.case.title": "Come è stato giudicato {case_id}, dal più vecchio",
        "view.case.votes_note": (
            "Per un controllo campionato i voti grezzi stanno sotto al punteggio "
            "combinato: è lì che il rumore del giudice si vede."
        ),
        "view.promote.button": "Tieni come riferimento",
        "view.promote.refused": "Rifiutato: {why}",
        "view.list.unavailable": (
            "L'elenco delle esecuzioni non si può mostrare: {why}"
        ),
        "view.baseline.promoted": (
            "Il riferimento è {run_key}, impostato il {promoted_at}."
        ),
        "view.baseline.is": "Il riferimento è {run_key}.",
        "view.baseline.none": "Questa suite non ha ancora un riferimento.",
        "view.baseline.unreadable": (
            "Nemmeno il riferimento si è potuto leggere: {why}"
        ),
        "view.suspend.title": "Metti da parte {case_id}",
        "view.suspend.reason": "Perché viene messo da parte?",
        "view.suspend.show": "Mostra la modifica",
        "view.suspend.explain": (
            "Una sospensione vive nella suite, che è codice. Questa pagina non "
            "scrive nulla: produce la riga da aggiungere, e la committi tu — "
            "così il motivo viaggia col caso nella stessa revisione di tutto "
            "il resto."
        ),
        "view.suspend.needs_reason": (
            "Una sospensione senza motivo dichiarato è un caso che sparisce in "
            "silenzio. Scrivi perché."
        ),
        # --- la lettura (`digline explain`, ADR 0012) ------------------------
        #
        # Vale qui la regola scritta in inglese sopra: ogni stringa è una
        # constatazione, mai un'istruzione, e nessuna parla di una seconda
        # esecuzione — una lettura riguarda una run e il suo riferimento.
        "explain.heading.tally": "Che cosa è stato eseguito",
        "explain.heading.settings.compared": "Che cosa differiva sotto",
        "explain.heading.settings.alone": "Com'era configurato",
        "explain.heading.checks.compared": "Che cosa si è mosso",
        "explain.heading.checks.alone": "Che cosa ha rilevato",
        "explain.heading.judge": (
            "Che cosa ha detto il giudice, dove i campioni non concordavano"
        ),
        "explain.heading.judge.failed": (
            "Che cosa ha detto il giudice, dove ha bocciato ogni campione"
        ),
        "explain.judge.answer.one": "la risposta:",
        "explain.judge.answer.sample": "la risposta nel campione {sample}:",
        "explain.judge.answer.more": (
            "… (altri {count} caratteri; la risposta intera: {command})"
        ),
        "explain.judge.answer.unrecorded": (
            "la risposta non è registrata; esegui con record_responses per leggerla qui"
        ),
        "explain.judge.answer.oversize": (
            "non conservata: superava il limite del registratore"
        ),
        "explain.judge.answer.unaligned": (
            "quale campione era in disaccordo non è registrato"
        ),
        "explain.tally.cases.none": "Nessun caso è stato eseguito.",
        "explain.tally.cases.one": "È stato eseguito 1 caso.",
        "explain.tally.cases.many": "Sono stati eseguiti {count} casi.",
        "explain.tally.checks.none": "Nessun controllo è stato eseguito.",
        "explain.tally.checks.one": "È stato eseguito 1 controllo.",
        "explain.tally.checks.many": "Sono stati eseguiti {count} controlli.",
        "explain.tally.unjudged.none": "Ogni caso è stato valutato.",
        "explain.tally.unjudged.one": "1 caso non è stato valutato.",
        "explain.tally.unjudged.of.one": (
            "Casi valutati: {judged} su {total}; 1 non lo è stato."
        ),
        "explain.tally.unjudged.of.many": (
            "Casi valutati: {judged} su {total}; {count} non lo sono stati."
        ),
        "explain.tally.suspended.none": "Nessun caso è sospeso.",
        "explain.tally.suspended.one": "1 caso è sospeso.",
        "explain.tally.suspended.many": "{count} casi sono sospesi.",
        "explain.tally.within_noise.one": (
            "1 controllo si è mosso, e l'intervallo misurato dal riferimento "
            "copre lo spostamento."
        ),
        "explain.tally.within_noise.many": (
            "{count} controlli si sono mossi, e gli intervalli misurati dal "
            "riferimento coprono lo spostamento."
        ),
        "explain.tally.suite_config.changed": (
            "La suite è cambiata rispetto al riferimento: questi numeri "
            "confrontano regole diverse."
        ),
        "explain.tally.suite_config.unchanged": (
            "I controlli della suite sono invariati rispetto al riferimento."
        ),
        "explain.tally.comparability": (
            "Il modo di giudicare è cambiato: questi punteggi non sono "
            "confrontabili con il riferimento. Lo strumento che ha valutato non "
            "è quello che ha valutato il riferimento, e ogni differenza qui "
            "sotto è misurata su due scale."
        ),
        "explain.tally.rejudged": (
            "Le risposte giudicate qui sono state riascoltate da una "
            "esecuzione archiviata: al sistema sotto esame non è stato chiesto "
            "nulla, quindi questi numeri misurano il modo di giudicare."
        ),
        "explain.tally.rejudged.reviewed": (
            "Questo è un giro sulle sole risposte riviste: il giudice ha "
            "giudicato quelle di un'esecuzione archiviata, e quello che dice è "
            "se il giudice è d'accordo con la persona."
        ),
        "explain.tally.rejudged.suite": (
            "Le risposte giudicate qui sono state riascoltate da una "
            "esecuzione della suite '{suite}', abbinate per id del caso: al "
            "sistema sotto esame non è stato chiesto nulla, quindi questi numeri "
            "misurano il modo di giudicare."
        ),
        "explain.tally.canary": (
            "Un controllo sentinella si è mosso. Non entra in nessun "
            "aggregato, e ciò di cui il suo movimento parla è quale modello "
            "abbia risposto, non quanto bene."
        ),
        "judged.range": (
            "l'intervallo del giudice su queste risposte è al più {range} su "
            "{count} giudizi ({check}, risposta {answer} del caso {case})"
        ),
        "judged.range.none": (
            "l'intervallo del giudice su queste risposte non è stato misurato: "
            "nessuna risposta giudicata ha restituito due punteggi"
        ),
        "judged.errored.one": ", e 1 giudizio non ha restituito un punteggio",
        "judged.errored.many": (
            ", e {count} giudizi non hanno restituito un punteggio"
        ),
        "judged.floor": (
            "; misurato su risposte registrate, che non sono un campione di ciò "
            "che produce una run dal vivo, quindi questo è un limite inferiore "
            "all'intervallo del giudice in produzione"
        ),
        "judged.calibration.inside": (
            "; il caso di calibrazione {case} ha ottenuto {score}, dentro la "
            "banda dichiarata {low}–{high}"
        ),
        "judged.calibration.outside": (
            "; il caso di calibrazione {case} ha ottenuto {score}, fuori dalla "
            "banda dichiarata {low}–{high}"
        ),
        "judged.calibration.unjudged": (
            "; il caso di calibrazione {case} non è stato possibile giudicarlo"
        ),
        "judged.calibration.not_applicable": (
            "; il controllo non si applica al caso di calibrazione {case}"
        ),
        "judged.calibration.none": (
            "; questa suite non dichiara un caso di calibrazione, e un giudice "
            "che ha perso la sua scala risulta perfettamente ripetibile"
        ),
        "explain.tally.unreconciled.one": (
            "1 controllo non torna con ciò che la suite ha chiesto. Non è una "
            "regressione: non si sa che cosa l'esecuzione abbia misurato. È "
            "nominato sotto, tra i controlli non valutati."
        ),
        "explain.tally.unreconciled.many": (
            "{count} controlli non tornano con ciò che la suite ha chiesto. Non "
            "è una regressione: non si sa che cosa l'esecuzione abbia misurato. "
            "Sono nominati sotto, tra i controlli non valutati."
        ),
        "explain.tally.reference_unreconciled.one": (
            "1 controllo del riferimento non torna con ciò che la sua suite ha "
            "chiesto. Non si sa che cosa il riferimento abbia misurato, e il "
            "confronto è fatto contro di esso."
        ),
        "explain.tally.reference_unreconciled.many": (
            "{count} controlli del riferimento non tornano con ciò che la sua "
            "suite ha chiesto. Non si sa che cosa il riferimento abbia "
            "misurato, e il confronto è fatto contro di esso."
        ),
        "explain.tally.misnamed.one": (
            "1 controllo ha restituito un verdetto con un nome che non è quello "
            "della sua asserzione, ed è stato rifiutato. Il difetto è "
            "dell'asserzione, non del sistema sotto esame. È nominato sotto, tra i "
            "controlli non valutati."
        ),
        "explain.tally.misnamed.many": (
            "{count} controlli hanno restituito un verdetto con un nome che non "
            "è quello della loro asserzione, e sono stati rifiutati. Il difetto "
            "è dell'asserzione, non del sistema sotto esame. Sono nominati sotto, "
            "tra i controlli non valutati."
        ),
        "explain.tally.calibration.one": (
            "1 caso di calibrazione è fuori dalla banda dichiarata: {cases}. I "
            "punteggi giudicati in questa esecuzione non stanno sulla scala su "
            "cui vengono confrontati. Non entra in nessun aggregato, e al "
            "sistema sotto esame non è stato chiesto nulla per esso."
        ),
        "explain.tally.calibration.many": (
            "{count} casi di calibrazione sono fuori dalla banda dichiarata: "
            "{cases}. I punteggi giudicati in questa esecuzione non stanno sulla "
            "scala su cui vengono confrontati. Non entrano in nessun aggregato, "
            "e al sistema sotto esame non è stato chiesto nulla per essi."
        ),
        "explain.tally.calibration.case": (
            "{case} per {check} a {score}, {side} {low}–{high}"
        ),
        "explain.side.above": "sopra",
        "explain.side.below": "sotto",
        "explain.tally.reviewed.one": (
            "{said}, e il caso fallisce: {cases}. Non entra in nessun "
            "aggregato, e al sistema sotto esame non è stato chiesto nulla per "
            "essa."
        ),
        "explain.tally.reviewed.many": (
            "{said}, e ciascuna fallisce: {cases}. Non entrano in nessun "
            "aggregato, e al sistema sotto esame non è stato chiesto nulla per "
            "esse."
        ),
        "explain.tally.reviewed.passed_no": (
            "{case} per {check}, promossa dove la persona ha detto no"
        ),
        "explain.tally.reviewed.failed_yes": (
            "{case} per {check}, bocciata dove la persona ha detto sì"
        ),
        "explain.tally.on_the_line.one": (
            "1 controllo ha misurato una banda che copre la propria soglia: da "
            "quale lato sia caduto dipende dai campioni estratti."
        ),
        "explain.tally.on_the_line.many": (
            "{count} controlli hanno misurato una banda che copre la propria "
            "soglia: da quale lato siano caduti dipende dai campioni estratti."
        ),
        "explain.tally.uncertain.one": (
            "1 controllo giudicato su un caso è incerto, e il suo verdetto "
            "poteva andare dall'altra parte: {cases}."
        ),
        "explain.tally.uncertain.many": (
            "{count} controlli giudicati su dei casi sono incerti, e i loro "
            "verdetti potevano andare dall'altra parte: {cases}."
        ),
        "explain.uncertain.case": "{case} · {check}: {why}",
        "explain.uncertain.split": (
            "i campioni non sono stati tutti d'accordo, {agreement} sul verdetto "
            "di maggioranza"
        ),
        "explain.uncertain.split.errored": (
            "i campioni non sono stati tutti d'accordo, {agreement} sul verdetto "
            "di maggioranza e {errored} che non hanno potuto giudicare"
        ),
        "explain.uncertain.near": (
            "la media {score} è entro {margin} dalla soglia {threshold}, {source}"
        ),
        "explain.uncertain.margin.declared": "la tolleranza del controllo",
        "explain.uncertain.margin.default": (
            "un margine di {margin}, perché il controllo non dichiara una tolleranza"
        ),
        "explain.uncertain.and": "; e ",
        "section.uncertain": "Verdetti incerti",
        "uncertain.moves_nothing": (
            "Questi verdetti non muovono nessun codice di uscita e non cambiano "
            "nessun verdetto."
        ),
        "uncertain.also_worse": (
            ". Questo controllo è anche peggiorato rispetto al riferimento, ed è "
            "quello, non l'incertezza, a far uscire con 1: vedi {section}."
        ),
        "section.unfailed": "Che cosa non esclude un passaggio in ogni campione",
        "unfailed.run": (
            "{total} campioni su {total} passati: non esclude un tasso di "
            "fallimento per campione fino al {rate} % al 95 %."
        ),
        "unfailed.cases.one": (
            "{cases} ha passato {samples} campione/i su {samples}: per questo "
            "caso non esclude un tasso di fallimento per campione fino al "
            "{rate} % al 95 %."
        ),
        "unfailed.cases.many": (
            "{count} casi hanno passato {samples} campione/i su {samples} "
            "ciascuno ({cases}): per ciascuno di loro non esclude un tasso di "
            "fallimento per campione fino al {rate} % al 95 %."
        ),
        "explain.tally.denominator_moved.one": (
            "1 controllo di esecuzione è stato misurato su un numero di casi "
            "diverso da quello del riferimento accanto: le due non sono la "
            "stessa misura, e nessuna è uno spostamento dell'altra."
        ),
        "explain.tally.denominator_moved.many": (
            "{count} controlli di esecuzione sono stati misurati su un numero di "
            "casi diverso da quello del riferimento accanto: le due non sono la "
            "stessa misura, e nessuna è uno spostamento dell'altra."
        ),
        "explain.check.on_the_line": (
            " La banda misurata da questa esecuzione copre la soglia: da quale "
            "lato sia caduto dipende dai campioni estratti."
        ),
        "explain.setting.target.changed": (
            "Il sistema sotto esame era configurato con {name} {after}; il "
            "riferimento con {before}."
        ),
        "explain.setting.target.changed.observed": (
            "Il sistema sotto esame ha riportato {name} {after}; il "
            "riferimento ha riportato {before}."
        ),
        "explain.setting.target.changed.recorded": (
            "Il sistema sotto esame ha registrato {name} {after}; il "
            "riferimento ha registrato {before}."
        ),
        "explain.setting.target.new": (
            "Il sistema sotto esame ha registrato {name} {after}, che il "
            "riferimento non registrava."
        ),
        "explain.setting.target.missing": (
            "Il riferimento registrava {name} {before}; questa esecuzione non "
            "ne registra alcuno."
        ),
        "explain.setting.target.unknown": (
            "Se {name} sia cambiato non è noto: un lato non l'ha registrato, "
            "oppure è stato trattenuto."
        ),
        "explain.setting.judge.changed": (
            "Il giudice era configurato con {name} {after}; il giudice del "
            "riferimento con {before}."
        ),
        "explain.setting.judge.changed.observed": (
            "Il giudice ha riportato {name} {after}; il giudice del "
            "riferimento ha riportato {before}."
        ),
        "explain.setting.judge.changed.recorded": (
            "Il giudice ha registrato {name} {after}; il giudice del "
            "riferimento ha registrato {before}."
        ),
        "explain.setting.judge.new": (
            "Il giudice ha registrato {name} {after}, che il riferimento non "
            "registrava."
        ),
        "explain.setting.judge.missing": (
            "Il giudice del riferimento registrava {name} {before}; questa "
            "esecuzione non ne registra alcuno."
        ),
        "explain.setting.judge.unknown": (
            "Se {name} del giudice sia cambiato non è noto: un lato non l'ha "
            "registrato, oppure è stato trattenuto."
        ),
        "explain.setting.judge.added": (
            "{after} ha valutato questa esecuzione e non ha valutato il riferimento."
        ),
        "explain.setting.judge.removed": (
            "{before} ha valutato il riferimento e non ha valutato questa esecuzione."
        ),
        "explain.setting.rule.changed.loosened": (
            "{name} è passato da {before} a {after}, un'asticella più bassa di "
            "quella con cui è stato approvato il riferimento."
        ),
        "explain.setting.rule.changed.tightened": (
            "{name} è passato da {before} a {after}, un'asticella più alta di "
            "quella con cui è stato approvato il riferimento."
        ),
        "explain.setting.rule.changed": "{name} è passato da {before} a {after}.",
        "explain.setting.rule.new.tightened": (
            "{name} è un controllo a cui questa esecuzione è sottoposta e il "
            "riferimento no."
        ),
        "explain.setting.rule.new.new_group": (
            "{name} controlla un gruppo che il riferimento non aveva. "
            "L'aggregato era già controllato per gruppo, quindi è stato "
            "etichettato un caso, non riscritta una regola."
        ),
        "explain.setting.rule.new.now_grouped": (
            "{name} è qui perché questo aggregato ora è controllato per gruppo, "
            "mentre nel riferimento non lo era."
        ),
        "explain.setting.rule.missing.loosened": (
            "{name} non si applica più; il riferimento vi era sottoposto."
        ),
        "explain.setting.rule.unknown": (
            "Se {name} sia cambiato non è noto: un lato non l'ha registrato."
        ),
        "explain.setting.rule.unnameable": (
            "La soglia di accordo non è registrata in un'esecuzione, quindi da "
            "queste due non si può dire se sia cambiata."
        ),
        "explain.setting.artifact.changed": "{name} è cambiato: {tally}.",
        "explain.setting.artifact.changed.untallied": "{name} è cambiato.",
        "explain.setting.artifact.new": (
            "{name} è sotto esame in questa esecuzione e non lo era nel riferimento."
        ),
        "explain.setting.artifact.missing": (
            "{name} era sotto esame nel riferimento e non lo è in questa esecuzione."
        ),
        "explain.setting.artifact.unknown": (
            "{name} è sotto esame; il contenuto non è incluso, quindi se sia "
            "cambiato non è noto."
        ),
        "explain.setting.target.alone": (
            "Il sistema sotto esame era configurato con {name} {after}."
        ),
        "explain.setting.target.alone.observed": (
            "Il sistema sotto esame ha riportato {name} {after}."
        ),
        "explain.setting.judge.alone": (
            "Il giudice era configurato con {name} {after}."
        ),
        "explain.setting.judge.alone.observed": (
            "Il giudice ha riportato {name} {after}."
        ),
        "explain.setting.target.alone.recorded": (
            "Il sistema sotto esame ha registrato {name} {after}."
        ),
        "explain.setting.judge.alone.recorded": (
            "Il giudice ha registrato {name} {after}."
        ),
        "explain.setting.target.alone.withheld": (
            "Il sistema sotto esame ha registrato {name}; il valore non è incluso."
        ),
        "explain.setting.judge.alone.withheld": (
            "Il giudice ha registrato {name}; il valore non è incluso."
        ),
        "explain.setting.artifact.alone": "{name} era sotto esame.",
        "explain.setting.artifact.alone.withheld": (
            "{name} era sotto esame; il contenuto non è incluso."
        ),
        "explain.check.regressed": (
            "{where} è peggiorato: da {before} a {now}, un calo di {delta}."
        ),
        "explain.check.improved": (
            "{where} è migliorato: da {before} a {now}, un aumento di {delta}."
        ),
        "explain.check.incomparable": (
            "{where}: misurato su {considered} casi qui e "
            "{reference_considered} nel riferimento, quindi {before} e {now} "
            "non sono un movimento l'uno dell'altro."
        ),
        "explain.check.common": (
            "{where}, sui {cases} casi giudicati da entrambe le esecuzioni: "
            "{before} → {now} (esecuzioni intere: {whole_before} su "
            "{reference_considered} → {whole_now} su {considered})."
        ),
        "explain.check.unchanged": (
            "{where} si è spostato da {before} a {now}, entro la tolleranza "
            "dichiarata dalla suite."
        ),
        "explain.check.within_noise": (
            "{where} si è spostato da {before} a {now}, entro l'intervallo "
            "misurato dal riferimento."
        ),
        "explain.check.within_noise.mean": (
            "{where} si è spostato da {before} a {now}, entro il pavimento di "
            "rumore dato dai campioni del riferimento, {noise}."
        ),
        "explain.check.new": (
            "{where} è stato controllato qui e non è nel riferimento, quindi "
            "non c'è nulla con cui confrontarlo."
        ),
        "explain.check.missing": (
            "{where} è nel riferimento e qui non è stato controllato."
        ),
        "explain.check.errored": "{where} non è stato valutato.",
        "explain.check.not_applicable": (
            "{where} non si applica, quindi lì non ha controllato nulla."
        ),
        "explain.check.stopped_applying.pass": (
            "{where} ha smesso di applicarsi: nel riferimento passava a "
            "{before}, e qui non si applica."
        ),
        "explain.check.stopped_applying.fail": (
            "{where} ha smesso di applicarsi: nel riferimento falliva a "
            "{before}, e qui non si applica. Il fallimento non c'è più perché il "
            "caso non raggiunge più la regola, non perché la regola sia "
            "rispettata."
        ),
        "explain.check.started_applying.pass": (
            "{where} ha cominciato ad applicarsi: nel riferimento non si "
            "applicava, e qui passa a {now}."
        ),
        "explain.check.started_applying.fail": (
            "{where} è peggiorato: nel riferimento non si applicava, e qui "
            "fallisce a {now}."
        ),
        "explain.check.not_compared.run": (
            "{where} non è stato confrontato: il controllo che conta non si "
            "applica a nessun caso in questa esecuzione, e la cifra del "
            "riferimento è {before}."
        ),
        "explain.check.not_compared.reference": (
            "{where} non è stato confrontato: il controllo che conta non si "
            "applicava a nessun caso nel riferimento, e la cifra di questa "
            "esecuzione è {now}."
        ),
        "explain.tally.not_applicable.one": (
            "1 controllo non si applica al suo caso. Non è passato e non è fallito."
        ),
        "explain.tally.not_applicable.many": (
            "{count} controlli non si applicano ai loro casi. Non sono passati e "
            "non sono falliti."
        ),
        "explain.tally.not_applicable.all": (
            "Nessun controllo si applica a nessun caso: nulla è stato giudicato."
        ),
        "explain.check.failing": "{where} è sotto la sua soglia, a {now}.",
        "explain.check.contradicted.no": (
            "{where} è promosso a {now}, e una persona ha detto no alla "
            "risposta: il giudice contraddice la persona, e il caso fallisce."
        ),
        "explain.check.contradicted.yes": (
            "{where} è bocciato a {now}, e una persona ha detto sì alla "
            "risposta: il giudice contraddice la persona, e il caso fallisce."
        ),
        "explain.check.contradicted.steps": (
            "{where} è bocciato a {now}, e una persona ha detto sì al turno: i "
            "suoi passi contraddicono la persona, e il caso fallisce."
        ),
        "explain.check.suspended": (
            "Il caso {case} è stato messo da parte, quindi su di esso non è "
            "stato misurato nulla. Il motivo dichiarato non viaggia qui."
        ),
        "explain.check.suspended.stated": (
            "Il caso {case} è stato messo da parte, quindi su di esso non è "
            "stato misurato nulla. La suite dichiara il motivo: {reason}"
        ),
        "explain.where.run": "l'intera esecuzione",
        "explain.bar": " La soglia è {threshold}.",
        "explain.noise.beyond": (
            " È fuori dall'intervallo misurato dal riferimento, {noise}."
        ),
        "explain.noise.beyond.mean": (
            " È fuori dal pavimento di rumore dato dai campioni del "
            "riferimento, {noise}."
        ),
        "explain.nothing": "Niente in questo gruppo.",
        "log.heading": (
            "tenant {tenant} · {suite} · {count} esecuzioni lette in questo "
            "archivio, da {first} a {last}"
        ),
        "log.empty": (
            "tenant {tenant} · {suite} · nessuna esecuzione letta in questo "
            "archivio, in questa finestra."
        ),
        "log.window": "Finestra: da {since} a {until}.",
        "log.window.open": "…",
        "log.not_read.schema": (
            "{count} esecuzioni allo schema {version} non sono state lette."
        ),
        "log.not_read.unreadable": "{count} file non si sono potuti leggere.",
        "log.not_read.refused": (
            "{count} esecuzioni sono state rifiutate dall'archivio e non lette: "
            "`digline list` le nomina."
        ),
        "log.not_read.on_record": (
            "{count} esecuzioni nominate dal riferimento o dal registro non sono "
            "state lette qui: {before} prima della prima letta, {after} dopo "
            "l'ultima."
        ),
        "log.not_read.on_record.none_read": (
            "{count} esecuzioni nominate dal riferimento o dal registro non sono "
            "state lette qui."
        ),
        "log.span.unread": (
            "; {count} esecuzioni registrate al suo interno non sono state lette"
        ),
        "log.roll.unread": (
            "{count} esecuzioni registrate tra le due non sono state lette, quindi "
            "non si sa cosa abbiano registrato."
        ),
        "log.side.target": "Sistema",
        "log.side.judge": "Giudice",
        "log.span": (
            "  {sighting} — da {first} a {last}, {runs} esecuzioni{environments}"
        ),
        "log.environments": " ({environments})",
        "log.sighting.answered": "{who}, ha riportato {answered}",
        "log.sighting.absent": "{who}: {absence}",
        "log.absence.declared_nothing": "nessuna configurazione dichiarata",
        "log.absence.no_instrument": "nessun giudice",
        "log.absence.several_judges": (
            "più giudici; nessun singolo modello che ha risposto"
        ),
        "log.absence.projected": (
            "la configurazione è proiettata, quindi a chi è stato chiesto e chi "
            "ha risposto sono token che solo la tabella dei nomi può leggere"
        ),
        "log.absence.withheld": (
            "il modello che ha risposto è trattenuto presso un endpoint nominato"
        ),
        "log.absence.not_reported": "nessun modello che ha risposto è stato riportato",
        "log.absence.not_recorded": (
            "non registrato: il documento non dice quale versione l'ha scritto"
        ),
        "log.absence.echoed": (
            "l'endpoint ha restituito l'id richiesto, quindi il modello che ha "
            "risposto non è identificato"
        ),
        "log.canary_only": (
            "Dove il modello che ha risposto non è identificato, solo un canary "
            "vede se il suo comportamento è cambiato."
        ),
        "log.replay": (
            "{run} ha rivalutato {source} senza interrogare il sistema; non conta "
            "come avvistamento del sistema."
        ),
        "log.rolls.none": "Nessun avvicendamento registrato.",
        "log.roll": (
            "{side}: {sent} ha riportato {before} l'ultima volta a "
            "{last_before}, e {after} la prima volta a {first_after}."
        ),
        "log.roll.silence": (
            "{count} esecuzioni tra le due non hanno registrato il modello che ha "
            "risposto."
        ),
        "log.reference": (
            "Riferimento {run}, registrato a {created_at}, approvato a {promoted_at}."
        ),
        "log.reference.undated": (
            "Riferimento {run}, registrato a {created_at}; quando sia stato "
            "approvato non è registrato."
        ),
        "log.reference.none": "Nessun riferimento approvato per questa suite.",
        "log.reference.side": "  {side}: {sighting}",
        "log.spread.heading": "Scarto fra run",
        "log.spread.none": (
            "  Questa suite non dichiara controlli di run, quindi non c'è nulla "
            "da leggere fra run."
        ),
        "log.spread.no_runs": (
            "  Nessuna run letta in questo store, in questa finestra, quindi "
            "non c'è nulla da leggere fra run. Se questa suite dichiari un "
            "controllo di run questa lettura non può dirlo: legge le run, e "
            "non ce ne sono."
        ),
        "log.spread.flipped": (
            "  {count} controlli di run hanno cambiato esito rispetto al "
            "riferimento, quindi per loro non viene letto nessun intervallo: "
            "un esito cambiato non porta un intervallo."
        ),
        "log.spread.scoreless": (
            "  {count} controlli di run non hanno registrato un punteggio, "
            "quindi per loro non c'è nessun intervallo da leggere."
        ),
        "log.spread.projected": (
            "  Il riferimento è proiettato, quindi i suoi controlli di run hanno "
            "per nome dei token e non si possono accoppiare con questi {count}. "
            "Se uno abbia cambiato stato rispetto a esso non è noto, quindi per "
            "loro non si legge nessun intervallo: un cambio di stato non porta "
            "un intervallo."
        ),
        "log.spread.set": (
            "  Su {count} run confrontabili in questo store, in questa "
            "finestra — l'ultima non è fra queste{excluded}."
        ),
        "log.spread.excluded": "; escluse: {excluded}",
        "log.spread.excluded.rejudged": "{count} rigiudicate",
        "log.spread.excluded.partial": "{count} misure parziali",
        "log.spread.excluded.unjudged": "{count} non giudicate del tutto",
        "log.spread.excluded.scale_lost": "{count} non calibrate",
        "log.spread.excluded.config_hash": "{count} che misurano altre regole",
        "log.spread.excluded.population": "{count} che contano altri casi",
        "log.spread.excluded.artifacts": "{count} che provano un altro prompt",
        "log.spread.excluded.target_config": (
            "{count} che interrogano un altro sistema"
        ),
        "log.spread.excluded.judge_config": (
            "{count} che giudicano con un altro strumento"
        ),
        "log.spread.excluded.config_unrecorded": (
            "{count} in cui solo una delle due run ha registrato la configurazione"
        ),
        "log.spread.excluded.identity": (
            "{count} in cui è stato riportato un altro modello"
        ),
        "log.spread.unidentified": (
            "  {count} run su {total} non hanno identificato il modello che ha "
            "risposto."
        ),
        "log.spread.commits": "  Le run contate sono state scritte da {count} commit.",
        "log.spread.versions": "  Scritte da digline {versions}.",
        "log.spread.range": (
            "  {name}: l'ultima run ha ottenuto {latest} contro {reference} del "
            "riferimento, una differenza di {difference}. {name} è andata da "
            "{low} a {high} nelle run contate."
        ),
        "log.spread.range.alone": (
            "  {name}: l'ultima run ha ottenuto {latest}. {name} è andata da "
            "{low} a {high} nelle run contate."
        ),
        "log.spread.no_comparable": (
            "  {name}: nessuna run in questo store è stata misurata allo stesso "
            "modo, quindi non c'è un intervallo da leggere."
        ),
        "log.spread.within": (
            "    Dentro l'ultima run, lo stesso aggregato per campione è andato "
            "da {low} a {high} — un'altra misura, non confrontabile con "
            "l'intervallo qui sopra."
        ),
        "log.spread.floor": (
            "  Se il punteggio dell'ultima run stia dentro questo scarto non "
            "viene detto: un intervallo descrive le run che ha letto e non può "
            "portare quella frase. Un valore sotto il minimo o sopra il massimo "
            "allarga l'intervallo, quindi restare fuori indica un punteggio non "
            "ancora visto, non un cambiamento."
        ),
        "log.register.heading": "Decisioni registrate",
        "log.register.none": "  Nessuna decisione registrata per questa suite.",
        "log.register.unreadable": (
            "  Il registro non si è potuto leggere, quindi nessuna decisione è "
            "mostrata."
        ),
        "log.register.torn": (
            "  L'ultima riga del registro è incompleta e non è stata letta."
        ),
        "log.register.reference": "  Rispetto al riferimento {run}:",
        "log.register.entry": (
            "    {recorded_at} · {disposition}: {run}, uscita {exit_code} — "
            "{regressed} peggiorati, {improved} migliorati, {unjudged} non valutati"
        ),
        "log.disposition.accepted": "accettata",
        "log.disposition.rejected": "rifiutata",
        "log.disposition.unsure": "incerta",
    },
}


def strings(locale: Locale) -> Mapping[str, str]:
    """The table for `locale`, or `ValueError` naming what is available.

    Checked **at the call**, before any markup is produced: a document that
    fails halfway is worse than one that never starts, because a truncated
    report still looks like a report.
    """
    table = TEXT.get(locale)
    if table is None:
        available = ", ".join(sorted(TEXT))
        raise RefusedError(f"unknown locale {locale!r}; available: {available}")
    return table


def phrase(locale: Locale, key: str, **params: object) -> str:
    """One localized string. A missing key is a programming error and says so
    with the key, rather than rendering an empty cell nobody notices."""
    table = strings(locale)
    template = table.get(key)
    if template is None:
        raise KeyError(f"no text for {key!r} in locale {locale!r}")
    return template.format(**params) if params else template
