"""The run as a value, and its deterministic serialization.

`Run` is data, not an object that knows how to persist itself: the
`ResultStore` lives in `digline.store` and depends on the core, never the
other way round.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from typing import Any, Literal, cast, get_args

from digline.core.aggregate import Label, RunAssertion, split_grouped_name
from digline.core.assertions import STEPS_CHECKED
from digline.core.calibration import CalibrationBand
from digline.core.protocols import Assertion
from digline.core.refused import NameRef, RefusedError, Said, Withheld, Written
from digline.core.reviewed import Against, Reviewed
from digline.core.sampling import declared_at_least
from digline.core.text import recordable
from digline.core.tokens import TokenKind, is_token
from digline.core.types import (
    CHECK_TYPES,
    DRIVER_METADATA_KEYS,
    NO_USAGE,
    NOTHING_EXTRA,
    REDACTED,
    Cause,
    CheckType,
    ConfigValue,
    Disclosure,
    ErrorKind,
    Message,
    Origin,
    Output,
    OutputKind,
    RecordedPass,
    ResultAbsence,
    Score,
    Status,
    ToolStatus,
    Usage,
    Verdict,
    at_precision,
    canonical,
    declared_floor,
    floor_width_refusal,
    output_kind,
    tolerance_or_zero,
    travels,
)

__all__ = [
    "DocumentRefusedError",
    "ENDPOINT_PERIMETER_FIELDS",
    "MAX_RECORDED_CHARS",
    "OBSERVED_FIELDS",
    "PERIMETER_FIELDS",
    "SYSTEM_NAME_FIELDS",
    "identity_of",
    "NO_BASELINE",
    "key_of",
    "Artifact",
    "CallTotals",
    "NO_CALLS",
    "CaseResult",
    "RecordedResponse",
    "RecordedStep",
    "RecordedToolCall",
    "Run",
    "RunUsage",
    "CONFIG_SOURCES",
    "ConfigSource",
    "IDENTITY_FIELDS",
    "IdentityField",
    "ANSWERS",
    "AnswersWord",
    "REJUDGED_ONLY",
    "RejudgedOnly",
    "SourceSuite",
    "SystemConfig",
    "CaseProgress",
    "TimingSummary",
    "JudgeTime",
    "JudgedUnder",
    "Duration",
    "EarlierLegs",
    "judge_time",
    "Partial",
    "ProposalMeasured",
    "partial_from_dict",
    "partial_to_dict",
    "artifacts_sha",
    "case_from_dict",
    "case_latency",
    "case_to_dict",
    "config_from_dict",
    "config_hash",
    "config_to_dict",
    "config_of_both_legs",
    "record_finish",
    "record_output",
    "record_steps",
    "record_timings",
    "record_tools",
    "record_trajectory",
    "recorded_step_to_dict",
    "recorded_steps_from_list",
    "step_calls",
    "steps_as_reported",
    "steps_of",
    "summarise_timings",
    "totals_from_dict",
    "totals_to_dict",
    "trajectory_chars",
    "usage_from_dict",
    "usage_to_dict",
    "redact",
    "release_tuple",
    "restore_output",
    "run_from_json",
    "run_to_json",
    "without_responses",
]

# 16: `Run.pinned` joined the run — which declared files must not drift, by the
#    keys `artifacts` already uses. Additive: a run written before it pinned
#    nothing, which is what an absent key says. It leaves `config_hash` alone,
#    and it travels, being a declaration the suite author wrote about files whose
#    paths are already in the document rather than anything the end company
#    measured. (ADR 0029 §3)
# 2: `assertion_id` joined the verdict — `compare()` pairs on it, so a file
#    written without it cannot be compared correctly.
# 3: `tenant` and `redacted` joined the run. A file without a tenant cannot be
#    placed in a perimeter, and one without the redaction flag cannot be told
#    apart from a complete document. Both must be rejected, not guessed at.
# 4: `environment` joined the run. A comparison that cannot say whether it is
#    reading staging or production is a comparison nobody should act on.
# 5: `CaseResult.suspended` joined the run. A file written without it cannot
#    distinguish a case deliberately set aside from one that was never there.
# 6: `Run.aggregate` joined the run — verdicts about the run rather than about a
#    case. A file without them cannot be compared on the figure that gates a
#    release.
# 7: `Run.artifacts` joined the run — the files that *are* the thing under test,
#    the prompt above all. Additive: a file written before them declared none,
#    which is exactly what `{}` says. (ADR 0003)
# 8: `Run.target_config` and `Run.judge_config` joined the run — the parameters
#    that decided how the system answered, and the instrument that graded it.
#    Additive: a document written before them recorded no configuration, which
#    is what an empty one says, and a baseline promoted before them still
#    compares — every field reports `unknown` rather than a change. (ADR 0005)
# 9: `samples`, `sample_min` and `sample_max` joined every sampled verdict — the
#    raw per-sample scores and the interval they span, which `compare()` reads
#    as a noise floor. Additive twice over: a run at `samples=1` records none of
#    them and is byte for byte the file it was, and a run that already sampled
#    carries `metadata["scores"]`, from which the migration *derives* them
#    rather than inventing them. So no baseline needs re-promoting. (ADR 0006)
# 10: three passengers at once, which is what ADR 0014 §1's passenger rule
#    exists to make legitimate rather than convenient. `Run.digline_version` —
#    the document saying what wrote it (ADR 0014 §3); `CaseResult.responses` —
#    the target's answers, recorded only where the suite asked for them and
#    never crossing a boundary (ADR 0015); `CaseResult.canary` — the case that
#    watches the model instead of measuring it (ADR 0016). Additive three times
#    over: every one of them has a value the old document already justifies —
#    not recorded, none recorded, not a canary — so nothing is invented and no
#    baseline needs re-promoting.
# 11: two passengers, checked against ADR 0014 §1 in ADR 0018 §3.
#    `RecordedResponse.tool_calls` — the trajectory beside the answer it belongs
#    to, so a trajectory assertion can be re-judged instead of errored
#    (ADR 0018 §1, §4); and `Run.resumed_at` — one entry per leg of a resumed
#    run, pre-vetted by ADR 0017 §11 and boarding the first bump that something
#    else forced. Additive both times: `()` for a run that recorded no
#    trajectory and none is recoverable, absent for a run nobody resumed. So the
#    step writes nothing and no baseline needs re-promoting.
# 12: `CaseResult.calibration` — the check a calibration case calibrates and the
#    band its score has to land in, never the answer it carries (ADR 0024 §4,
#    §9). Checked against ADR 0014 §1: case data outside `config_hash`, as the
#    canary is; absent means *not a calibration case*, which is what every older
#    case was, so the step writes nothing; and what it adds to a document is a
#    name and two numbers. The first passenger of this version, and not the
#    last: `Verdict.scale` and `Run.judge_samples` are ruled onto the same bump,
#    so 12 stays open until they have boarded it.
#    `Run.judge_samples` boarded second: how many times each judged check asked
#    the judge per recorded answer, on a replay. Outside `config_hash` (it is a
#    replay's own parameter, not the suite's); absent means *did not measure the
#    judge's range*, which is what every older run did; a count of our own
#    calls. The range it produces is metadata on judged verdicts, numbers only.
#    `Verdict.judged` boarded third, and closes the train: `true` on a verdict
#    whose assertion `KIND` declares `judged`, absent otherwise. Outside
#    `identity` and `config_hash` (`KIND` is a `ClassVar`); absent means *not
#    recorded as judged*, never derived from a name; one boolean about the check.
#    It is what the shape reading reads. (ADR 0024 §6.4)
#
# 13: an open train, ruled for two passengers and boarding them as they are
#    built. Build order is not ruling order.
#    Boarded first: the tool call nobody named. `RecordedToolCall.tool` may be
#    `None`, and the document then omits `tool` and writes
#    `"tool_absence": "not_reported"` — never `null`, which every earlier
#    reader turns into a tool named "None". Checked against ADR 0014 §1 in ADR
#    0018 §1's 2026-09-17 amendment: payload inside `RecordedResponse`, outside
#    `config_hash`; the step writes nothing, because no schema-12 writer could
#    omit `tool`; `redact()` drops it with the response and promotion strips it.
#    The bump did not create the refusal an old reader gives — an omitted `tool`
#    was already refused by name — and a journal, whose version does not move
#    with this one, has only that refusal.
#    Boarded second, and closes the train: `Score.sample_means`, written as
#    `"sample_means": true` beside `samples` on a verdict whose samples are
#    means of judgements rather than judgements — a fold of folds, stamped in
#    `combine_samples`. Checked against ADR 0014 §1 in ADR 0024 §6.5: outside
#    `identity` and `config_hash`; the step writes nothing, but here absent
#    means *not stamped*, never *judgements*, because every 0.14.x run of a
#    `Repeated` check in a sampled suite wrote an unstamped fold the step could
#    not derive — the shape reading carries that by pairing; one boolean that
#    crosses with the samples it qualifies. Unlike the passenger before it, this
#    one needs the bump's refusal: 0.14.x would ignore the key and read means
#    as judgements.
#
# 14: an open train, and its first passenger is what a run consumed.
#    `Run.usage` — two lines of one bill, the target's and the judge's, on
#    every run; and `RecordedResponse.usage` — the four counts of one call,
#    under the recording switch that already governs the answer they belong to.
#    Until now digline recorded no token count anywhere: `ProviderTarget`
#    priced `Completion.usage`, kept the money and copied the counts into
#    `Response.metadata`, which is never persisted, and `JudgeBase.spent_usd`
#    reached no document at all. Checked against ADR 0014 §1 in ADR 0025 §7:
#    outside `config_hash` (what a run consumed cannot change what it was asked
#    to do); the step writes **nothing**, because `None` is the only honest
#    value for a run whose counts are gone and `0` would say a paid run
#    consumed nothing; and the grain decides the boundary — the run total is
#    the software house's own invoice and travels, the per-call count is
#    payload and rides the response. The bump creates no refusal and needs
#    none: an old reader ignoring `usage` misreads nothing, because no verdict
#    depends on it. It rides on the train alone (ADR 0025 §10).
#
# 15: one passenger, and the consumers were ready before the field was.
#    `Usage.thinking_tokens` — the output tokens a model spent thinking, where
#    the provider reports the split, as `int | None` where `None` is *not
#    reported* and is never guessed as `0`. A breakdown and not a new billable
#    quantity: both providers report it **inside** the output count, so
#    `Pricing.cost` does not read it and adding it would bill a reasoning call
#    twice — the inverse of `cache_write_tokens`, which is reported outside
#    `input_tokens` and must be added. Checked against ADR 0014 §1 in ADR 0026
#    §6: outside `config_hash` (what a call consumed is the thing measured);
#    the step writes **nothing**, because a call measured before this release
#    may well have thought and nothing in its document says how much; and the
#    grain decides the boundary exactly as it does for the four beside it — in
#    a total it crosses, on a recorded response it does not. The bump creates
#    no refusal and needs none, so it rides the train alone (ADR 0026 §7).
#
#    It exists because it was mistaken for shipped: ADR 0025's reconnaissance
#    proposed it, 0.16.0 shipped `Usage` with four counts, and the gap was
#    found by somebody sitting down to write the plugin patch that would fill
#    it.
#
# 17: one passenger, and it rides alone because it changes what runs already
#    written read as. `CaseResult.calibration.assertion_id` — the identity the
#    suite resolved the band's check to at load. Until 16 `scale_lost` bound a
#    band to its verdict by `score.name`, which a third-party assertion may set
#    to something other than its declared name; the band then matched nothing,
#    and *no band was checked* read exactly like *every band held* — removing a
#    cause of exit 2 and promotion's condition 5 in silence. A `Run` whose band
#    binds no verdict is now refused. Checked against ADR 0014 §1: case data
#    outside `config_hash`, as the band already was; one identifier that is
#    already on the verdict beside it. **The step writes a value** — derived
#    from the case's verdicts, never from the name — and the bump needs its
#    refusal: 0.20.x would ignore the key and bind by name again. A run that
#    exited 0 can read as exit 2 after migrating; the migration does not change
#    what happened, it corrects what the document said about it. (ADR 0024
#    §4.7, amended 2026-09-26)
#
# 18: one passenger, `projected`, and it rides alone because a reader that
#    ignored it would read a projection as a document that names things. Beside
#    `redacted`, never replacing it: a projected run is always a redacted one,
#    and `Run(redacted=...)` is public. The key is written on every document,
#    like `redacted`, and read as required. Checked against ADR 0014 §1: a
#    declaration about the document, outside `config_hash`. **The bump needs
#    its refusal**: 0.24.x would ignore the key and meet tokens where it
#    expects a provider and a model. The step writes `false`, which is what
#    every document before 18 is. (ADR 0034 §8)
#
# 19: one passenger, `modules_unchecked`, additive. A reader that ignores it
#    reads every number right, because the fact moves none; what it misses is
#    a sentence. Written only where it was recorded, absent is *not recorded*,
#    on `usage`'s rule, and the step writes nothing, because a document before
#    19 recorded nothing about it. Checked against ADR 0014 §1: outside
#    `config_hash`, since two runs of one configuration can differ in it.
#    (ADR 0052, the field on the run)
#
# 20: one passenger, `floor_standard_errors` on a verdict, additive. Written
#    only where the check declared a width; absent is *declared none*, never
#    `null`, and the step writes nothing, because a document before 20 could
#    not have declared one. Checked against ADR 0014 §1 in ADR 0050's
#    passenger table: inside `config_hash`, but only where declared, so a
#    suite that declares none hashes exactly as before. (ADR 0050)
#
# 21: three passengers, additive, and the step writes nothing for any of them.
#    `every_call_seen` and `every_cost_known` on each line of the bill (#563),
#    and `error_kind` on a case (#425). Each is written only where recorded;
#    absent is *not recorded*, never `null`, because a document before 21
#    recorded none of the three. Outside `config_hash`: each is something a
#    run measured, not something the suite declared (ADR 0014 §1).
#
# 22: two passengers, additive, and the step writes nothing for either: the
#    provenance a projection reads. `origin` on a verdict, stamped by the
#    driver, says who wrote its metadata (#711), and `named` on a
#    configuration says which of its keys are digline's words (#323). Each is
#    absent where not recorded, and a projection never reads an absent one as
#    digline's: every configuration key and every non-builtin metadata key is
#    a token. (ADR 0034 §17)
#
# 23: four passengers, additive, and the step writes nothing for any of them.
#    Three on a recorded response: `finish` and `tools`, the two keys
#    `ToolsCalled` reads live and the document did not keep, so a replay judged
#    a reply that ended on a tool call and named none, or whose two lists
#    disagreed, on another trajectory than the live run (ADR 0057); and
#    `steps`, the trajectory as the checks on steps read it live (ADR 0060 §5).
#    Written only where the target reported them, under `record_responses`, on
#    `usage`'s model; absent is *not recorded*, and the replay then derives the
#    names from `tool_calls` as before and has no steps to give. Outside
#    `config_hash`: each is something a run measured (ADR 0014 §1). And one on
#    a case: `reviewed`, the check a reviewed answer is for, by identity and
#    by name, and the person's yes or no, written on that kind of case alone
#    and absent on every other, which is every case before 23 (ADR 0059 §1).
#
# 24: one passenger, additive, and the step writes nothing for it:
#    `excluded_at_promotion` on a reference, the cases a person left out of it
#    by name at `promote --exclude`, each with who and when. Written only where
#    a case was excluded; absent is *nothing excluded*, which is every document
#    before 24. Outside `config_hash`: it is something a person did at the
#    promotion, not something the suite declared (ADR 0065 §1, ADR 0014 §1).
#
# 25: one passenger, additive, and the step writes nothing for it: a reviewed
#    answer's record on a case, `reviewed`, in its new shape (ADR 0067 §1, §2,
#    §4). `good` absent is an answer awaiting the person's verdict, which no
#    gate reads; `judged`, with `failing`, in place of `check` and
#    `assertion_id`, is an answer reviewed as a whole; `revised` and
#    `held_out`, written only where true, say the verdict is the person's
#    after review and that she held the answer out; `blind_failing`, on a
#    revised verdict about the whole answer, keeps what the blind one expected
#    to fail. Every document before 25
#    carries `check` and `good` and neither flag, which reads as what it was:
#    a blind verdict, held in, about its check. Outside `config_hash`: what a
#    person said, not what the suite declared (ADR 0014 §1).
#    A second, of 2026-11-22, additive, and the step writes nothing for it:
#    `check_type` on a verdict, the word its check's type is declared with,
#    stamped by the driver beside `judged` (ADR 0067 §1 (d), as noted that
#    day). Absent is *not recorded*: every verdict before 25, and every check
#    digline has no word for. Outside `identity` and `config_hash`: a copy of
#    a declaration, read by the comparison of a re-judge with its source.
#    A third, of 2026-11-22, additive, and the step writes nothing for it:
#    `accepted_contradictions` on a reference, each contradiction a person
#    accepted by name at `promote --accept-contradiction`, with its check,
#    direction, the judgements that went against the person, who and when
#    (ADR 0067 §6). Absent is *nothing accepted*, which is every document
#    before 25. Outside `config_hash`: something a person did at the
#    promotion, as `excluded_at_promotion` is.
#
# 26: the schema train of ADR 0080, which lists its passengers and the
#    records that decide them. The step **removes** `"tolerance": 0` from each
#    per-case verdict, the first step that removes a value, and writes nothing
#    for any key the train adds: absent is *not recorded*. A per-case verdict
#    omits `tolerance` where none was declared; before 26 it wrote one always,
#    so a `0` did not say whether it was declared (#1062). Each key of the
#    train is written by the commit that brings its passenger.
#
# 27: the schema train of ADR 0085, which lists its passengers and the
#    records that decide them. The step writes nothing: absent is *not
#    recorded*, for every key the train adds. Each key is written by the pull
#    request that brings its passenger.
#
#    `not_applicable`, a word of a verdict's status (ADR 0092). `reported` and
#    `reviewed` on a configuration: who said it, and which keys of one the
#    application reported the suite had declared (ADR 0084 §3, §4). Outside
#    `config_hash`, as the configuration is.
SCHEMA_VERSION = 27


class DocumentRefusedError(ValueError):
    """Raised when a stored document does not have the shape of a run.

    A `ValueError`, like `DifferentSuitesError` beside it, so the CLI's existing
    handler maps it to `EXIT_USAGE` and every caller that already catches
    `ValueError` around a read keeps working with no new plumbing.

    **The name exists for the boundary that cannot see a bare one.**
    `digline-mcp` translates the exceptions digline raises on purpose and lets
    everything else travel to the client as a crash, so a refusal with no type
    of its own reaches an agent as "Error executing tool get_run" with the
    reason on stderr. That is the defect just closed for the store's two
    refusals, and re-raising this one untyped would have reopened it in the
    same release. Adding bare `ValueError` to that list is not the alternative:
    it would hand an agent the internals of genuine bugs, which is exactly what
    the list exists to keep back.

    **`declared_schema` says which refusal this is, where the type cannot.** A
    document at a schema this digline does not read and a document that is
    not JSON raise the same class, and they ask for different things: the
    first for another digline or `migrate`, the second for the file. It holds
    the schema the document declares when that is why it was refused, and
    `None` otherwise, so a caller tells the two apart by reading a field rather
    than a sentence. `run` and `rejudge` read it before they spend. (#621)

    **`role` says which document it was, for the same reason**: `run` or
    `baseline` where a store read it as one, `None` where nobody said. A
    baseline that is not JSON and a run that is not JSON raise the same class
    and the same sentence, and a person meeting one had two files to look in.
    (#672)
    """

    def __init__(
        self,
        *args: object,
        declared_schema: int | None = None,
        role: str | None = None,
    ) -> None:
        super().__init__(*args)
        self.declared_schema = declared_schema
        self.role = role


#: What a recorded tool call writes under `tool_absence` when the reporter did
#: not name the tool. The only value: digline records every name it is given, so
#: it has no omission of its own to declare. (ADR 0018 §1, amended 2026-09-17)
TOOL_NOT_REPORTED = "not_reported"


def _num(value: float) -> float:
    return at_precision(value)


def release_tuple(version: str) -> tuple[int, ...]:
    """The numeric release segment of a version, for comparing two of them.

    `"0.10.0"` -> `(0, 10, 0)`, and that example is the whole reason this
    function exists rather than a `<` between two strings: `"0.10.0" < "0.9.0"`
    is true lexically, so a string comparison would have stopped warning at
    exactly the release after the one that introduced it (ADR 0014 §4).

    Everything after the release segment is ignored — `7.4.0rc1`, `7.4.0.post1`
    and `7.4.0` all read as `(7, 4, 0)`. A pre-release is not far enough from
    its release to justify a second rule, and `packaging` is not a runtime
    dependency of digline: the core has one, and this is not where it takes
    another.

    Empty for anything that does not begin with a number, which is what an
    unrecorded version is: `()` compares less than every real release, so an
    absent value can never be read as *ahead*.
    """
    parts: list[int] = []
    for chunk in version.split("."):
        digits = ""
        for char in chunk:
            if not char.isdigit():
                break
            digits += char
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


#: The one recorded field that describes the client's own perimeter rather than
#: the model. `https://llm-gw.internal.acme-bank.it/v1` names an internal
#: gateway and often the customer with it, so under redaction it gets the ADR
#: 0003 artifact treatment: the value goes, the key stays as withheld, and a
#: comparison across it answers `unknown`. Everything else here — a model id, a
#: temperature, a token cap, a region — is a measurement of the system and
#: travels in clear. (ADR 0005 §2)
#:
#: `fingerprint` joins it for the same argument one field over. On the official
#: endpoint it is an opaque backend id and harmless; but `base_url` makes one
#: plugin cover every OpenAI-compatible server, and on a customer's own vLLM the
#: value is whatever *that server* wrote there — a build path, a container tag,
#: a hostname. Software nobody here reviews, describing the client's perimeter.
#: (ADR 0005 §9)
PERIMETER_FIELDS = frozenset({"base_url", "fingerprint"})

#: The keys that say who answered, and as what: without both, a configuration
#: names no system. `identity_of` is built from them.
#:
#: A set rather than the pair written where it is checked, because it was
#: written three times — once in `SystemConfig`'s refusal and twice in
#: `digline.targets.config` — and three hand-kept copies of one list drift
#: apart without anybody deciding they should.
SYSTEM_NAME_FIELDS = frozenset({"provider", "model"})

#: The keys a configuration may hold: the closed table of ADR 0005 §1.
#:
#: Enforced in `digline.targets.config` and nowhere else, because that is the
#: one place the values are written by somebody outside this repository. A
#: plugin declares what it actually sends and is reviewed; an application
#: behind HTTP is not, and ADR 0005 §1 keeps what is outside the contract out
#: of the record — an open
#: mapping of unknown keys is exactly where an account identifier or a
#: customer's own tuning would end up, in the box where nobody can check it.
CONTRACT_FIELDS = SYSTEM_NAME_FIELDS | frozenset(
    {
        "max_tokens",
        "temperature",
        "top_p",
        "top_k",
        "seed",
        "region",
        "base_url",
        "response_format",
        "json_mode",
    }
)

#: Withheld **only where the run went to an endpoint the suite named**, and in
#: clear otherwise.
#:
#: `resolved_model` was unconditional in the other direction for one afternoon,
#: on the ground that a model id is a public product name. That is true of
#: `claude-sonnet-5-20260115` and false of what a customer's own vLLM or gateway
#: puts in the same field: `acme-legal-assistant-prod-eu-west-v3` is a project
#: codename, an environment and a region, and it travelled beside a `base_url`
#: withheld for describing exactly that. It arrives in the *same reply from the
#: same server* as `fingerprint`, so it is in `fingerprint`'s trust category
#: whenever `fingerprint` is.
#:
#: The *sent* `model` is not in here and does not belong: it is written in the
#: suite and the suite goes through a review, which is the argument ADR 0003 §4
#: makes for opting artifacts in. Two model names, two provenances.
#: (ADR 0005 §9, amended)
#: The per-million rates a suite **declared** for its target's model, recorded in
#: `target_config` beside `pricing = "declared"` (ADR 0022 §2).
#:
#: A negotiated rate is the customer's commercial fact, in `base_url`'s class,
#: so at a named endpoint these are withheld exactly as `resolved_model` is. The
#: withholding is a **latch, not a constraint**: the value never prints, but
#: `config_hash` is computed from it and travels in clear beside inputs that all
#: cross the boundary, so the hash narrows it. A rate that cannot afford to be
#: narrowed belongs in a Python suite that prices without declaring, or at an
#: unnamed endpoint. (ADR 0022 §6)
DECLARED_PRICE_FIELDS = frozenset(
    {"input_per_mtok", "output_per_mtok", "cache_read_per_mtok", "cache_write_per_mtok"}
)

ENDPOINT_PERIMETER_FIELDS = frozenset({"resolved_model"}) | DECLARED_PRICE_FIELDS

#: The fields a provider **reported** rather than the target **sent**.
#:
#: They are recorded and compared like any other, and this set exists for one
#: reason: absence means something different for them, so the sentence a reader
#: is owed is different. `config.change.new` says *"not sent for the
#: reference"*, which is true of a temperature and false of a resolved model id
#: — nobody sent that, on either side. (ADR 0005 §9)
OBSERVED_FIELDS = frozenset({"resolved_model", "fingerprint"})

#: **digline's closed vocabulary of configuration keys**: the names digline's
#: own code gives a configuration's fields, whoever filled them. A key here is
#: digline's word, and a projection lets it cross in clear where the
#: configuration recorded it as `named`; its value stays a token, and a
#: perimeter value stays withheld. A class declared in reviewed code, which is
#: how a widening of what crosses is made (ADR 0046). `pricing` is the word
#: `ProviderTarget` writes beside a declared price. (ADR 0034 §17.2; #323)
#: `score_prompt_digest` and `claim_prompt_digest` are the words a
#: `ScoreJudge` and a `ClaimCountJudge` write for the digest of their
#: instruction; each value, a digest of a text in digline's own source, stays
#: a token like every value. (ADR 0005 §4, amended 2026-11-14; ADR 0068 §3)
#: `language` is the word a judge writes for the language its reason was
#: asked in; its value, a name the suite declared, stays a token. (ADR 0068
#: §1, as amended 2026-12-01)
#: What a projection writes in place of a foreign verdict's metadata value: the
#: form an artifact's withheld text already has. (ADR 0034 §17.3)
WITHHELD_METADATA: Mapping[str, object] = {"withheld": True}

#: The digest of a judge's instruction, one key per kind of judge, each
#: merged over the judges that write it and no other: a `ClaimCountJudge`
#: beside a `ScoreJudge` on one model never writes `score_prompt_digest`, so it
#: does not disagree with it. (ADR 0068 §3, narrowing ADR 0005 §4's merge rule
#: for these two keys alone)
JUDGE_PROMPT_DIGESTS: frozenset[str] = frozenset(
    {"score_prompt_digest", "claim_prompt_digest"}
)

#: A judge's settings beyond the configuration contract: the language its
#: reason is asked in. Named, so a projection writes the key in clear and the
#: value as a token, and **not** in `CONTRACT_FIELDS`, which is also the closed
#: table an application behind HTTP may report, and which ADR 0005's amendment
#: of 2026-09-23 and ADR 0030 keep closed to a free string. (ADR 0068 §1, as
#: amended 2026-12-01)
JUDGE_SETTINGS: frozenset[str] = frozenset({"language"})

NAMED_CONFIG_KEYS: frozenset[str] = (
    CONTRACT_FIELDS
    | OBSERVED_FIELDS
    | PERIMETER_FIELDS
    | ENDPOINT_PERIMETER_FIELDS
    | frozenset({"pricing"})
    | JUDGE_PROMPT_DIGESTS
    | JUDGE_SETTINGS
)


#: What a promotion replaces when the suite has no baseline yet. A word rather
#: than an empty value, so the first promotion says what it is — and no key can
#: be spelt this way, a key being a slugged timestamp and a hash. **Not a
#: wildcard**: it states that nothing is there, and is refused when something
#: is. (ADR 0031 §2)
NO_BASELINE = "none"


def key_of(created_at: str, config_hash: str) -> str:
    """The key a run is known by: its `created_at` made safe as a filename, then
    its `config_hash`.

    In the core rather than in the store because it names a *reference*, not a
    file. The store files a run under it, `list` marks the baseline with it, the
    register records it, and a promotion names the reference it replaces by it
    (ADR 0031 §1) — and the report and the wire, which import nothing but the
    core, have to be able to print the same string. Colons are legal in a
    filename on macOS and Linux and not on Windows, which is the whole of the
    slug.
    """
    return f"{re.sub(r'[^0-9A-Za-z]+', '-', created_at).strip('-')}-{config_hash}"


def is_run_key(text: str) -> bool:
    """Whether `text` has the form `key_of` gives a key: a slugged time and a
    digest, and nothing else.

    **A check of form**, the one a projected document's `rejudged_from` is
    held to. It says the text names nothing, not that a run is filed under it.
    Not in `__all__`: the host reads it to decide whether a file's name may be
    shown on a page that names nothing (#332). (Delta-pass over 0.25.2, F-1)
    """
    return bool(_RUN_KEY.fullmatch(text))


def identity_of(provider: str, model: str) -> str:
    """The label for one instrument: `anthropic/claude-haiku-4-5`.

    A **label**, not a key. A model id may itself contain a slash — OpenRouter
    names them `anthropic/claude-3.5-sonnet` — so `openai/anthropic/claude-3.5-
    sonnet` reads correctly and cannot be split back, which is fine because
    nothing splits it: it is compared for equality and shown to a reader.
    """
    return f"{provider}/{model}"


#: What a target may declare of the answers it returns: that they were captured
#: before the run. (ADR 0089 §2)
type AnswersWord = Literal["captured"]

ANSWERS: frozenset[str] = frozenset(get_args(AnswersWord.__value__))

#: What a re-judge narrowed itself to: the source's reviewed answers.
#: (ADR 0067 §1 (d), as amended 2026-12-18)
type RejudgedOnly = Literal["reviewed"]

REJUDGED_ONLY: frozenset[str] = frozenset(get_args(RejudgedOnly.__value__))

#: What the identity of two suites' target is read on, where a run re-judges
#: another suite's answers. (ADR 0083 §3)
type IdentityField = Literal["artifacts", "target_config"]

IDENTITY_FIELDS: frozenset[str] = frozenset(get_args(IdentityField.__value__))


@dataclass(frozen=True, slots=True)
class SourceSuite:
    """The other suite whose run a re-judge's answers came from, beside
    `Run.rejudged_from`, which names the run. (ADR 0083 §4)"""

    #: The source suite's name, in the same tenant.
    suite: str
    #: What was recorded on both sides and compared equal. Whatever is not here
    #: is the person's word that the two suites ask one target: empty is their
    #: word on all of it.
    verified: tuple[IdentityField, ...] = ()

    def __post_init__(self) -> None:
        if not self.suite:
            raise ValueError("SourceSuite.suite must not be empty")
        if set(cast(tuple[object, ...], self.verified)) - IDENTITY_FIELDS:
            raise ValueError(
                "SourceSuite.verified holds a word that is not one of digline's: "
                f"{', '.join(sorted(IDENTITY_FIELDS))}"
            )
        object.__setattr__(self, "verified", tuple(sorted(set(self.verified))))


#: Who said what a configuration holds. `declared`: the instrument itself, and
#: it may have declared nothing. `answer`: the measured application, in its
#: answer. `nothing`: an instrument that has no configuration to declare.
#: `no_instrument`, of a judge alone: the suite holds no judged check.
#: (ADR 0084 §3.1)
type ConfigSource = Literal["declared", "answer", "nothing", "no_instrument"]

CONFIG_SOURCES: frozenset[str] = frozenset(get_args(ConfigSource.__value__))


@dataclass(frozen=True, slots=True)
class SystemConfig:
    """The parameters that decided how the system answered, as it declared them.

    Flat and scalar, because the whole feature is the **named delta**:
    `temperature 0.3 -> 0.7` is a sentence a reviewer acts on, and a nested
    structure has no such sentence. What a plugin cannot say in one scalar is
    outside the contract, and ADR 0005 §1 keeps what is outside the contract out
    of the record — `additional_request_fields` and `extra_body` above all.

    `withheld` names the keys whose values were removed at a boundary, rather
    than dropping the key. Same distinction as `Artifact.withheld`: *this run
    kept it back* and *this run never had it* are different facts, and only the
    first one may be reported as `unknown` instead of as a change.

    `identities` names **which** instruments were in play, and is the judge
    side's answer to a question the target side cannot ask: a target is bound
    once per run, while a suite may hold several judges. It is recorded even
    when there is one, because "which graded" has to be comparable whatever the
    count — replacing one of two judges is exactly the change ADR 0005 §4
    exists to catch, and a record that fell silent as soon as there were two
    would go blind precisely there.

    `values` then elaborates: **only when there is a single identity** is there
    a single set-up to record. With two instruments in play there is no one
    `max_tokens`, and inventing a merged one would describe a judge nobody
    built.

    An empty one is not a fact by itself: `reported` says whether nothing was
    declared, or nobody recorded what was. Absent stays absent, and absent is
    never a change.
    """

    values: Mapping[str, ConfigValue] = field(default_factory=dict[str, "ConfigValue"])
    withheld: frozenset[str] = frozenset()
    #: `provider/model` per distinct instrument, sorted and distinct. Empty on
    #: the target side, where the set could only ever hold one element and would
    #: repeat what `values` already says.
    identities: tuple[str, ...] = ()
    #: Whether the keys, the string values and the identities are tokens. Not
    #: written in the document: it is the run's `projected`, handed down by the
    #: parser the way `redacted` is handed to a case, and `Run` refuses a
    #: configuration that disagrees with the run it sits in. (ADR 0034 §8)
    projected: bool = False
    #: The keys of this configuration that are **digline's words**, recorded
    #: when the run was: those in `NAMED_CONFIG_KEYS`, in `values` or in
    #: `withheld`. A projection lets them cross in clear and tokenises every
    #: other key. Recorded rather than recomputed, so that a vocabulary changed
    #: later does not reinterpret what this run's keys were. `None` is *not
    #: recorded*: a configuration written before schema 22 or built by hand,
    #: which a projection never reads as digline's. (ADR 0034 §17.2; #323)
    named: frozenset[str] | None = field(default=None, kw_only=True)
    #: Who said it. `None` is *not recorded*: every document before schema 27,
    #: and one built by hand. (ADR 0084 §3.1)
    reported: ConfigSource | None = field(default=None, kw_only=True)
    #: The keys the suite declared of a configuration the application reported,
    #: and that it therefore agreed with. Empty is *unreviewed*. `None` is *not
    #: recorded*, and the only value where `reported` is not `answer`.
    #: (ADR 0084 §4)
    reviewed: tuple[str, ...] | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        self._check_source()
        # Sorted and de-duplicated here rather than by every caller: it is a
        # *set* that happens to be written as a tuple, and two runs listing the
        # same judges in two orders must produce the same document.
        object.__setattr__(self, "identities", tuple(sorted(set(self.identities))))
        if any(not label for label in self.identities):
            raise ValueError("SystemConfig.identities must not hold an empty label")
        if self.named is not None:
            # Read as `object`: a document is written by whoever holds it.
            names = cast(object, self.named)
            if not isinstance(names, frozenset) or not all(
                isinstance(key, str) for key in cast(frozenset[object], names)
            ):
                raise ValueError(
                    "SystemConfig.named must be a set of the configuration's keys"
                )
            absent = sorted(self.named - set(self.values) - self.withheld)
            if absent:
                raise ValueError(
                    f"SystemConfig names {', '.join(absent)} as digline's words "
                    "and holds no such key: the record would classify a key "
                    "the configuration does not have"
                )
        both = sorted(set(self.values) & self.withheld)
        if both:
            raise ValueError(
                f"SystemConfig declares {', '.join(both)} both withheld and "
                "present: the flag would announce a guarantee the value "
                "contradicts"
            )
        # Read as `object`, because the annotation is a promise and this is the
        # check: a document is written by whoever holds it, and `_config_from_dict`
        # comes through here rather than trusting what it parsed.
        declared = cast(Mapping[str, object], self.values)
        for key, value in declared.items():
            # Refused where it is written rather than where it is read: a
            # nested value would reach the report as a delta nobody can read.
            if value is not None and not isinstance(value, str | int | float | bool):
                raise ValueError(
                    f"SystemConfig records {key!r} as a "
                    f"{type(value).__name__}, which is not a scalar: a "
                    "configuration is diffed field by field and rendered by "
                    "value"
                )
        if not self.values:
            return
        # The key check here and the identity check below read keys by their
        # text, and a projected configuration has none: its keys are tokens.
        # Relaxed together and never one alone, because this one fires first,
        # and a projection would meet it on both sides. Not broken rules: rules
        # whose subject is absent. The document the projection was built from
        # had the text, and passed them. (ADR 0034 §8; #263's sweep, checks 1
        # and 2)
        missing = (
            [] if self.projected else sorted(SYSTEM_NAME_FIELDS - set(self.values))
        )
        if missing:
            raise ValueError(
                f"SystemConfig is missing {', '.join(missing)}: a "
                "configuration that cannot say who answered, and as what, "
                "names no system"
            )
        if len(self.identities) > 1:
            raise ValueError(
                f"SystemConfig lists {len(self.identities)} instruments and a "
                "single set-up: with more than one in play there is no one "
                "set-up to record, and a merged one would describe something "
                "nobody built"
            )
        if self.projected:
            return
        # Verified rather than believed, like every other claim in this module:
        # a single identity that contradicted `values` would be two answers to
        # "what graded this" in one object.
        declared_identity = identity_of(
            str(self.values["provider"]), str(self.values["model"])
        )
        if self.identities and self.identities[0] != declared_identity:
            raise ValueError(
                f"SystemConfig names {self.identities[0]!r} and describes "
                f"{declared_identity!r}: one object cannot answer 'what "
                "graded this' twice"
            )

    def _check_source(self) -> None:
        """`reported` and `reviewed`, against each other and what is held."""
        source = cast(object, self.reported)
        if source is not None and source not in CONFIG_SOURCES:
            # Named by the field and never by the value, which a document's
            # holder wrote: `check_type` is refused the same way.
            raise ValueError(
                "SystemConfig.reported is not one of digline's words for who "
                f"reported a configuration: {', '.join(sorted(CONFIG_SOURCES))}"
            )
        if source in ("nothing", "no_instrument") and self.recorded:
            raise ValueError(
                f"SystemConfig says {source!r} reported it and holds a "
                "configuration: somebody did"
            )
        if self.reviewed is None:
            return
        if source != "answer":
            raise ValueError(
                "SystemConfig.reviewed is set on a configuration the "
                "application did not report: only what arrived in an answer is "
                "there to be reviewed"
            )
        keys = cast(object, self.reviewed)
        if not isinstance(keys, tuple) or not all(
            isinstance(key, str) for key in cast(tuple[object, ...], keys)
        ):
            raise ValueError(
                "SystemConfig.reviewed must be a tuple of the configuration's keys"
            )
        # A set written as a tuple, as `identities` is.
        object.__setattr__(self, "reviewed", tuple(sorted(set(self.reviewed))))
        if set(self.reviewed) - set(self.values) - self.withheld:
            raise ValueError(
                "SystemConfig.reviewed names a key the configuration does not "
                "hold: what was not reported agreed with nothing"
            )

    @property
    def recorded(self) -> bool:
        """Whether this side has a configuration at all.

        The question `compare()` asks first: a side that recorded nothing yields
        `unknown` for every field, never a column of fabricated `new`s.
        """
        return bool(self.values or self.withheld or self.identities)

    @property
    def _at_named_endpoint(self) -> bool:
        """Whether this run went to an endpoint the suite named.

        Read from `withheld` as well as `values`, because `base_url` is itself a
        perimeter field: after one redaction it has moved, and a second pass that
        looked only at `values` would conclude *first-party* and let
        `resolved_model` through. `redact()` promises it never widens, and this
        is where that promise is kept. (ADR 0005 §9, amended)
        """
        return "base_url" in self.values or "base_url" in self.withheld

    def perimeter(self) -> frozenset[str]:
        """The fields this configuration keeps back at a boundary.

        **This** configuration: the widening is decided by the `base_url` on
        the object it is called on, and `Run.judge_config` is a `SystemConfig`
        like `Run.target_config`. A judge behind a gateway withholds its
        `resolved_model`; a target that names no endpoint carries it in clear.
        One document routinely holds both. (ADR 0005 §9)
        """
        if not self._at_named_endpoint:
            return PERIMETER_FIELDS
        return PERIMETER_FIELDS | ENDPOINT_PERIMETER_FIELDS

    def redacted(self) -> SystemConfig:
        """The same configuration with the perimeter fields kept back."""
        perimeter = self.perimeter()
        gone = {key for key in self.values if key in perimeter}
        if not gone:
            return self
        return SystemConfig(
            values={k: v for k, v in self.values.items() if k not in gone},
            withheld=self.withheld | gone,
            # A provider and a model are measurements and travel in clear, so
            # the instruments a run used are named in a redacted document too.
            identities=self.identities,
            projected=self.projected,
            # A key moved to `withheld` is the same key, digline's word or not.
            named=self.named,
            reported=self.reported,
            reviewed=self.reviewed,
        )


@dataclass(frozen=True, slots=True)
class Artifact:
    """One file that is the thing under test, as it was when the run happened.

    `sha` is the SHA-256 of the bytes and `text` is the content. **Redaction
    removes both**, leaving only the path and `withheld=True`.

    Dropping the digest is not caution for its own sake. A digest is a
    *verifier*: prompts live in a small, guessable space — the software house
    wrote the template and the customer tuned the numbers — so a few thousand
    candidates hashed against a leaked digest recover the text in milliseconds,
    and with it the end company's business rules. A digest that travelled would
    defeat the withholding it travelled beside. (ADR 0003 §4)

    The two absences are still different facts and a reader is owed both:
    `withheld=True` is *this suite chose not to send it*, while a run with no
    entry at all declared no artifacts (or predates them).

    Keys are plain strings and never `Path`: the core imports no `pathlib`, and
    the layering gate is what keeps that true.
    """

    sha: str = ""
    text: str | None = None
    withheld: bool = False

    def __post_init__(self) -> None:
        # Empty only where there is nothing to put in it: a complete artifact
        # without a digest would be a record of a file nobody can identify.
        if not self.sha and not self.withheld:
            raise ValueError("Artifact.sha must not be empty")
        if self.withheld and self.text is not None:
            raise ValueError(
                "Artifact declares itself withheld but carries its text: the "
                "flag would announce a guarantee nothing provides"
            )


def _pinned_from(
    raw: Mapping[str, Any], artifacts: Mapping[str, Artifact]
) -> tuple[str, ...]:
    """The declared must-not-drift paths, refused if one names nothing recorded.

    **The same refusal the write side makes, on the read side.** `read_pinned`
    catches a typo when the suite loads, and that is where the author is — but it
    only ever runs on the machine that produced the run. A document is read
    somewhere else and by somebody else: `<tenant>/baselines/` is committed and
    git-mergeable, so a pin naming nothing recorded arrives through an ordinary
    conflict resolution, no adversary required.

    Left unchecked it is the exact failure ADR 0029 §4 exists to prevent, reached
    by the other door: `artifact_deltas` iterates the paths the two runs recorded,
    a pin outside that set produces no row at all, and the comparison is green
    because the control silently does not exist. A refusal here costs a reader
    nothing and turns *no such control* into a sentence. (F-2, the 0.19.0
    delta-pass)
    """
    declared = tuple(
        sorted(str(path) for path in cast(Sequence[Any], raw.get("pinned") or ()))
    )
    unknown = [path for path in declared if path not in artifacts]
    if unknown:
        raise ValueError(
            f"run document pins {', '.join(unknown)}, which it records no "
            "artifact for: a pinned path outside the recorded set produces no "
            "comparison at all, so the document declares a control that cannot "
            "fire. Fix the `pinned` list or record the artifact"
        )
    return declared


def artifacts_sha(artifacts: Mapping[str, Artifact]) -> str:
    """One short digest for a whole artifact set.

    What `runs_page` labels a run with, so two runs of one prompt sort together
    at a glance.

    Empty when anything in the set was withheld. A redacted run has no digests
    to build from, and a label computed from their absence would be stable,
    identical across every redacted run, and mean nothing — which is worse than
    no label, because it looks like one.
    """
    if any(item.withheld or not item.sha for item in artifacts.values()):
        return ""
    payload = json.dumps(
        sorted((path, item.sha) for path, item in artifacts.items()),
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


#: The ceiling for one recorded field, in characters, and the rule is
#: **whole or nothing**: a response over it records neither its output nor its
#: input, and says so.
#:
#: Truncation is the option that looks kindest and is worst. A clipped answer
#: re-judged produces a score that looks like every other score — a plausible
#: number measured on evidence the document does not admit is partial.
#: `MAX_FAILURE_CHARS` clips a *reason* because a reason is a sentence for a
#: person and half a sentence still informs them; this is evidence for a re-run,
#: and half of it is not evidence. (ADR 0015 §3)
MAX_RECORDED_CHARS = 65_536


def record_output(output: Output) -> tuple[str, OutputKind]:
    """One answer as the document stores it, and which branch it came from.

    Text stays text — a model's reply is the common case and a reader opening a
    run file should find it readable rather than JSON-escaped. The other two
    branches become canonical JSON, so the same answer always produces the same
    bytes and a run file stays deterministic.

    `kind` is recorded beside it because the text alone cannot say: `"[]"` is a
    structured answer, a conversation with no turns, or a model that literally
    replied with two brackets, and a replay that guessed would grade a different
    thing from the one that was measured.
    """
    kind = output_kind(output)
    if kind is None:  # pragma: no cover - the driver only ever holds an Output
        raise ValueError("record_output was given something that is not an Output")
    if kind == "text":
        return cast(str, output), kind
    return (
        json.dumps(
            canonical(output), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ),
        kind,
    )


def record_trajectory(
    metadata: Mapping[str, object],
) -> tuple[RecordedToolCall, ...] | None:
    """The trajectory a target reported, as the document will hold it.

    Reads `metadata["tool_calls"]`, which is where a target puts what the model
    called — the live record, beside `tools` and never inside it, so that
    `ToolsCalled`'s reader keeps its type (ADR 0018 §6). `()` where the target
    reported nothing, which is the ordinary case and records nothing.

    **Strict about shape, and deliberately.** A malformed entry raises rather
    than being skipped: a silently dropped call would produce a document that
    understates the trajectory, and a run file that disagrees with the assertion
    that judged it is worse than one that refuses to be written. The forgiving
    reader is the *assertion*, which reports *nobody said* as an error a person
    can act on.

    `arguments` is canonicalised here, by `record_output`'s rule, so a mapping
    and the same mapping in another key order produce the same bytes.
    """
    found = metadata.get("tool_calls")
    if found is None:
        # The target said nothing about tools — not that the model called none.
        return None
    if isinstance(found, str) or not isinstance(found, Sequence):
        raise RefusedError(
            f"a target reported its tool calls as a {type(found).__name__}, not "
            "a sequence of calls: there is no trajectory to record"
        )
    calls: list[RecordedToolCall] = []
    for entry in cast("Sequence[object]", found):
        if not isinstance(entry, Mapping):
            raise RefusedError(
                f"a target reported a tool call as a {type(entry).__name__}, "
                "not a mapping with a 'tool' in it"
            )
        item = cast("Mapping[str, object]", entry)
        # Defaulting to `success` is a plain-function target's contract from the
        # day the trajectory arrived, and changing it would reinterpret every
        # trajectory one has reported. A writer that does not know says
        # `not_reported`, the way every provider plugin does. (ADR 0018 §1,
        # amended 2026-09-15)
        raw_status = item.get("status", "success")
        raw_absence = item.get("result_absence")
        calls.append(
            RecordedToolCall(
                tool=_reported_tool(item),
                arguments=_recorded_arguments(item.get("arguments")),
                result=None if item.get("result") is None else str(item["result"]),
                status=cast(ToolStatus, str(raw_status)),
                result_absence=(
                    None
                    if raw_absence is None
                    else cast(ResultAbsence, str(raw_absence))
                ),
            )
        )
    return tuple(calls)


def record_finish(metadata: Mapping[str, object]) -> str | None:
    """Why the reply ended, as the document will hold it, or `None`.

    Reads `metadata["finish"]`, which `ToolsCalled` reads live (ADR 0057). A
    string is kept as written; anything else is *not recorded*, because no
    other value can equal the `"tool_use"` that assertion compares against, so
    leaving it out changes no verdict a replay can give. Not strict about shape
    the way `record_trajectory` is: a refusal here would stop a run that
    recorded fine before schema 23, over a key it never wrote.
    """
    found = metadata.get("finish")
    return found if isinstance(found, str) else None


def record_tools(metadata: Mapping[str, object]) -> tuple[str | None, ...] | None:
    """The names `ToolsCalled` reads live, as the document will hold them, or
    `None`.

    Reads `metadata["tools"]` (ADR 0057). Kept when it is a list of names, each
    a string or `None` — an empty string included, so the replay errors it as
    the live run did. Anything else is *not recorded*: a malformed list is one
    `ToolsCalled` errors live, and refusing it here would stop a run that
    recorded fine before schema 23. Where it is not recorded, the replay derives
    the names from `tool_calls`, as before.
    """
    found = metadata.get("tools")
    if not isinstance(found, list | tuple):
        return None
    names = cast("Sequence[object]", found)
    if not all(name is None or isinstance(name, str) for name in names):
        return None
    return tuple(cast("Sequence[str | None]", names))


def _reported_tool(item: Mapping[str, object]) -> str | None:
    """The tool a target named, or `None` where it said it named none.

    `"tool": None` is the absence, and it is a statement: the reporter handed
    over a call and did not name the tool. A mapping with no `tool` key at all
    is not that statement but a malformed entry, and raises by this function's
    caller's rule — strict about shape. `str()` is no longer applied: it is what
    turned `None` into a tool named `"None"`. (ADR 0018 §1, amended 2026-09-17)
    """
    if "tool" not in item:
        raise RefusedError(
            "a target reported a tool call with no 'tool' in it: a call whose "
            'tool nobody named says so with "tool": None'
        )
    tool = item["tool"]
    if tool is None or isinstance(tool, str):
        return tool
    raise RefusedError(
        f"a target reported a tool call whose 'tool' is {type(tool).__name__}, "
        "not a name"
    )


def _recorded_arguments(value: object) -> str | None:
    """Canonical JSON for a mapping, the text itself for a string, `None` for
    nothing — which is *the target reported a call without them* and is not the
    same fact as an empty object."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(
        canonical(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def trajectory_chars(calls: Sequence[RecordedToolCall]) -> int:
    """How much text a trajectory would add to the record.

    Counted against `MAX_RECORDED_CHARS` with `output` and `input`, because the
    three are what a re-judge needs together: keeping the answer and dropping
    the calls that produced it would store evidence the document does not admit
    is partial. (ADR 0018 §1)
    """
    return sum(
        len(call.tool or "") + len(call.arguments or "") + len(call.result or "")
        for call in calls
    )


def restore_output(text: str, kind: OutputKind) -> Output:
    """`record_output` read backwards, for a replay.

    The inverse has to exist here rather than in the driver: what a document
    means is this module's business, and a second reader of these bytes would be
    a second answer to what they say.
    """
    if kind == "text":
        return text
    raw = json.loads(text)
    if kind == "structured":
        return cast(Mapping[str, object], raw)
    return tuple(
        Message(role=str(turn["role"]), content=str(turn["content"]))
        for turn in cast(Sequence[Mapping[str, Any]], raw)
    )


@dataclass(frozen=True, slots=True)
class RecordedToolCall:
    """One tool call the target reported, as the document holds it.

    Recorded only inside `RecordedResponse`, which is what gives it every
    boundary sentence it needs without inventing one: `redact()` drops the whole
    response, `digline.wire` does not know its name, and `promote_baseline`
    strips it. A tool argument is the end company's data by construction — a
    `lookup` carries the identifier it looked up — so nothing here travels and
    no `Disclosure` releases it. (ADR 0018 §2)

    `arguments` is canonical JSON, by the rule `record_output` already follows,
    so the same call always produces the same bytes and a run file stays
    diffable. `None` is *the target reported a call without them*, which is a
    different fact from an empty object and is not written as one.

    `result` and `status` are recorded because a tool that ran and **failed** is
    invisible to a names-only trajectory: the model called the right tool, the
    call raised, and the agent answered from nothing. `status` is also the one
    field here a fake cannot forge into vacuity — a tool that raises reports
    `error` whether or not the model is real. (ADR 0018 §1)

    **What a provider does not report is named, never defaulted.** A provider
    plugin sees the model *ask* for a client-side tool and nothing after, so its
    calls carry `status="not_reported"` and `result_absence="not_reported"`; a
    server tool that succeeded carries `result_absence="not_recorded"`, because
    its payload is bulk. An assertion may assert on the tool and its arguments,
    and errors — never fails — on a status or a result nobody reported. (ADR
    0018 §1, amended 2026-09-15)

    **`tool` is `None` where the reporter did not name the tool** — a provider
    whose reply carried a call without a name, or a target that said
    `"tool": None`. The document omits `tool` and writes
    `"tool_absence": "not_reported"` instead, never `null`: `null` is what an
    older reader turns into a tool named `"None"`. (ADR 0018 §1, amended
    2026-09-17)
    """

    #: The name, as reported. `None` is *the reporter did not name it*; `""` is
    #: refused, because a writer that does not know says `None`.
    tool: str | None
    arguments: str | None = None
    result: str | None = None
    status: ToolStatus = "success"
    #: Why `result` is empty, where the writer knows. `None` keeps its 0.12
    #: meaning: the target reported no result and said nothing about why.
    result_absence: ResultAbsence | None = None

    def __post_init__(self) -> None:
        if self.tool == "":
            raise ValueError(
                "RecordedToolCall.tool must not be empty: a call to nothing is "
                "not a call, and a call nobody named is recorded as None"
            )
        # The exact sentence 0.12.x raises for a value it does not know, kept
        # so that the refusal an old reader gives a newer document and the one
        # this reader gives a corrupt document read alike.
        if self.status not in ("success", "error", "not_reported"):
            raise ValueError(
                f"RecordedToolCall.status must be 'success', 'error' or "
                f"'not_reported', got {self.status!r}"
            )
        if self.result_absence not in (None, "not_reported", "not_recorded"):
            raise ValueError(
                "RecordedToolCall.result_absence must be 'not_reported' or "
                f"'not_recorded', got {self.result_absence!r}"
            )
        if self.result_absence is not None and self.result is not None:
            raise ValueError(
                f"RecordedToolCall declares its result {self.result_absence} "
                "and carries one: a reader cannot be told both"
            )


#: Who acted in a step. `engine`, declared by hand, is a later release's
#: (ADR 0058 §9); 1.1 produces these two.
type Actor = Literal["model", "tool"]
_ACTORS: frozenset[str] = frozenset({"model", "tool"})


@dataclass(frozen=True, slots=True)
class RecordedStep:
    """One step of a trajectory. (ADR 0058 §7, §9; ADR 0060 §1, §5)

    `index` is the step's place in the trajectory, from 0, for the order the
    checks on steps read. A `model` step is one call to a model and carries the
    `finish` its reply reported, `None` where none was reported; a `tool` step
    is one tool call the model asked for, carries it as `call`, and never a
    finish, because a tool does not end a reply.

    **Here, beside `RecordedToolCall`, since schema 23**, because the run
    document holds steps on a recorded response (ADR 0060 §5); a recording
    holds them too. A tool step's call is written by this module's serializer
    of a tool call, inline in the step, so a call has one written form
    wherever it is kept.

    `finish` is the text the target gave, not checked against `Finish`'s
    words: a finish nobody normalised is carried as given (ADR 0058 §12).
    """

    index: int
    actor: Actor
    finish: str | None = None
    call: RecordedToolCall | None = None

    def __post_init__(self) -> None:
        # `bool` is an `int` in Python, and `True` is not a place in a list.
        if type(self.index) is not int or self.index < 0:
            raise RefusedError("RecordedStep.index must be an integer from 0")
        if self.actor not in _ACTORS:
            raise RefusedError(
                f"RecordedStep.actor must be 'model' or 'tool', got "
                f"{str(self.actor)[:40]!r}"
            )
        if self.actor == "model" and self.call is not None:
            raise RefusedError(
                "a model step carries no tool call: the call the model asked "
                "for is the tool step after it"
            )
        if self.actor == "tool":
            if self.call is None:
                raise RefusedError("a tool step carries its call")
            if self.finish is not None:
                raise RefusedError(
                    "a tool step carries no finish: a tool does not end a reply "
                    "(ADR 0058 §7)"
                )
        if self.finish == "":
            raise RefusedError(
                "RecordedStep.finish must be a non-empty string, or None where "
                "none was reported"
            )


def steps_of(
    calls: Iterable[tuple[str | None, Sequence[RecordedToolCall] | None]],
) -> tuple[RecordedStep, ...]:
    """The steps of a trajectory, from its calls to a model, in order.
    (ADR 0060 §1)

    Each call is the `finish` its reply reported and the tool calls it asked
    for. It becomes one `model` step with that finish, then one `tool` step
    per tool call, indexed from 0 across the whole trajectory. A call whose
    tool calls are `None`, nobody said, is its model step alone.

    The one place steps are made: a reply's metadata, a run's collection and
    the close of an episode all come here, so the three cannot order a
    trajectory three ways.
    """
    steps: list[RecordedStep] = []
    for finish, called in calls:
        steps.append(RecordedStep(index=len(steps), actor="model", finish=finish))
        for call in called or ():
            steps.append(RecordedStep(index=len(steps), actor="tool", call=call))
    return tuple(steps)


def steps_as_reported(
    calls: Sequence[tuple[str | None, Sequence[Mapping[str, object]] | None]],
) -> list[dict[str, object]] | None:
    """The steps as `metadata["response"]["steps"]` holds them, or `None`.
    (ADR 0060 §1, §2)

    Each call is its `finish` and its tool calls in the form
    `metadata["response"]["tool_calls"]` already uses. `steps_of` decides the
    order and the indices; each tool step then carries its call in that live
    form, inline beside `index` and `actor`, so a reader finds the same call
    the same way in both keys.

    `None` where any call's tool calls are `None`: steps that left a call's
    tools out would say it called none, so a check that counts tool steps
    would pass on what nobody reported. The calls are read by
    `record_trajectory`, the run document's own reader, and a malformed one is
    refused there rather than skipped.
    """
    recorded: list[tuple[str | None, Sequence[RecordedToolCall]]] = []
    live: list[Mapping[str, object]] = []
    for finish, called in calls:
        if called is None:
            return None
        recorded.append((finish, record_trajectory({"tool_calls": called}) or ()))
        live.extend(called)
    reported: list[dict[str, object]] = []
    at = iter(live)
    for step in steps_of(recorded):
        entry: dict[str, object] = {"index": step.index, "actor": step.actor}
        if step.actor == "tool":
            entry.update(next(at))
        elif step.finish is not None:
            entry["finish"] = step.finish
        reported.append(entry)
    return reported


def record_timings(metadata: Mapping[str, object]) -> dict[str, float] | None:
    """The named timings a target reported, or `None` where it reported none.
    (ADR 0077 §1)

    Reads `metadata["timings"]`, a mapping from a name to milliseconds. `None`
    is *not reported*, never `{}`. **Strict about shape, as `record_steps` is**,
    and for its reason: a value silently dropped would summarise a run on
    fewer answers than the checks were given, so a name that is not a
    non-empty string, or a value that is not a finite, non-negative number, is
    refused naming the key.
    """
    found = metadata.get("timings")
    if found is None:
        return None
    if not isinstance(found, Mapping):
        raise RefusedError(
            f"a target reported its timings as a {type(found).__name__}, not a "
            "mapping from a name to milliseconds: the key 'timings' is "
            "reserved for that"
        )
    timings: dict[str, float] = {}
    for name, value in cast("Mapping[object, object]", found).items():
        if not isinstance(name, str) or not name:
            raise RefusedError(
                "a target reported a timing whose name is not a non-empty "
                "string, under the key 'timings'"
            )
        if (
            isinstance(value, bool)
            or not isinstance(value, int | float)
            or not math.isfinite(value)
            or value < 0
        ):
            raise RefusedError(
                Written.said(
                    "a target reported the timing ",
                    NameRef("timing", name),
                    " under the key 'timings' as something that is not a "
                    "finite, non-negative number of milliseconds",
                )
            )
        timings[name] = float(value)
    return timings


#: A digest as digline writes one: the first 16 hexadecimal characters of a
#: SHA-256.
_DIGEST = re.compile(r"[0-9a-f]{16}")


@dataclass(frozen=True, slots=True)
class ProposalMeasured:
    """That the checks a partial measurement asked were a proposal's, and not
    the suite's. (ADR 0081 §10)

    `digest` is the file's, `suite.proposed.toml` as it stood when the run was
    planned, and `checks` the `params_digest` of each check measured, in the
    file's order: what ties the run to the numbers a person was trying. The
    numbers themselves are where every check's are, the threshold and the
    tolerance on each verdict. Digests alone, so nothing of the file crosses.
    """

    digest: str
    checks: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.checks:
            raise ValueError("ProposalMeasured.checks must name at least one check")
        for value in (self.digest, *self.checks):
            if not _DIGEST.fullmatch(value):
                raise ValueError(
                    "ProposalMeasured holds something that is not a digest of "
                    "16 hexadecimal characters"
                )


@dataclass(frozen=True, slots=True)
class Partial:
    """What a partial measurement chose at launch: the cases, the samples, and
    the suite it was taken from. (ADR 0076 §2)

    A run that carries one is **not a run of the suite**, and every reader
    that takes a run for one refuses it or steps over it by this mark:
    `promote` and `compare` refuse it, `--run latest`, `where` and the
    estimate step over it. `cases` are the selected ids in the suite's order;
    `samples` is this measurement's count, which its own `config_hash` is
    computed at; `suite_samples` is the suite's, so a reader says *10 samples
    where the suite asks 3* without the suite; `suite_config_hash` is the
    suite's as declared at launch, which ties the measurement to the state of
    the suite it was taken from. No free text: a reason would be payload.
    `proposal` is there only where the checks asked were a proposal's, with the
    suite's cases, target and judge. Absent, they were the suite's.
    (ADR 0081 §10)
    """

    cases: tuple[str, ...]
    samples: int
    suite_samples: int
    suite_config_hash: str
    proposal: ProposalMeasured | None = None

    def __post_init__(self) -> None:
        if not self.cases:
            raise ValueError("Partial.cases must name at least one case")
        if len(set(self.cases)) != len(self.cases):
            raise ValueError("Partial.cases names a case twice")
        if self.samples < 1 or self.suite_samples < 1:
            raise ValueError("Partial.samples and suite_samples are at least 1")
        if not self.suite_config_hash:
            raise ValueError("Partial.suite_config_hash must not be empty")


def partial_to_dict(partial: Partial) -> dict[str, object]:
    return {
        "cases": list(partial.cases),
        "samples": partial.samples,
        "suite_samples": partial.suite_samples,
        "suite_config_hash": partial.suite_config_hash,
        # Absent where the checks were the suite's, which is true of every
        # document written before the key. (ADR 0081 §10, ADR 0085 §5)
        **(
            {}
            if partial.proposal is None
            else {
                "proposal": {
                    "digest": partial.proposal.digest,
                    "checks": list(partial.proposal.checks),
                }
            }
        ),
    }


def _proposal_from_dict(raw: object, where: str) -> ProposalMeasured:
    """`partial.proposal`, refused and never coerced: a reader that dropped what
    it could not read would take a proposal's checks for the suite's."""
    at = f"{where}: 'partial.proposal'"
    if not isinstance(raw, Mapping):
        raise DocumentRefusedError(f"{at} is a JSON {_json_type(raw)}, not an object")
    held = cast("Mapping[str, object]", raw)
    digest, checks = held.get("digest"), held.get("checks")
    if (
        not isinstance(digest, str)
        or not isinstance(checks, list)
        or not all(isinstance(c, str) for c in cast("list[object]", checks))
    ):
        raise DocumentRefusedError(f"{at} is not a digest and a list of digests")
    try:
        return ProposalMeasured(digest=digest, checks=tuple(cast("list[str]", checks)))
    except ValueError as exc:
        raise DocumentRefusedError(Written.of(exc, f"{at}: ", named=False)) from exc


def partial_from_dict(raw: object, where: str) -> Partial:
    """A `partial` held to the types `partial_to_dict` writes: refused, never
    coerced. A null is refused, as every absent-as-*not partial* key is."""
    if not isinstance(raw, Mapping):
        raise DocumentRefusedError(
            f"{where}: 'partial' is a JSON {_json_type(raw)}, not an object"
        )
    held = cast("Mapping[str, Any]", raw)
    cases = held.get("cases")
    if not isinstance(cases, list) or not all(
        isinstance(case, str) for case in cast("list[object]", cases)
    ):
        raise DocumentRefusedError(f"{where}: 'partial.cases' is not a list of ids")
    digest = held.get("suite_config_hash")
    if not isinstance(digest, str):
        raise DocumentRefusedError(
            f"{where}: 'partial.suite_config_hash' is not a string"
        )
    return Partial(
        cases=tuple(cast("list[str]", cases)),
        samples=declared_integer(held, "samples", f"{where} 'partial'"),
        suite_samples=declared_integer(held, "suite_samples", f"{where} 'partial'"),
        suite_config_hash=digest,
        proposal=(
            _proposal_from_dict(held["proposal"], where) if "proposal" in held else None
        ),
    )


@dataclass(frozen=True, slots=True)
class TimingSummary:
    """One declared timing over a run: how many answers reported it, and the
    median and the worst of them, in milliseconds. (ADR 0077 §3)

    Not payload: numbers, under a name the suite's code declares. So a run
    keeps it through `redact()` and a reference through `promote`, as the bill
    is kept. `samples` is at least one: a name no answer reported is not on
    the run at all.
    """

    samples: int
    median_ms: float
    max_ms: float

    def __post_init__(self) -> None:
        if self.samples < 1:
            raise ValueError(
                "TimingSummary.samples must be at least 1: a timing no answer "
                "reported is not summarised"
            )
        for value in (self.median_ms, self.max_ms):
            if not math.isfinite(value) or value < 0:
                raise ValueError(
                    "TimingSummary holds a median or a maximum that is not a "
                    "finite, non-negative number of milliseconds"
                )
        if self.median_ms > self.max_ms:
            raise ValueError(
                "TimingSummary.median_ms is above its max_ms: a median is "
                "never above the worst"
            )


@dataclass(frozen=True, slots=True)
class JudgeTime:
    """The judges' time on one case: how many of their calls were timed, and the
    median and the worst of them, in milliseconds. (ADR 0088 §2)

    Not payload: numbers, recorded whatever the suite records. `samples` zero is
    a zero declared, a case that called no judge, and it has no median and no
    worst. A case whose judges' time nobody recorded has no `JudgeTime` at all.
    """

    samples: int
    median_ms: float | None = None
    max_ms: float | None = None

    def __post_init__(self) -> None:
        if self.samples < 0:
            raise ValueError("JudgeTime.samples must not be negative")
        if self.samples == 0:
            if self.median_ms is not None or self.max_ms is not None:
                raise ValueError("JudgeTime of no call has no median and no worst")
            return
        if self.median_ms is None or self.max_ms is None:
            raise ValueError("JudgeTime of a call has a median and a worst")
        # The three rules a timing's summary already has, asked of it.
        TimingSummary(self.samples, self.median_ms, self.max_ms)


@dataclass(frozen=True, slots=True)
class Duration:
    """How long a run took, by phase, in milliseconds. (ADR 0088 §2)

    `wall_ms` is summed over the legs that recorded one, `legs_timed` of them;
    how many legs there were is `Run.resumed_at`'s length plus one. `target_ms`
    is the target's calls, each timed around the call, and `judges_ms` the
    judges' calls, `None` where a judge of the run kept no time: each is summed
    over the record the run holds of each case, so the calls of a case that was
    retried on resume are in neither. No third phase is derived. `left_out`
    counts the times that were not a finite, non-negative number.
    """

    wall_ms: float
    target_ms: float
    judges_ms: float | None
    legs_timed: int = 1
    left_out: int = 0

    def __post_init__(self) -> None:
        for value in (self.wall_ms, self.target_ms, self.judges_ms):
            if value is not None and not is_time(value):
                raise ValueError(
                    "Duration holds a time that is not a finite, non-negative "
                    "number of milliseconds"
                )
        if self.legs_timed < 1:
            raise ValueError("Duration.legs_timed must be at least 1")
        if self.left_out < 0:
            raise ValueError("Duration.left_out must not be negative")


def is_time(value: float) -> bool:
    """Whether a number of milliseconds is a time: a clock can step back, and a
    division can give NaN. (ADR 0088 §3)"""
    return math.isfinite(value) and value >= 0


def judge_time(calls: Sequence[float | None] | None) -> JudgeTime | None:
    """The summary of one case's judge calls, `None` in the list for a call whose
    time was not one. `None` back where the time was not recorded, or where every
    call's was left out. (ADR 0088 §3)"""
    if calls is None:
        return None
    if not calls:
        return JudgeTime(0)
    found = summarise_timings(
        ({"judge": ms} for ms in calls if ms is not None), ("judge",)
    ).get("judge")
    if found is None:
        return None
    return JudgeTime(found.samples, found.median_ms, found.max_ms)


def summarise_timings(
    reported: Iterable[Mapping[str, float]], names: Sequence[str]
) -> dict[str, TimingSummary]:
    """The summary of each declared name, over every answer that reported it.

    A name no answer reported is left out, and a name the suite does not
    declare is never read: only a name the code declares crosses. (ADR 0077
    §2, §3)
    """
    seen: dict[str, list[float]] = {name: [] for name in names}
    for timings in reported:
        for name, value in timings.items():
            if name in seen:
                seen[name].append(value)
    summary: dict[str, TimingSummary] = {}
    for name in names:
        values = sorted(seen[name])
        if not values:
            continue
        middle = len(values) // 2
        median = (
            values[middle]
            if len(values) % 2
            else (values[middle - 1] + values[middle]) / 2
        )
        summary[name] = TimingSummary(
            samples=len(values), median_ms=_num(median), max_ms=_num(values[-1])
        )
    return summary


def case_latency(case: CaseResult) -> TimingSummary | None:
    """The target's time for one case: the median and the worst of the
    `latency_ms` its recorded answers carry, or `None` where it carries none.

    Read from the answers and from nothing else, so it exists exactly where
    they do: under `record_responses`, in a complete run. A reference and a
    redacted document carry no answers, and their cases read `None`, which is
    *not recorded* and never a time of zero. The judge's time is not in it:
    no answer records it.

    **A time that is not a finite, non-negative number is not recorded
    either**: a target's clock can step back, a division can give NaN, and
    a run written by 1.8.0 can hold a negative time, which that release read.
    Such a time is left out, so `samples` counts the times read, below the
    answers where one was left out; a case whose every time was left out reads
    `None`. Never an error: the run it is read from may have been paid for.
    """
    return summarise_timings(
        (
            {"target": response.latency_ms}
            for response in case.responses
            if response.latency_ms is not None
            and math.isfinite(response.latency_ms)
            and response.latency_ms >= 0
        ),
        ("target",),
    ).get("target")


def record_steps(metadata: Mapping[str, object]) -> tuple[RecordedStep, ...] | None:
    """The steps a target reported, as the document will hold them, or `None`.
    (ADR 0060 §5)

    Reads `metadata["steps"]`, the form `steps_as_reported` writes. `None`
    where the target reported none, which is *not recorded* and never `()`:
    an empty list would say the target took no step.

    **Strict about shape, as `record_trajectory` is**, and for its reason: a
    step silently dropped would write a document that understates the
    trajectory, and a run file that disagrees with the checks that judged it
    is worse than one that refuses to be written. Each step is indexed in
    order from 0; a `model` step carries at most its `finish`; a `tool` step
    carries one call, read by `record_trajectory`.
    """
    found = metadata.get("steps")
    if found is None:
        return None
    if isinstance(found, str) or not isinstance(found, Sequence):
        raise RefusedError(
            f"a target reported its steps as a {type(found).__name__}, not a "
            "sequence of steps: there is no trajectory to record"
        )
    steps: list[RecordedStep] = []
    for at, raw in enumerate(cast("Sequence[object]", found)):
        if not isinstance(raw, Mapping):
            raise RefusedError(
                f"a target reported step {at} as a {type(raw).__name__}, not a "
                "mapping with an 'index' and an 'actor'"
            )
        entry = dict(cast("Mapping[str, object]", raw))
        index = entry.pop("index", None)
        actor = entry.pop("actor", None)
        if type(index) is not int or index != at:
            raise RefusedError(
                f"a target reported step {at} with the index {index!r}: steps "
                "are indexed from 0, in the order they were taken"
            )
        if actor == "model":
            finish = entry.pop("finish", None)
            if entry or (finish is not None and not isinstance(finish, str)):
                raise RefusedError(
                    f"a target reported model step {at} with keys a model step "
                    "does not carry: only its 'finish', a string"
                )
            steps.append(RecordedStep(index=at, actor="model", finish=finish))
        elif actor == "tool":
            # One entry in, one call out: `record_trajectory` returns `None`
            # only for an absent key, which this one is not.
            call = cast(
                "tuple[RecordedToolCall, ...]",
                record_trajectory({"tool_calls": [entry]}),
            )[0]
            steps.append(RecordedStep(index=at, actor="tool", call=call))
        else:
            raise RefusedError(
                f"a target reported step {at} with the actor "
                f"{str(actor)[:40]!r}: a step's actor is 'model' or 'tool'"
            )
    return tuple(steps)


def step_calls(steps: Sequence[RecordedStep]) -> tuple[RecordedToolCall, ...]:
    """The tool calls a trajectory's steps carry, in order."""
    return tuple(step.call for step in steps if step.call is not None)


@dataclass(frozen=True, slots=True)
class RecordedResponse:
    """One answer the target gave, kept where it was born.

    Recorded only where the suite asked for it — `Suite.record_responses` — and
    **never crossing a boundary**: `redact()` drops it and `digline.wire` does
    not know its name. The target's output is the end company's data by
    construction, and `Verdict.reason` is already redacted *because the judge
    quotes it*. Releasing the thing quoted from while withholding the quote
    would not be a boundary. (ADR 0015 §4)

    `input` is the rendered prompt and is not an extra: the prompt is built
    inside the target, so a stored answer with no stored question cannot be
    re-judged by any assertion that reads the input — which is most of the ones
    that call a model.

    `cost_usd` and `latency_ms` ride along for a reason that is easy to discover
    too late: a suite holding a `CostBudget` re-judged without them does not fail
    that check, it **errors** it, turning a declared gate into a row nobody
    gated on.

    Two absences, and they are different facts a reader is owed:
    `withheld` is redaction, `oversize` is the recorder refusing a field over
    `MAX_RECORDED_CHARS`.
    """

    output: str | None = None
    kind: OutputKind | None = None
    input: str | None = None
    cost_usd: float | None = None
    latency_ms: float | None = None
    #: What the model called on the way to this answer, in the order it called
    #: it.
    #:
    #: **`None` and `()` are different facts**, on the rule `Completion.tools`
    #: already follows: `()` is a target saying *the model called nothing*, which
    #: `ToolsCalled` scores; `None` is a target that said nothing about tools at
    #: all, which it errors. ADR 0018 §1 kept only the tuple, on the ground that
    #: the distinction lived on the live record — and the replay is exactly the
    #: reader that needs it, so an honest zero-call run could be measured and
    #: then not re-judged. Corrected in 0.12.1; see that ADR's dated note.
    tool_calls: tuple[RecordedToolCall, ...] | None = None
    #: What this one call consumed, where the target reported it.
    #:
    #: `None` is a target that reported no counts — `HttpTarget` prices from a
    #: JSON path and has none, and a plain-function target has whatever its
    #: author built. It is never a zero: a call that consumed nothing is not a
    #: call that was made.
    #:
    #: **Payload, unlike the run's totals.** A per-call count is a fact about
    #: one of the end company's requests, so it rides the recorded answer it
    #: belongs to: `redact()` drops it with the response, `promote_baseline`
    #: strips it through `without_responses`, and `digline.wire` never learns
    #: its name. It is recorded under the switch that already governs the
    #: answer — `Suite.record_responses` — and gains none of its own, because a
    #: second flag is a second thing to forget. (ADR 0025 §1, §8)
    usage: Usage | None = None
    withheld: bool = False
    oversize: bool = False
    #: Why the reply ended, as the target reported it: `"tool_use"`, `"stop"`
    #: and the rest of `Finish`, or whatever text a function target wrote.
    #: `ToolsCalled` reads it live, to error a reply that ended on a tool call
    #: and named none, so the replay hands it back. `None` is *not recorded*:
    #: a target that reported no finish, or a document before schema 23.
    #: Recorded under `record_responses`, beside `tool_calls`, on `usage`'s
    #: model: no switch of its own. Last in the field order, so a positional
    #: construction of this public class keeps meaning what it meant. (ADR 0057)
    finish: str | None = None
    #: The names `ToolsCalled` reads live, as the target reported them under
    #: `tools`, `None` where it named none. Recorded, not rebuilt from
    #: `tool_calls`, because a target may report the two apart, or `tools`
    #: alone. `None` is *not recorded*, and the replay then derives the names
    #: from `tool_calls`, as every replay did before schema 23. (ADR 0057)
    tools: tuple[str | None, ...] | None = None
    #: The trajectory as steps, as the target reported them under `steps`:
    #: one `model` step per call to a model, then a `tool` step per tool call
    #: it asked for. The checks on steps read them live, so the replay hands
    #: them back. `None` is *not recorded*, never `()`, which would say the
    #: target took no step: a target that reported none, or a document before
    #: schema 23. Recorded under `record_responses`, on `usage`'s model, whole
    #: or nothing with the text. Last in the field order. (ADR 0060 §5)
    steps: tuple[RecordedStep, ...] | None = None
    #: The named timings the target reported for this answer, every name it
    #: reported, declared or not. Payload, as the answer is: a name chosen at
    #: run time can be built out of the answer, so it is recorded under
    #: `record_responses`, whole or nothing with the text, and dropped by
    #: `redact()` and by promotion. `None` is *not recorded*: a target that
    #: reported none, or a document before schema 26. Last in the field order.
    #: (ADR 0077 §3)
    timings: Mapping[str, float] | None = None

    def __post_init__(self) -> None:
        if self.withheld and self.oversize:
            raise ValueError(
                "RecordedResponse declares itself both withheld and oversize: "
                "they are two different absences and a reader cannot be told "
                "both"
            )
        if self.withheld and (
            self.tool_calls is not None
            or self.tools is not None
            or self.finish is not None
            or self.steps is not None
            or self.timings is not None
            or any(
                value is not None
                for value in (
                    self.output,
                    self.kind,
                    self.input,
                    self.cost_usd,
                    self.latency_ms,
                    # A withheld answer keeps back what it consumed too: the
                    # counts are a measure of the text that was withheld, and
                    # releasing them beside a withheld marker would be the
                    # boundary leaking through the field that says it holds.
                    self.usage,
                )
            )
        ):
            raise ValueError(
                "RecordedResponse declares itself withheld but still carries "
                "what redaction removes: the flag would announce a guarantee "
                "nothing provides"
            )
        if self.oversize and (
            self.output is not None
            or self.input is not None
            or self.tool_calls is not None
            # The trajectory is kept whole or not at all, and these are half of
            # what a trajectory assertion reads. (ADR 0057)
            or self.tools is not None
            or self.finish is not None
            or self.steps is not None
            # Names, which may carry the answer, so whole or nothing with it.
            # (ADR 0077 §3)
            or self.timings is not None
        ):
            raise ValueError(
                "RecordedResponse declares itself oversize but carries text: "
                "over the ceiling the rule is whole or nothing, and a kept half "
                "is the truncation that rule exists to refuse"
            )
        if self.withheld or self.oversize:
            return
        if self.output is None:
            raise ValueError(
                "RecordedResponse carries no output and does not say why: a "
                "record of an answer nobody can read is not a record"
            )
        if self.kind is None:
            raise ValueError(
                "RecordedResponse carries an output without its kind: the text "
                "alone cannot say which branch of Output it came from, and a "
                "replay that guessed would judge a different thing"
            )

    @property
    def replayable(self) -> bool:
        """Whether this answer can be handed to the assertions again.

        Derived, so nothing can claim it: a withheld or oversize response has no
        text, and a replay built on one would be a weaker measurement wearing
        the declared suite's name.
        """
        return self.output is not None and self.kind is not None

    @property
    def replayable_trajectory(self) -> bool:
        """Whether a trajectory assertion can be handed this answer again.

        `()` qualifies and `None` does not, which is the whole of the fix: a
        recorded *zero-call* answer is a measurement and replays as one, while
        an answer from a target that never reported has nothing to replay and is
        refused before `Replay` speaks. Without the refusal the rebuilt metadata
        would have to invent `tools: []` — claiming the model called nothing
        about a target that never said so, which is the vacuous green this
        product refuses. (0.12.1)

        This is what `ToolCalledWith` needs, because only `tool_calls` carries
        the arguments. `ToolsCalled` needs less: see `replayable_tools`.
        """
        return self.tool_calls is not None

    @property
    def replayable_tools(self) -> bool:
        """Whether `ToolsCalled` can be handed this answer again: the names it
        reads were recorded, or can be derived from the recorded calls.

        Narrower than nothing and wider than `replayable_trajectory`: a target
        that reported `tools` and no `tool_calls` can be re-judged on its names
        from schema 23, where before it was refused. (ADR 0057)
        """
        return self.tools is not None or self.tool_calls is not None

    @property
    def replayable_steps(self) -> bool:
        """Whether a check that counts steps can be handed this answer again:
        the steps were recorded. Nothing else gives them back, since counting
        turns from tool calls would read three calls of one turn as three.
        (ADR 0060 §4, §5)"""
        return self.steps is not None


@dataclass(frozen=True, slots=True)
class CaseResult:
    """The verdicts produced for a single test case, or the reason there are
    none.

    `suspended` carries the stated reason a case was not evaluated. It is
    recorded rather than left implicit so that suspension travels through the
    store and reaches the report: a suite whose coverage silently shrank is
    indistinguishable from one that never covered the case, and the reader in
    world 3 has no code with which to tell them apart.

    The reason is **payload**. A developer will write things like "fails on the
    Rossi account", so it is redacted exactly like a verdict's reason.
    """

    case_id: str
    verdicts: Sequence[Verdict] = ()
    suspended: str | None = None
    #: What the target answered, one entry per sample, in the order produced.
    #: Empty unless the suite asked for them, and **never** on a boundary: this
    #: is the payload in its most literal form. (ADR 0015 §1)
    responses: Sequence[RecordedResponse] = ()
    #: This case watched the model rather than measuring it. Recorded here and
    #: not only on the `Case`, because every reader downstream — the aggregates,
    #: the comparison, the report — meets the *run* and not the suite, and a
    #: case whose exclusion could only be learnt from the suite would be a case
    #: excluded invisibly. (ADR 0016 §1)
    canary: bool = False
    #: This case calibrated the judge rather than measuring the system: the
    #: check it names was graded on an answer the author wrote, and its score
    #: has to land inside the band. The answer itself is never here — it is
    #: payload and it is already in the committed cases file. (ADR 0024 §4)
    calibration: CalibrationBand | None = None
    #: This case was an answer the application gave and a person's yes or no
    #: about it: the check it names was graded on that answer, and its verdict
    #: has to be the person's. The answer is never here, for the calibration
    #: case's reason. Absent on every other case. (ADR 0059 §1, schema 23)
    reviewed: Reviewed | None = None
    #: Of what kind the error was, where the target or the mapper errored this
    #: case: `raised`, or `shape` for a target that returned something that is
    #: not a `Response`. `None` on every other case, and on a document written
    #: before schema 21, which did not record it. Where it failed is the
    #: journal's `cause`; this is the document's, and it is digline's own word,
    #: so it crosses every boundary the case does, a projection included.
    #: `shape` is the target's alone (`ErrorKind`). (#425)
    error_kind: ErrorKind | None = None
    #: The case's mark, `positive` or `negative`, copied from the suite's case
    #: by the driver, and `None` for a case with none and on every document
    #: written before schema 26. Recorded on the run so that `compare()` can
    #: recount an aggregate over the cases both runs judged without reading the
    #: suite, which it never does (ADR 0065). A word of digline's vocabulary,
    #: so a projection crosses it in clear. (ADR 0078 §1)
    label: Label | None = None
    #: The case's group, copied from the suite's case, for the same reason:
    #: a grouped aggregate is recounted over its group's common cases. `None`
    #: for a case in no group and before schema 26. The author's string, so a
    #: projection makes it a token, the kind an aggregate's group already is.
    #: (ADR 0078 §1)
    group: str | None = None
    #: The judges' time on this case, `JudgeTime(0)` where it called none and
    #: `None` where nobody recorded it, as on every document before 27. Out of
    #: the equality: a time differs between two executions of one measurement,
    #: and two runs that answered and judged alike are equal. (ADR 0088 §2)
    judge_time: JudgeTime | None = field(default=None, compare=False)

    def __post_init__(self) -> None:
        if not self.case_id:
            raise ValueError("CaseResult.case_id must not be empty")
        if cast(object, self.label) not in (None, "positive", "negative"):
            raise ValueError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.case_id),
                    " carries a label that is neither positive nor negative",
                )
            )
        if self.group is not None and not self.group:
            raise ValueError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.case_id),
                    " carries an empty group: absent is no group",
                )
            )
        if self.canary and self.calibration is not None:
            raise ValueError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.case_id),
                    " is both a canary and a calibration case: "
                    "one asks the target and the other bypasses it",
                )
            )
        if self.reviewed is not None and (self.canary or self.calibration is not None):
            raise ValueError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.case_id),
                    " is a reviewed answer and also a canary or a calibration "
                    "case: a reviewed answer is a kind of its own (ADR 0059 §1)",
                )
            )
        if self.suspended is None:
            return
        if not self.suspended:
            raise ValueError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.case_id),
                    " is suspended without a stated reason: "
                    "an empty reason is refused for the same cause as an empty "
                    "Verdict.reason — nobody can review it",
                )
            )
        if self.verdicts:
            raise ValueError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.case_id),
                    " is suspended but carries verdicts: "
                    "suspension means it was not evaluated",
                )
            )
        if self.responses:
            raise ValueError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.case_id),
                    " is suspended but carries recorded "
                    "answers: a suspended case is never called, so there is nothing "
                    "it could have answered",
                )
            )


