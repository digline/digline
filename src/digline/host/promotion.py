"""Promotion for anything that drives digline: the hash is computed, not passed.

`ResultStore.promote_baseline` checks a run against `expected_config_hash`,
the configuration in force — condition 2 in ADR 0002 §8. A caller
outside digline could not compute that hash from the names `docs/api.md`
documented: it is `suite.config_hash(pricing=...)` over the digest of the
target the run was measured with, and a Python suite that declares no target
contributes nothing (ADR 0022 §4). The value within easy reach was
`run.config_hash`, which compares the run with itself and passes every time.
That is a vacuous green, and fixed decision 3 refuses it.

So the public route is `promote`, which takes what the suite was loaded as and
computes the hash itself. Everything a caller could get wrong is inside it, and
the only thing it still takes is what only the caller knows: which target was
measured. (#256)
"""

from __future__ import annotations

from collections.abc import Collection

from digline.core import CrossingRefusedError, Run
from digline.core.compare import asked_samples
from digline.core.declared import Declared, NotPassing, not_passing
from digline.host.errors import UsageError
from digline.host.loader import TARGET_ATTR, Loaded, load_target
from digline.host.resolve import LATEST
from digline.host.resolve import replacing as expected_baseline_of
from digline.report.text import phrase
from digline.run import Suite, price_digest_of
from digline.store import (
    AcceptanceRefusedError,
    BaselineMovedError,
    CasesChangedError,
    ConfigMismatchError,
    ContradictedRunError,
    ErroredRunError,
    ExclusionRefusedError,
    NothingJudgedError,
    PromotionRefusal,
    ReplayedRunError,
    ResultStore,
    RunRef,
    SuiteMismatchError,
    TenantMismatchError,
    UnacceptedPinsError,
    UncalibratedRunError,
    refusal_for_unaccepted_pins,
    refusals_for,
)
from digline.wire.promotion import PromotionCheck

__all__ = [
    "COMPARED",
    "PROMOTION_REFUSALS",
    "PromotionCheck",
    "check_promotion",
    "pricing_for",
    "promote",
    "promote_priced",
    "not_passing_note",
    "promotion_notes",
    "promotion_refusal",
]


#: What a promotion held the run against, said under the line that names it.
#: The configuration hash is the suite's checks and its judge, as the suite
#: declares them now, and a run made under other ones is refused; the target's
#: configuration is not read again, it is the one the run recorded. A person
#: who read only *baseline set to* took the promotion for a check of the whole
#: system, on a hand-written multi-turn agent in Python. (P-1734)
COMPARED = (
    "compared: the run's checks and judge with the suite's in force, by their "
    "configuration hash, and they match; the target's configuration is the "
    "one the run recorded, not read again"
)


#: Every refusal a promotion raises for a reason it names: conditions 1 to 14
#: of `ResultStore.promote_baseline`, and the exclusions beside 14. Closed, so a
#: refusal `promote --check` reports by name is one `promote` would raise, and
#: anything else — a run that is not there, a document of another schema —
#: stops the check as it stops the promotion, before it is asked.
PROMOTION_REFUSALS: tuple[type[Exception], ...] = (
    TenantMismatchError,
    SuiteMismatchError,
    ConfigMismatchError,
    ErroredRunError,
    ReplayedRunError,
    UncalibratedRunError,
    BaselineMovedError,
    CrossingRefusedError,
    NothingJudgedError,
    UnacceptedPinsError,
    ContradictedRunError,
    CasesChangedError,
    AcceptanceRefusedError,
    ExclusionRefusedError,
)


def promotion_refusal(
    run: Run,
    baseline: Run | None,
    config_hash: str,
    *,
    declared: Declared | None,
    accepting: Collection[str] = frozenset(),
) -> PromotionRefusal | UnacceptedPinsError | None:
    """The refusal `promote_baseline` would raise first for `run`, asked
    before anybody promotes it, or `None` where it would raise none of these.

    **The store's own functions, in the store's order**, so a page or a line
    that asks *is it promotable?* asks the question the promotion asks rather
    than a list copied by hand: the document's conditions (`refusals_for`),
    then condition 11 against `baseline` with the paths `accepting` names.
    A form sends none, so a page passes nothing.

    **Not condition 8.** Whether the baseline moved since a person compared
    against it is a fact about the instant of the write, and `baseline` is
    the one the caller holds now: asked here it would be the baseline
    compared with itself.

    `config_hash` is the configuration in force, as `promote` computes it,
    and `baseline` the run the suite's baseline was promoted from, or `None`
    before the first promotion, where no pin cause can hold. (ADR 0002 §8,
    ADR 0053)
    """
    refusals = refusals_for(run, config_hash, declared=declared)
    if refusals:
        return refusals[0]
    return refusal_for_unaccepted_pins(run, baseline, accepting, declared=declared)


