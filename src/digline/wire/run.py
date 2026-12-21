"""What the run tools say to a program.

`run_json` is what `digline run --json` prints and what the MCP `run` tool
returns: a run was written, and here is how to name it. It carries no verdict —
it reports that a run happened, not whether it was any good.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from digline.core import (
    CallTotals,
    Disclosure,
    Minter,
    Run,
    RunUsage,
    SystemConfig,
    Verdict,
    Withheld,
    contradicted,
    crossing_refusal,
    tolerance_or_zero,
)
from digline.core.projection import project_check_name
from digline.core.run import Partial, partial_to_dict
from digline.report import contradicted_said
from digline.run import CallPlan
from digline.store import Listing, RunRef
from digline.store.protocol import skipped_advice
from digline.wire.compare import accepted_json, case_latency_json
from digline.wire.contract import OUTPUT_VERSION
from digline.wire.text import neutralised

__all__ = [
    "contradiction_notes",
    "run_document",
    "run_json",
    "runs_json",
    "usage_lines",
]


def contradiction_notes(run: Run, *, mint: Minter | None = None) -> tuple[str, ...]:
    """Who contradicted a person in `run`, as `digline run` says it on stderr
    beside the bill: `contradicted_said`'s sentence, which names each check,
    its case and, through who contradicted, its direction. Empty where every
    check agreed with every person.

    A run's `notes` carry it after `suite_notes`, so a front end with no stderr
    hears it where `digline run` says it: over MCP, and in `run --json`. Facts
    of the run, a check's name and a case's id, and no recorded word. `mint`
    names them by the tokens the run's projection carries, as `suite_notes`
    names its checks. (ADR 0059 §1; ADR 0011 §4; P-1582)"""
    found = contradicted(run)
    if not found:
        return ()
    if mint is not None:
        found = tuple(
            replace(
                item,
                case_id=mint("case_id", item.case_id),
                check=project_check_name(item.check, mint),
            )
            for item in found
        )
    return (contradicted_said(found, "en"),)


#: Why the judges' line of a resumed run was a lower bound, through 1.10. No
#: command says it since 1.11: the journal records what each case's judges
#: spent, and a resumed run's line holds every leg's (ADR 0085 §3). Kept for a
#: caller of `execute()` that hands down `done` and `spent` and no `earlier`.
#: Terminal text, under ADR 0087 §2's rule for a sentence: the promise is on
#: the line's `every_call_seen`. (#1208)
RESUMED_JUDGES = (
    "judge: the run was resumed, and the judge's calls of the legs before the "
    "resume are not counted: the journal does not record what a judge spent"
)


def resumed_judges_note(run: Run, *, resumed: bool) -> str | None:
    """`RESUMED_JUDGES` where `run` was resumed without its earlier legs' judges'
    bill and holds a judged verdict,
    whose judges' line then holds its last leg's calls only; `None`
    otherwise. `resumed` is the caller's: a run document records no resume,
    so only the command that resumed it can say why. (#1208)"""
    judged = any(verdict.judged for case in run.results for verdict in case.verdicts)
    return RESUMED_JUDGES if resumed and judged else None


def usage_lines(usage: RunUsage | None) -> list[str]:
    """The bill, one line per side, for a terminal.

    Here and not in the CLI because both front ends say it, and a sentence
    written twice is a sentence that drifts — the reason `digline.wire` exists.
    Pure, like everything in this package: no clock, no I/O.

    English and not localised: this is *terminal* output, which defaults to `en`
    like every other line the CLI prints, not a document with a recipient who
    did not choose the language.

    **Three facts, each with its own qualifier, said only where it carries
    information**: *calls*, *counts* and *cost*, as
    `target: 3 calls · counts: 120 in / 40 out, from 2 of 3 calls · cost: at
    least 0.008990 USD, not every call priced`. A qualifier on every run is one
    a reader learns to skip, taking the rare one with it, and the rare one is
    the whole point. So a whole line reads `target: 2 calls · counts: none ·
    cost: 0.008990 USD`, with no *of* and no clause. Each marker qualifies the
    fact it is about (#563): *not every call seen*, a call that raised and is
    on no line, goes with the calls; *not every call priced*, a call on the
    line whose cost nobody stated, goes with the cost, which is then a lower
    bound, *at least*. `_cost` has the figure's own rules.

    `None` — a document that recorded no bill — produces no lines at all rather
    than a row of zeros, which would be a claim it never made.

    **A marker not recorded is a third state, and is said as one**:
    *completeness not recorded*, beside the fact it is about. It is what a
    judge digline cannot read gives, a judge written as a function: its calls
    were made and none of them is on the line. It speaks of the record, not of
    the calls, and stays apart from *not known*, which is the cost looked at
    and found to be a lower bound of zero. A line with no call and that marker
    reads *not recorded*, with no figure, because `0.000000 USD` would say the
    judging cost nothing. A line built by hand claims nothing, so it reads the
    same. (#569)

    **A line where no call answered and digline knows calls were made states
    no count and no sum.** Every call raised: `calls` is zero because it
    counts the calls that answered, how many were made is recorded nowhere,
    and a call that raised may have been billed. So it reads *no call
    answered, calls made and cost not recorded*, with *not every call seen*
    beside it. It used to say `0 calls` and `0.000000 USD`.
    """
    if usage is None:
        return []
    lines: list[str] = []
    for side, line in (("target", usage.target), ("judge", usage.judge)):
        # A line with no call is skipped only when it is known to be whole: a
        # run whose every target call raised has nothing on the line, and
        # that is the one where saying so matters most (#563); a judge nobody
        # can read has nothing on it either, and is not a judge that cost
        # nothing (#569).
        if not line.calls and line.every_call_seen is True:
            continue
        if not line.calls and line.every_call_seen is None:
            lines.append(f"{side}: not recorded")
            continue
        # No call answered and digline knows calls were made: every one
        # raised. `calls` counts the calls that answered, so its zero is not
        # how many were made, which is recorded nowhere, and a call that
        # raised may have been billed, so neither a count nor a sum is said.
        # The marker stays: it is what tells a reader calls were made.
        if not line.calls and line.every_call_seen is False:
            lines.append(
                f"{side}: no call answered, calls made and cost not recorded; "
                "not every call seen"
            )
            continue
        lines.append(
            f"{side}: {_calls(line)} · counts: {_counts(line)} · cost: {_cost(line)}"
        )
    return lines


#: Where a marker on the line was not recorded: a judge digline cannot read,
#: or a line built by hand. It is about the record, not about the calls — it
#: does not say a call was missed or a cost unknown, only that nobody wrote
#: down whether. (#569)
_UNRECORDED = "completeness not recorded"

#: The decimals a cost is printed to, and the smallest figure they can show.
_DECIMALS = 6
_SMALLEST = f"{10**-_DECIMALS:.{_DECIMALS}f}"


#: What the line says of a fact where no figure can be printed: the state,
#: one per value of its marker, and not the reason. (P-1206d, rule 6)
_STATE = {False: "not known", None: _UNRECORDED}

#: The scope a figure is exact on, where only the calls' marker makes it
#: incomplete: the calls on the line are the calls seen. (P-1206d, rule 4)
_ON_SEEN = "on the calls seen"


def _incomplete(marker: bool | None, missing: str) -> str | None:
    """The reason a fact's own marker makes it incomplete, or `None` where
    the marker is true.

    **The rules of the line** (P-1206d, decided by P-1206e). A number whose
    completeness is known and true is exact. Its completeness is its own
    marker and that of the set it sums over: the counts and the cost sum
    over the calls. Incompleteness from its own marker is a lower bound,
    *at least <figure>, <reason>*, because which calls are missing is not
    known; incompleteness inherited alone is a figure exact on a scope that
    can be named, *<figure> on the calls seen*; where both, its own marker
    wins. A scope already named is not joined by a second.
    """
    if marker is True:
        return None
    return missing if marker is False else _UNRECORDED


def _inherited(line: CallTotals) -> bool:
    """Whether the set the counts and the cost sum over is incomplete."""
    return line.every_call_seen is not True


def _calls(line: CallTotals) -> str:
    """The calls that answered: exact where every call made was seen, and a
    lower bound where one was not, or where that was not recorded."""
    calls = f"{line.calls} call{'s' if line.calls != 1 else ''}"
    reason = _incomplete(line.every_call_seen, "not every call seen")
    return calls if reason is None else f"at least {calls}, {reason}"


def _counts(line: CallTotals) -> str:
    """The token totals, with the scope they are exact on.

    `none` is the absence of a measurement, not the number zero: no call
    reported counts, and no bound touches it. Where some calls did not
    report, the scope is named, *from 2 of 3 calls*, and a second scope is
    not added; where every call on the line reported and not every call was
    seen, the totals are exact *on the calls seen*.
    """
    if not line.counted:
        return "none"
    totals = f"{line.tokens.input_tokens} in / {line.tokens.output_tokens} out"
    if line.partial:
        return f"{totals}, from {line.counted} of {line.calls} calls"
    return f"{totals} {_ON_SEEN}" if _inherited(line) else totals


def _cost(line: CallTotals) -> str:
    """The sum of the known costs: exact, exact on a named scope, or a lower
    bound.

    **A figure the declared precision would print as zero is not printed as
    zero**, because `0.000000` reads as a run that cost nothing. Where the
    ceiling is known it reads *under* the smallest figure the precision can
    show; a named scope makes the whole statement relative to it, so its
    ceiling is known there too. Otherwise the expression of the bound is
    *more than zero*, which is already a lower bound. (F-1, the delta-pass
    over 1.0.2; P-1206e)

    **Where no figure can be printed, the line says the state, not the
    reason**: *not known* where not every call was priced and the known
    costs sum to zero (#834), *completeness not recorded* where that was not
    recorded. With a figure, the clause gives the reason.
    """
    figure = f"{line.spent_usd:.{_DECIMALS}f} USD"
    unshowable = line.spent_usd > 0 and float(f"{line.spent_usd:.{_DECIMALS}f}") == 0
    reason = _incomplete(line.every_cost_known, "not every call priced")
    if reason is None:
        exact = f"under {_SMALLEST} USD" if unshowable else figure
        return f"{exact} {_ON_SEEN}" if _inherited(line) else exact
    if line.spent_usd == 0:
        return _STATE[line.every_cost_known]
    bound = "more than zero" if unshowable else f"at least {figure}"
    return f"{bound}, {reason}"


def run_json(
    ref: RunRef,
    plan: CallPlan,
    *,
    resumed: bool = False,
    judge_reading: str | None = None,
    usage: RunUsage | None = None,
    replayed: bool = False,
    notes: Sequence[str] = (),
    errored_checks: int,
    unpriced: Sequence[str] | None = None,
    mint: Minter | None = None,
    partial: Partial | None = None,
    run: Run | None = None,
) -> dict[str, object]:
    """The written run, named, with what it cost to make.

    `sentence` is `CallPlan.sentence()` — the line the CLI prints to stderr
    before the first call. Over MCP there is no stderr, and `AGENTS.md` §7 asks
    an agent to say what a hunt cost; the acknowledged integer covers the calls
    to the target only, so the sentence is what carries the judge repeats a
    caller has to include when it reports the spend. (ADR 0011 §2, §4)

    `replayed` is `rejudge`'s, and it is passed through to `sentence()` for
    the reason that method gives: a re-judge calls no target, and the ordinary
    sentence would announce a bill that never arrives. Until #500 this builder
    did not take it, so `rejudge --json` said on stdout the opposite of what
    `rejudge` said on stderr. (ADR 0015 §6)

    `notes` is `suite_notes(suite)`, the lines the CLI prints on stderr before
    the first call: a check whose class declares no `KIND`, a tolerance that
    switches its check off; then `contradiction_notes(run)`, the line it
    prints beside the bill where a check contradicted a person. Always present
    and empty when there is nothing to say, so that an empty list is a suite
    that was read and not a digline that did not look. Sentences and not
    their facts, as `runs.note` is. (#396; ADR 0011 §4, ADR 0024 §6.4)

    `mint` is the minter of a front end that projects its answers, `None` in
    clear. It is read by `unpriced` alone: the plan's sentence is named by the
    caller, which hands over the plan already projected.

    `resumed` and `reused` are facts about *this launch*, not about the run:
    the stored document carries no marker for having been resumed, because a
    resumed run asserts nothing untrue of either of its legs (ADR 0017 §10).
    They are here because a pipeline that launched the resume is entitled to
    know what its own call did, at the one moment the fact exists.
    """
    payload: dict[str, object] = {
        "output_version": OUTPUT_VERSION,
        "key": ref.key,
        "tenant": ref.tenant,
        "suite": ref.suite,
        "sentence": plan.sentence(replayed=replayed),
        "resumed": resumed,
        "reused": plan.reused,
        "notes": list(notes),
        # How many checks could not run: `len(errored_verdicts(run))`, the case
        # checks and the aggregates. In every document this function builds,
        # `0` included: a key present on some and absent on others would make
        # every reader branch on the absence. Every caller holds the run it
        # counts, so no default stands in for a count nobody took. (#654)
        "errored_checks": errored_checks,
        # What a partial measurement chose, as its document says it, or `null`
        # for a run of the suite. Its cases are named as the caller hands
        # them: in clear, or the tokens of a projected run. (ADR 0076 §2)
        "partial": None if partial is None else partial_to_dict(partial),
    }
    # Present only where a replay measured the judge's range: the sentence that
    # never states the range without the calibration beside it, for a pipeline
    # that reads this instead of stderr. An added key, and absent everywhere
    # else, so no existing consumer sees a byte change. (ADR 0024 §5.4)
    if judge_reading is not None:
        payload["judge_reading"] = judge_reading
    # What the run consumed, for the pipeline that reads this instead of
    # stderr — the same two lines, structured. Absent on a document that
    # recorded none, which is never a run that consumed nothing. (ADR 0025 §9)
    if usage is not None:
        payload["usage"] = _usage_document(usage)
    # Why a cost is not known, the sentences `digline run` prints on stderr
    # after the bill, once each: in this envelope and never in the stored run
    # document, which §8.3 keeps them out of. Three states, each honest:
    # - empty: the caller looked, and nobody said why;
    # - the sentences, as given, where the answer is read in clear;
    # - under projection, each sentence withheld whole and the list keeping
    #   its length. A sentence is a plugin's free text, which names a model and
    #   which nothing mints, so it cannot cross; that reasons exist, and how
    #   many, is digline's own count and names nothing.
    # The contract keeps the key optional. The command line always passes it,
    # and so does `digline-mcp`'s `run` from the release whose floor names a
    # core that takes `mint`; a release of the server below that floor does
    # not. (ADR 0004 §8.0, item 2, and §8.3)
    # Each case's target time, from the answers the run recorded, where the
    # caller passes the run and reads in clear. A time rides the recorded
    # answers, which a projection never carries, so under `mint` the key is
    # absent rather than a list of `null`s that would say *not recorded* of
    # answers that were. An added key under 8.
    if run is not None and mint is None:
        payload["case_latency"] = case_latency_json(run)
    # What the target declared of its answers, under projection too: the word
    # is digline's. Absent where it declared nothing. (ADR 0089 §3)
    if run is not None and run.answers is not None:
        payload["answers"] = run.answers
    if unpriced is not None:
        payload["unpriced"] = [
            Withheld("cost_reason", sentence, quoted=False).rendered(mint)
            for sentence in unpriced
        ]
    return neutralised(payload)


def runs_json(
    rows: Sequence[tuple[str, Run]],
    *,
    tenant: str,
    suite: str,
    baseline_key: str | None,
    listing: Listing | None,
    note: str | None = None,
    refused: int = 0,
    baseline_unreadable: bool = False,
    skipped: Mapping[int, int] | None = None,
    unreadable: int | None = None,
    misfiled: int | None = None,
) -> dict[str, object]:
    """Every stored run of a suite, newest first, with the baseline marked.

    The list `AGENTS.md` §2 is about: promote from the middle of several, never
    from the first one that goes green. A caller choosing a run needs to see the
    ones it is choosing between.

    Sorted on `created_at`, the recorded fact, and not on the filename that
    encodes it — the same rule `resolve_key` follows for `latest`.

    **What was left out is a field and not an aside.** In the CLI the note goes
    to stderr so it cannot break a pipeline reading stdout; over MCP there is no
    stderr, and a listing that quietly dropped half a suite's history would read
    exactly like a suite with a shorter history. `AGENTS.md` §8 tells a reader
    to propose a migration, and these are the fields it proposes from.

    `unreadable` is a **count and not a list of paths**: a path under
    `.digline/` is this machine's fact, and the count is what a caller needs in
    order to say something true. (ADR 0011 §4)

    `note` is the caller's whole sentence about what was left out:
    `SuiteRuns.note()` where the rows came from `suite_runs`, because the scan's
    skips are one part of it and the runs the read refused and a baseline that
    could not be read are the others. `refused` counts the runs the scan found
    and the store refused to read, for the reason `unreadable` is a count.
    `baseline_unreadable` is what keeps `baseline_key: null` from reading as *no
    baseline yet* about a baseline that is there and could not be read. Both
    are added keys, under the same `OUTPUT_VERSION`. (#314)

    **The three have defaults, and the defaults are true for every caller that
    omits them.** A caller written before #314 read each run and the baseline
    bare, so any refusal raised out of it and never reached this function: for
    it nothing was refused, and its note was the scan's. They exist so that a
    `digline-mcp` already published keeps working against this core: a core
    that broke a published caller of its own has had to ship a repair for it
    once already.

    **Or the counts in its place**, `skipped`, `unreadable` and `misfiled`,
    where the listing is not in clear: a projected `SuiteRuns` withholds its
    listing, because the listing holds file names, and keeps the counts. Then
    `note` is required, since the listing's own note is what is missing. One
    of the two, never both. (#362; ADR 0054 §7)
    """
    if listing is None:
        if note is None or skipped is None or unreadable is None or misfiled is None:
            raise ValueError(
                "runs_json without a listing needs its note, skipped, "
                "unreadable and misfiled counts"
            )
    elif skipped is not None or unreadable is not None or misfiled is not None:
        raise ValueError("runs_json takes a listing or its counts, not both")
    else:
        skipped = listing.skipped
        unreadable = len(listing.unreadable)
        misfiled = len(listing.misfiled)
        note = listing.note() if note is None else note
    ordered = sorted(rows, key=lambda row: row[1].created_at, reverse=True)
    return neutralised(
        {
            "output_version": OUTPUT_VERSION,
            "tenant": tenant,
            "suite": suite,
            "baseline_key": baseline_key,
            "rows": [
                {
                    "key": key,
                    "created_at": run.created_at,
                    "environment": run.environment,
                    "git_commit": run.git_commit,
                    "cases": len(run.results),
                    # A partial measurement, marked as `list` marks it, or
                    # `null` for a run of the suite. (ADR 0076 §2)
                    "partial": (
                        None if run.partial is None else partial_to_dict(run.partial)
                    ),
                    # Which digline wrote each one. A caller choosing between runs
                    # can see that one of them came from a release it does not have,
                    # which is the same fact the CLI prints on stderr. (ADR 0014 §3)
                    "digline_version": run.digline_version,
                    # The column `digline view`'s grid already shows, so the machine
                    # surface is no thinner than the human one. Fixed decision 9's
                    # crossing list and nothing more: no `metadata`, so no
                    # `Disclosure` is needed here — the counts are one `get_run`
                    # away — and no `reason`, because none crosses. (ADR 0020 §7)
                    "aggregate": [
                        {
                            "assertion": verdict.score.name,
                            "assertion_id": verdict.assertion_id,
                            "status": verdict.status,
                            "score": verdict.score.score,
                            "threshold": verdict.threshold,
                            "tolerance": tolerance_or_zero(verdict.tolerance),
                        }
                        for verdict in run.aggregate
                    ],
                }
                for key, run in ordered
            ],
            "note": note,
            # What to do about what was left out, in the direction the versions say
            # — a list, because a store can owe both sentences at once. Beside the
            # note rather than inside it: the note is what happened, this is what
            # follows from it. (ADR 0014 §5)
            "advice": list(skipped_advice(skipped)),
            "skipped": {str(version): n for version, n in sorted(skipped.items())},
            "unreadable": unreadable,
            "refused": refused,
            "baseline_unreadable": baseline_unreadable,
            # Files left out because their name is not their run's key: a
            # count, as `unreadable` is, and an added key (ADR 0040 §5).
            "misfiled": misfiled,
        }
    )


def _verdict_document(verdict: Verdict, disclosure: Disclosure) -> dict[str, object]:
    """What a verdict *is*, and nothing it merely carried.

    Fixed decision 9's list, exactly: name, identity, status, score, threshold,
    tolerance, and the metadata an assertion measured, where the suite disclosed
    it. `reason` is not here and cannot be added by a caller — the judge quotes
    the output, so the reason *is* the output.
    """
    return {
        # `assertion`, as every other document that carries a verdict names it:
        # until `OUTPUT_VERSION = 4` this one said `name`. (#678)
        "assertion": verdict.score.name,
        "assertion_id": verdict.assertion_id,
        "status": verdict.status,
        "score": verdict.score.score,
        "threshold": verdict.threshold,
        "tolerance": tolerance_or_zero(verdict.tolerance),
        # The instrument's own readings, as recorded. A score of 0.667 with no
        # interval beside it cannot say whether it was measured once or five
        # times, and telling a wobble from a drift — AGENTS.md §3 — is the
        # judgement this surface exists to support. (ADR 0006 §9)
        "samples": list(verdict.score.samples),
        "sample_min": verdict.score.sample_min,
        "sample_max": verdict.score.sample_max,
        # What those samples **are**, beside them. Absent, a reader cannot tell
        # two judgements from two means of judgements — the misreading schema 13
        # was spent to stop (ADR 0024 §6.5), shipped by the one surface built
        # for a model to read. It travels with `samples` because a reading of
        # the instrument that cannot say what its numbers are is not a reading.
        # (ADR 0011 §5, amended 2026-09-19)
        "sample_means": verdict.score.sample_means,
        # A model placed this score, so a movement here may be the judge's noise
        # and the same movement on a deterministic check cannot be. Not
        # derivable from anything else that crosses: the `shape` list needs a
        # reference and omits folds.
        "judged": verdict.judged,
        "metadata": {
            k: v
            for k, v in verdict.score.metadata.items()
            if k in disclosure.score_metadata
        },
    }


def run_document(
    run: Run, disclosure: Disclosure, *, note: str | None = None
) -> dict[str, object]:
    """One stored run, as something outside the perimeter may read it.

    **An MCP response is a boundary crossing** and fixed decision 9 governs it.
    This does not go to a terminal or to a CI log inside the perimeter: it goes
    into a model's context, commonly a model hosted by somebody else, and from
    there into transcripts and caches nobody here controls. That is a worse
    destination than the CI stdout for which `delta_json` already refuses to
    emit a reason.

    **Chosen, not inherited.** The obvious alternative was
    `run_to_json(run, redacted=True, disclosure=…)`, which already omits rather
    than empties and already stamps `"redacted": true`. It was rejected because
    that document is under `SCHEMA_VERSION` — two contracts, two lifetimes.
    Inheriting the projection would mean the boundary moves whenever the storage
    document moves; choosing it means the boundary moves when ADR 0011 §5 does,
    and only then. `tests/test_wire_keys.py` is what makes the difference real:
    a field added here without an entry in `contract.py`'s `_ADDED` fails it.
    Until #312 this sentence named `tests/test_wire_boundary.py`, which tests
    what must be absent and fails on no added field. Measured on 2026-10-02, a
    key added here left the whole suite green.

    What crosses is the verdict. What does not: `Verdict.reason`, the stated
    reason a case was suspended, `Score.metadata` the suite did not disclose,
    artifact text without `Disclosure(artifact_body=True)`, and the case inputs
    entirely — `Case.vars` and `Case.metadata` are the data.
    The refusal for an artifact under `.digline` or `.git` is applied in this
    function, through `core.run.crossing_refusal`. A file outside the
    perimeter does not reach it from a run recorded since ADR 0042, because
    `host.artifacts.read_artifacts` refuses it when the run is made; a run
    recorded before, keyed outside, is refused here with the rest.

    `suspended` is a **boolean**. That a case was set aside is a fact about
    coverage and belongs here; the sentence explaining it is payload and does
    not. A developer writes things like "fails on the Rossi account".

    **The instrument's own flags cross, since 0.16.0** — the decision the gap
    recorded here was waiting for (ADR 0011 §5, amended 2026-09-19). A caller
    can tell a replay, a canary, a calibration case and a judged check from
    their neighbours, and can tell two judgements from two means of them.

    **`Run.judge_samples` is the one that does not cross, and it is ruled out
    rather than pending.** The numbers it qualifies — `judge_min`, `judge_max`,
    `judge_errored`, `judge_answer` — live in `Score.metadata`, which this
    projection filters to the suite's `Disclosure` with no `travels()` fallback,
    so a bare count would arrive with nothing to count against. It waits for the
    decision that lets the range itself cross, and `tests/test_wire_boundary.py`
    asserts its absence so this reads as a ruling and not as a gap.

    **An exit of ADR 0042 §3**, and called here rather than inherited, for the
    reason this does not call `redact()` at all: with artifacts disclosed, a
    file under `.digline` or `.git`, or keyed outside the perimeter, refuses the
    whole response. The agent receives the sentence, not a narrower document.

    **`note` is the one key a caller decides**, which is why it is optional.
    A run named through `latest` brings what resolving it stepped over,
    `Resolved.note`, and the key is there, empty when nothing was. A baseline
    is never resolved, so `get_baseline` passes nothing and the key is absent:
    an empty note there would claim a resolution that did not happen. The
    sentence is the one `list_runs` already returns in clear, so it opens no
    new crossing. An added key. (#433)
    """
    if disclosure.artifact_body:
        refused = crossing_refusal(
            run,
            going="the MCP response, which discloses artifacts, would carry its text",
        )
        if refused is not None:
            raise refused
    return neutralised(
        {
            "output_version": OUTPUT_VERSION,
            "tenant": run.tenant,
            "environment": run.environment,
            "suite": run.suite,
            "config_hash": run.config_hash,
            "created_at": run.created_at,
            "git_commit": run.git_commit,
            # A fact about our own instrument, never about the end company, so it
            # crosses like a measurement does. It is also what makes a document that
            # reaches a model's context traceable back to the release that wrote it.
            # (ADR 0014 §3)
            "digline_version": run.digline_version,
            # On a baseline, when a person approved it — `created_at` is when it was
            # measured. A fact about our own process, so it crosses; empty where it
            # was not recorded, and on any document that is not a baseline.
            # (ADR 0014 §3)
            "promoted_at": run.promoted_at,
            # On a baseline, the cases a person left out of it at its promotion,
            # each with who and when; empty on a run and on a reference promoted
            # whole. A fact about our own process, like `promoted_at`. An added
            # key. (ADR 0065 §1)
            "excluded_at_promotion": [
                {"case_id": item.case_id, "by": item.by, "at": item.at}
                for item in run.excluded_at_promotion
            ],
            # On a baseline, the contradictions a person accepted by name at its
            # promotion, each with its check, direction, the judgements that went
            # against the person, who and when; empty elsewhere. An added key.
            # (ADR 0067 §6)
            "accepted_contradictions": [
                accepted_json(item) for item in run.accepted_contradictions
            ],
            # The run whose recorded answers this one was judged from, or empty.
            # The sharpest of the six: a consumer that reads a replay as a fresh
            # measurement concludes the system improved on a day nothing was
            # asked of it. The **key** and not a boolean — `redact()` already
            # rules it travels, being a timestamp and a config hash, and a caller
            # can pass it straight back to `get_run`. `compare` carries the
            # boolean; a caller reading one run had nothing.
            # (ADR 0011 §5, amended 2026-09-19)
            "rejudged_from": run.rejudged_from or "",
            # What the re-judge narrowed itself to, and what the target declared
            # of its answers, each absent where there is nothing to say.
            # (ADR 0067 §1 (d); ADR 0089 §3)
            **(
                {}
                if run.rejudged_only is None
                else {"rejudged_only": run.rejudged_only}
            ),
            **({} if run.answers is None else {"answers": run.answers}),
            # Which suite that key is of, where it is another's, and what was
            # checked of the target. Absent, the key is of this suite, as it
            # always was. (ADR 0083 §4, §9)
            **(
                {}
                if run.rejudged_from_suite is None
                else {
                    "rejudged_from_suite": {
                        "suite": run.rejudged_from_suite.suite,
                        "verified": list(run.rejudged_from_suite.verified),
                    }
                }
            ),
            "results": [
                {
                    "case_id": case.case_id,
                    "suspended": case.suspended is not None,
                    # The two ways a case is an **instrument** rather than a
                    # measurement. A canary's score is a fingerprint of which
                    # model answered (ADR 0016) and a calibration case's score
                    # measures the judge against an answer the author wrote
                    # (ADR 0024 §4) — so a reader that averaged either into
                    # "quality" would be averaging the ruler into the thing
                    # measured. Both are the suite author's own declarations and
                    # carry no case data; the band is a check's name and two
                    # numbers. (ADR 0011 §5, amended 2026-09-19)
                    "canary": case.canary,
                    "calibration": (
                        None
                        if case.calibration is None
                        else {
                            "check": case.calibration.check,
                            "low": case.calibration.low,
                            "high": case.calibration.high,
                        }
                    ),
                    # The third: a person's yes or no about an answer the
                    # application gave, and the check it is for. The answer
                    # stays in the cases file; the yes or no is the suite
                    # author's declaration, as a band is. (ADR 0059 §1)
                    # Since `OUTPUT_VERSION` 6 (ADR 0067): `check` is `null`
                    # for an answer reviewed as a whole and `good` for one
                    # awaiting the person's verdict, and `revised` and
                    # `held_out` say whether the verdict is hers after review
                    # and whether she held the answer out.
                    "reviewed": (
                        None
                        if case.reviewed is None
                        else {
                            "check": case.reviewed.check,
                            "good": case.reviewed.good,
                            "revised": case.reviewed.revised,
                            "held_out": case.reviewed.held_out,
                        }
                    ),
                    # Of what kind the case's error was, `raised` or `shape`,
                    # or `null`: the reason that says it does not cross, and
                    # this word is digline's own. (#425)
                    "error_kind": case.error_kind,
                    "verdicts": [
                        _verdict_document(v, disclosure) for v in case.verdicts
                    ],
                }
                for case in run.results
            ],
            "aggregate": [_verdict_document(v, disclosure) for v in run.aggregate],
            # Measurements of the system, by ADR 0005's ruling: a model id and a
            # temperature are what decided how it answered, and a document that
            # named neither could not say which model produced the run it describes.
            "target_config": _config_document(run.target_config),
            "judge_config": _config_document(run.judge_config),
            # The digest leaves **with** the text or not at all. A digest is a
            # verifier: prompts live in a small, guessable space, so a few thousand
            # candidates hashed against a leaked one recover the text in
            # milliseconds, and with it the end company's business rules. A digest
            # travelling beside a withheld prompt would defeat the withholding it
            # travelled beside (ADR 0003 §4).
            #
            # The path stays either way, and `withheld` says which absence it is:
            # "this suite kept it back" and "this run declared no artifacts" are
            # different facts and a reader is owed both.
            "artifacts": {
                path: (
                    {"sha": artifact.sha, "text": artifact.text}
                    if disclosure.artifact_body
                    else {"withheld": True}
                )
                for path, artifact in sorted(run.artifacts.items())
            },
            # Which of them the suite declared must not drift. Ungated by
            # `disclosure`, like the paths it names — which this document already
            # carries whatever the disclosure says — and for `canary`'s reason: a
            # document that reports an exit 2 its own contents cannot account for
            # is the thing ADR 0029 §3 recorded the field to prevent, and leaving
            # it out of the boundary form reintroduced exactly that pair.
            # (F-4, the 0.19.0 delta-pass)
            "pinned": sorted(run.pinned),
            # The modules nobody read from source, names and all, or `null` for
            # a run that did not record it. (ADR 0052, the field on the run)
            #
            # `null` is a convention, not a decision. The form follows `usage`,
            # the next key, while in the run file the absent key is *not
            # recorded* and a null is a malformed document (`core/run.py`, the
            # reader's "`in`, not `.get()`"). **No ADR decides the form on the
            # wire**: this copies a practice and applies no rule.
            "modules_unchecked": (
                None if run.modules_unchecked is None else list(run.modules_unchecked)
            ),
            # What the run consumed, as the two lines the document holds. It
            # crosses because of its **grain**: a run total is the software
            # house's own invoice for its own run — it names no case, no request
            # and nobody — and world 2 is defined by needing the signal without
            # holding the data. The per-call counts are payload and this
            # projection never learns their name, which is the same split
            # `redact()` makes. `null` where the document recorded none, which
            # is every document written before schema 14. (ADR 0025 §8, §9)
            "usage": None if run.usage is None else _usage_document(run.usage),
            "metadata": _disclosed(run.metadata, disclosure.run_metadata),
            # So a reader can tell what this document was allowed to carry, rather
            # than inferring it from what happens to be absent.
            "disclosure": {
                "run_metadata": sorted(disclosure.run_metadata),
                "score_metadata": sorted(disclosure.score_metadata),
                "artifact_body": disclosure.artifact_body,
            },
            **({} if note is None else {"note": note}),
        }
    )


def _usage_document(usage: RunUsage) -> dict[str, object]:
    """The bill, both lines, with `partial` computed rather than left to be
    derived.

    A consumer that had to compare two integers to learn whether a total covers
    the whole run is a consumer that will forget to, and the one who forgets
    reads a partial total as a complete one — the failure this field exists to
    prevent. Same reason the CLI prints it rather than leaving it to be read off
    two numbers. (ADR 0025 §3, §9)
    """
    return {
        side: {
            "calls": line.calls,
            "counted": line.counted,
            "partial": line.partial,
            "input_tokens": line.tokens.input_tokens,
            "output_tokens": line.tokens.output_tokens,
            "cache_read_tokens": line.tokens.cache_read_tokens,
            "cache_write_tokens": line.tokens.cache_write_tokens,
            # `null` where no call in the line reported a split — the total's
            # own third state, and never a zero. (ADR 0026 §3)
            "thinking_tokens": line.tokens.thinking_tokens,
            "spent_usd": line.spent_usd,
            # Whether the line is the whole bill: `false` where a call raised
            # and is on no line, or was seen and not priced; `null` where it
            # was not recorded. (#563)
            "every_call_seen": line.every_call_seen,
            "every_cost_known": line.every_cost_known,
        }
        for side, line in (("target", usage.target), ("judge", usage.judge))
    }


def _config_document(config: SystemConfig) -> dict[str, object]:
    """One system's declared configuration, with ADR 0005's withholding applied.

    Through `SystemConfig.redacted()` and not through a rule written again here:
    one implementation of a perimeter is one place to get it wrong. It keeps
    back `base_url` — the client's topology — which was already reduced to a
    host by `endpoint_host` when it was recorded, so no credential was ever in
    the value to begin with.

    **Withheld is absent, never emptied**, and that is an invariant of the type
    rather than a promise of this function: `SystemConfig.__post_init__` refuses
    to hold a key as both present and withheld. The names travel so a reader can
    tell `unknown` from `unchanged` — ADR 0005 §2's distinction, which is the
    whole reason the flag exists.
    """
    kept = config.redacted()
    return {
        "values": dict(sorted(kept.values.items())),
        "withheld": sorted(kept.withheld),
        "identities": list(kept.identities),
        # Null is *not recorded* on both, and an empty `reviewed` is
        # *unreviewed*. (ADR 0084 §3, §4)
        "reported": kept.reported,
        "reviewed": None if kept.reviewed is None else list(kept.reviewed),
    }


def _disclosed(
    values: Mapping[str, object], allowed: frozenset[str]
) -> dict[str, object]:
    """Nothing here travels on its own merit, numbers included: an amount copied
    out of a customer's request is their data wearing the same clothes as a
    measurement."""
    return {k: v for k, v in values.items() if k in allowed}
