"""Re-judging a stored run: the honest answer to a response cache.

A cache hands back an old answer *as though it were a new one*: nothing in the
resulting document says the model was never asked, so a suite can go green
against answers produced by a model that has since been replaced. That is fixed
decision 3's vacuously green assertion arriving through the plumbing.

What this does instead is replay a stored run's recorded answers through the
**current** suite's assertions and write a run that declares where the answers
came from — `Run.rejudged_from` — so no reader and no pipeline can mistake it
for a measurement. It costs no call to the target and every call to the judge,
which is the whole point: what is under examination is the judge, or the
threshold, or the rubric.

Every refusal here is a refusal to produce a *weaker* measurement wearing the
declared suite's name. (ADR 0015 §6)
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from digline.core import (
    Artifact,
    Before,
    EachStep,
    MaxSteps,
    Never,
    RecordedResponse,
    Run,
    SourceSuite,
    Subsequence,
    SystemConfig,
    ToolCalledWith,
    artifact_deltas,
    config_deltas,
    key_of,
    restore_output,
)
from digline.core.run import OBSERVED_FIELDS, IdentityField
from digline.run.driver import (
    Mapper,
    Response,
    default_mapper,
    execute,
    live_step,
)
from digline.run.suite import TRAJECTORY_CHECKS, Case, Suite

__all__ = [
    "Replay",
    "ReplayError",
    "rejudge",
    "rejudge_reviewed",
    "reviewed_left_out",
    "reviewed_round",
    "source_identity",
]


class ReplayError(Exception):
    """Raised when a stored run cannot be replayed through this suite."""


class Replay:
    """A target that answers out of a stored run, in the order it answered.

    Stateful, which a target is allowed to be — it is any callable — and here it
    has to be: `Suite.samples` means the driver asks the same case N times, and
    what a replay owes it is the N *different* answers that were recorded, not
    the first one N times.

    Everything it could refuse is refused in `__init__`, before the driver is
    started and before a judge is paid. A refusal discovered on case thirty-seven
    is a refusal that has already cost money.
    """

    def __init__(self, suite: Suite, source: Run) -> None:
        _check(suite, source)
        self._source = source
        self._pending: dict[str, list[RecordedResponse]] = {
            case.case_id: list(case.responses) for case in source.results
        }

    def __call__(self, case: Case) -> Response:
        queue = self._pending.get(case.id)
        if not queue:
            # Unreachable through `rejudge`, which counts every case up front.
            # Kept because a `Replay` is constructible on its own, and a target
            # that ran out of answers must say so rather than repeat one.
            raise ReplayError(
                f"case {case.id!r} has no recorded answer left in run "
                f"{self._source.created_at}: a replay hands back what was "
                "recorded, and repeating one would be a sample nobody measured"
            )
        answer = queue.pop(0)
        assert answer.output is not None and answer.kind is not None
        return Response(
            output=restore_output(answer.output, answer.kind),
            input=answer.input,
            cost_usd=answer.cost_usd,
            latency_ms=answer.latency_ms,
            metadata=_reported_trajectory(answer),
        )


def _reported_trajectory(answer: RecordedResponse) -> Mapping[str, object]:
    """What a trajectory assertion reads, rebuilt from what was recorded.

    This is the half of a replay that did not exist, and its absence was not
    cosmetic: `Response.metadata` was never reconstructed, so a replayed
    `ToolsCalled` read an empty mapping, took its *nobody reported* branch and
    returned **error** — a declared gate quietly becoming a row nobody gated on,
    which is exactly what ADR 0015 §1 made `cost_usd` ride the record to avoid.
    (ADR 0018 §4)

    **Both keys or neither.** `tools` is what `ToolsCalled` reads and
    `tool_calls` what `ToolCalledWith` reads; writing one without the other
    would answer one assertion and error the other over the same recording.

    **From schema 23, what was recorded is handed back as recorded.** `tools`
    comes from the document where it was recorded, and `finish` beside it, so a
    reply that ended on a tool call and named none, or whose two lists
    disagreed, is judged on the trajectory the live run judged. Where `tools`
    was not recorded — every document before 23 — the names are derived from
    `tool_calls` as before, so an older document replays exactly as it did.
    `tools` may now arrive without `tool_calls`: the one assertion that reads
    the calls is refused that replay by `_check`. (ADR 0057)

    **`()` is not `None`, and collapsing them was a defect.** A recorded
    response carrying no calls is a target that reported *the model called
    nothing* — a real measurement, which `ToolsCalled` scores rather than
    errors. Returning `{}` for it made the replay say *nobody reported*, so an
    honest run in which the agent answered from memory could not be re-judged at
    all: it scored `fail` when it was measured and was refused when it was
    replayed. The distinction is the whole reason `Completion.tools` separates
    the two, and the replay now preserves it — empty keys for an empty
    trajectory, no keys only where the response is one `_check` has already
    refused. (0.12.1, from the release delta-pass)
    """
    # `None` reaches here only where the suite declares **no** trajectory
    # assertion — `_check` refuses it otherwise, before a judge is paid. Nothing
    # reads these keys on that path, so the honest answer is to write neither
    # rather than to invent `tools: []` and claim the model called nothing about
    # a target that never said so.
    #
    # An `assert` stood here for an hour and was wrong: it read the refusal as a
    # universal invariant when the refusal is conditional on the suite, so every
    # replay of a plain-function target died with `AssertionError`. The guard
    # belongs where the fact is known, which is `_check`.
    found: dict[str, object] = {}
    if answer.tools is not None:
        found["tools"] = list(answer.tools)
    elif answer.tool_calls is not None:
        found["tools"] = [call.tool for call in answer.tool_calls]
    if answer.tool_calls is not None:
        found["tool_calls"] = [
            {
                "tool": call.tool,
                "arguments": call.arguments,
                "result": call.result,
                "status": call.status,
                "result_absence": call.result_absence,
            }
            for call in answer.tool_calls
        ]
    if answer.finish is not None:
        found["finish"] = answer.finish
    # The steps, in the live form `steps_as_reported` writes: a tool step
    # carries its call as `tool_calls` carries it here, so the checks that
    # read both find the same calls. Absent where not recorded, which is every
    # document before schema 23. (ADR 0060 §5)
    if answer.steps is not None:
        found["steps"] = [live_step(step) for step in answer.steps]
    # The timings that were recorded, never new ones: a replay measures no
    # time. Absent where not recorded, which is every document before schema
    # 26. (ADR 0077 §6)
    if answer.timings is not None:
        found["timings"] = dict(answer.timings)
    return found


def _serves(check: object, answer: RecordedResponse) -> bool:
    """Whether a recorded answer gives back what this trajectory check reads.
    (ADR 0057; ADR 0060 §4, §5)"""
    if isinstance(check, ToolCalledWith):
        # The arguments, which only `tool_calls` carries.
        return answer.replayable_trajectory
    if isinstance(check, MaxSteps | EachStep):
        # The steps and nothing else: no fallback counts turns, and no names
        # give back what a state is computed from.
        return answer.replayable_steps
    if isinstance(check, Subsequence | Before | Never):
        return answer.replayable_steps or answer.replayable_tools
    # `ToolsCalled`: the names, recorded or derived from the calls.
    return answer.replayable_tools


def _check(suite: Suite, source: Run) -> None:
    """The six refusals, in the order a reader meets them.

    Each one names what is missing, because each is a different mistake: a suite
    that never recorded, a suite that has since changed how many times it asks,
    a document that kept its answers back, a perimeter being crossed, a
    suite that judges a trajectory over a run that recorded none, and a run
    that is not a run of the suite.

    The fifth is a refusal rather than an errored check on purpose: an errored
    check *is* the defect ADR 0018 was written to close, so a replay that
    produced one quietly would be the gate-that-is-not-a-gate wearing a
    different hat. (ADR 0018 §4)
    """
    if source.tenant != suite.tenant:
        raise ReplayError(
            f"the stored run belongs to tenant {source.tenant!r} and this "
            f"suite is {suite.tenant!r}: a replay does not cross a perimeter, "
            "for the reason a comparison does not"
        )
    # A partial measurement is not a run of the suite, and a re-judge of one
    # that covers what the suite asks, every case or the suite's count, would
    # be judged as one: the run it wrote carried no `partial`, and `compare`
    # accepted what it refuses from the run the answers came from. Refused
    # rather than carried: the mark ties the selection to the suite's hash at
    # launch, and a re-judge is written under the suite's hash now, so which
    # state a carried mark would describe is a question, not a copy. The
    # partial measurements that cover less were already refused, by the case
    # or the count. (ADR 0076 §3)
    if source.partial is not None:
        count = len(source.partial.cases)
        raise ReplayError(
            f"run {key_of(source.created_at, source.config_hash)} is a partial "
            f"measurement ({count} case{'' if count == 1 else 's'} × "
            f"{source.partial.samples} samples, where the suite asks "
            f"{source.partial.suite_samples}), and a re-judge of it would be "
            "judged as a run of the suite, which it is not. Re-judge a run of "
            "the suite, or read the partial measurement against another run "
            "with `digline diff`"
        )

    # Which assertions would read a trajectory. Named types rather than a
    # protocol because the two that read one are the two the core ships, and a
    # third-party assertion that reads `metadata["tool_calls"]` is not
    # discoverable from here — it gets the errored check, which is the outcome
    # this refusal exists to spare the two that *are* knowable.
    trajectory_checks = [
        assertion
        for assertion in suite.assertions
        if isinstance(assertion, TRAJECTORY_CHECKS)
    ]

    recorded = {case.case_id: case for case in source.results}
    if not any(case.responses for case in source.results):
        raise ReplayError(
            "the stored run recorded no answers, so there is nothing to "
            "re-judge. Recording is opt-in: set `record_responses=True` on the "
            "suite and run it again — a run already produced cannot gain "
            "answers nobody kept"
        )

    for case in suite.cases:
        if case.suspended is not None:
            # Never called, so it recorded nothing, and the driver will set it
            # aside again exactly as it did the first time.
            continue
        if case.calibration is not None:
            # It carries its own answer and the driver never asks the target for
            # it, so ADR 0015 §6's second refusal does not apply: a replay
            # re-judges it from the declaration, exactly as a live run does.
            # (ADR 0024 §4.7)
            continue
        if case.reviewed_answer is not None:
            # The same: the answer is the person's, in the declaration, and the
            # target is never asked for it. (ADR 0059 §1)
            continue
        stored = recorded.get(case.id)
        if stored is None or not stored.responses:
            raise ReplayError(
                f"case {case.id!r} has no recorded answer in the stored run. A "
                "case added since it was produced cannot be re-judged from it, "
                "and judging the rest would be a narrower measurement carrying "
                "the declared suite's name"
            )
        held = [r for r in stored.responses if not r.replayable]
        if held:
            why = (
                "withheld at a boundary"
                if held[0].withheld
                else "over the size ceiling"
            )
            raise ReplayError(
                f"case {case.id!r} has a recorded answer that is {why}, so it "
                "cannot be judged again. A partial replay is a weaker "
                "measurement claiming to be the declared one — the rule the "
                "driver already applies when one call of a sampled case fails"
            )
        if len(stored.responses) != suite.samples:
            raise ReplayError(
                f"case {case.id!r} recorded {len(stored.responses)} answer(s) "
                f"and this suite samples {suite.samples} time(s). A replay at "
                "one count over a run taken at another is a different "
                "measurement wearing the suite's name: set `samples` to what "
                "was recorded, or produce a new run"
            )
        # Each check asks for what it reads. `ToolCalledWith` reads the calls,
        # which only `tool_calls` carries. `ToolsCalled` reads the names, which
        # schema 23 records as `tools` and which `tool_calls` can still give,
        # so a target that reported names and no calls is re-judged on them
        # rather than refused. The three on order read the steps or the names;
        # `MaxSteps` and `EachStep` read the steps alone, which a document
        # before schema 23 never holds. (ADR 0057; ADR 0060 §4, §5)
        unserved = [
            check
            for check in trajectory_checks
            if not all(_serves(check, r) for r in stored.responses)
        ]
        # Both read the steps alone, and say what they do with them.
        stepless = next(
            (
                (check.name, "counts" if isinstance(check, MaxSteps) else "reads")
                for check in unserved
                if isinstance(check, MaxSteps | EachStep)
            ),
            None,
        )
        if stepless is not None:
            name, does = stepless
            raise ReplayError(
                f"case {case.id!r} has a recorded answer with no steps, and this "
                f"suite holds {name!r}, which {does} them. Steps are "
                "recorded from schema 23, where the target reported them, so a "
                "run produced before, or by a target that reports none, cannot "
                "give them back. Re-judge without it, or produce a new run"
            )
        if unserved:
            raise ReplayError(
                f"case {case.id!r} has a recorded answer from a target that "
                f"reported no trajectory, and this suite holds "
                f"{unserved[0].name!r}, which judges one. The run was "
                "produced before trajectories were recorded, or by a target "
                "that does not report them — so re-judging it would error that "
                "check rather than measure it, which is a declared gate "
                "becoming a row nobody gated on. Produce a new run with a "
                "target that reports its trajectory"
            )


def source_identity(
    source: Run,
    *,
    target_config: SystemConfig,
    artifacts: Mapping[str, Artifact],
) -> SourceSuite:
    """Whether another suite's run and this suite ask one target, read on what
    both sides record: the configuration the loaded target declares before any
    call, and the files this suite has under test. (ADR 0083 §3)

    A difference is a refusal, `ReplayError`: the answers would be another
    system's, judged under this suite's name. What one side did not record is
    neither, and is left out of `verified`: it is the person's word.

    What the provider said answered is not read. A target that has made no call
    has observed nothing, so the field would be missing from every one, and it
    is a difference nobody declared.
    """
    suite = f"run {key_of(source.created_at, source.config_hash)} of suite "
    suite += repr(source.suite)
    verified: list[IdentityField] = []
    files = (
        # A run built from the declaration, because that is what is compared.
        artifact_deltas(replace(source, artifacts=dict(artifacts), pinned=()), source)
        if artifacts and source.artifacts
        else ()
    )
    for delta in files:
        if delta.outcome not in ("same", "unknown"):
            how = {
                "changed": "holds another text than",
                "new": "is under test here and not in",
                "missing": "is not under test here and is in",
            }[delta.outcome]
            raise ReplayError(
                f"artifacts: {delta.path} {how} {suite}, so its answers are "
                "another system's. Re-judge a run of the target as it is now, or "
                "run this suite"
            )
    if files and all(delta.outcome == "same" for delta in files):
        verified.append("artifacts")
    fields = [
        delta
        for delta in config_deltas(target_config, source.target_config)
        if delta.field not in OBSERVED_FIELDS
    ]
    for field in fields:
        if field.outcome not in ("same", "unknown"):
            here = "nothing" if field.after is None else repr(field.after)
            there = "nothing" if field.before is None else repr(field.before)
            raise ReplayError(
                f"target_config: {field.field} is {here} in this suite's target "
                f"and {there} in {suite}, so its answers are another system's. "
                "Re-judge a run of the target as it is now, or run this suite"
            )
    if fields and all(field.outcome == "same" for field in fields):
        verified.append("target_config")
    return SourceSuite(source.suite, tuple(verified))


def _of_its_suite(suite: Suite, source: Run, declared: SourceSuite | None) -> None:
    """Refused where the run is of a suite nobody declared: the run written
    would name a key its reader looks for in the wrong suite. (ADR 0083 §4)"""
    said = suite.name if declared is None else declared.suite
    # Another tenant's run is refused as that, by the check that has always said
    # it: no suite name crosses the perimeter. (fixed decision 8)
    if source.tenant == suite.tenant and source.suite != said:
        raise ReplayError(
            f"the stored run is of suite {source.suite!r}, and the re-judge was "
            f"asked for a run of {said!r}: a run of another suite is re-judged "
            "by naming it, with `--from-suite`"
        )


def rejudge(
    suite: Suite,
    source: Run,
    *,
    key: str,
    created_at: str,
    mapper: Mapper = default_mapper,
    git_commit: str | None = None,
    run_metadata: Mapping[str, object] | None = None,
    pricing: str = "",
    judge_samples: int = 0,
    on_unpriced: Callable[[str], None] | None = None,
    from_suite: SourceSuite | None = None,
) -> Run:
    """Judge `source`'s recorded answers with `suite`, and say so in the run.

    What is fresh and what is carried through follows from what actually
    happened, which is the whole discipline of this function:

    - the **judge** configuration is measured now, because the judge really ran
      and is the thing under examination;
    - the **target** configuration and the **artifacts** are carried from the
      source, because they describe the system and the prompt that produced
      these answers — recording today's prompt beside yesterday's answers would
      claim one produced the other;
    - `created_at`, `git_commit` and `digline_version` are this evaluation's,
      because this evaluation is happening now;
    - `config_hash` is the current suite's: the rules moving is the point. Its
      declared price is `pricing`, the digest of the target the suite would run
      today — the replay wrapper answers from stored responses and declares no
      price of its own (ADR 0022 §4).

    `judge_samples` asks each judged check that many times per recorded answer
    and stamps the count on the run: what each verdict records is unchanged, and
    the judge's own range is in its metadata (ADR 0024 §5).

    `from_suite` is the declaration that `source` is another suite's run, as
    `source_identity` returns it; without one, a run of another suite is
    refused. (ADR 0083)

    The run it returns cannot be promoted (`ReplayedRunError`), which is ADR
    0015 §7 and is enforced in the store rather than here: a value does not know
    what a caller intends to do with it.
    """
    _of_its_suite(suite, source, from_suite)
    produced = execute(
        suite,
        Replay(suite, source),
        created_at=created_at,
        mapper=mapper,
        git_commit=git_commit,
        run_metadata=run_metadata,
        pricing=pricing,
        judge_samples=judge_samples,
        # A re-judge pays the judge, so the judge's sentences reach the front
        # end as `run`'s do, once each, after the run. (ADR 0004 §8.3)
        on_unpriced=on_unpriced,
    )
    return replace(
        produced,
        target_config=source.target_config,
        artifacts=dict(source.artifacts),
        rejudged_from=key,
        # The answers are that run's, and so is what was declared of them.
        answers=source.answers,
        rejudged_from_suite=from_suite,
        judge_samples=judge_samples,
        # The answers are the source's, so is what is known of the modules that
        # produced them. (ADR 0052, decision 2)
        modules_unchecked=source.modules_unchecked,
    )


def reviewed_round(suite: Suite, source: Run) -> Suite:
    """`suite`, narrowed to the reviewed answers `source` holds, and nothing
    else: what `rejudge --reviewed` judges again. (ADR 0067 §1 (d))

    A reviewed answer's answer is the person's, in the declaration, so no
    recorded response is needed and none is read. What is refused is the
    run's reviewed answer the suite no longer declares as one: its answer is
    read from the declaration, and judging the rest would be a narrower round
    than the run's, carrying its name, for ADR 0015 §6's reason. A reviewed
    answer the suite declares and the run does not hold is not the run's, and
    is left out; `reviewed_left_out` counts them for the front end.
    """
    _of_its_suite(suite, source, None)
    if source.tenant != suite.tenant:
        raise ReplayError(
            f"the stored run belongs to tenant {source.tenant!r} and this "
            f"suite is {suite.tenant!r}: a replay does not cross a perimeter, "
            "for the reason a comparison does not"
        )
    held = [case.case_id for case in source.results if case.reviewed is not None]
    if not held:
        raise ReplayError(
            "the stored run holds no reviewed answer, so `--reviewed` has "
            "nothing to judge again: a round on the reviewed answers is read "
            "from a run that judged some"
        )
    declared = {
        case.id: case for case in suite.cases if case.reviewed_answer is not None
    }
    for case_id in held:
        if case_id not in declared:
            raise ReplayError(
                f"case {case_id!r} is a reviewed answer in the stored run, and "
                "this suite no longer declares it as one. Its answer is read "
                "from the declaration, so it cannot be judged again, and "
                "judging the rest would be a narrower round carrying the run's "
                "name. Declare it again, or produce a new run"
            )
    wanted = set(held)
    return replace(suite, cases=[case for case in suite.cases if case.id in wanted])


def reviewed_left_out(suite: Suite, source: Run) -> int:
    """How many reviewed answers `suite` declares that `source` does not hold,
    which a round on the run's reviewed answers does not judge."""
    held = {case.case_id for case in source.results if case.reviewed is not None}
    return sum(
        1
        for case in suite.cases
        if case.reviewed_answer is not None and case.id not in held
    )