def promotion_notes(run: Run) -> tuple[str, ...]:
    """What a person promoting `run` is owed beside the line that names it.

    One sentence per check that met its agreement with a sample that never
    voted: the case, the check, and how many of the samples asked for were
    judged. The floor of that check rests on the judged ones alone, and the
    person signing the reference is told before anything is compared against
    it. Not a refusal: `min_agreement` is the suite author's declaration of how
    many samples are enough, and a check that met it is the verdict its author
    asked for (#656, *Decided*). A check that errored outright is refused by
    the store before this is reached.

    Composed here and not in `store/`, which refuses and does not narrate. In
    English, like every other line `promote` prints.
    """
    notes: list[str] = []
    for case in run.results:
        for verdict in case.verdicts:
            asked = asked_samples(verdict)
            errored = verdict.score.metadata.get("errored_samples")
            if asked is None or not isinstance(errored, int) or errored <= 0:
                continue
            notes.append(
                phrase(
                    "en",
                    "promote.unjudged_samples",
                    case=case.case_id,
                    check=verdict.score.name,
                    judged=asked - errored,
                    asked=asked,
                )
            )
    return tuple(notes)


def not_passing_note(failing: NotPassing) -> str:
    """The warning a person signing a reference is owed where it does not pass
    its own checks: the cases that measure the system and the run-level checks
    that failed, each by name, and that `compare` reads them as the norm from
    then on. `""` where it passes everything it measured. (ADR 0072 §2)

    **A warning and not a refusal**, as ADR 0072 §2 decides: a reference is a
    measurement, and a judged suite below its threshold on its first day is an
    honest one. On standard error, in English, like every line `promote`
    prints.
    """
    if not failing:
        return ""
    names = [
        phrase("en", "promote.not_passing.case", case=case, checks=", ".join(checks))
        for case, checks in failing.cases
    ]
    if failing.run_level:
        names.append(
            phrase(
                "en",
                "promote.not_passing.aggregate",
                names=", ".join(failing.run_level),
            )
        )
    cases = len(failing.cases)
    run_level = len(failing.run_level)
    return phrase(
        "en",
        "promote.not_passing",
        cases=phrase(
            "en",
            f"promote.not_passing.cases.{'one' if cases == 1 else 'many'}",
            count=cases,
        ),
        run_level=phrase(
            "en",
            f"promote.not_passing.run_level.{'one' if run_level == 1 else 'many'}",
            count=run_level,
        ),
        names="; ".join(names),
    )


def pricing_for(loaded: Loaded, target: str | None, suite_spec: str) -> str:
    """The declared-price digest of the target a command is about.

    `target` is the `--target` spec, or `None` for the suite's own. A `suite.py`
    with no `target` at all, and no spec, contributes nothing: it is promoted as
    it always was, because there is no price there to have declared. A TOML
    suite refuses a spec, as `load_target` says. (ADR 0022 §5)

    `suite_spec` names the suite in `load_target`'s refusals and nothing else.
    """
    if (
        target is None
        and loaded.module is not None
        and not hasattr(loaded.module, TARGET_ATTR)
    ):
        return ""
    return price_digest_of(load_target(target, loaded, suite_spec))


def promote(
    store: ResultStore,
    loaded: Loaded,
    key: str,
    *,
    target: str | None,
    replacing: str,
    promoted_at: str,
    accepting_pins: Collection[str] = frozenset(),
    excluding: Collection[str] = frozenset(),
    excluded_by: str = "",
    accepting_contradictions: Collection[str] = frozenset(),
) -> Run:
    """Promote the run `key` to be the baseline of the loaded suite.

    - `key` is a run key. `latest` is refused: resolve it with `resolve_key`
      first, which hands back what its scan stepped over for the caller to show.
    - `target` is the spec of the target the run was measured with, or `None`
      for the suite's own. **It is a parameter because only the caller knows
      which target was measured**: a suite with several would otherwise sign a
      run of one system as the reference for another (ADR 0022 §5).
    - `replacing` is the reference this promotion replaces, as `compare` printed
      it: a key, or `none` where the suite has no baseline yet (ADR 0031 §1).
    - `promoted_at` is the signature's time, read by the caller: `utc_now_iso()`.
    - `accepting_pins` names the pinned paths whose drift or loss this promotion
      accepts: exactly the paths the comparison implicates, or the promotion is
      refused. Empty accepts nothing, which is the prudent default. It is not
      recorded in the reference, so a caller that accepts says so where it
      reports the promotion (ADR 0053).
    - `excluding` names the cases this promotion leaves out of the reference,
      each a case the run carries and the suite no longer declares, and
      `excluded_by` the person who says so, as they typed it. The reference
      records both, with `promoted_at`, and the run is not touched. Empty
      excludes nothing (ADR 0065 §1).
    - `accepting_contradictions` names the cases whose contradiction this
      promotion accepts, each where the judge could not hold its verdict
      steady across the suite's stored runs, with `excluded_by` as the person
      who accepts. The reference records each, with the judgements that went
      against the person; it holds for this run alone. Empty accepts nothing
      (ADR 0067 §6).

    Returns the reference written, which is what `promote_baseline` returns and
    what a projection starts from (ADR 0034 §2). Every refusal is in `REFUSALS`.
    """
    suite = loaded.suite
    pricing = pricing_for(loaded, target, f"suite {suite.name!r}")
    return promote_priced(
        store,
        suite,
        pricing,
        key,
        replacing=replacing,
        promoted_at=promoted_at,
        accepting_pins=accepting_pins,
        excluding=excluding,
        excluded_by=excluded_by,
        accepting_contradictions=accepting_contradictions,
    )