@dataclass(frozen=True, slots=True)
class CallTotals:
    """One line of the bill: what was asked for, and how much of it was counted.

    `calls` is every call this line covers. `counted` is how many of those
    reported their usage, and it is the field that keeps the rest honest: a
    total with no count of what it totals is the undercount that reads as good
    news. Two ordinary things make them differ — a target that reports no
    counts at all (`HttpTarget` prices from a JSON path and has none), and a
    resumed leg whose earlier calls were journaled without their answers. A
    reader acts on both identically: do not read this as the whole bill.
    (ADR 0025 §3)

    `spent_usd` is on the line rather than left to be summed, because the sum
    is only available where responses were recorded — that is, not on the
    ordinary run, which is exactly the one whose cost gets asked about.

    **Two markers say whether the line is the whole bill, and `counted` does
    not** (#563). `calls` is true of the calls it counts, and silent about the
    ones it does not see:

    - `every_call_seen` is `False` where digline **knows** a call was made and
      is not on the line: a call that raised, the target's or a judge's. Its
      cost is unknown, and counting it at zero would be the undercount that
      reads as good news, so it stays off `calls` and this says so. It is
      `None` where digline does not know whether a call was made at all: a
      judge that is not `Billable` keeps no count digline can read, and `False`
      there would claim a miss nothing established.
    - `every_cost_known` is `False` where a call was seen and its cost was not:
      a reply whose `cost_usd` is `None`, and a reply of the wrong shape. Such a
      call adds nothing to `spent_usd`, which is what it does not know.

    `None` on either is *not recorded*, and it is the default, so a line built
    by hand claims nothing: `CallTotals(calls=n)` is how a caller that kept no
    figures says so. `NO_CALLS` is the line of no call at all, complete on
    both, and is what a fold starts from. In a sum `False` wins over `None`,
    and `None` over `True`.
    """

    calls: int = 0
    counted: int = 0
    tokens: Usage = NO_USAGE
    spent_usd: float = 0.0
    every_call_seen: bool | None = None
    every_cost_known: bool | None = None

    def __post_init__(self) -> None:
        if self.calls < 0 or self.counted < 0:
            raise ValueError("CallTotals counts must not be negative")
        if self.counted > self.calls:
            raise ValueError(
                f"CallTotals counted {self.counted} of {self.calls} calls: a "
                "line cannot count more calls than it covers"
            )
        if not math.isfinite(self.spent_usd):
            # **The guard above was written for the wrong half of the problem.**
            # `NaN` and `inf` are not negative, so a cost that is neither a
            # number nor an error passed it — and since 0.16.0 that value flows
            # into a run-level total, where two lines at 1e308 sum to `inf`.
            #
            # What it costs is not arithmetic but readability: the document is
            # written with a bare `Infinity` or `NaN`, which CPython's `json`
            # accepts as an extension and **no strict parser does**. So the run
            # file round-trips here and is refused by the first conforming
            # reader — another language's parser, a linter, or the MCP client's
            # JSON layer, which ADR 0011 §5 calls a worse destination than CI
            # stdout. Refused here rather than at the serializer: a document
            # that cannot be written is worse than one that cannot be read, and
            # the honest place to stop a number that is not a number is where it
            # is made. (B-1, the 0.16.0 delta-pass)
            raise ValueError(
                f"CallTotals.spent_usd is {self.spent_usd}, which is not a "
                "finite number: a bill that is not a number is not a bill, and "
                "it writes a document no strict JSON reader will parse"
            )
        if self.spent_usd < 0:
            raise ValueError("CallTotals.spent_usd must not be negative")

    @property
    def partial(self) -> bool:
        """Whether this total covers only part of what it was asked to cover.

        Derived, never stored: two sources of truth for one fact drift apart.
        A line that made no calls is not partial — it is a zero, which is what
        a replay's target line is (ADR 0025 §3).
        """
        return self.counted < self.calls

    def _folded(self, tokens: Usage, *, counted: int) -> Usage:
        """This line's counts with another call's — or with another line's.

        **A line that counted nothing is not an unreported measurement, it is
        no measurement**, and the difference matters for exactly one field.
        `NO_USAGE` carries `thinking_tokens=None`, and `Usage.__add__` makes any
        unreported side unreport the total (ADR 0026 §3) — correct between two
        calls, wrong against the seed of a fold, where it would turn every
        reported split in the run into *not reported*. The other four counts
        are zeros and would not have noticed.

        So the neutrality is decided by `counted`, which is the honest
        predicate: nothing counted, nothing to fold, take the other side whole.
        """
        if self.counted == 0:
            return tokens
        if counted == 0:
            return self.tokens
        return self.tokens + tokens

    def __add__(self, other: CallTotals) -> CallTotals:
        """Two lines of the same side, summed.

        A run's line is a fold over its cases, and a fold written by hand at
        each call site is a fold that drifts. `partial` survives the sum by
        construction: a line that counted less than it covered keeps that gap.
        """
        return CallTotals(
            calls=self.calls + other.calls,
            counted=self.counted + other.counted,
            tokens=self._folded(other.tokens, counted=other.counted),
            spent_usd=self.spent_usd + other.spent_usd,
            every_call_seen=_least_complete(
                self.every_call_seen, other.every_call_seen
            ),
            every_cost_known=_least_complete(
                self.every_cost_known, other.every_cost_known
            ),
        )

    def plus(self, *, tokens: Usage | None, spent_usd: float | None) -> CallTotals:
        """This line with one more call on it, a call that was seen.

        `tokens=None` is a call that reported no counts: it raises `calls` and
        leaves `counted` where it was, which is the whole mechanism behind
        `partial`. The money is added either way — a call that could be priced
        was paid for whether or not its counts arrived.

        `spent_usd=None` is a call whose cost is not known: it adds nothing to
        `spent_usd` and makes `every_cost_known` false. A zero would be a price
        nobody stated. (#563)
        """
        return CallTotals(
            calls=self.calls + 1,
            counted=self.counted + (0 if tokens is None else 1),
            tokens=self.tokens if tokens is None else self._folded(tokens, counted=1),
            spent_usd=self.spent_usd + (spent_usd or 0.0),
            every_call_seen=self.every_call_seen,
            every_cost_known=_least_complete(
                self.every_cost_known, spent_usd is not None
            ),
        )