def _never_asked(case: Case) -> Response:
    """The target of a round on reviewed answers, which the driver never
    calls: every case carries its answer. Refusing rather than answering, so
    a path that did call it would say so instead of judging an invented
    reply. (ADR 0067 §1 (d))"""
    raise ReplayError(
        f"case {case.id!r} asked the target for an answer in a round on reviewed "
        "answers, which carry their own: no target is called here"
    )


def rejudge_reviewed(
    suite: Suite,
    source: Run,
    *,
    key: str,
    created_at: str,
    mapper: Mapper = default_mapper,
    git_commit: str | None = None,
    run_metadata: Mapping[str, object] | None = None,
    pricing: str = "",
    judge_samples: int = 0,
    on_unpriced: Callable[[str], None] | None = None,
) -> Run:
    """Judge `source`'s reviewed answers again with `suite` as declared now,
    and nothing else, without calling any target. (ADR 0067 §1 (d))

    What is carried and what is fresh is `rejudge`'s, for its reasons, and so
    is the declaration: the run says `rejudged_from`, and the store refuses to
    promote it, which is ADR 0015 §7 and holds here as it is written. The
    answers were not measured by this run, so neither was the target.
    """
    produced = execute(
        reviewed_round(suite, source),
        _never_asked,
        created_at=created_at,
        mapper=mapper,
        git_commit=git_commit,
        run_metadata=run_metadata,
        pricing=pricing,
        judge_samples=judge_samples,
        on_unpriced=on_unpriced,
    )
    return replace(
        produced,
        target_config=source.target_config,
        artifacts=dict(source.artifacts),
        rejudged_from=key,
        # The answers are that run's, and so is what was declared of them.
        answers=source.answers,
        rejudged_only="reviewed",
        judge_samples=judge_samples,
        modules_unchecked=source.modules_unchecked,
    )


def replayable_cases(source: Run) -> Sequence[str]:
    """Which cases of a stored run carry answers that can be judged again.

    For a front end that wants to say what a replay will cover before it starts
    — the same courtesy `planned_calls` pays before a real run.
    """
    return tuple(
        case.case_id
        for case in source.results
        if case.responses and all(r.replayable for r in case.responses)
    )