def promote_priced(
    store: ResultStore,
    suite: Suite,
    pricing: str,
    key: str,
    *,
    replacing: str,
    promoted_at: str,
    accepting_pins: Collection[str] = frozenset(),
    excluding: Collection[str] = frozenset(),
    excluded_by: str = "",
    accepting_contradictions: Collection[str] = frozenset(),
) -> Run:
    """`promote`, for a caller that computed `pricing_for` once already.

    `digline view` does, at launch: resolving the target again on every request
    would import the user's target module once per promotion. Internal, and not
    in `docs/api.md` — a caller outside digline has no launch to compute it at.
    """
    if key == LATEST:
        raise UsageError(
            f"promote takes a run key, not {LATEST!r}: resolve it with "
            "`resolve_key` first, which also says what its scan stepped over"
        )
    return store.promote_baseline(
        RunRef(tenant=suite.tenant, suite=suite.name, key=key),
        suite.config_hash(pricing=pricing),
        # What the caller compared against, as they typed it — never read from
        # the store here, which would make the check compare the baseline with
        # itself. (ADR 0031 §1) The helper is imported under another name
        # because the parameter `replacing` would hide it in this function.
        expected_baseline=expected_baseline_of(replacing),
        declared=suite.declared(),
        promoted_at=promoted_at,
        accepting_pins=accepting_pins,
        excluding=excluding,
        excluded_by=excluded_by,
        accepting_contradictions=accepting_contradictions,
    )


def check_promotion(
    store: ResultStore,
    loaded: Loaded,
    key: str,
    *,
    target: str | None,
    replacing: str,
    accepting_pins: Collection[str] = frozenset(),
    excluding: Collection[str] = frozenset(),
    excluded_by: str = "",
    accepting_contradictions: Collection[str] = frozenset(),
) -> PromotionCheck:
    """What `promote` would do with the same arguments, without doing it.

    The store's `check_promotion` asks every condition `promote_baseline`
    asks, in its order and against the baseline present now, 8 and 11
    included, and writes nothing. The target is loaded as `promote` loads it,
    because the configuration hash in force is over its declared price; a
    `suite.py` with no target, and a TOML suite, load none.

    A refusal in `PROMOTION_REFUSALS` is returned, by name; any other raises,
    as it would from `promote`, because the check could not be asked.
    """
    if key == LATEST:
        raise UsageError(
            f"promote takes a run key, not {LATEST!r}: resolve it with "
            "`resolve_key` first, which also says what its scan stepped over"
        )
    suite = loaded.suite
    config_hash = suite.config_hash(
        pricing=pricing_for(loaded, target, f"suite {suite.name!r}")
    )
    ref = RunRef(tenant=suite.tenant, suite=suite.name, key=key)
    run_config_hash: str | None = None
    try:
        run_config_hash = store.read_run(ref).config_hash
        reference = store.check_promotion(
            ref,
            config_hash,
            expected_baseline=expected_baseline_of(replacing),
            declared=suite.declared(),
            accepting_pins=accepting_pins,
            excluding=excluding,
            excluded_by=excluded_by,
            accepting_contradictions=accepting_contradictions,
        )
    except PROMOTION_REFUSALS as refused:
        return _checked(
            suite,
            key,
            replacing,
            config_hash,
            run_config_hash,
            accepting_pins,
            excluding,
            accepting_contradictions,
            None,
            (type(refused).__name__, str(refused)),
        )
    return _checked(
        suite,
        key,
        replacing,
        config_hash,
        run_config_hash,
        accepting_pins,
        excluding,
        accepting_contradictions,
        reference,
        None,
    )


def _checked(
    suite: Suite,
    key: str,
    replacing: str,
    config_hash: str,
    run_config_hash: str | None,
    accepting_pins: Collection[str],
    excluding: Collection[str],
    accepting_contradictions: Collection[str],
    reference: Run | None,
    refusal: tuple[str, str] | None,
) -> PromotionCheck:
    checks = (
        None
        if reference is None
        else len(
            {v.score.name for case in reference.results for v in case.verdicts}
            | {v.score.name for v in reference.aggregate}
        )
    )
    return PromotionCheck(
        tenant=suite.tenant,
        suite=suite.name,
        run=key,
        replacing=replacing,
        config_hash=config_hash,
        run_config_hash=run_config_hash,
        excluding=tuple(sorted(set(excluding))),
        accepting_pins=tuple(sorted(set(accepting_pins))),
        accepting_contradictions=tuple(sorted(set(accepting_contradictions))),
        cases=None if reference is None else len(reference.results),
        failing=None if reference is None else not_passing(reference),
        checks=checks,
        refusal=refusal,
    )
