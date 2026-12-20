"""The projection: a run with every name replaced by a token.

Two ways in, for two documents. `project` makes **the committed file**: when
the store lives with the end company, that file is a projection of a promotion
that already happened (ADR 0034 §2). `project_served` makes **what a page
served at the data owner's side shows**, which may be a run nobody promoted
(ADR 0038 §1). Both are produced inside the process that owns the name table
(ADR 0036 §7), which is not digline's: this module is what that process calls,
and it is handed the minting function rather than a table.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import cast

from digline.core.aggregate import grouped_name, split_grouped_name
from digline.core.declared import Declared
from digline.core.refused import Written
from digline.core.run import (
    NAMED_CONFIG_KEYS,
    WITHHELD_METADATA,
    CaseResult,
    Run,
    SystemConfig,
    redact,
)
from digline.core.tokens import Minter, TokenKind, is_token
from digline.core.types import DRIVER_METADATA_KEYS, NOTHING_EXTRA, ConfigValue, Verdict

__all__ = [
    "ProjectionRefusedError",
    "project",
    "project_check_name",
    "project_declared",
    "project_served",
]


class ProjectionRefusedError(ValueError):
    """Raised when a run cannot be projected, or the minter answered wrong.

    A `ValueError` like the core's other refusals, and listed in
    `host.REFUSALS` so a front end translates it rather than crashing.
    """


def project(run: Run, mint: Minter) -> Run:
    """`run` as the software house may commit it: redacted, then every name
    replaced by the token `mint` returns for it.

    **`project_served` with the two refusals of a reference in front.** What
    it produces, and everything else it refuses, is `project_served`'s, so the
    two cannot drift: for a reference, both return the same document.

    **Refused**, as `ProjectionRefusedError`, before anything else:

    - a run that is already projected, first, so that this sentence and not
      the next one is what a projected document meets;
    - a run that is not a promoted reference. **This is checked from what the
      document says, and nothing more**: no recorded answer may remain, and a
      document whose writer stamps every promotion must carry its stamp. A
      `Run` built by hand with a stamp and no answers passes. Nothing on the
      value says that `promote_baseline` returned it, and nothing here can.

    **An empty `promoted_at` is not, by itself, *not promoted*.** What is
    checked is whether the document names its writer. One that names none is
    read as a reference whose promotion time was not recorded, and it is
    projected without one. A writer named and no stamp is refused, because
    that writer stamps every promotion it makes. The field and
    `digline_version` arrived together, at schema 10 (ADR 0014 §3), which is
    why the writer is what is read; the check does not read when the document
    was written, so any document that names no writer passes it. (ADR 0084 §1)

    **Why these two are this function's and not `project_served`'s.** Their
    reason is ADR 0034 §2's: start from a promotion, and inherit its refusals
    for free, so that a non-reference is not committed. A page that is served
    commits nothing, and that reason does not reach it (ADR 0038 §1). They are
    refused unconditionally here, not by a parameter: a parameter would make the
    committed file's protection a default, and a default is what no test of a
    flag exercises.
    """
    if run.projected:
        raise ProjectionRefusedError(
            "this run is already projected: its names are tokens, and "
            "projecting it again would mint tokens for tokens"
        )
    if not run.promoted_at and run.digline_version:
        raise ProjectionRefusedError(
            f"this run carries no promotion: it was written by digline "
            f"{run.digline_version}, which stamps every promotion, so it is not "
            "the reference promote_baseline returned, and a projection to "
            "commit starts from that reference. A page that shows it uses "
            "project_served"
        )
    if any(case.responses for case in run.results):
        raise ProjectionRefusedError(
            "this run still carries the target's recorded answers, and a "
            "promoted reference carries none: project the run promote_baseline "
            "returned. A page that shows it uses project_served"
        )
    return project_served(run, mint)


def project_served(run: Run, mint: Minter) -> Run:
    """`run` as a page served at the data owner's side may show it: redacted,
    then every name replaced by the token `mint` returns for it. **Promoted or
    not.** (ADR 0038 §1)

    **It carries what a projected reference carries, and no more**, plus what a
    run has that a reference does not (ADR 0038 §2). Recorded answers become
    `RecordedResponse(withheld=True)`, so their **count** crosses, as every
    number crosses a projection today, under ADR 0034 §4's open axis. An
    errored verdict keeps its status and loses its reason, and its string
    metadata goes with redaction. Promotion's refusals are not applied: the
    runs they refuse are the ones a reviewer most needs to see.

    **The order is the definition.** The projection is `redact(run)` first and
    tokenisation after it, never the reverse. Redaction withholds the
    perimeter fields while their keys are still text: `base_url` and
    `fingerprint`, and `resolved_model` wherever `base_url` names an endpoint.
    Tokenise first and the keys are tokens, so nothing recognises them. The
    perimeter fields then cross under tokens, and the widening that withholds
    `resolved_model` never switches on. `Run`'s perimeter check does not catch
    that: on a projected document it cannot fire. It holds because nothing is
    there to find, and only this order puts nothing there. (ADR 0034 §8,
    §7.2's route)

    **No `Disclosure`.** Redaction here is with `NOTHING_EXTRA`. So the owning
    process needs no suite, and nothing a suite disclosed crosses a projection.
    That is a narrowing, and `projected` declares it.

    Where each name goes, by kind, is `rename`'s list: one map, which the
    resolver reads in the other direction. **Through one table**, a served run
    and a projected reference pair case by case, so `compare()` can be run on
    the two projections (ADR 0038 §3, shape B).

    **What tells its document from a projected reference** is what the
    document already says: a reference carries `promoted_at` and no answer, and
    a run nobody promoted carries no `promoted_at`. `read_baseline` refuses a
    projected document that is not a reference, so a served projection cannot
    stand where a reference belongs.

    It returns a `Run`. It writes nothing, commits nothing, and knows neither
    the store nor where the document goes. `run_to_json` serializes it.

    **Refused**, as `ProjectionRefusedError`:

    - a run that is already projected;
    - a token that is not a token: `mint` answered something without a
      token's form, gave one (kind, text) two tokens within this call, or
      gave two (kind, text) one token. **The check on a token is of its form**:
      a minter that echoed a 22-character name of the token alphabet back
      would pass;
    - an identity on the target side, which no kind covers. It is empty
      whenever digline wrote the run;
    - a verdict whose `assertion_id` is not a digest: an assertion that
      overrides `identity` with readable text, which a projection would carry
      in clear. `dataclass_identity` derives one that projects.

    What `Run` refuses of a projected document, it refuses here too, because
    the result is built through it.
    """
    if run.projected:
        raise ProjectionRefusedError(
            "this run is already projected: its names are tokens, and "
            "projecting it again would mint tokens for tokens"
        )
    if run.target_config.identities:
        raise ProjectionRefusedError(
            "the target configuration lists identities, which no token kind "
            "covers: digline records them on the judge side only"
        )
    # First, and for the reason in the docstring: withheld while the keys are
    # still text. Then a foreign verdict's own values, which `rename` cannot
    # do, because it is the map the resolver reads back too and a withheld
    # value does not come back. (ADR 0034 §17.3)
    source = _withhold_foreign(redact(run, NOTHING_EXTRA))
    try:
        return rename(source, _Tokens(mint), projected=True)
    except ValueError as exc:
        # What `Run` refuses of a projected document, named as this function's
        # refusal: most often an identity written by hand as readable text,
        # whose message says to use `dataclass_identity`. A typed refusal, the
        # minter's included, passes through unchanged. (Delta-pass over
        # 0.25.0, F-4)
        if type(exc) is not ValueError:
            raise
        raise ProjectionRefusedError(Written.of(exc, "", named=False)) from exc


#: What `rename` is handed: the new text for a name of a kind. `project` hands
#: it a minter's token for the text; `resolve_tokens` hands it a row's text for
#: the token.
type Rename = Callable[[TokenKind, str], str]


def rename(run: Run, name: Rename, *, projected: bool) -> Run:
    """`run` with every name replaced by `name(kind, name)`, and `projected`
    set as given.

    **The one map from place to kind**, in both directions: the projection
    writes a token where this says a kind sits, and the resolver checks a row's
    kind against the same place. Written once so that the two cannot disagree
    about the document's shape.

    - a case's id: `case_id`;
    - a verdict's name, and an aggregate's family: `verdict_name`;
    - the group inside `family[group=…]`: `group`, rebuilt with `grouped_name`;
      and a case's own `group`, the same kind (ADR 0078 §1);
    - a calibration band's check, and a reviewed answer's: `calibration_check`;
    - artifact paths, as keys and in `pinned`: `artifact_path`;
    - configuration keys, in `values` and in `withheld`, and string values:
      the key and value kinds of their side. **Except a key the configuration
      records as `named`** and the vocabulary still holds, which is digline's
      word and stays as it is (ADR 0034 §17.2);
    - a judge's `provider/model` label: `judge_identity`;
    - an application module a check could not reach: `module_name` (#712);
    - a case left out of a reference at its promotion: `case_id`, and the
      person who left it out: `person` (ADR 0065 §1);
    - a metadata key on a verdict that is not `builtin`: `metadata_key`.
      **Except the keys the driver writes**, `DRIVER_METADATA_KEYS`, which stay
      as they are on every verdict (ADR 0034 §17.3, §17.4);
    - a timing's name on the run's summary: `timing`, its numbers as they are
      (ADR 0077 §2);
    - a partial measurement's cases: `case_id` (ADR 0076 §2).
    """
    return replace(
        run,
        results=tuple(_case(case, name) for case in run.results),
        aggregate=tuple(_aggregate(v, name) for v in run.aggregate),
        artifacts={
            name("artifact_path", path): artifact
            for path, artifact in run.artifacts.items()
        },
        pinned=tuple(name("artifact_path", path) for path in run.pinned),
        modules_unchecked=(
            None
            if run.modules_unchecked is None
            else tuple(name("module_name", m) for m in run.modules_unchecked)
        ),
        excluded_at_promotion=tuple(
            replace(
                item,
                case_id=name("case_id", item.case_id),
                by=name("person", item.by),
            )
            for item in run.excluded_at_promotion
        ),
        # The case, the check and the person who accepted a contradiction are
        # tokens, as an exclusion's are; the direction, the counts and the
        # time are digline's. (ADR 0067 §6)
        accepted_contradictions=tuple(
            replace(
                item,
                case_id=name("case_id", item.case_id),
                check=name("verdict_name", item.check),
                by=name("person", item.by),
            )
            for item in run.accepted_contradictions
        ),
        # A timing's name is the suite's word, a token; the numbers cross as
        # they are. (ADR 0077 §2)
        timings=(
            None
            if run.timings is None
            else {name("timing", key): value for key, value in run.timings.items()}
        ),
        # A partial measurement's cases are case ids, tokens as every case id
        # is; its numbers and the suite's digest cross as they are.
        # (ADR 0076 §2)
        partial=(
            None
            if run.partial is None
            else replace(
                run.partial,
                cases=tuple(name("case_id", c) for c in run.partial.cases),
            )
        ),
        target_config=_config(
            run.target_config,
            name,
            "target_config_key",
            "target_config_value",
            projected=projected,
        ),
        judge_config=_config(
            run.judge_config,
            name,
            "judge_config_key",
            "judge_config_value",
            projected=projected,
        ),
        projected=projected,
    )


class _Tokens:
    """`mint`, asked every time and held to one answer per (kind, text).

    Asked every time rather than cached, because a cache would hide the one
    inconsistency this call can see: a minter that answers one (kind, text)
    with two tokens. Two tokens for one name pair as `new` plus `missing`,
    which exits 0. (ADR 0036 §6)
    """

    def __init__(self, mint: Minter) -> None:
        self._mint = mint
        self._by_text: dict[tuple[TokenKind, str], str] = {}
        self._by_token: dict[str, tuple[TokenKind, str]] = {}

    def __call__(self, kind: TokenKind, text: str) -> str:
        # Held as `object`: the minter is the owning process's code, and its
        # annotation is a promise this checks rather than trusts.
        answer = cast(object, self._mint(kind, text))
        if not isinstance(answer, str) or not is_token(answer):
            raise ProjectionRefusedError(
                f"the minter answered {answer!r} for a {kind}, which does not "
                "have a token's form: 22 characters of url-safe base64"
            )
        token = answer
        seen = self._by_text.setdefault((kind, text), token)
        if seen != token:
            raise ProjectionRefusedError(
                f"the minter gave one {kind} two tokens in one projection: the "
                "same name would pair as new and missing"
            )
        owner = self._by_token.setdefault(token, (kind, text))
        if owner != (kind, text):
            raise ProjectionRefusedError(
                f"the minter gave a {kind} a token it had already given "
                f"another {owner[0]} in this projection: two names would read "
                "as one"
            )
        return token


def _verdict(verdict: Verdict, renamed: str, name: Rename) -> Verdict:
    return replace(
        verdict,
        score=replace(
            verdict.score,
            name=renamed,
            metadata={
                _metadata_key(verdict, key, name): value
                for key, value in verdict.score.metadata.items()
            },
        ),
    )


def _metadata_key(verdict: Verdict, key: str, name: Rename) -> str:
    """A metadata key as a projection writes it: in clear on a builtin verdict
    and wherever the driver wrote it, a token everywhere else. An unrecorded
    origin is not digline's. (ADR 0034 §17.3–§17.5)"""
    if verdict.origin == "builtin" or key in DRIVER_METADATA_KEYS:
        return key
    return name("metadata_key", key)


def _withhold_foreign(run: Run) -> Run:
    """`run` with each value a non-builtin verdict wrote itself withheld, in the
    form an artifact's withheld text has. The driver's own values stay: they
    are its keys' readings, and they cross with them. (ADR 0034 §17.3)"""

    def held(verdict: Verdict) -> Verdict:
        if verdict.origin == "builtin":
            return verdict
        return replace(
            verdict,
            score=replace(
                verdict.score,
                metadata={
                    key: value
                    if key in DRIVER_METADATA_KEYS
                    else dict(WITHHELD_METADATA)
                    for key, value in verdict.score.metadata.items()
                },
            ),
        )

    return replace(
        run,
        results=tuple(
            replace(case, verdicts=tuple(held(v) for v in case.verdicts))
            for case in run.results
        ),
        aggregate=tuple(held(v) for v in run.aggregate),
    )


def _case(case: CaseResult, name: Rename) -> CaseResult:
    return replace(
        case,
        case_id=name("case_id", case.case_id),
        # The author's name for a group, the kind an aggregate's group already
        # takes; the mark is digline's word and stays. (ADR 0078 §1)
        group=None if case.group is None else name("group", case.group),
        verdicts=tuple(
            _verdict(v, name("verdict_name", v.score.name), name) for v in case.verdicts
        ),
        calibration=(
            None
            if case.calibration is None
            else replace(
                case.calibration,
                check=name("calibration_check", case.calibration.check),
            )
        ),
        # A check's name, as the band's is, so the same kind; the person's yes
        # or no is digline's boolean and crosses as it is. (ADR 0059 §1)
        # The whole answer's checks are identities, digests that cross as a
        # verdict's do, and its flags are digline's booleans. (ADR 0067 §4)
        reviewed=(
            None
            if case.reviewed is None or case.reviewed.check is None
            else replace(
                case.reviewed,
                check=name("calibration_check", case.reviewed.check),
            )
        )
        if case.reviewed is None or case.reviewed.check is not None
        else case.reviewed,
    )


def _aggregate(verdict: Verdict, name: Rename) -> Verdict:
    return _verdict(verdict, project_check_name(verdict.score.name, name), name)


def project_check_name(check: str, mint: Rename) -> str:
    """A check's name as a projection writes it: the family as a
    `verdict_name`, and the group inside `family[group=…]`, where there is one,
    as a `group`. The rule `project_served` applies to an aggregate's name,
    exported so that a sentence composed from a suite's declaration names a
    check by the token its run carries. (ADR 0054 §7)"""
    family, group = split_grouped_name(check)
    renamed = mint("verdict_name", family)
    if group is not None:
        renamed = grouped_name(renamed, mint("group", group))
    return renamed


def project_declared(declared: Declared, mint: Minter) -> Declared:
    """`declared` with each case id minted as the projection mints a case's.

    `headline` and the exit code read a run against the cases a suite declares
    (ADR 0049 §3). Held against a projected run, the ids must be the tokens it
    carries, or every case reads as undeclared. (ADR 0054 §7)"""
    return Declared(
        subject=frozenset(mint("case_id", case) for case in declared.subject),
        watching=frozenset(mint("case_id", case) for case in declared.watching),
    )


def _config(
    config: SystemConfig,
    name: Rename,
    key: TokenKind,
    value: TokenKind,
    *,
    projected: bool,
) -> SystemConfig:
    def mapped(v: ConfigValue) -> ConfigValue:
        return name(value, v) if isinstance(v, str) else v

    # digline's words stay as they are, in both directions: recorded as
    # `named` and still in the vocabulary. Either alone is not enough, so a
    # forged record or a word since dropped is a token. (ADR 0034 §17.2)
    clear = None if config.named is None else config.named & NAMED_CONFIG_KEYS

    def keyed(k: str) -> str:
        return k if clear is not None and k in clear else name(key, k)

    return SystemConfig(
        values={keyed(k): mapped(v) for k, v in config.values.items()},
        withheld=frozenset(keyed(k) for k in config.withheld),
        identities=tuple(name("judge_identity", label) for label in config.identities),
        projected=projected,
        named=clear,
        # digline's word, in clear, and keys, as `withheld`'s are. (ADR 0085 §5)
        reported=config.reported,
        reviewed=(
            None
            if config.reviewed is None
            else tuple(keyed(k) for k in config.reviewed)
        ),
    )