def _least_complete(left: bool | None, right: bool | None) -> bool | None:
    """Two completeness markers summed: `False` over `None` over `True`.

    One call missing makes the whole line incomplete, whatever else is
    unknown, and one line nobody recorded makes the sum unrecorded unless
    something already says it is incomplete. (#563)
    """
    if left is False or right is False:
        return False
    if left is None or right is None:
        return None
    return True


#: The line of no call at all: zero, and complete on both markers, because no
#: call was missed and no cost is unknown. A fold starts here, and it is
#: neutral in a sum. `CallTotals()` is not that: its markers are *not
#: recorded*. (#563)
NO_CALLS = CallTotals(every_call_seen=True, every_cost_known=True)


@dataclass(frozen=True, slots=True)
class RunUsage:
    """What the run consumed, as two lines of one bill.

    Separate because they move for different reasons and mean different things:
    the target line is what the *thing under test* cost, and the judge line is
    what the *instrument* cost. A sum would hide the one substitution ADR 0005
    §4 exists to catch, and the judge's half has never reached any document at
    all. (ADR 0025 §2)

    **Two judge instances configured identically are two bills, and they add.**
    `judge_config` records them as one identity — the instrument, not the
    instance — so a reader can meet one judge in the configuration and a total
    that reads like two. That is correct and it is stated rather than smoothed:
    equal configuration is not the same instrument, and merging the bill would
    hide a suite paying twice for what it believes is one judge. (ADR 0025 §4)
    """

    target: CallTotals = CallTotals()
    judge: CallTotals = CallTotals()


@dataclass(frozen=True, slots=True)
class JudgedUnder:
    """What a run's results were judged under: the evidence `execute()` asks for
    beside a non-empty `done`. (ADR 0017 §4.1)

    **It comes from digline, during the run the results come from**, on
    `CaseProgress.judged_under`. The caller keeps it beside the results and hands
    it back. It is never built from the suite as it is now: that value always
    matches, and a pass nobody measured is kept. digline cannot tell the two
    apart, because the functions that compute it are public.

    **The facts a resume compares, under the names the journal gives them**, so
    `execute()` and `--resume` keep a result by one rule. Text, a flag and a
    commit that may be absent: whoever writes results to disk writes them too.
    None holds a case's text.

    **Keep it only where the cases may be.** `cases_digest` is a digest of the
    cases: it says none of them, and whoever holds it and can guess a short case
    can confirm the guess. Not a secret, and not a value to publish.
    """

    #: Whose results these are: the perimeter, where in it the run happened, and
    #: the suite.
    tenant: str
    environment: str
    suite: str
    #: The original run's `config_hash`, the declared price included.
    config_hash: str
    #: `Suite.cases_digest()`, taken in that run.
    cases_digest: str
    #: A digest of the files under test, each path with its SHA-256, as
    #: `artifacts` handed them to `execute()`.
    artifacts: str
    #: A digest of which of them must not drift, as `pinned` handed them.
    pinned: str
    #: A digest of what the target declared before it answered, its model
    #: included. What is learned by answering is left out.
    target_config: str
    #: The same, of what the judges declared.
    judge_config: str
    #: Whether the run recorded its answers: a document holds them for every
    #: case or for none.
    record_responses: bool
    #: The commit handed to `execute()`, or `None` where none was. digline reads
    #: no repository here, so a caller that hands none is not told of a change.
    git_commit: str | None
    #: The digline that judged.
    digline_version: str

    def differences(self, other: JudgedUnder) -> tuple[str, ...]:
        """The fields that differ, by name, in the order declared."""
        return tuple(
            f.name
            for f in fields(self)
            if getattr(self, f.name) != getattr(other, f.name)
        )


@dataclass(frozen=True, slots=True)
class CaseProgress:
    """One case as the driver finished it, for whoever is recording as it goes.

    Handed to `execute()`'s `on_case` callback and consumed by the journal
    (ADR 0017 §4). It lives in the core rather than beside `execute()` for a
    layering reason: the store may not import `digline.run`, so a value declared
    in the driver would either invert the dependency or force the store to
    accept an untyped object. It is a pure value made of core types, which is
    what this package is for.

    The observed configurations travel **with each case** rather than being
    asked for once at the end, because a journal that recorded only the verdicts
    would resume into the averaging ADR 0017 §7 exists to prevent: the identity
    the provider reported has to have been written down *before* the crash.
    Asking the target for it is a property read on an object the driver already
    holds — it calls nothing and costs nothing.

    `cause` names the layer that produced the error and is the one thing here
    the run document has no field for. That asymmetry is deliberate: the journal
    may hold what the document does not, precisely because it is deleted on
    success.
    """

    result: CaseResult
    observed_target: SystemConfig = field(default_factory=SystemConfig)
    observed_judge: SystemConfig = field(default_factory=SystemConfig)
    cause: Cause = ""
    #: What this case's target calls consumed, for the journal to write down.
    #:
    #: **Written whatever the suite records.** It is the journal's own fact
    #: about work already paid for, not a recording of the answer: a suite with
    #: `record_responses` off still spent the money, and a resumed run that
    #: could not say so would under-bill in silence. So it does not ride
    #: `Suite.record_responses`, which governs the *answer*. (ADR 0025 §11,
    #: corrected 2026-09-18)
    usage: CallTotals = field(default_factory=CallTotals)
    #: The declared timings each of this case's answers reported, one mapping
    #: per answer that reported any, for the journal to write down. **Written
    #: whatever the suite records**, for `usage`'s reason: a resumed run
    #: summarises every leg, and the answers of the earlier legs are gone with
    #: their process. (ADR 0077 §3)
    timings: tuple[Mapping[str, float], ...] = ()
    #: What this case's judge calls consumed, for the reason `usage` has: a
    #: resumed run bills every leg's. (ADR 0085 §3, #1208)
    judge_usage: CallTotals = field(default_factory=CallTotals)
    #: How long each of this case's target calls and judge calls took, in
    #: milliseconds, `None` for a time that was not one; `judge_ms` is `None` as
    #: a whole where a judge kept no time. (ADR 0088 §2)
    target_ms: tuple[float | None, ...] = ()
    judge_ms: tuple[float | None, ...] | None = None
    #: What this run's results are judged under, the same value for every case:
    #: whoever keeps `result` to hand it back through `done` keeps this beside
    #: it, and passes it as `judged_under`. `None` only on a value built by
    #: hand. (ADR 0017 §4.1)
    judged_under: JudgedUnder | None = None


@dataclass(frozen=True, slots=True)
class EarlierLegs:
    """What the legs before this one spent on the judges and how long they took,
    as the journal recorded it: handed to `execute()` beside `done` and `spent`.
    (ADR 0085 §3, ADR 0088 §5)

    `judge` is summed over every record, as `spent` is. `target_ms` and
    `judge_ms` are the last record's of each case, the one `done` keeps. `walls`
    holds one entry per leg, `None` for a leg that was killed before it wrote
    its time."""

    judge: CallTotals
    target_ms: Mapping[str, tuple[float | None, ...]]
    judge_ms: Mapping[str, tuple[float | None, ...] | None]
    walls: tuple[float | None, ...]


@dataclass(frozen=True, slots=True)
class Exclusion:
    """A case a person left out of a reference by name, at its promotion.
    (ADR 0065 §1)

    `case_id` is the case left out; `by` is the person's own mark, as they
    typed it with `--by`, never read from git or the environment (ADR 0059 §1's
    reason); `at` is the promotion's `promoted_at`, empty where the caller
    recorded none, as that field is. The run the reference came from still
    holds the case: only the reference does not.
    """

    case_id: str
    by: str
    at: str = ""

    def __post_init__(self) -> None:
        if not self.case_id:
            raise ValueError("Exclusion.case_id must not be empty")
        if not self.by:
            raise ValueError(
                "Exclusion.by must not be empty: a case leaves a reference only "
                "by a person who said so"
            )


@dataclass(frozen=True, slots=True)
class AcceptedContradiction:
    """A contradiction a person accepted by name at a promotion, on a verdict
    the judge could not hold steady. (ADR 0067 §6)

    `case_id` and `check` name the verdict, as the gate's sentence names it;
    `direction` is which way the judge went against the person; `against` of
    `judgements` is how many judgements of that check on that answer went
    against her, in every run read at the acceptance; `by` is the person's
    own mark, typed with `--by`; `at` is the promotion's `promoted_at`.
    It holds for the run it was accepted on, and no later run.
    """

    case_id: str
    check: str
    direction: Against
    against: int
    judgements: int
    by: str
    at: str = ""

    def __post_init__(self) -> None:
        if not self.case_id or not self.check:
            raise ValueError(
                "AcceptedContradiction names a case and a check, and this one "
                "leaves one empty"
            )
        if not self.by:
            raise ValueError(
                "AcceptedContradiction.by must not be empty: a contradiction is "
                "accepted only by a person who said so"
            )
        if self.direction not in ("passed_no", "failed_yes"):
            raise ValueError(
                f"AcceptedContradiction.direction is {self.direction!r}: it is "
                "passed_no or failed_yes"
            )
        if not 0 <= self.against <= self.judgements:
            raise ValueError(
                f"AcceptedContradiction counts {self.against} judgements against "
                f"the person of {self.judgements}"
            )


@dataclass(frozen=True, slots=True)
class Run:
    """One execution of the suite, with its anchors.

    `tenant` names the perimeter the run belongs to — one end customer of a
    software house, one project of a team. It is mandatory because a run that
    does not know its perimeter cannot be compared, stored or promoted without
    someone guessing, and guessing is how one customer's results end up next to
    another's. `compare()` and `promote_baseline` both refuse to cross it.

    `environment` names *where within that perimeter* the run happened —
    production, staging, acceptance. It is deliberately not part of the tenant
    and not part of the layout: the same customer's staging and production are
    the same perimeter, holding the same data under the same ownership.
    Comparing staging against the baseline is the pre-release check, so it must
    stay legal; `compare()` reports both environments and constrains neither.

    `redacted` says this value carries no payload, and is **verified rather than
    believed** — see `__post_init__`.

    `config_hash` covers assertions, thresholds and tolerances — not the test
    data, which changes on its own schedule. `git_commit` is optional because
    the core cannot query git: whoever builds the `Run` supplies it if known.

    `created_at` is passed in by the caller rather than read from the clock: the
    core touches no process-global state, and its tests stay deterministic.
    """

    tenant: str
    environment: str
    suite: str
    config_hash: str
    created_at: str
    git_commit: str | None = None
    results: Sequence[CaseResult] = ()
    #: Verdicts about the run itself — precision, recall — rather than about any
    #: one case. Same type, same rules: a mandatory threshold makes each one a
    #: gate, and `compare()` reports whether it regressed.
    aggregate: Sequence[Verdict] = ()
    metadata: Mapping[str, object] = field(default_factory=dict[str, object])
    #: The files that *are* the thing under test — the prompt above all — keyed
    #: by the path the suite declared. Read by the CLI and handed to the driver,
    #: never opened here: the core touches no filesystem. (ADR 0003)
    artifacts: Mapping[str, Artifact] = field(default_factory=dict[str, "Artifact"])
    #: Which of those files the suite declared **must not drift**, by the same
    #: keys. A declaration, not a measurement: the author wrote it, and it is
    #: what lets a comparison lift a `changed` on a named path into an exit code.
    #:
    #: Recorded here rather than read from the suite at comparison time, so two
    #: archived documents answer the same way tomorrow as today — everything else
    #: that moves an exit code in this system is recorded in the document the
    #: exit code is about. Carried through `redact()` for `canary`'s reason: a
    #: redacted document that lost it would report an exit code its own contents
    #: could not account for. Outside `config_hash`. (ADR 0029 §3)
    pinned: tuple[str, ...] = ()
    #: What decided how the system answered — provider, model, temperature, the
    #: token cap, the region or the endpoint host. Beside `config_hash` and
    #: never inside it: `config_hash` is the identity of the suite, this is the
    #: identity of the system, and a change here must leave two runs comparable
    #: for the same reason a changed prompt does. (ADR 0005 §3)
    target_config: SystemConfig = field(default_factory=SystemConfig)
    #: The measuring instrument. A judge that moved makes the scores less
    #: comparable with the baseline whatever the target did, which is a stronger
    #: statement than a target change and is reported as one. (ADR 0005 §4)
    judge_config: SystemConfig = field(default_factory=SystemConfig)
    redacted: bool = False
    #: Whether this is a **projection**: redacted, and then every string that
    #: is not digline's or the committing party's replaced by a token (ADR 0034
    #: §4, §5). A narrowing, declared rather than silent (§8), and **verified
    #: rather than believed**, like `redacted`: see `__post_init__`. A projected
    #: run is always a redacted one. Built by `digline.core.project`, never set
    #: by hand on a run that holds text.
    projected: bool = False
    #: The digline that wrote this document, beside the `schema_version` that
    #: says what shape it is. Stamped by `execute()`, never read from here: the
    #: core touches no process-global state, and a `Run` built by hand records
    #: nothing. `""` means **not recorded** — a migrated file, a document built
    #: in a test — and is never read as version zero. It survives redaction: a
    #: fact about the software house's own instrument, not about the end
    #: company. (ADR 0014 §3)
    digline_version: str = ""
    #: The stored run whose recorded answers this run was judged from, when it
    #: was judged from one. The declaration that keeps a replay from reading as
    #: a fresh measurement — and what `promote_baseline` refuses on, because a
    #: replay has no target variance and its interval would freeze a noise floor
    #: measured without the noise. (ADR 0015 §6, §7)
    rejudged_from: str | None = None
    #: The other suite that run is of, and what was checked of the target the
    #: two share. `None` beside a `rejudged_from` is a run of this suite, which
    #: is what every document before schema 27 says by omitting it. The key
    #: alone does not address the run: two suites of one tenant can hold a run
    #: under the same key. (ADR 0083 §4, §9)
    rejudged_from_suite: SourceSuite | None = None
    #: What the re-judge narrowed itself to, beside `rejudged_from` and never
    #: without it: `rejudge --reviewed` writes `reviewed`, and nothing else does.
    #: `None` is *not such a round*, or *not recorded* on a run written before
    #: schema 27. (ADR 0067 §1 (d), as amended 2026-12-18)
    rejudged_only: RejudgedOnly | None = None
    #: That the target declared it reads captured answers back, so this run
    #: asked the system nothing. `None` is *not declared*, and *not recorded*
    #: before schema 27: never a measurement vouched for. Read through
    #: `measured_the_system`. (ADR 0089 §2)
    answers: AnswersWord | None = None
    #: When this document was promoted to be the baseline, as the promoter
    #: stamped it. Empty on a run — a run has not been promoted — and empty on a
    #: baseline promoted before this field existed, which is *not recorded* and
    #: never read as a date.
    #:
    #: `created_at` is when the run was **measured**; this is when a person
    #: **signed it off**, and the two are days apart in the ordinary case. It is
    #: passed in rather than read here for the reason `created_at` is: the core
    #: touches no clock, and neither does the store. (ADR 0014 §3)
    promoted_at: str = ""
    #: One entry per leg of a run that was resumed, in the order the legs ran.
    #: `()` is a run nobody resumed, which is the ordinary case and is what a
    #: document written before this field says by omitting it.
    #:
    #: A fact about the *process* and not about the suite, so it stays out of
    #: `config_hash`; and a fact about the software house's own instrument, so
    #: it survives `redact()` in clear, like `digline_version` and
    #: `promoted_at`. Pre-vetted against the passenger rule by ADR 0017 §11 and
    #: boarded by ADR 0018 §3, which is the bump that finally forced the move.
    resumed_at: tuple[str, ...] = ()
    #: How many times each judged check asked the judge per recorded answer, on
    #: a replay that measured the judge's own range. `0` is a run that did not,
    #: which is every run but those, and what a document written before this
    #: field says by omitting it. The verdicts record what a single judgement
    #: records; the range is in each judged verdict's metadata. A fact about our
    #: own instrument, so it survives `redact()`. (ADR 0024 §5.3, §9)
    judge_samples: int = 0
    #: What this run consumed, as two lines — the target's and the judge's.
    #:
    #: `None` is **not recorded**: a migrated document, a `Run` built by hand in
    #: a test, a library caller who built one directly. It is never read as
    #: zero, on the rule `digline_version = ""` already follows — a run measured
    #: last month consumed something, and nothing in its document can say what.
    #: A run that *was* recorded and reported nothing is `CallTotals(calls=n,
    #: counted=0)`, which is a different statement and looks like one.
    #:
    #: A fact about our own instrument and our own bill, so it survives
    #: `redact()` in clear, like `digline_version` and `resumed_at`. The
    #: per-call counts do not: they ride `RecordedResponse` and are payload.
    #: (ADR 0025 §1, §8)
    usage: RunUsage | None = None
    #: The names the loader found already in `sys.modules` from an origin
    #: digline did not load, so whether the application was read from source is
    #: not known for them. `None` is **not recorded**, on `usage`'s rule: a
    #: migrated document, a `Run` built by hand. Never read as zero. It crosses,
    #: names and all: they come from the perimeter artifact and pinned paths
    #: already cross from. (ADR 0052, decision 2 and the field on the run)
    modules_unchecked: tuple[str, ...] | None = None
    #: The cases a person left out of this reference by name at its promotion,
    #: in the order of their ids. `()` on a run, and on every reference
    #: promoted whole, which is what a document written before schema 24 says
    #: by omitting it. Each id is a case the run carried and this document does
    #: not: the run file is not touched. A fact about our own process, like
    #: `promoted_at`, so it survives `redact()`; a projection tokenises the case
    #: and the person. Outside `config_hash`. (ADR 0065 §1)
    excluded_at_promotion: tuple[Exclusion, ...] = ()
    #: The contradictions a person accepted by name at this reference's
    #: promotion, each on a verdict the judge could not hold steady. `()` on a
    #: run, and on every reference that accepted none, which is what a
    #: document before schema 25 says by omitting it. A fact about our own
    #: process, as `excluded_at_promotion` is, so it survives `redact()`; a
    #: projection tokenises the case, the check and the person. Outside
    #: `config_hash`. (ADR 0067 §6)
    accepted_contradictions: tuple[AcceptedContradiction, ...] = ()
    #: The timings the suite declares, each summarised over every answer the
    #: target gave in the run that reported it: `{name: TimingSummary}`.
    #: `None` is *not recorded*: a suite that declares no timing, and every
    #: document before schema 26. Not payload, so it survives `redact()` and
    #: promotion, as `usage` does; a projection tokenises the names. Outside
    #: `config_hash`. (ADR 0077 §3)
    timings: Mapping[str, TimingSummary] | None = None
    #: How long the run took, by phase. `None` is *not recorded*: every document
    #: before 27, and a run resumed without its earlier legs' times. Kept by a
    #: promotion and by `redact()`, as the bill is. Out of the equality, for
    #: `CaseResult.judge_time`'s reason. (ADR 0088 §2)
    duration: Duration | None = field(default=None, compare=False)
    #: The cases and the samples a partial measurement chose at launch, and
    #: the suite it was taken from. `None` on a run of the suite, and on every
    #: document before schema 26: absent is *a run of the suite*. Never on a
    #: reference: promotion refuses a partial measurement. Not payload; a
    #: projection tokenises the cases. (ADR 0076 §2)
    partial: Partial | None = None

    def __post_init__(self) -> None:
        if not self.tenant:
            raise ValueError("Run.tenant must not be empty")
        if self.excluded_at_promotion:
            left_out = [item.case_id for item in self.excluded_at_promotion]
            if len(set(left_out)) != len(left_out):
                raise ValueError(
                    "Run.excluded_at_promotion names a case twice: a case is "
                    "left out of a reference once"
                )
            kept = {case.case_id for case in self.results}
            carried = sorted(set(left_out) & kept)
            if carried:
                raise ValueError(
                    Written.said(
                        "Run.excluded_at_promotion names ",
                        NameRef("case_id", carried[0]),
                        ", which this document still carries: an excluded "
                        "case is the one a reference does not hold",
                    )
                )
        if not self.environment:
            raise ValueError("Run.environment must not be empty")
        if not self.suite:
            raise ValueError("Run.suite must not be empty")
        if not self.config_hash:
            raise ValueError("Run.config_hash must not be empty")
        if self.judge_samples == 1 or self.judge_samples < 0:
            raise ValueError(
                f"Run.judge_samples is {self.judge_samples}: it is 0 on a run "
                "that did not measure the judge's range, and at least 2 on one "
                "that did"
            )
        if self.judge_samples and self.rejudged_from is None:
            raise ValueError(
                "Run.judge_samples is set on a run that declares no "
                "rejudged_from: the judge's range is measured on answers that do "
                "not move, which only a replay has"
            )
        if self.rejudged_from_suite is not None:
            if self.rejudged_from is None:
                raise ValueError(
                    "Run.rejudged_from_suite is set on a run that declares no "
                    "rejudged_from: it says which suite that run is of, and "
                    "there is no run"
                )
            if self.rejudged_from_suite.suite == self.suite:
                raise ValueError(
                    "Run.rejudged_from_suite names the run's own suite: absent "
                    "is what says the answers came from a run of it"
                )
        # As `object`: a caller that type-checks nothing, and a document.
        only, answers = cast(object, self.rejudged_only), cast(object, self.answers)
        if only is not None:
            if not isinstance(only, str) or only not in REJUDGED_ONLY:
                raise ValueError("Run.rejudged_only is not a word of digline's")
            if self.rejudged_from is None:
                raise ValueError(
                    "Run.rejudged_only is set on a run that declares no "
                    "rejudged_from: it narrows a re-judge, and there is none"
                )
        if answers is not None and (
            not isinstance(answers, str) or answers not in ANSWERS
        ):
            raise ValueError("Run.answers is not a word of digline's")
        for case in self.results:
            _check_band_binds(case)
            _check_review_binds(case)
        for what, config in (
            ("target_config", self.target_config),
            ("judge_config", self.judge_config),
        ):
            # Its checks are relaxed on this flag, so a configuration that
            # claimed it inside a run that does not would relax them for
            # nothing. (ADR 0034 §8)
            if config.projected != self.projected:
                raise ValueError(
                    f"Run.projected is {self.projected} but {what} says "
                    f"{config.projected}: a configuration is projected exactly "
                    "when the run it sits in is"
                )
        for what, config, never in (
            ("target_config", self.target_config, "no_instrument"),
            ("judge_config", self.judge_config, "answer"),
        ):
            if config.reported == never:
                raise ValueError(
                    f"Run.{what} says {never!r} reported it, which only the "
                    "other side's configuration can say"
                )
        if self.projected:
            _check_projected(self)
        if not self.redacted:
            return
        # `redacted` is a claim about the contents, so it is checked against
        # them. Otherwise `Run(..., redacted=True)` could be built with full
        # reasons and the serializer would believe it — the flag would announce
        # a guarantee nothing provides, which is worse than no flag at all. Same
        # family as a status that cannot contradict its threshold.
        #
        # Only the reasons can be checked here. Whether a metadata value should
        # have survived depends on the `Disclosure` that produced this run, and
        # a `Run` does not carry one: use `redact()` and the flag is correct by
        # construction.
        # Checkable here, unlike the metadata: no `Disclosure` releases a
        # perimeter field, so a redacted run that still carries one is wrong
        # whatever policy produced it.
        for what, config in (
            ("target_config", self.target_config),
            ("judge_config", self.judge_config),
        ):
            # `config.perimeter()` and not `PERIMETER_FIELDS`: on a compatible
            # endpoint that set includes `resolved_model`, and by the time this
            # runs `base_url` has moved to `withheld` — which is the half of
            # `_at_named_endpoint` that makes the check see it.
            leaked = sorted(set(config.values) & config.perimeter())
            if leaked:
                # Two readers reach this, and only one of them can act on
                # "build it with redact()". The other received the document and
                # does not hold the original — for them the sentence that helps
                # is which field is wrong and why the file is refused, so both
                # are said. A run digline 0.8.0 wrote from a compatible endpoint
                # is the one real instance: `resolved_model` travelled there and
                # is withheld from 0.8.1 (ADR 0005 §9, amended).
                raise ValueError(
                    f"Run.redacted is set but {what} still carries "
                    f"{', '.join(leaked)}: the document claims a perimeter it "
                    "does not keep. If you hold the unredacted run, build it "
                    "with redact(); if this arrived from elsewhere, it was "
                    "written by a version whose perimeter was wider and the "
                    "sender has to send it again"
                )
        for verdict in self.aggregate:
            if verdict.reason != REDACTED:
                raise ValueError(
                    f"Run.redacted is set but the aggregate verdict for "
                    f"{verdict.score.name!r} still carries a reason; build it "
                    "with redact()"
                )
        for case in self.results:
            if case.suspended is not None and case.suspended != REDACTED:
                raise ValueError(
                    f"Run.redacted is set but case {case.case_id!r} still "
                    "carries its suspension reason; build it with redact()"
                )
            for verdict in case.verdicts:
                if verdict.reason != REDACTED:
                    raise ValueError(
                        f"Run.redacted is set but the verdict for "
                        f"{verdict.score.name!r} on case {case.case_id!r} still "
                        "carries a reason; build it with redact()"
                    )
            # The loudest one, checked the same way. A recorded answer is the
            # payload in its most literal form, and a document that claimed a
            # perimeter while carrying one would announce the opposite of what
            # it holds. (ADR 0015 §4)
            for response in case.responses:
                if not response.withheld:
                    raise ValueError(
                        f"Run.redacted is set but case {case.case_id!r} still "
                        "carries a recorded answer from the target. That is the "
                        "payload itself, not a sentence about it: build the "
                        "document with redact(), which keeps the count and "
                        "drops the text"
                    )


#: The forms of the strings a projection leaves in clear because they are
#: digline's own vocabulary (ADR 0034 §4, class (a)). Checked on a projected
#: document, where a string without its form is a name that should have been a
#: token. (Delta-pass over 0.25.0, F-4)
_RUN_KEY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:T[0-9-]*Z?)?-[0-9a-f]{16}")
_VERSION = re.compile(
    r"[0-9]+\.[0-9]+\.[0-9]+(?:(?:a|b|rc)[0-9]+)?(?:\.(?:post|dev)[0-9]+)?"
)


#: An ISO 8601 date, or date and time, with an optional offset. A pattern
#: rather than `datetime.fromisoformat`, because the core imports no clock
#: module (`tests/test_layering.py`), and a form is all this asks.
_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}"
    r"(?:[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,6})?)?)?"
    r"(?:Z|[+-][0-9]{2}:?[0-9]{2})?"
)


def _is_time(text: str) -> bool:
    return _TIME.fullmatch(text) is not None


def has_the_form_of_a_time(text: str) -> bool:
    """Whether `text` has the form digline writes a time in, the one a
    projection asks of `created_at` and `resumed_at`: for a reader of a file
    digline wrote, which refuses one that holds anything else where it reads
    it, rather than carry it into a run. Not exported."""
    return _is_time(text)


def _check_projected(run: Run) -> None:
    """Refuse a run that declares itself projected and holds a string the
    projection does not let through.

    `projected` is a claim about the contents, so it is checked against them,
    for `redacted`'s reason: a flag that announced a guarantee nothing provided
    would be worse than no flag. Every string in the document is in one of
    three classes: digline's own vocabulary, the committing party's own strings
    (`tenant`, `suite`, `environment`, `git_commit`), or a token. A string in
    none of them is refused. (ADR 0034 §4, §8)

    The strings it leaves in clear as digline's own vocabulary are checked for
    their form instead: a verdict's and a band's `assertion_id` and
    `config_hash` are digests, `digline_version` a version, `rejudged_from` a
    run key, and `created_at`, `promoted_at` and `resumed_at` times. Without it,
    a name in any of them was read, and written out again. (Delta-pass over
    0.25.0, F-4) A case's `error_kind` is one of digline's words for an error,
    the first field added after the test that holds this function's classes
    (#425, #710).

    **One thing this does not decide, and says so here.** Numbers: ADR 0034
    §4 leaves them the one axis its enumeration does not decide, so a number is
    let through wherever it sits.

    **The provenance of schema 22 is held where it is recorded.** A
    configuration key in clear must be one its configuration records as
    `named` and one of `NAMED_CONFIG_KEYS`. A metadata key in clear on a
    `foreign` verdict must be one the driver writes, and every other key there
    is a token whose value is withheld. A verdict that records no origin is
    held only to the old rule, that no string value crosses: a projected
    document written before schema 22 carries its metadata keys in clear, and
    refusing it here, where every read is built, would make it unreadable,
    which is `SCHEMA_VERSION`'s to decide (#712's reason). (ADR 0034 §17.0,
    §17.5)
    """
    if not run.redacted:
        # The serializer decides from `redacted` alone whether a reason is
        # written or required, so this is the refusal the document format
        # already implies, stated where it is decided. (ADR 0034 §8)
        raise ValueError(
            "Run.projected is set on a run that is not redacted: a projection "
            "is redacted first, and a document that claimed one without the "
            "other would have its reasons written back"
        )

    def token(kind: TokenKind | None, what: str, text: str) -> None:
        # `kind` is the one the projection mints this text under, so a front
        # end that projects says the token, never the name (ADR 0054 §8). A
        # target's identity has none: the projection refuses one.
        if not is_token(text):
            raise ValueError(
                Written.said(
                    f"Run.projected is set but {what} is ",
                    repr(text) if kind is None else NameRef(kind, text),
                    ", which is not a "
                    "token: a projected document names nothing, and this names "
                    "something",
                )
            )

    def formed(what: str, text: str, shape: str, ok: bool) -> None:
        # Empty is absent, and absent names nothing.
        if text and not ok:
            raise ValueError(
                f"Run.projected is set but {what} is {text!r}, which is not "
                f"{shape}: a projection leaves this field in clear because "
                "digline writes it, and what digline writes has that form"
            )

    def identity(v: Verdict, where: str) -> None:
        # The check is named as the run names it, a token once projected; the
        # identity is kept back, as a projected document keeps it back: the
        # projection refuses it whole. (ADR 0054 §8)
        if not _DIGEST.fullmatch(v.assertion_id):
            raise ValueError(
                Written.said(
                    f"Run.projected is set but the verdict {v.score.name!r} "
                    f"{where} has the identity ",
                    Withheld("identity", v.assertion_id),
                    ", which is not a digest, so a "
                    "projection would carry it in clear. An assertion that "
                    "overrides `identity` must return a digest to be projected: "
                    "derive it with `dataclass_identity`, as `AssertionBase` does",
                )
            )

    formed(
        "config_hash",
        run.config_hash,
        "a digest",
        bool(_DIGEST.fullmatch(run.config_hash)),
    )
    formed(
        "digline_version",
        run.digline_version,
        "a version",
        bool(_VERSION.fullmatch(run.digline_version)),
    )
    formed(
        "rejudged_from",
        run.rejudged_from or "",
        "a run key",
        bool(_RUN_KEY.fullmatch(run.rejudged_from or "")),
    )
    formed("created_at", run.created_at, "a time", _is_time(run.created_at))
    formed("promoted_at", run.promoted_at, "a time", _is_time(run.promoted_at))
    for resumed in run.resumed_at:
        formed("a resume time", resumed, "a time", _is_time(resumed))
    # A case left out at the promotion is a case, and the person who left it
    # out a name: both are tokens here, and the time is digline's. (ADR 0065)
    for item in run.excluded_at_promotion:
        token("case_id", "an excluded case", item.case_id)
        token("person", "the person who excluded a case", item.by)
        formed("an exclusion time", item.at, "a time", _is_time(item.at))
    # An accepted contradiction names a case, a check and a person: tokens;
    # its direction is digline's vocabulary, and the time digline's.
    # (ADR 0067 §6)
    for accepted in run.accepted_contradictions:
        token("case_id", "an accepted contradiction's case", accepted.case_id)
        token("verdict_name", "an accepted contradiction's check", accepted.check)
        token("person", "the person who accepted a contradiction", accepted.by)
        formed("an acceptance time", accepted.at, "a time", _is_time(accepted.at))
    # A timing's name is a word of the suite's: a token here, its numbers in
    # clear. (ADR 0077 §2)
    for name in run.timings or {}:
        token("timing", "a timing's name", name)
    # A partial measurement's cases are cases: tokens; the suite's digest is
    # digline's. (ADR 0076 §2)
    if run.partial is not None:
        for case_id in run.partial.cases:
            token("case_id", "a partial measurement's case", case_id)
        formed(
            "partial.suite_config_hash",
            run.partial.suite_config_hash,
            "a digest",
            bool(_DIGEST.fullmatch(run.partial.suite_config_hash)),
        )

    def verdict(v: Verdict, where: str, *, grouped: bool) -> None:
        family, group = (
            split_grouped_name(v.score.name)
            if grouped
            else (
                v.score.name,
                None,
            )
        )
        identity(v, where)
        token("verdict_name", f"the name of a verdict {where}", family)
        if group is not None:
            token("group", f"the group of a verdict {where}", group)
        for key, value in v.score.metadata.items():
            if isinstance(value, str):
                # A builtin verdict's keys, and the driver's, are digline's
                # words; any other verdict's are its author's, and a
                # projection mints them. (ADR 0034 §17.3)
                named = v.origin == "builtin" or key in DRIVER_METADATA_KEYS
                raise ValueError(
                    Written.said(
                        f"Run.projected is set but the verdict {v.assertion_id!r} "
                        f"{where} carries the string metadata ",
                        repr(key) if named else NameRef("metadata_key", key),
                        ": a string crosses a projection only as a token",
                    )
                )
            if v.origin != "foreign" or key in DRIVER_METADATA_KEYS:
                continue
            if not is_token(key) or value != WITHHELD_METADATA:
                raise ValueError(
                    f"Run.projected is set but the foreign verdict "
                    f"{v.assertion_id!r} {where} carries the metadata {key!r} "
                    "in clear: a foreign verdict's own keys cross a projection "
                    "as tokens, with their values withheld"
                )

    for case in run.results:
        token("case_id", "a case id", case.case_id)
        where = f"of a case {case.case_id!r}"
        # The mark is digline's word, held by `CaseResult`; the group is the
        # author's name. (ADR 0078 §1)
        if case.group is not None:
            token("group", f"the group {where}", case.group)
        formed(
            f"the error kind {where}",
            case.error_kind or "",
            "one of digline's words for an error",
            (case.error_kind or "") in _ERROR_KINDS,
        )
        for v in case.verdicts:
            verdict(v, where, grouped=False)
        if case.calibration is not None:
            token(
                "calibration_check",
                f"the calibration check {where}",
                case.calibration.check,
            )
            formed(
                f"the calibration band's identity {where}",
                case.calibration.assertion_id,
                "a digest",
                bool(_DIGEST.fullmatch(case.calibration.assertion_id)),
            )
        if case.reviewed is not None:
            # A check's name, as a band's is, so the same kind. (ADR 0059 §1)
            if case.reviewed.check is not None:
                token(
                    "calibration_check",
                    f"the reviewed answer's check {where}",
                    case.reviewed.check,
                )
            # Identities, each a digest: the whole answer's checks are named
            # by identity alone, and their names are their verdicts'.
            # (ADR 0067 §4)
            for bound in (
                *(
                    ()
                    if case.reviewed.assertion_id is None
                    else (case.reviewed.assertion_id,)
                ),
                *case.reviewed.judged,
            ):
                # `failing` and `blind_failing` are parts of `judged`, which
                # the reviewed answer refuses otherwise, so each is checked here.
                formed(
                    f"the reviewed answer's identity {where}",
                    bound,
                    "a digest",
                    bool(_DIGEST.fullmatch(bound)),
                )
    for v in run.aggregate:
        verdict(v, "in the aggregate", grouped=True)
        # An identity, crossed in clear as `assertion_id` is. (ADR 0078 §1)
        formed(
            f"the identity the aggregate {v.assertion_id!r} counted",
            v.over or "",
            "a digest",
            bool(_DIGEST.fullmatch(v.over or "")),
        )
    if run.metadata:
        # A projection is redacted with no `Disclosure`, and under none the
        # run's metadata travels not at all, numbers included.
        #
        # **This does not decide the class of numbers**, and is not a
        # precedent for it. A number here is refused because `NOTHING_EXTRA`
        # already removed every entry, whatever its type: the instance is
        # closed by the redaction the projection starts from, not by ADR 0034
        # §4, which still leaves numbers undecided everywhere else.
        # Payload, which a projection drops (decision 9): kept back here as
        # it is there. (ADR 0054 §8)
        raise ValueError(
            Written.said(
                "Run.projected is set but the run carries metadata (",
                Withheld("run_metadata", ", ".join(sorted(run.metadata)), quoted=False),
                "): a projection keeps none",
            )
        )
    for path, artifact in run.artifacts.items():
        token("artifact_path", "an artifact path", path)
        if not artifact.withheld:
            raise ValueError(
                Written.said(
                    "Run.projected is set but the artifact ",
                    NameRef("artifact_path", path),
                    " is not "
                    "withheld: a projection keeps neither an artifact's text nor "
                    "its digest",
                )
            )
    for path in run.pinned:
        token("artifact_path", "a pinned path", path)
    for side, config in (("target", run.target_config), ("judge", run.judge_config)):
        # A key in clear is digline's word, recorded as one and known as one
        # today: either alone would let a recorded or a forged name through.
        # (ADR 0034 §17.2)
        clear = (config.named or frozenset()) & NAMED_CONFIG_KEYS
        keys, values = _CONFIG_KINDS[side]
        for key, value in config.values.items():
            if key not in clear:
                token(keys, f"a {side}_config key", key)
            if isinstance(value, str):
                token(values, f"a {side}_config value", value)
        for key in config.withheld:
            if key not in clear:
                token(keys, f"a withheld {side}_config key", key)
        for label in config.identities:
            token(
                "judge_identity" if side == "judge" else None,
                f"a {side} identity",
                label,
            )


#: The kinds a projection mints a configuration's keys and values under, by
#: side. (ADR 0034 §5)
_CONFIG_KINDS: Mapping[str, tuple[TokenKind, TokenKind]] = {
    "target": ("target_config_key", "target_config_value"),
    "judge": ("judge_config_key", "judge_config_value"),
}


def _check_band_binds(case: CaseResult) -> None:
    """Refuse a calibration band that no verdict of its case carries.

    `scale_lost` answers from the run alone, and an unbound band gives it
    nothing to read: it returned empty, which is what a band that held returns
    too. Two facts under one value is the defect, so the second fact is refused
    here rather than given a name of its own. The driver cannot produce it — a
    verdict that never came back is recorded as an unreconciled one carrying
    the identity it was asked (ADR 0027 §3) — so what reaches this is a run
    built by hand or a document edited after it was written.

    Checked on the run and not on the `CaseResult`, because the driver builds a
    calibration result before its reconcile pass repairs it: a third-party
    verdict stamped with the wrong identity is a gap there, not a crash. A
    suspended case has no verdict and binds nothing by design. (ADR 0024 §4.7,
    amended 2026-09-26)
    """
    band = case.calibration
    if band is None or case.suspended is not None:
        return
    if any(v.assertion_id == band.assertion_id for v in case.verdicts):
        return
    raise ValueError(
        Written.said(
            "case ",
            NameRef("case_id", case.case_id),
            " carries the calibration band of ",
            NameRef("calibration_check", band.check),
            ", and none of its verdicts is that check's "
            f"(assertion_id {band.assertion_id!r}). A band that binds no verdict "
            "checks nothing, and would read as a band that held",
        )
    )


def _check_review_binds(case: CaseResult) -> None:
    """Refuse a reviewed answer that no verdict of its case carries, for the
    reason `_check_band_binds` gives: `contradicted` reads the run alone, and
    an unbound one would read as a judge that agreed. (ADR 0059 §1)"""
    reviewed = case.reviewed
    if reviewed is None or case.suspended is not None:
        return
    carried = {v.assertion_id for v in case.verdicts}
    if reviewed.assertion_id is None:
        # About the whole answer: every judged check it names must have a
        # verdict, or one that ran nowhere would read as one that agreed.
        # (ADR 0067 §4)
        unbound = sorted(set(reviewed.judged) - carried)
        if not unbound:
            return
        raise ValueError(
            Written.said(
                "case ",
                NameRef("case_id", case.case_id),
                " is a reviewed answer about the whole answer, and none of its "
                f"verdicts is the judged check {unbound[0]!r}'s. A reviewed "
                "answer that binds no verdict checks nothing, and would read as "
                "a judge that agreed with the person",
            )
        )
    if reviewed.assertion_id in carried:
        return
    raise ValueError(
        Written.said(
            "case ",
            NameRef("case_id", case.case_id),
            " is a reviewed answer for ",
            NameRef("calibration_check", reviewed.check or ""),
            ", and none of its verdicts is that check's "
            f"(assertion_id {reviewed.assertion_id!r}). A reviewed answer that "
            "binds no verdict checks nothing, and would read as a judge that "
            "agreed with the person",
        )
    )


def config_hash(
    assertions: Iterable[Assertion],
    *,
    samples: int = 1,
    min_agreement: float | None = None,
    run_assertions: Iterable[RunAssertion] = (),
    pricing: str = "",
) -> str:
    """Fingerprint of the suite *configuration*.

    `pricing` is the digest of a price the suite **declared** for its target,
    or empty. It is here for the reason a threshold is: tokens are measured, but
    a `CostBudget` judges dollars, and dollars are tokens read on a declared
    rate — change the rate and the same run passes or fails against the same
    bar. The price is the ruler, not the thing measured. Empty leaves the hash
    byte-identical, so a suite that declares nothing hashes as it always did.
    (ADR 0022 §3, §4)

    Built from each assertion's `identity` **plus its threshold and tolerance**,
    sorted so the result is independent of declaration order.

    The two halves are deliberately split. `identity` covers what an assertion
    checks — needle, pattern, schema, cap — and is what `compare()` pairs on, so
    it must survive a threshold change or the verdicts would stop meeting.
    Threshold and tolerance are added back here because they still change what
    the suite *means*: a baseline recorded under a threshold of 0.7 cannot be
    promoted as the reference for a suite that now demands 0.9.

    So a raised threshold is comparable but not promotable — which is the
    behaviour we want: look at the diff, then decide to re-baseline.

    `samples` joins them for the same reason, so a run sampled three times is
    comparable with a run sampled once — the checks are the same — but not
    promotable as its baseline.

    It does not cover the test data: goldens and cases change constantly, and
    tying them into the fingerprint would make the baseline useless the moment a
    case is added. Nothing here ever sees a case.
    """
    assertions = tuple(assertions)
    entries = sorted(
        (a.identity, _num(a.threshold), _num(tolerance_or_zero(a.tolerance)))
        for a in assertions
    )
    # `samples` belongs here and not in any assertion's identity: it changes how
    # confidently every check is judged, exactly as a threshold changes where
    # the bar sits. A baseline taken at one sample is not a reference for a
    # suite that now takes three.
    aggregates = sorted(
        (a.identity, _num(float(a.threshold)), _num(float(a.tolerance)))
        for a in run_assertions
    )
    body: list[object] = [entries, samples, min_agreement, aggregates]
    if pricing:
        # Appended only when present: every suite that declares no price keeps
        # the exact bytes, and so the exact hash and run keys, it had before.
        body.append(pricing)
    # The floor widths, on the price's rule and for its reason: a width is a
    # rule a movement is read against, so it belongs in the hash, and only
    # where a check declares one, so a suite that declares none keeps the
    # bytes it had. Keyed under its own name rather than appended bare, so a
    # width can never read as a price. `declared_floor` refuses what is not a
    # width. (ADR 0050, ADR 0014 §1 as amended)
    widths = sorted(
        (a.identity, _num(width))
        for a in assertions
        if (width := declared_floor(a)) is not None
    )
    if widths:
        body.append({"floor_standard_errors": widths})
    # `at_least`, on the width's rule and for the threshold's reason: it is how
    # a check's judgements become its verdict, so a reference is not promoted
    # across it, and only where declared, so no existing hash moves. Keyed
    # under its own name, as the width is. (ADR 0067 §7)
    counts = sorted(
        (a.identity, f"{declared[0]}/{declared[1]}")
        for a in assertions
        if (declared := declared_at_least(a)) is not None
    )
    if counts:
        body.append({"at_least": counts})
    payload = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def pricing_digest(model: str, rates: Mapping[str, float | None]) -> str:
    """The identity of one declared price, as `config_hash` takes it.

    Over the model and its rates, canonically: two suites that declare the same
    price for the same model get the same digest whichever form they are
    written in (ADR 0007 §9). Unkeyed on purpose — ADR 0022 §6 weighed a salt
    and refused it, and declares what that costs instead.

    That refusal is for a rate, and only its costs carry to other digests. Its
    reason was that a rate is not a secret. An assertion identity digests a
    rubric, which is exactly the text ADR 0003 §4 keeps from travelling, so a
    salt refused for the identities has to argue its own case (ADR 0022 §6,
    corrected 2026-09-26).
    """
    payload = json.dumps(
        {
            "model": model,
            **{
                name: None if value is None else _num(float(value))
                for name, value in rates.items()
            },
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _redact_verdict(verdict: Verdict, disclosure: Disclosure) -> Verdict:
    return Verdict(
        score=Score(
            name=verdict.score.name,
            score=verdict.score.score,
            metadata={
                k: v
                for k, v in verdict.score.metadata.items()
                if travels(v) or k in disclosure.score_metadata
            },
            # Copied explicitly, and stated rather than inherited. These are
            # fields on the value, so they bypass `travels()` entirely — the
            # rule that lets `spread` cross a boundary would never have been
            # asked about them. They travel for the same reason `spread` does:
            # they measure the system's own variability, not what it judged, and
            # the software house seeing how unstable a check is without seeing
            # what it looked at is exactly the arrangement ADR 0002 produces.
            # (ADR 0006 §4)
            samples=verdict.score.samples,
            sample_min=verdict.score.sample_min,
            sample_max=verdict.score.sample_max,
            # What those numbers are, beside them, for their reason: a fact
            # about how the scores were stored, never about the case. (ADR 0024
            # §6.5)
            sample_means=verdict.score.sample_means,
            # Indices, a fact about the fold and never about the case: they
            # cross where the samples do. (ADR 0080 §3)
            errored_at=verdict.score.errored_at,
            # And the samples the check did not apply to. (ADR 0092 §4)
            not_applicable_at=verdict.score.not_applicable_at,
        ),
        threshold=verdict.threshold,
        status=verdict.status,
        reason=REDACTED,
        tolerance=verdict.tolerance,
        assertion_id=verdict.assertion_id,
        # A declaration, like the tolerance beside it, and listed for the same
        # reason the samples are: a field this rebuild does not name is a
        # field it drops. (ADR 0050, ADR 0014 §1's third condition)
        floor_standard_errors=verdict.floor_standard_errors,
        # A fact about the check, never about the case. (ADR 0024 §6.4)
        judged=verdict.judged,
        # Who wrote the metadata, which the projection after this reads. (ADR
        # 0034 §17.3)
        origin=verdict.origin,
        # A fact about the check, as `judged` is. (ADR 0067 §1 (d))
        check_type=verdict.check_type,
        # An identity, which crosses as `assertion_id` does. (ADR 0078 §1)
        over=verdict.over,
        # Two numbers about the fold, so a redacted copy writes the pass its
        # source recorded. (ADR 0092 §9)
        recorded_pass=verdict.recorded_pass,
    )


class CrossingRefusedError(RefusedError):
    """An artifact's text was about to leave the `Run` object from a place it
    must not leave: the store, the repository's own directory, or outside the
    perimeter. Raised by `redact()` and `wire.run_document` when the suite
    discloses artifacts, and returned by `refusals_for` as a promotion
    condition whatever the `Disclosure`. (ADR 0042 §3, §4)

    The command is refused and the document is not narrowed: `withheld` means
    *this suite kept it back* (ADR 0003 §5), and a file this rule stopped is not
    a choice the suite made.
    """


#: The segments that keep an artifact home, each with what it holds. Compared
#: after `casefold()`: on a case-insensitive filesystem `.DIGLINE/t/runs/x.json`
#: opens the store, and that is the key `read_artifacts` records. (ADR 0042 §3)
_HELD_SEGMENTS: Mapping[str, str] = {
    ".digline": "it is under .digline, the store",
    ".git": "it is under .git, the repository's own directory",
}

#: A drive-letter path, `C:` or `C:\…`, which `relpath` returns across drives
#: on Windows and which no `/` at the front would show.
_DRIVE = re.compile(r"^[A-Za-z]:")


def barred_from_crossing(key: str) -> str | None:
    """Why an artifact recorded under `key` must not cross, or `None` if it may.

    **The one predicate behind all three exits** — `redact()`, `run_document`
    and promotion — because a check written three times is three rules that can
    come to disagree. It reads the key and nothing else, so it is pure and lives
    beside `redact()`. (ADR 0042 §3)

    Held back when **any** segment, without regard to case, is `.digline` or
    `.git`: not only the first, because a repository can hold stores and
    checkouts below its root (`examples/*/.digline`, a submodule's `.git`). And
    held back when the key is absolute or climbs out through `..`: §2 stops new
    ones being recorded, and this stops the old ones crossing. Any `..` segment
    and not only a leading one, since `relpath` never writes one elsewhere and a
    key that does is not one `read_artifacts` wrote.

    Both separators are split on: a run recorded on Windows keys its artifacts
    with `\\`, and is read here wherever it is read.

    **Named apart from `withheld` on purpose.** `withheld` is what a
    `Disclosure` kept back, a choice the suite made and a field in the document.
    This is a key no `Disclosure` releases, and the two meet on one line of
    `crossing_refusal`, where a name like *held back* would read as the other.
    """
    if key.startswith(("/", "\\")) or _DRIVE.match(key):
        return "its key is absolute, outside the perimeter"
    segments = [part.casefold() for part in re.split(r"[/\\]", key)]
    if ".." in segments:
        return "its key leaves the perimeter"
    for segment in segments:
        if segment in _HELD_SEGMENTS:
            return _HELD_SEGMENTS[segment]
    return None


def crossing_refusal(run: Run, *, going: str) -> CrossingRefusedError | None:
    """The refusal for every artifact `run` would carry across `exit`, or `None`.

    Only an artifact that still carries its text: one already withheld has
    nothing left to cross but its key, which every redacted document carries.

    `going` completes the sentence with where the text was going, and is the
    only thing the three exits say differently. The paths are named: after ADR 0042
    §2 whatever is still refused is inside the user's own tree, so its path
    names a place there and never a customer. (ADR 0042 §4)
    """
    held = [
        (key, why)
        for key, artifact in sorted(run.artifacts.items())
        if not artifact.withheld and (why := barred_from_crossing(key)) is not None
    ]
    if not held:
        return None
    named = "; ".join(f"{key} ({why})" for key, why in held)
    return CrossingRefusedError(
        f"run {key_of(run.created_at, run.config_hash)} records the artifact "
        f"{named}, and {going}. A file from the store, from .git or from outside "
        "the perimeter does not cross, whatever the suite discloses. Remove it "
        "from the suite's artifacts and run again (ADR 0042)"
    )


def redact(run: Run, disclosure: Disclosure = NOTHING_EXTRA) -> Run:
    """Return `run` without its payload: the verdict travels, the payload stays.

    This is the primitive, and `run_to_json(..., redacted=True)` is built on it
    rather than the other way round. A redaction that lived only in the
    serializer would be an opt-out every future transport — a Postgres store, an
    HTTP push, an export — would have to remember, and the one that forgets
    sends the payload with nothing to stop it (fixed decision 5).

    What survives is what a verdict *is*: name, identity, status, score,
    threshold, tolerance. What goes is `reason` — the judge quotes the output,
    so it is the output — and metadata not covered by `disclosure`.

    Applying it twice with the same `disclosure` changes nothing; applying it
    again with a narrower one narrows further. It never widens: what has been
    removed cannot come back.

    **It refuses rather than narrows** when the disclosure lets artifacts cross
    and `barred_from_crossing` bars one of them: this is one of the three exits
    ADR 0042 §3 names, and the refusal says so instead of filing the file under
    a `withheld` the suite did not choose.
    """
    if disclosure.artifact_body:
        refused = crossing_refusal(
            run, going="a redacted document disclosing artifacts would carry its text"
        )
        if refused is not None:
            raise refused
    return Run(
        tenant=run.tenant,
        environment=run.environment,
        suite=run.suite,
        config_hash=run.config_hash,
        created_at=run.created_at,
        git_commit=run.git_commit,
        results=tuple(
            CaseResult(
                case_id=case.case_id,
                verdicts=tuple(_redact_verdict(v, disclosure) for v in case.verdicts),
                # The reason a case was set aside is payload for the same cause
                # as a judge's reason: a developer writes it about real data.
                suspended=None if case.suspended is None else REDACTED,
                # The count survives and nothing else does. No `Disclosure`
                # releases this and none may be added: *this run recorded its
                # answers and kept them back* and *this run recorded none* are
                # different facts, and only the first needs a marker to say so.
                # (ADR 0015 §4)
                responses=tuple(
                    RecordedResponse(withheld=True) for _ in case.responses
                ),
                # Carried: *which* case watched the model is a fact about the
                # suite's design, not about the end company's data, and a
                # redacted document that lost it would report an exit code its
                # own contents could not account for.
                canary=case.canary,
                # Carried for the canary's reason: an identity, a name and two
                # numbers, none of them the end company's, and a redacted
                # document that lost them would report an exit code its own
                # contents could not account for. (ADR 0024 §9, §4.7)
                calibration=case.calibration,
                # Carried for the same reason: an identity, a name and a yes or
                # no, the person's about an answer that stays behind, and the
                # exit code reads them. (ADR 0059 §1)
                reviewed=case.reviewed,
                # Carried: digline's own word for what failed, about the
                # target's or the mapper's code and never about the data. The
                # sentence that says it is the reason, which stays behind.
                # (#425)
                error_kind=case.error_kind,
                # Carried: the mark is digline's word and the group a name a
                # projection makes a token, and an aggregate's recount reads
                # both. (ADR 0078 §1)
                label=case.label,
                group=case.group,
                # Carried: numbers, about our own judges. (ADR 0088 §2)
                judge_time=case.judge_time,
            )
            for case in run.results
        ),
        aggregate=tuple(_redact_verdict(v, disclosure) for v in run.aggregate),
        # Nothing here travels on its own merit, numbers included: an amount
        # copied out of a customer's request is their data wearing the same
        # clothes as a measurement.
        metadata={
            k: v for k, v in run.metadata.items() if k in disclosure.run_metadata
        },
        # A prompt is the software house's file and the end company's rules at
        # the same time, so it leaves only where the suite said it may. Withheld
        # rather than dropped: the reader learns that there *was* an artifact
        # and that this suite kept it, which is not what an empty map says.
        #
        # The digest goes with the text. It is a verifier, and a prompt is
        # guessable enough that keeping it would hand over what withholding the
        # text was for. (ADR 0003 §4)
        artifacts=(
            dict(run.artifacts)
            if disclosure.artifact_body
            else {path: Artifact(text=None, withheld=True) for path in run.artifacts}
        ),
        # Carried, whatever the disclosure says, for `canary`'s reason above: it
        # is a declaration the suite author wrote, not a measurement of the end
        # company's data, and it names paths this document already carries as
        # keys. A redacted run that lost it would be a run whose exit code its
        # own contents could not account for. No `Disclosure` gates it, because
        # the alternative is a control that redaction silently disarms — which is
        # the shape ADR 0029 §3 refused for `Artifact` and must not reappear
        # here. (ADR 0029 §3, §5)
        pinned=run.pinned,
        # A model id and a temperature are measurements of the system and cross
        # on their own merit. `base_url` is the client's topology, so it — and
        # only it — is kept back, by the same rule and with the same `unknown`
        # outcome as a withheld artifact. No `Disclosure` releases it: one
        # special field, one existing rule, no new mechanism. (ADR 0005 §2)
        target_config=run.target_config.redacted(),
        judge_config=run.judge_config.redacted(),
        redacted=True,
        # Carried: redaction never widens, and a projection that lost its
        # declaration by being redacted again would read as a document that
        # names things. (ADR 0034 §8)
        projected=run.projected,
        # Carried, not dropped. Which digline wrote a document is what makes a
        # strange file supportable, and withholding it would buy no secrecy —
        # it names our own instrument, never the end company. (ADR 0014 §3)
        digline_version=run.digline_version,
        # A run key — a timestamp and a config hash — so it carries no payload
        # and travels. Withholding it would hide from a reader that the answers
        # were replayed, which is the one thing this field exists to say.
        rejudged_from=run.rejudged_from,
        # The committing party's own string, as `suite` is, and digline's words.
        rejudged_from_suite=run.rejudged_from_suite,
        # digline's words, both.
        rejudged_only=run.rejudged_only,
        answers=run.answers,
        # When a person signed this off is a fact about our own process, not
        # about the end company's data, so it travels like `digline_version`.
        promoted_at=run.promoted_at,
        # And so is when it was resumed: the legs of our own instrument, never
        # anything about what it measured. (ADR 0018 §3)
        resumed_at=run.resumed_at,
        # A count of our own judge calls, never anything about what was judged.
        # (ADR 0024 §9)
        judge_samples=run.judge_samples,
        # Carried in clear. A run total is the software house's own invoice for
        # its own run: it names no case, no request and nobody, and world 2 is
        # defined by needing the signal without holding the data. The *per-call*
        # counts are payload and go with the responses above, which is why the
        # split is by grain and not by field. (ADR 0025 §8)
        usage=run.usage,
        # Carried in clear, names and all: they come from the perimeter the
        # artifacts and pinned paths already cross from. (ADR 0052, the field on
        # the run, condition 3) That holds for a redacted document and not for
        # a projected one, where those paths are tokens: `project` tokenises
        # these names too, as `module_name`. (#712)
        modules_unchecked=run.modules_unchecked,
        # Carried, for `promoted_at`'s reason: who left which case out of the
        # reference, and when, is a fact about our own process. A case id
        # crosses a redaction as every case id does, and the person is the
        # committing party's own mark; a projection tokenises both. (ADR 0065)
        excluded_at_promotion=run.excluded_at_promotion,
        # Carried for the same reason: a person's acceptance at the promotion
        # is a fact about our own process. (ADR 0067 §6)
        accepted_contradictions=run.accepted_contradictions,
        # Carried in clear, as `usage` is: numbers, under names the suite's
        # code declares. The per-answer timings are payload and go with the
        # responses above. (ADR 0077 §3)
        timings=run.timings,
        # And how long it took, for the same reason. (ADR 0088 §2)
        duration=run.duration,
        # Carried: a mark about our own process, ids a redaction carries as
        # every case id, and numbers. (ADR 0076 §2)
        partial=run.partial,
    )


def without_responses(run: Run) -> Run:
    """The same run with the target's answers removed entirely.

    What `promote_baseline` writes. `<tenant>/baselines/` is **committed**, so
    promoting a run with recording on would put the model's answers into git as
    a side effect of the most routine action in the product — in the repository
    of a software house that may hold no right to keep that end company's data.

    Removed rather than withheld, unlike redaction: a withheld marker says *this
    document kept something back*, and a baseline kept nothing back — it is a
    reference of verdicts and never had answers to keep. Nothing is lost either,
    because a replay reads a stored **run**. (ADR 0015 §5)
    """
    if not any(case.responses for case in run.results):
        return run
    return replace(
        run,
        results=tuple(replace(case, responses=()) for case in run.results),
    )


def _verdict_to_dict(verdict: Verdict, *, redacted: bool) -> dict[str, object]:
    verdict = _as_recorded(verdict)
    payload: dict[str, object] = {
        "assertion": verdict.score.name,
        "assertion_id": verdict.assertion_id,
        "score": None if verdict.score.score is None else _num(verdict.score.score),
        "status": verdict.status,
        "threshold": _num(verdict.threshold),
        "metadata": canonical(verdict.score.metadata),
    }
    # Omitted where none was declared, so that a `0` written is a `0` declared.
    # (#1062, ADR 0080 §2)
    if verdict.tolerance is not None:
        payload["tolerance"] = _num(verdict.tolerance)
    # Absent when there is one sample, never `null`: an unsampled check records
    # nothing, so a run file from a suite left at `samples=1` is byte for byte
    # the file that suite produced before ADR 0006. (ADR 0006 §4)
    if verdict.score.sampled:
        payload["samples"] = [_num(value) for value in verdict.score.samples]
        assert verdict.score.sample_min is not None
        assert verdict.score.sample_max is not None
        payload["sample_min"] = _num(verdict.score.sample_min)
        payload["sample_max"] = _num(verdict.score.sample_max)
        # Beside the samples it qualifies, and only when true: every verdict
        # whose samples are judgements writes the document it wrote before.
        # (ADR 0024 §6.5)
        if verdict.score.sample_means:
            payload["sample_means"] = True
    # Only where a sample errored, so a run with none writes what it wrote at
    # 25. Beside the samples where there are any; on a fold that refused for
    # disagreement, beside `metadata["scores"]`. (ADR 0080 §3)
    if verdict.score.errored_at:
        payload["errored_at"] = list(verdict.score.errored_at)
    # The same, for the samples the check did not apply to. (ADR 0092 §4)
    if verdict.score.not_applicable_at:
        payload["not_applicable_at"] = list(verdict.score.not_applicable_at)
    # Omitted, not emptied: a redacted document must carry nothing from which
    # the reason could be guessed, not even its length.
    if not redacted:
        payload["reason"] = verdict.reason
    # Written only when true, the canary's convention: a suite with no judged
    # check writes the document it wrote before, and a key named for a
    # vocabulary would invite a reader to look for values it never holds.
    # (ADR 0024 §6.4)
    if verdict.judged:
        payload["judged"] = True
    # Absent where no width is declared, never `null`: a check that declares
    # none writes the document it wrote before schema 20. (ADR 0050)
    if verdict.floor_standard_errors is not None:
        payload["floor_standard_errors"] = _num(verdict.floor_standard_errors)
    # Absent is *not recorded*, the word a verdict written before schema 22
    # reads as, and a projection never takes for digline's. (ADR 0034 §17.5)
    if verdict.origin is not None:
        payload["origin"] = verdict.origin
    # Absent is *not recorded*, which is every verdict before schema 25 and
    # every check digline has no word for; nothing is guessed from a name.
    # (ADR 0067 §1 (d), as noted 2026-11-22)
    if verdict.check_type is not None:
        payload["check_type"] = verdict.check_type
    # Absent on a per-case verdict and on every aggregate before 26, which is
    # *not recorded*: `compare()` then says the delta as before. (ADR 0078 §1)
    if verdict.over is not None:
        payload["over"] = verdict.over
    return payload


def _refuse_what_redaction_omits(
    raw: Mapping[str, Any], field: str, where: str
) -> None:
    """Refuse a document that declares itself redacted and still carries a
    field redaction omits.

    In a redacted document the payload fields are absent, not emptied
    (decision 9), and every digline that ever wrote one omitted them. The
    reader does not read them on a redacted run, so before this a plain run
    whose flag said `true` lost every reason in silence — and promoting it
    committed a baseline declaring itself redacted with the run's metadata
    still in it. (#379)

    **What this cannot verify:** metadata and artifact text. A `Disclosure`
    declared in code may legitimately let a score's or a run's metadata cross,
    and an artifact's text, so either present under `"redacted": true` is a
    legal shape, and nothing in the document tells it from a plain run's. Only
    the reasons, which no `Disclosure` field covers, are checked here. The
    refusal names the field, never its text.
    """
    if field in raw:
        raise DocumentRefusedError(
            f"{where} carries {field!r}, but the run declares itself redacted: "
            "a redacted document omits it, so this file is not what its flag "
            "says"
        )


def _required(raw: Mapping[str, Any], key: str, where: str) -> Any:
    """Read a mandatory field, naming it when it is absent.

    No silent fallbacks. A default here would defeat the reason
    `SCHEMA_VERSION` exists: a file missing a field is a file this version
    cannot interpret, and reading it as if it could is exactly how a comparison
    ends up meaningless while staying syntactically valid. A tolerance quietly
    read as `0.0`, for instance, turns every recorded drift into a regression.
    """
    if key not in raw:
        raise ValueError(f"{where} is missing the mandatory field {key!r}")
    return raw[key]


def _verdict_from_dict(raw: Mapping[str, Any], *, redacted: bool) -> Verdict:
    where = "verdict"
    if redacted:
        _refuse_what_redaction_omits(raw, "reason", where)
    raw_score = _required(raw, "score", where)
    # Read together, and left absent together. A half-present interval is
    # refused by `Score` rather than repaired here: the missing half is not
    # derivable, and a noise floor quietly built from one end would admit
    # movement in a direction nobody measured.
    samples = _declared_samples(raw, where)
    verdict = Verdict(
        score=Score(
            name=str(_required(raw, "assertion", where)),
            # `null` is how an errored verdict writes no score; anything else
            # is a number or a refusal. (#379)
            score=None
            if raw_score is None
            else _number_from(raw_score, "score", where),
            metadata=dict(cast(Mapping[str, object], raw.get("metadata") or {})),
            samples=samples,
            sample_min=_optional_number(raw, "sample_min", where),
            sample_max=_optional_number(raw, "sample_max", where),
            sample_means=_sample_means(raw),
            errored_at=_sample_indices(raw, "errored_at", where),
            not_applicable_at=_sample_indices(raw, "not_applicable_at", where),
        ),
        threshold=declared_number(raw, "threshold", where),
        # Absent is *none declared*, `None`, which the step from 25 makes of
        # every `0` written before 26; a `0` written is a `0` declared. (#1062,
        # ADR 0080 §2)
        tolerance=_declared_tolerance(raw, where),
        status=_status_from(raw, where),
        # A redacted document has no `reason` to read; the marker keeps the
        # reconstructed verdict valid without inventing content. One that
        # still carries it is refused above, never silently emptied.
        reason=REDACTED if redacted else str(_required(raw, "reason", where)),
        assertion_id=str(_required(raw, "assertion_id", where)),
        # Absent is *not recorded as judged*, which is true of every verdict
        # written before 12, and nothing is guessed from a check's name.
        judged=_optional_flag(raw, "judged", where),
        floor_standard_errors=_declared_width(raw, where),
        origin=_origin_from(raw, where),
        check_type=_check_type_from(raw, where),
        over=_over_from(raw, where),
    )
    return _read_as_not_applicable(verdict) if _checked_nothing(verdict) else verdict


def _checked_nothing(verdict: Verdict) -> bool:
    """Whether this is the pass an `EachStep` recorded before schema 27 where
    its rule applied to no step.

    Only where digline wrote the metadata: a key of the same name on a suite's
    own check means what the suite says it means. Over several samples the
    count is a mean, so only a zero says the rule applied in none of them.
    (ADR 0092 §9)
    """
    checked = verdict.score.metadata.get(STEPS_CHECKED)
    return (
        verdict.status == "pass"
        and verdict.origin == "builtin"
        and isinstance(checked, int | float)
        and not isinstance(checked, bool)
        and checked == 0
        and all(score == 1.0 for score in (verdict.score.score, *verdict.score.samples))
    )


def _read_as_not_applicable(verdict: Verdict) -> Verdict:
    """That pass, as the word it would be recorded under now. What it held is
    kept beside it, so `_as_recorded` can write it back. (ADR 0092 §9)"""
    score = verdict.score
    return replace(
        verdict,
        status="not_applicable",
        score=Score(
            name=score.name,
            score=None,
            metadata=score.metadata,
            errored_at=score.errored_at,
        ),
        recorded_pass=RecordedPass(len(score.samples), score.sample_means),
    )


def _as_recorded(verdict: Verdict) -> Verdict:
    """`verdict` as its document held it: the inverse of the reading above, and
    the verdict itself everywhere else. (ADR 0092 §9)"""
    was = verdict.recorded_pass
    if was is None:
        return verdict
    bound = 1.0 if was.samples else None
    return replace(
        verdict,
        status="pass",
        score=replace(
            verdict.score,
            score=1.0,
            samples=(1.0,) * was.samples,
            sample_min=bound,
            sample_max=bound,
            sample_means=was.sample_means,
        ),
        recorded_pass=None,
    )


def _over_from(raw: Mapping[str, Any], where: str) -> str | None:
    """The identity an aggregate counted, or absent for *not recorded*. A
    non-empty string; its form, a digest, is held where a projection would
    cross it. (ADR 0078 §1)"""
    value = raw.get("over")
    if value is None:
        return None
    if isinstance(value, str) and value:
        return value
    raise ValueError(f"{where}: `over` is not a non-empty string")


def _declared_tolerance(raw: Mapping[str, Any], where: str) -> float | None:
    """A verdict's tolerance: `declared_number`'s rule where it is written, and
    `None` where it is not. Not a silent fallback, which `_required` warns
    against: at 26 an absent tolerance is a statement, *none declared*, which
    `migrate` made of every `0` written before 26. (#1062, ADR 0080 §2)"""
    return _optional_number(raw, "tolerance", where)


def _check_type_from(raw: Mapping[str, Any], where: str) -> CheckType | None:
    """One of `CheckType`'s words, or absent for *not recorded*. Anything else
    is refused by the field's name, never by what the file holds, as `origin`
    is: a projection crosses the word in clear. (ADR 0067 §1 (d))"""
    value = raw.get("check_type")
    if value is None:
        return None
    if isinstance(value, str) and value in CHECK_TYPES:
        return cast(CheckType, value)
    raise ValueError(
        f"{where}: `check_type` is not one of digline's words for a check's type"
    )


def _origin_from(raw: Mapping[str, Any], where: str) -> Origin | None:
    """`builtin`, `foreign`, or absent for *not recorded*. Anything else is
    refused by the field's name, never by what the file holds. (ADR 0034
    §17.3; #350)"""
    value = raw.get("origin")
    if value is None:
        return None
    if value == "builtin" or value == "foreign":
        return value
    raise ValueError(
        f"{where}: `origin` is not one of digline's two words for who wrote a "
        "verdict's metadata, builtin or foreign"
    )


#: Read off the type, as `_ERROR_KINDS` is.
_STATUSES: frozenset[str] = frozenset(get_args(Status.__value__))


def _status_from(raw: Mapping[str, Any], where: str) -> Status:
    """One of digline's four words, and anything else refused by name. Left
    to `Verdict`, a word it does not know was repeated in the refusal, and a
    refusal names the field, never what the file holds. (#350)"""
    word = _required(raw, "status", where)
    if not isinstance(word, str) or word not in _STATUSES:
        raise DocumentRefusedError(
            f"{where}: 'status' is not one of {', '.join(sorted(_STATUSES))}"
        )
    return cast(Status, word)


def _declared_width(raw: Mapping[str, Any], where: str) -> float | None:
    """`floor_standard_errors` where it is written, and only as a width.

    Absent is *declared none*. A `null` is refused rather than read as absent:
    the writer never puts one there, so a document that does was not written
    by digline as it stands. (ADR 0050)
    """
    if "floor_standard_errors" not in raw:
        return None
    value = raw["floor_standard_errors"]
    if value is None or floor_width_refusal(value) is not None:
        # Named, never repeated: what the file holds stays out. (#350)
        raise DocumentRefusedError(
            f"{where}: 'floor_standard_errors' is written only as a positive "
            "finite number"
        )
    return float(cast(float, value))


def _sample_means(raw: Mapping[str, Any]) -> bool:
    """`sample_means`, where it is written, and only as `true`.

    Absent is *not stamped* — never *these are judgements*. A document written
    at 13 stamps every fold of folds, so there the two coincide; one migrated
    from 12 holds unstamped folds the step could not derive, and the shape
    reading carries that difference by pairing. The key is written only when
    true, so anything else in it is refused by name rather than read as either.
    (ADR 0024 §6.5)
    """
    if "sample_means" not in raw:
        return False
    if raw["sample_means"] is not True:
        raise ValueError(
            f"verdict: 'sample_means' is written only as true, got "
            f"{raw['sample_means']!r}"
        )
    return True


def _sample_indices(raw: Mapping[str, Any], key: str, where: str) -> tuple[int, ...]:
    """The samples a score leaves out, under `errored_at` or
    `not_applicable_at`, or `()` where the key is absent: none was, or the
    document was written before the schema that records it, 26 for the first
    and 27 for the second. Anything but a non-empty list of integers is refused
    by name. (ADR 0080 §3, ADR 0092 §4)"""
    if key not in raw:
        return ()
    value = raw[key]
    if (
        not isinstance(value, list)
        or not value
        or not all(
            isinstance(i, int) and not isinstance(i, bool)
            for i in cast(list[object], value)
        )
    ):
        raise ValueError(
            f"{where}: {key!r} is a non-empty list of sample indices, got {value!r}"
        )
    return tuple(cast(list[int], value))


def run_to_dict(run: Run) -> dict[str, object]:
    return {
        "schema_version": SCHEMA_VERSION,
        "tenant": run.tenant,
        "environment": run.environment,
        "redacted": run.redacted,
        "projected": run.projected,
        "suite": run.suite,
        "config_hash": run.config_hash,
        "created_at": run.created_at,
        "git_commit": run.git_commit,
        "metadata": canonical(run.metadata),
        "results": [case_to_dict(case, redacted=run.redacted) for case in run.results],
        "aggregate": [
            _verdict_to_dict(v, redacted=run.redacted) for v in run.aggregate
        ],
        "artifacts": {
            path: _artifact_to_dict(item)
            for path, item in sorted(run.artifacts.items())
        },
        "target_config": config_to_dict(run.target_config),
        "judge_config": config_to_dict(run.judge_config),
        # Absent when nothing is pinned, which is the common case and is what a
        # document written before schema 16 already says. Sorted, so the document
        # does not record the order somebody typed.
        **({"pinned": sorted(run.pinned)} if run.pinned else {}),
        # Absent rather than empty, like every other unrecorded thing in this
        # document: `""` would be a value where there is none, and a migrated
        # file is exactly the case that has none (ADR 0014 §2).
        **({"digline_version": run.digline_version} if run.digline_version else {}),
        # Absent on a run that measured, present on a replay. Absent is the
        # ordinary case, so the ordinary document is unchanged. (ADR 0015 §6)
        **({"rejudged_from": run.rejudged_from} if run.rejudged_from else {}),
        # Absent where that run is of this suite. (ADR 0083 §4)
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
        # Each absent where there is nothing to say. (ADR 0067 §1 (d); ADR 0089
        # §2)
        **({} if run.rejudged_only is None else {"rejudged_only": run.rejudged_only}),
        **({} if run.answers is None else {"answers": run.answers}),
        # Present only on a baseline, and only on one promoted by a caller that
        # supplied the time. Absent is both "this is a run" and "nobody
        # recorded it", and neither is a date. (ADR 0014 §3)
        **({"promoted_at": run.promoted_at} if run.promoted_at else {}),
        # Absent on a run nobody resumed, which is almost every run. Absent is
        # *not resumed*, and it is never an invented time. (ADR 0018 §3)
        **({"resumed_at": list(run.resumed_at)} if run.resumed_at else {}),
        # Absent on every run that did not measure the judge's range, which is
        # all of them but one kind of replay, so no other document moves.
        # (ADR 0024 §9)
        **({"judge_samples": run.judge_samples} if run.judge_samples else {}),
        # Absent where nothing recorded it, which is every document written
        # before schema 14 and every `Run` built by hand. Absent is *not
        # recorded* and never a run that consumed nothing. (ADR 0025 §7)
        **({"usage": _run_usage_to_dict(run.usage)} if run.usage is not None else {}),
        # Absent where nothing recorded it, on `usage`'s rule: absent is *not
        # recorded* and never zero names. (ADR 0052)
        **(
            {"modules_unchecked": list(run.modules_unchecked)}
            if run.modules_unchecked is not None
            else {}
        ),
        # Absent on a run and on a reference promoted whole, which is what a
        # document before schema 24 says: absent is *nothing excluded*.
        # (ADR 0065 §1)
        **(
            {
                "excluded_at_promotion": [
                    {"case_id": item.case_id, "by": item.by, "at": item.at}
                    for item in run.excluded_at_promotion
                ]
            }
            if run.excluded_at_promotion
            else {}
        ),
        # Absent on a run and on a reference that accepted none, which is what
        # a document before schema 25 says: absent is *nothing accepted*.
        # (ADR 0067 §6)
        **(
            {
                "accepted_contradictions": [
                    _accepted_to_dict(item) for item in run.accepted_contradictions
                ]
            }
            if run.accepted_contradictions
            else {}
        ),
        # Absent where the suite declares no timing, which is what a document
        # before schema 26 says: absent is *not recorded*. (ADR 0077 §3)
        **(
            {"timings": _timings_to_dict(run.timings)}
            if run.timings is not None
            else {}
        ),
        # Absent is *not recorded*. (ADR 0088 §2)
        **(
            {}
            if run.duration is None
            else {"duration": _duration_to_dict(run.duration)}
        ),
        # Absent on a run of the suite, which is what a document before schema
        # 26 says: absent is *a run of the suite*. (ADR 0076 §2)
        **(
            {"partial": partial_to_dict(run.partial)} if run.partial is not None else {}
        ),
    }


def _timings_to_dict(timings: Mapping[str, TimingSummary]) -> dict[str, object]:
    return {
        name: {
            "samples": summary.samples,
            "median_ms": _num(summary.median_ms),
            "max_ms": _num(summary.max_ms),
        }
        for name, summary in sorted(timings.items())
    }


def _timings_from(raw: object) -> dict[str, TimingSummary]:
    """A run's `timings`, read strictly: an object of objects, each with a
    count and two numbers. A null is refused, as every absent-as-not-recorded
    key is. (ADR 0077 §3)"""
    if not isinstance(raw, Mapping):
        raise DocumentRefusedError(
            f"the run's 'timings' is a JSON {_json_type(raw)}, not an object"
        )
    summary: dict[str, TimingSummary] = {}
    for name, entry in cast("Mapping[str, object]", raw).items():
        if not isinstance(entry, Mapping):
            raise DocumentRefusedError(
                f"a timing in the run's 'timings' is a JSON {_json_type(entry)}, "
                "not an object"
            )
        held = cast("Mapping[str, Any]", entry)
        summary[str(name)] = TimingSummary(
            samples=declared_integer(held, "samples", "a timing of the run"),
            median_ms=declared_number(held, "median_ms", "a timing of the run"),
            max_ms=declared_number(held, "max_ms", "a timing of the run"),
        )
    return summary


def _accepted_to_dict(item: AcceptedContradiction) -> dict[str, object]:
    return {
        "case_id": item.case_id,
        "check": item.check,
        "direction": item.direction,
        "agreement": {"against": item.against, "judgements": item.judgements},
        "by": item.by,
        "at": item.at,
    }


def _accepted_from(raw: object) -> tuple[AcceptedContradiction, ...]:
    """`accepted_contradictions` back. Called only where the key is present,
    so a null is refused. Each entry holds its six keys and nothing else.
    (ADR 0067 §6)"""
    if not isinstance(raw, list):
        raise ValueError(
            f"run: accepted_contradictions is {raw!r}, which is not a list"
        )
    found: list[AcceptedContradiction] = []
    for entry in cast(list[object], raw):
        if not isinstance(entry, Mapping):
            raise ValueError(
                f"run: an entry of accepted_contradictions is {entry!r}, which "
                "is not an accepted contradiction"
            )
        fields = cast(Mapping[str, object], entry)
        keys = {"case_id", "check", "direction", "agreement", "by", "at"}
        agreement = fields.get("agreement")
        counts: Mapping[str, object] = (
            cast(Mapping[str, object], agreement)
            if isinstance(agreement, Mapping)
            else {}
        )
        if (
            set(fields) != keys
            or not all(
                isinstance(fields[k], str)
                for k in ("case_id", "check", "direction", "by", "at")
            )
            or set(counts) != {"against", "judgements"}
            or not all(
                isinstance(v, int) and not isinstance(v, bool) for v in counts.values()
            )
        ):
            raise ValueError(
                "run: an entry of accepted_contradictions holds "
                f"{sorted(fields)!r}; it holds case_id, check, direction, by and "
                "at, strings, and agreement, two counts"
            )
        direction = str(fields["direction"])
        if direction not in ("passed_no", "failed_yes"):
            raise ValueError(
                f"run: an accepted contradiction's direction is {direction!r}: "
                "it is passed_no or failed_yes"
            )
        found.append(
            AcceptedContradiction(
                case_id=str(fields["case_id"]),
                check=str(fields["check"]),
                direction=direction,
                against=cast(int, counts["against"]),
                judgements=cast(int, counts["judgements"]),
                by=str(fields["by"]),
                at=str(fields["at"]),
            )
        )
    return tuple(found)


def config_to_dict(config: SystemConfig) -> dict[str, object]:
    """Absent rather than emptied, like every other payload field.

    Public alongside `case_to_dict`, and for the same reason: the journal
    records the configuration a run declared and the identity it observed, and
    it records them with the document's own serializer. (ADR 0017 §3)

    `{}` is what a run written before ADR 0005 gains on migration, and says
    nothing of what was declared. From schema 27 `reported` is written on both
    sides of every run, and does. (ADR 0084 §3)
    """
    payload: dict[str, object] = {}
    if config.identities:
        payload["identities"] = list(config.identities)
    if config.values:
        payload["values"] = {key: config.values[key] for key in sorted(config.values)}
    if config.withheld:
        payload["withheld"] = sorted(config.withheld)
    # Written whenever recorded, empty included: an empty set is *recorded,
    # and none of the keys is digline's*, and absent is *not recorded*. (ADR
    # 0034 §17.2)
    if config.named is not None:
        payload["named"] = sorted(config.named)
    if config.reported is not None:
        payload["reported"] = config.reported
    # Written empty too: empty is *unreviewed*, absent is *not recorded*.
    if config.reviewed is not None:
        payload["reviewed"] = list(config.reviewed)
    return payload


def config_from_dict(
    raw: Mapping[str, Any], where: str, *, projected: bool = False
) -> SystemConfig:
    """Straight into the value, which does the checking.

    A document is written by whoever holds it, not only by this code, so what
    `SystemConfig` refuses on construction it refuses on the way in too.
    `projected` is the run's, handed down: the configuration does not write it.
    """
    values = cast(Mapping[str, ConfigValue], raw.get("values") or {})
    try:
        return SystemConfig(
            values=dict(values),
            withheld=frozenset(
                str(key) for key in cast(Sequence[Any], raw.get("withheld") or ())
            ),
            identities=tuple(
                str(label) for label in cast(Sequence[Any], raw.get("identities") or ())
            ),
            projected=projected,
            named=_named_from(raw.get("named"), where),
            # `SystemConfig` refuses a word that is not one of the four.
            reported=cast("ConfigSource | None", raw.get("reported")),
            reviewed=_reviewed_from(raw.get("reviewed"), where),
        )
    except ValueError as exc:
        raise ValueError(f"{where}: {exc}") from exc


def _named_from(raw: object, where: str) -> frozenset[str] | None:
    """`named` as the document wrote it: absent is not recorded, and anything
    but a list of strings is refused rather than read as some other set."""
    if raw is None:
        return None
    if not isinstance(raw, list) or not all(
        isinstance(key, str) for key in cast(list[object], raw)
    ):
        raise ValueError(f"{where}: `named` must be a list of keys, not {raw!r}")
    return frozenset(cast(list[str], raw))


def _one_word(raw: Mapping[str, Any], key: str, words: frozenset[str]) -> str | None:
    """A key that holds one of digline's words, or is absent. `in`, for
    `usage`'s reason: a null is neither."""
    if key not in raw:
        return None
    value: object = raw[key]
    if not isinstance(value, str) or value not in words:
        raise ValueError(f"run: `{key}` must be one of {', '.join(sorted(words))}")
    return value


def _source_suite_from(raw: object) -> SourceSuite:
    """`rejudged_from_suite` as the document wrote it, refused in any other
    shape. (ADR 0083 §4)"""
    held = cast("dict[str, object]", raw if isinstance(raw, dict) else {})
    suite, verified = held.get("suite"), held.get("verified")
    if not isinstance(suite, str) or not isinstance(verified, list):
        raise ValueError(
            "run: `rejudged_from_suite` must be an object with `suite`, a name, "
            "and `verified`, a list"
        )
    if not all(isinstance(word, str) for word in cast(list[object], verified)):
        raise ValueError("run: `rejudged_from_suite.verified` must be a list of words")
    # `SourceSuite` refuses a word that is not one of the two.
    return SourceSuite(suite, tuple(cast("list[IdentityField]", verified)))


def config_of_both_legs(earlier: SystemConfig, later: SystemConfig) -> SystemConfig:
    """What a run of two legs records of a configuration the application reports.

    The later leg's, reviewed as far as both were: `expect_config` is outside
    `config_hash`, so it may change between two legs, and the run holds the
    answers of both. The earlier leg's where the later heard no answer, because
    it had no call left to make. (ADR 0084 §4)
    """
    if later.reported == "answer" and not later.recorded:
        return earlier if earlier.recorded else later
    if earlier.reviewed is None or later.reviewed is None:
        return later
    both = set(earlier.reviewed) & set(later.reviewed)
    return replace(later, reviewed=tuple(both))


def _reviewed_from(raw: object, where: str) -> tuple[str, ...] | None:
    """`reviewed` as the document wrote it, refused in any other shape: a
    string would be read as a tuple of its characters."""
    if raw is None:
        return None
    if not isinstance(raw, list) or not all(
        isinstance(key, str) for key in cast(list[object], raw)
    ):
        raise ValueError(f"{where}: `reviewed` must be a list of keys")
    return tuple(cast(list[str], raw))


def _artifact_to_dict(artifact: Artifact) -> dict[str, object]:
    """Whatever is left after redaction, and nothing standing in for the rest.

    Absent rather than emptied, like every other payload field in this document
    (fixed decision 9): a withheld artifact carries neither `sha` nor `text`,
    and `withheld` is what tells a reader that it was kept back rather than
    never there. An empty string would be a value where there is none.
    """
    payload: dict[str, object] = {}
    if artifact.sha:
        payload["sha"] = artifact.sha
    if artifact.withheld:
        payload["withheld"] = True
    if artifact.text is not None:
        payload["text"] = artifact.text
    return payload


def _artifact_from_dict(raw: Mapping[str, Any], path: str) -> Artifact:
    where = ("artifact ", NameRef("artifact_path", path))
    text = raw.get("text")
    withheld = _optional_flag(raw, "withheld", where)
    sha = raw.get("sha")
    if sha is None and not withheld:
        raise ValueError(_at_where(where, " is missing 'sha'"))
    return Artifact(
        sha="" if sha is None else str(sha),
        text=None if text is None else str(text),
        withheld=withheld,
    )


def case_to_dict(case: CaseResult, *, redacted: bool) -> dict[str, object]:
    """One case as the document holds it.

    Public because the journal writes its case records with it (ADR 0017 §3).
    Two serializers for one value is how a journal and a run file start to
    disagree about a sampled verdict, and the disagreement would surface as a
    resumed run whose reused half is subtly not what it would have been.
    """
    payload: dict[str, object] = {
        "case_id": case.case_id,
        "suspended": case.suspended is not None,
        "verdicts": [_verdict_to_dict(v, redacted=redacted) for v in case.verdicts],
    }
    # The *fact* of suspension travels — a reader must see that coverage shrank.
    # The stated reason does not: it is payload, omitted rather than emptied.
    if case.suspended is not None and not redacted:
        payload["suspended_reason"] = case.suspended
    # Absent unless the suite asked for them, which is what keeps a run file
    # from a suite that did not opt in byte for byte the file it was before
    # ADR 0015 existed.
    if case.responses:
        payload["responses"] = [_response_to_dict(r) for r in case.responses]
    # Written only when true. Otherwise the flag would be added to every case of
    # every committed baseline in the world to say what its absence already
    # says, and a suite with no canary would stop producing the bytes it
    # produced before. (ADR 0016 §9)
    if case.canary:
        payload["canary"] = True
    # Written only when present, for the canary's reason one line up. The answer
    # the case carries is not a field of this value and so cannot be written.
    # (ADR 0024 §9)
    if case.calibration is not None:
        payload["calibration"] = {
            "check": case.calibration.check,
            "assertion_id": case.calibration.assertion_id,
            "low": _num(case.calibration.low),
            "high": _num(case.calibration.high),
        }
    # Written only when present, for the calibration's reason. The answer and
    # its input are not fields of this value and so cannot be written. Absent
    # on every other case, and on every document before 23. (ADR 0059 §1)
    if case.reviewed is not None:
        payload["reviewed"] = reviewed_to_dict(case.reviewed)
    # Written only when present: absent is a case that did not error at the
    # target or the mapper, and a document before 21. (#425)
    if case.error_kind is not None:
        payload["error_kind"] = case.error_kind
    # Written only when present: absent is a case with no mark or no group,
    # and every document before 26. The journal writes its case lines with
    # this function, so it holds them too. (ADR 0078 §1)
    if case.label is not None:
        payload["label"] = case.label
    if case.group is not None:
        payload["group"] = case.group
    # Absent is *not recorded*; a case that called no judge writes its zero.
    # (ADR 0088 §2)
    if case.judge_time is not None:
        payload["judge_time"] = _judge_time_to_dict(case.judge_time)
    return payload


def _judge_time_to_dict(time: JudgeTime) -> dict[str, object]:
    if time.median_ms is None or time.max_ms is None:
        return {"samples": time.samples}
    return {
        "samples": time.samples,
        "median_ms": _num(time.median_ms),
        "max_ms": _num(time.max_ms),
    }


def _judge_time_from(raw: Mapping[str, Any], where: str) -> JudgeTime | None:
    if "judge_time" not in raw:
        return None
    found = raw["judge_time"]
    if not isinstance(found, Mapping):
        raise ValueError(f"{where}: `judge_time` is not an object")
    held = cast(Mapping[str, Any], found)
    inside = f"{where} judge_time"
    samples = declared_integer(held, "samples")
    if samples == 0 and not {"median_ms", "max_ms"} & set(held):
        return JudgeTime(0)
    return JudgeTime(
        samples,
        declared_number(held, "median_ms", inside),
        declared_number(held, "max_ms", inside),
    )


def _duration_to_dict(duration: Duration) -> dict[str, object]:
    return {
        "wall_ms": _num(duration.wall_ms),
        "target_ms": _num(duration.target_ms),
        # Absent where a judge kept no time: not recorded, never a zero.
        **(
            {}
            if duration.judges_ms is None
            else {"judges_ms": _num(duration.judges_ms)}
        ),
        "legs_timed": duration.legs_timed,
        "left_out": duration.left_out,
    }


def _duration_from(raw: object) -> Duration:
    if not isinstance(raw, Mapping):
        raise ValueError("run: `duration` is not an object")
    held = cast(Mapping[str, Any], raw)
    where = "run duration"
    return Duration(
        wall_ms=declared_number(held, "wall_ms", where),
        target_ms=declared_number(held, "target_ms", where),
        judges_ms=(
            None
            if "judges_ms" not in held
            else declared_number(held, "judges_ms", where)
        ),
        legs_timed=declared_integer(held, "legs_timed"),
        left_out=declared_integer(held, "left_out"),
    )


def reviewed_to_dict(reviewed: Reviewed) -> dict[str, object]:
    """A reviewed answer's record in the run, each key written only where it
    says something (ADR 0067 §1, §2, §4, schema 25):

    - `check` and `assertion_id`, for an answer about one check; absent for one
      about the whole answer, which writes `judged` instead, and `failing`
      where the person expected some to fail;
    - `good`, the verdict the gate holds; absent while the answer awaits it;
    - `revised` and `held_out`, written only where they are true.

    So every document written before 25 is read as what it was: a blind
    verdict, held in, about its check."""
    payload: dict[str, object] = {}
    if reviewed.check is not None:
        payload["check"] = reviewed.check
        payload["assertion_id"] = reviewed.assertion_id
    else:
        payload["judged"] = list(reviewed.judged)
        if reviewed.failing:
            payload["failing"] = list(reviewed.failing)
        if reviewed.blind_failing:
            payload["blind_failing"] = list(reviewed.blind_failing)
    if reviewed.good is not None:
        payload["good"] = reviewed.good
    if reviewed.revised:
        payload["revised"] = True
    if reviewed.held_out:
        payload["held_out"] = True
    return payload


def usage_to_dict(usage: Usage) -> dict[str, object]:
    """The counts, with the cache fields absent where they are zero.

    Absent is not a third meaning here, unlike everywhere else in this
    document: the two cache counts *default* to zero on `Usage`, so a provider
    that reports no cached tier and one that reports zero cached tokens are the
    same record and read back the same. `input_tokens` and `output_tokens` are
    always written — they have no default, and a call that reported usage
    reported those two.
    """
    payload: dict[str, object] = {
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
    }
    if usage.cache_read_tokens:
        payload["cache_read_tokens"] = usage.cache_read_tokens
    if usage.cache_write_tokens:
        payload["cache_write_tokens"] = usage.cache_write_tokens
    # Written whenever it was **reported**, zero included: a `0` a provider
    # gave is a measurement, and dropping it as a default would turn *this
    # reply did no thinking* into *nobody said*. Absent is the third state and
    # means not reported. (ADR 0026 §1)
    if usage.thinking_tokens is not None:
        payload["thinking_tokens"] = usage.thinking_tokens
    return payload


def usage_from_dict(raw: object, where: str) -> Usage:
    """The counts back, refusing anything that is not a record of them.

    Strict about `null` on purpose. A `"usage": null` that quietly became
    *nothing was counted* would be the asymmetry the 0.15.x delta-pass found on
    `status`, where an explicit null was indistinguishable from an omitted key
    and read as success. Absent is the absence here; null is a malformed file.
    """
    if not isinstance(raw, Mapping):
        raise ValueError(
            f"{where}: usage is {raw!r}, which is not a record of token counts"
        )
    counts = cast(Mapping[str, Any], raw)
    thinking = counts.get("thinking_tokens")
    if "thinking_tokens" in counts and thinking is None:
        raise ValueError(
            f"{where}: 'thinking_tokens' is null: a provider that reported no "
            "split omits the key, and null is a document saying nothing where "
            "absence already says it"
        )
    return Usage(
        input_tokens=declared_integer(counts, "input_tokens", where),
        output_tokens=declared_integer(counts, "output_tokens", where),
        # Absent is 0, which is how `usage_to_dict` writes a zero. `null` is
        # refused rather than read as 0: no digline ever wrote one here. (#379)
        cache_read_tokens=(
            0
            if "cache_read_tokens" not in counts
            else declared_integer(counts, "cache_read_tokens", where)
        ),
        cache_write_tokens=(
            0
            if "cache_write_tokens" not in counts
            else declared_integer(counts, "cache_write_tokens", where)
        ),
        # `or 0` would read a reported zero as absent and vice versa, which is
        # the one distinction this field exists for.
        thinking_tokens=(
            None
            if thinking is None
            else declared_integer(counts, "thinking_tokens", where)
        ),
    )


def totals_to_dict(totals: CallTotals) -> dict[str, object]:
    """One line of the bill.

    `calls`, `counted` and `spent_usd` are written even at zero: they are what
    makes the line self-describing, and a line that had to be reconstructed
    from which keys are missing is not a bill. The token counts are omitted
    when nothing was counted, because `counted: 0` has already said so.
    """
    payload: dict[str, object] = {
        "calls": totals.calls,
        "counted": totals.counted,
        "spent_usd": _num(totals.spent_usd),
    }
    if totals.counted:
        payload["tokens"] = usage_to_dict(totals.tokens)
    # Written only where recorded: absent is *not recorded*, never `null`, and
    # is what a document before 21 holds. (#563)
    if totals.every_call_seen is not None:
        payload["every_call_seen"] = totals.every_call_seen
    if totals.every_cost_known is not None:
        payload["every_cost_known"] = totals.every_cost_known
    return payload


def totals_from_dict(raw: object, where: str) -> CallTotals:
    if not isinstance(raw, Mapping):
        # Its type, never its value: what the file holds stays out. (#350)
        raise ValueError(
            f"{where}: the line of the bill is a JSON {_json_type(raw)}, not an object"
        )
    line = cast(Mapping[str, Any], raw)
    tokens = line.get("tokens")
    return CallTotals(
        calls=declared_integer(line, "calls", where),
        counted=declared_integer(line, "counted", where),
        tokens=NO_USAGE if tokens is None else usage_from_dict(tokens, where),
        spent_usd=(
            0.0
            if "spent_usd" not in line
            else declared_number(line, "spent_usd", where)
        ),
        every_call_seen=_optional_marker(line, "every_call_seen", where),
        every_cost_known=_optional_marker(line, "every_cost_known", where),
    )


def _optional_marker(raw: Mapping[str, Any], field: str, where: str) -> bool | None:
    """`None` when the line does not carry `field`, which is *not recorded*;
    otherwise `declared_boolean`'s rule, so a `null` is refused: every writer
    omits the key instead. (#563)"""
    return None if field not in raw else declared_boolean(raw, field, where)


def _run_usage_to_dict(usage: RunUsage) -> dict[str, object]:
    return {
        "target": totals_to_dict(usage.target),
        "judge": totals_to_dict(usage.judge),
    }


def _module_names_from(raw: object) -> tuple[str, ...]:
    """`modules_unchecked` back. Called only where the key is present, so a
    null is refused, as `usage`'s is, rather than read as *not recorded*."""
    if not isinstance(raw, list) or not all(
        isinstance(name, str) for name in cast(list[object], raw)
    ):
        raise ValueError(
            f"run: modules_unchecked is {raw!r}, which is not a list of module names"
        )
    return tuple(cast(list[str], raw))


def _exclusions_from(raw: object) -> tuple[Exclusion, ...]:
    """`excluded_at_promotion` back. Called only where the key is present, so
    a null is refused, as `modules_unchecked`'s is. Each entry holds three
    strings and nothing else. (ADR 0065 §1)"""
    if not isinstance(raw, list):
        raise ValueError(
            f"run: excluded_at_promotion is {raw!r}, which is not a list of exclusions"
        )
    found: list[Exclusion] = []
    for entry in cast(list[object], raw):
        if not isinstance(entry, Mapping):
            raise ValueError(
                f"run: an entry of excluded_at_promotion is {entry!r}, which is "
                "not an exclusion"
            )
        fields = cast(Mapping[str, object], entry)
        if set(fields) != {"case_id", "by", "at"} or not all(
            isinstance(value, str) for value in fields.values()
        ):
            raise ValueError(
                "run: an entry of excluded_at_promotion holds "
                f"{sorted(fields)!r}; it holds three strings, case_id, by and at"
            )
        found.append(
            Exclusion(
                case_id=str(fields["case_id"]),
                by=str(fields["by"]),
                at=str(fields["at"]),
            )
        )
    return tuple(found)


def _run_usage_from_dict(raw: object) -> RunUsage:
    """The two lines back.

    Called only where the key is **present**, so `None` here is an explicit
    `"usage": null` and is refused rather than read as *not recorded*. The
    absence is the missing key and nothing else — the asymmetry the 0.15.x
    delta-pass found on `status`, where `.get()` plus `is None` made an
    explicit null indistinguishable from an omitted one and it read as
    success. (ADR 0025 §7)
    """
    if not isinstance(raw, Mapping):
        raise ValueError(f"run: usage is {raw!r}, which is not two lines of a bill")
    both = cast(Mapping[str, Any], raw)
    return RunUsage(
        target=totals_from_dict(_required(both, "target", "run usage"), "target"),
        judge=totals_from_dict(_required(both, "judge", "run usage"), "judge"),
    )


def _response_to_dict(response: RecordedResponse) -> dict[str, object]:
    """Whatever the recorder kept, and nothing standing in for the rest.

    Absent rather than emptied, like every other payload field in this document:
    a withheld answer carries no text and no numbers, and the flag is what tells
    a reader it was kept back rather than never recorded.
    """
    payload: dict[str, object] = {}
    if response.withheld:
        payload["withheld"] = True
        return payload
    if response.oversize:
        payload["oversize"] = True
    if response.output is not None:
        payload["output"] = response.output
    if response.kind is not None:
        payload["kind"] = response.kind
    if response.input is not None:
        payload["input"] = response.input
    if response.cost_usd is not None:
        payload["cost_usd"] = _num(response.cost_usd)
    # A time that is NaN or infinite is not written: JSON has no such number,
    # and every reader refuses a document holding one, this one included. The
    # field is absent, which every schema reads as *not recorded*.
    if response.latency_ms is not None and math.isfinite(response.latency_ms):
        payload["latency_ms"] = _num(response.latency_ms)
    if response.usage is not None:
        payload["usage"] = usage_to_dict(response.usage)
    # Absent where the target said nothing about tools, `[]` where it said the
    # model called none. A suite whose target reports no trajectory writes the
    # file it wrote before this field existed; one whose agent answered without
    # calling anything records that it did. (0.12.1)
    if response.tool_calls is not None:
        payload["tool_calls"] = [_tool_call_to_dict(c) for c in response.tool_calls]
    # Absent where not recorded, which is every document before schema 23, and
    # a target that reported neither. A name nobody gave is `null` inside the
    # list, as `ToolsCalled` reads it live. (ADR 0057)
    if response.tools is not None:
        payload["tools"] = list(response.tools)
    if response.finish is not None:
        payload["finish"] = response.finish
    # Absent where not recorded, never `[]`. A tool step's call is written
    # inline, as `tool_calls` writes it, so a call has one written form
    # wherever it is kept. (ADR 0060 §5)
    if response.steps is not None:
        payload["steps"] = [recorded_step_to_dict(step) for step in response.steps]
    # Absent where not recorded, never `{}`; every name the target reported.
    # (ADR 0077 §3)
    if response.timings is not None:
        payload["timings"] = {
            name: _num(value) for name, value in sorted(response.timings.items())
        }
    return payload


def recorded_step_to_dict(step: RecordedStep) -> dict[str, object]:
    """`index` and `actor`, then a model step's finish where one was reported,
    or a tool step's call as a run document writes one, inline. A recording
    writes its steps with this too. (ADR 0058 §11, ADR 0060 §5)"""
    payload: dict[str, object] = {"index": step.index, "actor": step.actor}
    if step.finish is not None:
        payload["finish"] = step.finish
    if step.call is not None:
        payload.update(_tool_call_to_dict(step.call))
    return payload


def _tool_call_to_dict(call: RecordedToolCall) -> dict[str, object]:
    """Absent rather than emptied, like every other payload field here.

    `status` is written only when it is not `success`: `success` is what its
    absence already says, and writing it on every call of every recorded
    response would be a key that repeats the ordinary case. (ADR 0018 §1)

    `not_reported` is therefore always **written**, and that is load-bearing: a
    0.12.x reader refuses the value by name rather than reading its absence as
    success. (ADR 0018 §1, amended 2026-09-15)

    **A call nobody named omits `tool`** and says so under its own key. Never
    `"tool": null`: every reader before schema 13 does `str()` on it and reads a
    tool named `"None"`, silently. An omitted `tool` is one they refuse by name —
    and that refusal is the only one a journal gets, because `JOURNAL_VERSION`
    does not move with `SCHEMA_VERSION`. (ADR 0018 §1, amended 2026-09-17)
    """
    payload: dict[str, object] = (
        {"tool_absence": TOOL_NOT_REPORTED}
        if call.tool is None
        else {"tool": call.tool}
    )
    if call.arguments is not None:
        payload["arguments"] = call.arguments
    if call.result is not None:
        payload["result"] = call.result
    if call.result_absence is not None:
        payload["result_absence"] = call.result_absence
    if call.status != "success":
        payload["status"] = call.status
    return payload


def _no_null(entry: Mapping[str, Any], key: str) -> None:
    """Refuse `"<key>": null` where an absent key already means something.

    A document that omits the key is saying the ordinary thing; a document that
    writes null is saying nothing at all, and the two must not arrive as one
    value. No digline writer emits either null — `_tool_call_to_dict` omits what
    it does not have — so this refuses a hand-written or forged document and
    costs a well-formed one nothing.
    """
    if key in entry and entry[key] is None:
        raise ValueError(
            f"{key!r} is null: a call that reports no {key} omits the key, and "
            "null is a document saying nothing where absence already says "
            "something"
        )


def _tool_call_from_dict(raw: object) -> RecordedToolCall:
    """Straight into the value, which does the checking — `_response_from_dict`'s
    rule, for the same reason: a document is written by whoever holds it.

    The shape is checked before the fields are read. A `tool_calls` holding
    anything but mappings — `["lookup"]`, `[5]`, a bare object — used to reach
    `_required` and raise `AttributeError`, which is not a `ValueError` and so
    escaped the CLI's handlers as a traceback. The writer refuses those same
    shapes by name; the reader now does too. (0.12.1, from the release
    delta-pass)
    """
    if not isinstance(raw, Mapping):
        raise ValueError(
            f"recorded tool call: expected a mapping with a 'tool' in it, got "
            f"{type(raw).__name__}"
        )
    entry = cast("Mapping[str, Any]", raw)
    # **Absent and null are two different things, and `.get()` made them one.**
    # `status` omitted means *success* — the convention the writer follows, since
    # writing it on every call of every response would repeat the ordinary case
    # (ADR 0018 §1). An explicit `"status": null` is a document that says
    # nothing, and reading it as success forged the one field this record calls
    # "the one field a fake cannot forge into vacuity". `tool_absence`, one line
    # below in the same function, was already refused by name — the asymmetry
    # was the finding.
    #
    # The same collapse bit again two days later on `"usage": null`, caught
    # while building 0.16.0 and closed the same way: `in` decides whether a key
    # is there, and its value is then read on its merits. One family.
    # (0.15.0 delta-pass §3)
    _no_null(entry, "status")
    _no_null(entry, "result_absence")
    status = entry.get("status")
    absence = entry.get("result_absence")
    try:
        return RecordedToolCall(
            tool=_recorded_tool(entry),
            arguments=(
                None if entry.get("arguments") is None else str(entry["arguments"])
            ),
            result=None if entry.get("result") is None else str(entry["result"]),
            status=cast(ToolStatus, "success" if status is None else str(status)),
            result_absence=(
                None if absence is None else cast(ResultAbsence, str(absence))
            ),
        )
    except ValueError as exc:
        raise ValueError(f"recorded tool call: {exc}") from exc


def _recorded_tool(entry: Mapping[str, Any]) -> str | None:
    """`tool`, or its declared absence — and nothing a reader has to guess at.

    Refused by name, each of them: `"tool": null`, which is the shape an older
    reader misreads as `"None"` and so is never written; a `tool` beside
    `tool_absence`, which says two things; and a `tool_absence` other than
    `not_reported`, because digline records every name it is given and so has
    no omission of its own to declare. (ADR 0018 §1, amended 2026-09-17)
    """
    if "tool_absence" in entry:
        if "tool" in entry:
            raise ValueError(
                "carries both 'tool' and 'tool_absence': a call is either named "
                "or not, and a reader cannot be told both"
            )
        if entry["tool_absence"] != TOOL_NOT_REPORTED:
            raise ValueError(
                f"'tool_absence' must be {TOOL_NOT_REPORTED!r}, got "
                f"{entry['tool_absence']!r}"
            )
        return None
    tool = _required(entry, "tool", "recorded tool call")
    if not isinstance(tool, str):
        raise ValueError(
            f"'tool' is {'null' if tool is None else type(tool).__name__}, not a "
            "name: a call nobody named omits 'tool' and says "
            f'"tool_absence": {TOOL_NOT_REPORTED!r}'
        )
    return tool


#: The three branches `Output` has, as the document may spell them. Read from a
#: document rather than trusted from it, like every other field here: a `kind`
#: nothing checked reached `restore_output` and failed there, one layer from the
#: name of the field that was wrong — an errored case where the honest answer is
#: a refusal that says `kind`. (0.10.1, from the release delta-pass)
_OUTPUT_KINDS: frozenset[str] = frozenset({"text", "structured", "conversation"})


def _recorded_calls(raw: Mapping[str, Any]) -> tuple[RecordedToolCall, ...] | None:
    """The trajectory, with the **container** checked before it is walked.

    0.12.1 shape-checked the elements — a `tool_calls` holding `["lookup"]` or
    `[5]` is refused by name. The container itself was not, so a scalar reached
    a `for` loop and raised a bare `TypeError`, which is **not** a `ValueError`
    and so is in none of the CLI's handler lists: `digline migrate` aborted the
    whole run instead of printing its per-file `refused <file>: <reason>` line,
    and `digline view` unwound into `socketserver` — a traceback on the terminal
    and *no response at all* in the browser. Same class as 0.12.1, one level up.
    (0.15.0 delta-pass §3)

    A string is refused rather than walked: iterating one yields characters, so
    `"lookup"` would have become six refusals about the letters of a tool name.

    Absent is `None` and `[]` is `()` — the two facts ADR 0018 §1 keeps apart —
    and a null is neither, so it is refused by name like every other null here.
    """
    if "tool_calls" not in raw:
        return None
    calls = raw["tool_calls"]
    if calls is None:
        raise ValueError(
            "recorded response: 'tool_calls' is null: a target that said nothing "
            "about tools omits the key, and one that reported no calls writes []"
        )
    if isinstance(calls, str) or not isinstance(calls, Sequence):
        raise ValueError(
            f"recorded response: 'tool_calls' is a {type(calls).__name__}, not a "
            "list of calls: the trajectory is a list, and a reader cannot walk "
            "what is not one"
        )
    return tuple(_tool_call_from_dict(c) for c in cast("Sequence[object]", calls))


def _recorded_tools(raw: Mapping[str, Any]) -> tuple[str | None, ...] | None:
    """The names, absent as *not recorded*, a null refused like every other
    null here, and each entry a string or `null`. (ADR 0057)"""
    if "tools" not in raw:
        return None
    names = raw["tools"]
    if names is None:
        raise ValueError(
            "recorded response: 'tools' is null: a response whose target named "
            "no tools omits the key"
        )
    if isinstance(names, str) or not isinstance(names, Sequence):
        raise ValueError(
            f"recorded response: 'tools' is a {type(names).__name__}, not a list "
            "of names"
        )
    entries = cast("Sequence[object]", names)
    if not all(name is None or isinstance(name, str) for name in entries):
        raise ValueError(
            "recorded response: 'tools' holds an entry that is neither a name nor null"
        )
    return tuple(cast("Sequence[str | None]", entries))


def _recorded_timings(raw: Mapping[str, Any]) -> dict[str, float] | None:
    """A recorded answer's timings, absent as *not recorded*, a null refused,
    and each value held to `declared_number`'s rule. (ADR 0077 §3)"""
    if "timings" not in raw:
        return None
    found = raw["timings"]
    if not isinstance(found, Mapping):
        raise ValueError(
            f"recorded response: 'timings' is a {_json_type(found)}, not an "
            "object: a response whose target reported none omits the key"
        )
    timings: dict[str, float] = {}
    for name, value in cast("Mapping[str, object]", found).items():
        number = _number_from(value, "timings", "recorded response")
        if number < 0:
            raise ValueError("recorded response: a timing is negative")
        timings[str(name)] = number
    return timings


def recorded_steps_from_list(found: object) -> tuple[RecordedStep, ...]:
    """Steps as `recorded_step_to_dict` writes them, read back with the run
    document's own reader, so a reviewed answer's steps in a cases file have
    the one written form a step has everywhere. (ADR 0059 §1, amended
    2026-11-05)"""
    read = _recorded_steps({"steps": found})
    return () if read is None else read


def _recorded_steps(raw: Mapping[str, Any]) -> tuple[RecordedStep, ...] | None:
    """The steps, absent as *not recorded*, a null refused like every other
    null here, each step in order from 0. (ADR 0060 §5)"""
    if "steps" not in raw:
        return None
    found = raw["steps"]
    if isinstance(found, str) or not isinstance(found, Sequence):
        raise ValueError(
            f"recorded response: 'steps' is {type(found).__name__}, not a list "
            "of steps: a response whose target reported none omits the key"
        )
    steps: list[RecordedStep] = []
    for at, item in enumerate(cast("Sequence[object]", found)):
        if not isinstance(item, Mapping):
            raise ValueError(f"recorded response: step {at} is not an object")
        entry = dict(cast("Mapping[str, Any]", item))
        index = entry.pop("index", None)
        actor = entry.pop("actor", None)
        finish = entry.pop("finish", None)
        if type(index) is not int or index != at:
            raise ValueError(
                f"recorded response: step {at} has the index {index!r}: steps "
                "are written in order from 0"
            )
        if finish is not None and not isinstance(finish, str):
            raise ValueError(
                f"recorded response: step {at} has a finish that is not text"
            )
        if actor == "tool":
            steps.append(
                RecordedStep(
                    index=at,
                    actor="tool",
                    finish=finish,
                    call=_tool_call_from_dict(entry),
                )
            )
            continue
        if entry:
            raise ValueError(
                f"recorded response: step {at} is a model step and carries a tool "
                "call's keys"
            )
        steps.append(RecordedStep(index=at, actor=cast(Actor, actor), finish=finish))
    return tuple(steps)


def _recorded_finish(raw: Mapping[str, Any]) -> str | None:
    """Why the reply ended, absent as *not recorded*, a null or a non-string
    refused. (ADR 0057)"""
    if "finish" not in raw:
        return None
    found = raw["finish"]
    if not isinstance(found, str):
        raise ValueError(
            f"recorded response: 'finish' is {type(found).__name__}, not a string: "
            "a response whose target reported no finish omits the key"
        )
    return found


def _response_from_dict(raw: Mapping[str, Any]) -> RecordedResponse:
    """Straight into the value, which does the checking — `_config_from_dict`'s
    rule, for the same reason: a document is written by whoever holds it."""
    kind = raw.get("kind")
    if kind is not None and str(kind) not in _OUTPUT_KINDS:
        # Named, never repeated: what the file holds stays out. (#350)
        raise ValueError(
            "recorded response: 'kind' is not one of "
            f"{', '.join(sorted(_OUTPUT_KINDS))}. The kind says which branch of "
            "Output the text came from, and a replay that guessed would judge a "
            "different thing from the one that was measured"
        )
    # Read before the `try` below, which prefixes what it catches: these
    # refusals already say where they are. (#379)
    cost = _optional_number(raw, "cost_usd", "recorded response")
    latency = _optional_number(raw, "latency_ms", "recorded response")
    withheld = _optional_flag(raw, "withheld", "recorded response")
    oversize = _optional_flag(raw, "oversize", "recorded response")
    try:
        return RecordedResponse(
            output=None if raw.get("output") is None else str(raw["output"]),
            kind=None if kind is None else cast(OutputKind, str(kind)),
            input=None if raw.get("input") is None else str(raw["input"]),
            cost_usd=cost,
            latency_ms=latency,
            # Absent is `None` and `[]` is `()`: the two facts the document now
            # keeps apart. `or ()` would have collapsed them again.
            tool_calls=_recorded_calls(raw),
            # Absent is `None` — a target that reported no counts — and the
            # reader refuses a null rather than reading it as nothing counted.
            usage=(
                None
                if "usage" not in raw
                else usage_from_dict(raw["usage"], "recorded response")
            ),
            withheld=withheld,
            oversize=oversize,
            finish=_recorded_finish(raw),
            tools=_recorded_tools(raw),
            steps=_recorded_steps(raw),
            timings=_recorded_timings(raw),
        )
    except DocumentRefusedError:
        # Already says where it is: `declared_integer` was told. (#379)
        raise
    except ValueError as exc:
        raise ValueError(f"recorded response: {exc}") from exc


#: The serializer of a recorded response and its inverse, under names another
#: module may import: a recording's response compartment is written and read
#: by these and by no second pair (ADR 0058 §11). Bound, not wrapped, so each
#: public name *is* the function a run document uses, and a test says so with
#: `is`.
recorded_response_to_dict = _response_to_dict
recorded_response_from_dict = _response_from_dict
#: The same, for one recorded tool call: a recording's tool step is written
#: and read by these. (ADR 0058 §9, §11)
recorded_tool_call_to_dict = _tool_call_to_dict
recorded_tool_call_from_dict = _tool_call_from_dict


def case_from_dict(raw: Mapping[str, Any], *, redacted: bool) -> CaseResult:
    """The inverse, and public for the same reason: a journal is read back."""
    where = "case result"
    suspended: str | None = None
    if redacted:
        _refuse_what_redaction_omits(raw, "suspended_reason", where)
    # Declared, not converted: whether `suspended_reason` is read at all
    # depends on this flag. (#379)
    if declared_boolean(raw, "suspended", where):
        suspended = (
            REDACTED if redacted else str(_required(raw, "suspended_reason", where))
        )
    return CaseResult(
        case_id=str(_required(raw, "case_id", where)),
        verdicts=tuple(
            _verdict_from_dict(v, redacted=redacted)
            for v in cast(Sequence[Mapping[str, Any]], raw.get("verdicts") or ())
        ),
        suspended=suspended,
        responses=tuple(
            _response_from_dict(r)
            for r in cast(Sequence[Mapping[str, Any]], raw.get("responses") or ())
        ),
        canary=_optional_flag(raw, "canary", where),
        calibration=_calibration_from_dict(raw.get("calibration")),
        reviewed=_reviewed_from_dict(raw, where),
        error_kind=_error_kind_from(raw, where),
        label=_label_from(raw, where),
        group=_group_from(raw, where),
        judge_time=_judge_time_from(raw, where),
    )


def _label_from(raw: Mapping[str, Any], where: str) -> Label | None:
    """`positive`, `negative`, or absent for *not recorded*. Anything else is
    refused by the field's name. (ADR 0078 §1)"""
    value = raw.get("label")
    if value is None:
        return None
    if value == "positive" or value == "negative":
        return value
    raise ValueError(f"{where}: `label` is neither positive nor negative")


def _group_from(raw: Mapping[str, Any], where: str) -> str | None:
    """A non-empty string, or absent for *no group* and *not recorded*.
    (ADR 0078 §1)"""
    value = raw.get("group")
    if value is None:
        return None
    if isinstance(value, str) and value:
        return value
    raise ValueError(f"{where}: `group` is not a non-empty string")


#: Read off the type, so the words are written once, in `ErrorKind`.
_ERROR_KINDS: frozenset[str] = frozenset(get_args(ErrorKind.__value__))


def _error_kind_from(raw: Mapping[str, Any], where: str) -> ErrorKind | None:
    """`None` when the document does not carry it; otherwise one of digline's
    two words, and anything else is refused, `null` included, because no
    digline writes one. (#425)"""
    if "error_kind" not in raw:
        return None
    word = raw["error_kind"]
    if word not in _ERROR_KINDS:
        raise DocumentRefusedError(
            f"{where}: 'error_kind' is not one of {', '.join(sorted(_ERROR_KINDS))}"
        )
    return cast(ErrorKind, word)


def _calibration_from_dict(raw: object) -> CalibrationBand | None:
    if raw is None:
        return None
    where = "case result calibration"
    if not isinstance(raw, Mapping):
        raise ValueError(f"{where} is not an object")
    fields_ = cast(Mapping[str, Any], raw)
    return CalibrationBand(
        check=str(_required(fields_, "check", where)),
        assertion_id=str(_required(fields_, "assertion_id", where)),
        low=declared_number(fields_, "low", where),
        high=declared_number(fields_, "high", where),
    )


def _reviewed_from_dict(raw: Mapping[str, Any], where: str) -> Reviewed | None:
    """Absent is a case of another kind. Anything present is one of the two
    forms a writer writes (ADR 0067 §4): `check` and `assertion_id`, as text,
    or `judged`, a list of identities, with `failing` a part of it. `good` is
    a boolean and nothing truthy, or absent while the answer awaits it;
    `revised` and `held_out` are `true` where written. `null` is refused,
    because no digline writes one. (ADR 0059 §1)"""
    if "reviewed" not in raw:
        return None
    found = raw["reviewed"]
    if not isinstance(found, Mapping):
        raise DocumentRefusedError(f"{where}: 'reviewed' is not an object")
    fields_ = cast(Mapping[str, Any], found)
    unknown = sorted(
        set(fields_)
        - {
            "check",
            "assertion_id",
            "good",
            "revised",
            "held_out",
            "judged",
            "failing",
            "blind_failing",
        }
    )
    if unknown:
        raise DocumentRefusedError(
            f"{where}: 'reviewed' carries {', '.join(unknown)}, which no digline writes"
        )
    check, identity = fields_.get("check"), fields_.get("assertion_id")
    whole = "judged" in fields_
    if whole:
        if "check" in fields_ or "assertion_id" in fields_:
            raise DocumentRefusedError(
                f"{where}: 'reviewed' carries both a 'check' and 'judged', and "
                "an answer is reviewed about one check or about the whole"
            )
        judged, failing = fields_.get("judged"), fields_.get("failing", [])
        blind = fields_.get("blind_failing", [])
        if (
            not _texts(judged)
            or not _texts(failing, empty=True)
            or not _texts(blind, empty=True)
        ):
            raise DocumentRefusedError(
                f"{where}: 'reviewed' needs 'judged', and 'failing' where "
                "written, each a list of identities as text"
            )
    elif not isinstance(check, str) or not isinstance(identity, str):
        raise DocumentRefusedError(
            f"{where}: 'reviewed' needs a 'check' and an 'assertion_id', as text"
        )
    elif "failing" in fields_ or "blind_failing" in fields_:
        raise DocumentRefusedError(
            f"{where}: 'reviewed' carries 'failing' beside a 'check': only an "
            "answer reviewed as a whole names checks expected to fail"
        )
    good = fields_.get("good")
    if "good" in fields_ and type(good) is not bool:
        raise DocumentRefusedError(
            f"{where}: 'reviewed' carries a 'good' that is not true or false"
        )
    for flag in ("revised", "held_out"):
        if flag in fields_ and fields_[flag] is not True:
            raise DocumentRefusedError(
                f"{where}: 'reviewed' carries a '{flag}' that is not true; it "
                "is written only where it is"
            )
    try:
        return Reviewed(
            check=None if whole else check,
            assertion_id=None if whole else identity,
            good=good,
            revised=fields_.get("revised", False),
            held_out=fields_.get("held_out", False),
            judged=tuple(cast("list[str]", fields_.get("judged", []))),
            failing=tuple(cast("list[str]", fields_.get("failing", []))),
            blind_failing=tuple(cast("list[str]", fields_.get("blind_failing", []))),
        )
    except ValueError as exc:
        raise DocumentRefusedError(
            Written.of(exc, f"{where}: 'reviewed': ", named=False)
        ) from exc


def _texts(value: object, *, empty: bool = False) -> bool:
    """A list of non-empty strings, and non-empty unless `empty` allows it."""
    if not isinstance(value, list):
        return False
    items = cast("list[object]", value)
    return (empty or bool(items)) and all(
        isinstance(item, str) and item for item in items
    )


def run_from_dict(raw: object) -> Run:
    """A stored document read back into a `Run`, or a `ValueError` saying why not.

    **Every malformed shape is a refusal, never a crash.** A document is written
    by whoever holds it, and the reader below trusts its shape field by field:
    `results: 5`, `artifacts: [1]`, `target_config: 5` or a bare `[]` for the
    whole document raised `TypeError` or `AttributeError`, which the CLI does
    not handle — so the process died with a traceback and **exit 1**, which is
    `EXIT_WORSE`: a corrupted file read, to a gate, exactly like a regression.
    Nine of thirteen malformed shapes tried did that. (Security pass of
    2026-09-23, finding 6.)

    Checking each field's shape where it is read is the style elsewhere
    (`_tool_call_from_dict`), and it gives the better message. It is also
    thirteen places, each one a place to forget. So the whole document is
    checked for being an object, and any shape error from inside is re-raised
    as a `ValueError` naming the document as malformed, with the original
    chained. The cost is stated: a genuine bug in this reader would now exit
    64 with its type in the message rather than 1 with a traceback — and exit
    64 is still a failure, where exit 1 was a false verdict.
    """
    if not isinstance(raw, Mapping):
        raise DocumentRefusedError(
            f"the run document is a JSON {type(raw).__name__}, not an object"
        )
    try:
        return _run_from_mapping(cast(Mapping[str, Any], raw))
    except (TypeError, AttributeError) as exc:
        raise DocumentRefusedError(
            Written.of(exc, "the run document does not have the shape of a run (", ")")
        ) from exc
    except ValueError as exc:
        # **A bare `ValueError` is a refusal nobody classified** (0.21.0
        # delta-pass, S-1). The validators behind this call raise the builtin
        # type with a sentence written for a reader, and the CLI then mapped
        # any `ValueError` to exit 64 — so on the command line they always
        # looked handled. `digline-mcp` translates only the types listed in
        # `host.REFUSALS`, and a builtin is not one: an edited document reached
        # an agent as "Error executing tool list_runs". The classification test
        # walks the exception *classes* digline defines, so a refusal raised
        # as a class digline did not define was invisible to it by
        # construction. Named here, at the one boundary every stored document
        # crosses, rather than at each raise site.
        #
        # Since ADR 0041 §4.2 a bare `ValueError` that reaches a front end
        # exits 70, so this conversion is also what keeps a document's fault a
        # refusal. The cost is the one §4.2 states: a bug in this reader is
        # converted the same way, and still reads as a refused document.
        #
        # **A typed refusal is converted too, since ADR 0054 §8.** It used to
        # pass through unchanged, and so a band's refusal
        # (`CalibrationBand.bounds`) and a verdict's
        # (`UnidentifiedVerdictError`) reached a person without the document's
        # path and an agent without `role`: the store adds both to a
        # `DocumentRefusedError` only. Written, its names are still names.
        if isinstance(exc, DocumentRefusedError):
            raise
        raise DocumentRefusedError(Written.of(exc, "", named=False)) from exc


def declared_integer(
    raw: Mapping[str, Any], field: str, where: str | None = None
) -> int:
    """The integer a document declares under `field`, which it must carry.

    **Only an `int` that is not a `bool` counts.** This replaced `int()`, which
    read `"18"`, `18.0` and `18.9` as 18 — so a run declaring a schema that
    does not exist was read as a current run, and could be listed, compared
    and promoted — and read `1.5` and `true` as 1, a schema the file does not
    declare (#350). A version is a declaration, and one that has to be
    converted before it can be read was not made.

    The refusal names the field and the value's *type*, never the value: the
    value is text from a file, and it would reach a terminal and a page.
    Not in `__all__`: the store reads it, on the documents it opens.

    `where` names the record the field sits in, for a field inside one — a
    token count is in a usage record, not at the top of the document.
    """
    if field not in raw:
        raise DocumentRefusedError(
            f"{where or 'the document'} is missing the mandatory field {field!r}"
        )
    value = raw[field]
    # `bool` is a subclass of `int` in Python, so `isinstance(True, int)`
    # holds: the second test is what keeps `true` from reading as 1.
    if not isinstance(value, int) or isinstance(value, bool):
        prefix = "" if where is None else f"{where}: "
        raise DocumentRefusedError(
            f"{prefix}{field!r} is a JSON {_json_type(value)}, not an integer"
        )
    return value


def declared_number(raw: Mapping[str, Any], field: str, where: str) -> float:
    """The number a document declares under `field`, which it must carry.

    **A JSON number, finite, and never a boolean.** This replaced `float()`,
    which read `"0.5"` as 0.5 and `true` as 1.0 — and read `Infinity` as a
    number, which is how a verdict whose file said `"tolerance": Infinity` or
    `true` turned a drop from 0.95 to 0.6 into *unchanged*, and `compare` stayed
    green (#379). An `int` is accepted: JSON does not tell `1` from `1.0`, and
    another program's serializer may write either. `NaN` and `Infinity` are
    refused because they are not JSON at all; Python's parser accepts them as
    an extension, so a type check alone would let them through.

    The refusal names where, the field and the value's type, never the value.
    Not in `__all__`.
    """
    if field not in raw:
        raise DocumentRefusedError(f"{where} is missing the mandatory field {field!r}")
    return _number_from(raw[field], field, where)


def _number_from(value: object, name: str, where: str) -> float:
    """`declared_number`'s rule on a value already taken out of the document:
    an element of a list has no key of its own to be looked up by."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise DocumentRefusedError(
            f"{where}: {name!r} is a JSON {_json_type(value)}, not a number"
        )
    if not math.isfinite(value):
        raise DocumentRefusedError(
            f"{where}: {name!r} is NaN or Infinity, which are not JSON numbers"
        )
    return float(value)


def _optional_number(raw: Mapping[str, Any], field: str, where: str) -> float | None:
    """`None` when the document does not carry `field`; otherwise
    `declared_number`'s rule, `null` included. Every writer of the fields read
    this way omits them rather than writing `null`, so a `null` is a document
    no digline wrote. (#379)"""
    return None if field not in raw else declared_number(raw, field, where)


def _optional_flag(raw: Mapping[str, Any], field: str, where: Said) -> bool:
    """`False` when the document does not carry `field`, which is how a flag
    written only when true says false; otherwise `declared_boolean`'s rule.
    (#379)"""
    return field in raw and declared_boolean(raw, field, where)


def _declared_samples(raw: Mapping[str, Any], where: str) -> tuple[float, ...]:
    """A verdict's samples: none when the key is absent, and otherwise a JSON
    array of numbers, each held to `declared_number`'s rule. `float()` over
    whatever was there read the string `"05"` as the samples 0.0 and 5.0, one
    per character. (#379)"""
    if "samples" not in raw:
        return ()
    samples = raw["samples"]
    if not isinstance(samples, list):
        raise DocumentRefusedError(
            f"{where}: 'samples' is a JSON {_json_type(samples)}, not an array"
        )
    return tuple(
        _number_from(value, "samples", where) for value in cast(list[object], samples)
    )


def declared_boolean(raw: Mapping[str, Any], field: str, where: Said) -> bool:
    """The flag a document declares under `field`, which it must carry.

    **Only a JSON boolean counts.** This replaced `bool()`, under which every
    non-empty string is true: a plain run declaring `"redacted": "false"` was
    read as redacted, its reasons were never read, and promoting it committed a
    baseline that declared `"redacted": true` while still carrying the run's
    metadata — a false declaration about the perimeter, written into git.
    The falsy direction is the same mistake: `"suspended": 0` read a suspended
    case as one that was not, and its reason was never read (#379).

    The refusal names where, the field and the value's *type*, never the
    value, for `declared_integer`'s reason. Not in `__all__`.
    """
    if field not in raw:
        raise DocumentRefusedError(
            _at_where(where, f" is missing the mandatory field {field!r}")
        )
    value = raw[field]
    if not isinstance(value, bool):
        raise DocumentRefusedError(
            _at_where(
                where, f": {field!r} is a JSON {_json_type(value)}, not a boolean"
            )
        )
    return value


def _at_where(where: Said, rest: str) -> Written:
    """A sentence that begins with `where`, which may quote a name, as an
    artifact's path does. (ADR 0054 §8)"""
    return Written.said(*((where,) if isinstance(where, str) else where), rest)


def declared_version(raw: Mapping[str, Any]) -> int:
    """The schema a document declares: `0` when it declares none, and refused
    by `declared_integer`'s rule when what it declares is not an integer.

    An absent version stays `0` for `migrate`, which names what such a document
    lacks. A reader asks for the key first: a document without it is damaged,
    not at an older schema. Not in `__all__`, like `declared_integer`.
    """
    if "schema_version" not in raw:
        return 0
    return declared_integer(raw, "schema_version")


def _json_type(value: object) -> str:
    """The JSON name of a parsed value's type — the word the file's author
    wrote, where `str` and `NoneType` are Python's."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int | float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _run_from_mapping(raw: Mapping[str, Any]) -> Run:
    if "schema_version" not in raw:
        # Broken, not old: no step of `digline migrate` starts here, so naming
        # a schema would send the reader to a command that refuses it too.
        raise DocumentRefusedError(
            "it declares no schema_version, which every run digline writes does: "
            "the file is damaged, or is not a run"
        )
    version = declared_version(raw)
    if version != SCHEMA_VERSION:
        # Typed here rather than converted by `run_from_dict`, so that the
        # schema it was refused for travels with it. (#621)
        raise DocumentRefusedError(
            f"schema_version {version} is not supported (expected {SCHEMA_VERSION})",
            declared_schema=version,
        )
    results = cast(Sequence[Mapping[str, Any]], raw.get("results") or ())
    # Read as declared, before anything else is read: the reader acts on
    # `redacted` — it does not read a reason it believes was removed — so a
    # flag converted here would decide what the rest of the file says. (#379)
    redacted = declared_boolean(raw, "redacted", "run")
    projected = declared_boolean(raw, "projected", "run")
    artifacts = {
        path: _artifact_from_dict(item, path)
        for path, item in cast(
            Mapping[str, Mapping[str, Any]], raw.get("artifacts") or {}
        ).items()
    }
    return Run(
        tenant=str(_required(raw, "tenant", "run")),
        environment=str(_required(raw, "environment", "run")),
        redacted=redacted,
        projected=projected,
        suite=str(_required(raw, "suite", "run")),
        config_hash=str(_required(raw, "config_hash", "run")),
        created_at=str(_required(raw, "created_at", "run")),
        # `git_commit` is the one optional field: a run produced outside a
        # repository legitimately has none.
        git_commit=None if raw.get("git_commit") is None else str(raw["git_commit"]),
        results=tuple(case_from_dict(case, redacted=redacted) for case in results),
        aggregate=tuple(
            _verdict_from_dict(v, redacted=redacted)
            for v in cast(Sequence[Mapping[str, Any]], raw.get("aggregate") or ())
        ),
        metadata=dict(cast(Mapping[str, object], raw.get("metadata") or {})),
        artifacts=artifacts,
        pinned=_pinned_from(raw, artifacts),
        target_config=config_from_dict(
            cast(Mapping[str, Any], _required(raw, "target_config", "run")),
            "target_config",
            projected=projected,
        ),
        judge_config=config_from_dict(
            cast(Mapping[str, Any], _required(raw, "judge_config", "run")),
            "judge_config",
            projected=projected,
        ),
        # Not `_required`: a document migrated from 9 carries none, and that
        # absence is a fact rather than a malformed file (ADR 0014 §2).
        digline_version=str(raw.get("digline_version") or ""),
        rejudged_from=(
            None if raw.get("rejudged_from") is None else str(raw["rejudged_from"])
        ),
        # `in`, for `usage`'s reason: absent is a run of this suite, and a null
        # would be read as one.
        rejudged_from_suite=(
            None
            if "rejudged_from_suite" not in raw
            else _source_suite_from(raw["rejudged_from_suite"])
        ),
        rejudged_only=cast(
            "RejudgedOnly | None", _one_word(raw, "rejudged_only", REJUDGED_ONLY)
        ),
        answers=cast("AnswersWord | None", _one_word(raw, "answers", ANSWERS)),
        promoted_at=str(raw.get("promoted_at") or ""),
        resumed_at=tuple(
            str(stamp) for stamp in cast(Sequence[Any], raw.get("resumed_at") or ())
        ),
        # A count read as declared, never converted into one: `int()` read 5.9
        # as 5, and 0.9 or `false` as a replay that never measured the judge.
        # Absent is 0, which is how `run_to_dict` writes a run that did not
        # measure; what the count may be — 0, or at least 2 — is
        # `__post_init__`'s rule, and it sees the number the file holds. (#367)
        judge_samples=(
            0 if "judge_samples" not in raw else declared_integer(raw, "judge_samples")
        ),
        # `in`, not `.get()`: an absent key is *not recorded* and a null is a
        # malformed document, and the two must not arrive here as one value.
        usage=(None if "usage" not in raw else _run_usage_from_dict(raw["usage"])),
        # `in` for `usage`'s reason: absent is *not recorded*, a null is refused.
        modules_unchecked=(
            None
            if "modules_unchecked" not in raw
            else _module_names_from(raw["modules_unchecked"])
        ),
        # Absent is *nothing excluded*; a present key is read strictly, and a
        # null is refused rather than read as absent. (ADR 0065 §1)
        excluded_at_promotion=(
            ()
            if "excluded_at_promotion" not in raw
            else _exclusions_from(raw["excluded_at_promotion"])
        ),
        accepted_contradictions=(
            ()
            if "accepted_contradictions" not in raw
            else _accepted_from(raw["accepted_contradictions"])
        ),
        # `in` for `usage`'s reason: absent is *not recorded*, a null is
        # refused. (ADR 0077 §3)
        timings=None if "timings" not in raw else _timings_from(raw["timings"]),
        duration=None if "duration" not in raw else _duration_from(raw["duration"]),
        # `in` for `usage`'s reason: absent is *a run of the suite*, a null is
        # refused. (ADR 0076 §2)
        partial=(
            None
            if "partial" not in raw
            else partial_from_dict(raw["partial"], "the run")
        ),
    )


def run_to_json(
    run: Run, *, redacted: bool = False, disclosure: Disclosure = NOTHING_EXTRA
) -> str:
    """Deterministic serialization: sorted keys, fixed float precision,
    trailing newline. Two identical runs produce identical bytes.

    With `redacted=True` the document is that of `redact(run, disclosure)`:
    payload keys are absent rather than emptied, and `"redacted": true` sits at
    the top level so no reader can mistake it for a complete document.
    """
    if redacted:
        run = redact(run, disclosure)
    # `ensure_ascii=False` stays, and `recordable()` is what lets it: a single
    # unpaired surrogate anywhere in provider text makes the whole document
    # un-encodable, so the run ended at exit 64 with **no file** after every
    # call had been paid for, and `--resume` replayed and died at the same byte
    # forever. `ensure_ascii=True` would fix that by escaping every accent and
    # arrow in every recorded reason, in the one artifact a human reviews in a
    # pull request — the readability that the whole escaping argument rests on.
    # So the broken code point is neutralised and nothing else is touched.
    # (from the release delta-pass over 0.15.0)
    return (
        json.dumps(
            recordable(run_to_dict(run)),
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )


def run_from_json(payload: str) -> Run:
    # Text that is not JSON is refused by the same type as a document that is
    # not a run (#353): `JSONDecodeError` is a `ValueError` outside `REFUSALS`,
    # and the S-1 conversion in `run_from_dict` runs one call too late to see
    # it. Its message is a description and a position, never an excerpt.
    try:
        raw = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise DocumentRefusedError(
            Written.of(exc, "the run document is not JSON (", ")", named=False)
        ) from exc
    return run_from_dict(raw)
