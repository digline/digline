"""How much the suite moves between runs — ADR 0024 §7, the fourth measurement.

The record rules ten things and this file asserts them one at a time. Two carry
the weight: the latest run is **never** in the range it is read against, and the
inside/outside clause is **withheld** — because a min-max range describes and
cannot gate, ruled 2026-09-22 on the measurement, not pending a number. A
spread that contained its own value would make *inside* true by construction,
which is `AGENTS.md` §5's excuse promoted to a feature.
"""

from __future__ import annotations

import json
from dataclasses import replace
from typing import Any, cast

import pytest

from digline.core import CaseResult, Run, Score, SystemConfig, Verdict
from digline.report.log import (
    EXCLUSIONS,
    SPREAD_ABSENCES,
    ExclusionKind,
    identity_log,
    log_text,
)
from digline.report.text import LOCALES, Locale, strings
from digline.wire.log import log_json

TENANT, SUITE = "acme", "qa"


def aggregate(
    name: str = "accuracy",
    score: float = 0.8,
    *,
    status: str = "pass",
    samples: tuple[float, ...] = (),
) -> Verdict:
    interval = (
        {"samples": samples, "sample_min": min(samples), "sample_max": max(samples)}
        if samples
        else {}
    )
    return Verdict(
        score=Score(name=name, score=score, **interval),  # pyright: ignore[reportArgumentType]
        threshold=0.5,
        status=status,  # pyright: ignore[reportArgumentType]
        reason="r",
        assertion_id=f"id-{name}",
    )


def a_run(
    when: str,
    score: float = 0.8,
    *,
    model: str = "m-1",
    commit: str | None = "abc123",
    version: str = "0.16.0",
    config_hash: str = "h",
    cases: tuple[str, ...] = ("c1",),
    suspended: str | None = None,
    canary: bool = False,
    rejudged_from: str | None = None,
    errored: bool = False,
    artifacts: dict[str, str] | None = None,
    judge: str = "j-1",
    samples: tuple[float, ...] = (),
    aggregates: tuple[Verdict, ...] | None = None,
) -> Run:
    from digline.core import Artifact

    results = tuple(
        CaseResult(
            case_id=case,
            verdicts=(
                (
                    Verdict(
                        score=Score(name="contains", score=None),
                        threshold=0.5,
                        status="error",
                        reason="broke",
                        assertion_id="id-c",
                    ),
                )
                if errored
                # A case the driver ran holds a verdict per check it was
                # asked, and a suspended case holds none. The run's cases are
                # given one each, so that the run judged something. (ADR 0049
                # §3, as amended 2026-12-07 and corrected the same day)
                else ()
                if suspended is not None and case == cases[0]
                else (
                    Verdict(
                        score=Score(name="contains", score=1.0),
                        threshold=0.5,
                        status="pass",
                        reason="found",
                        assertion_id="id-c",
                    ),
                )
            ),
            suspended=suspended if case == cases[0] else None,
            canary=canary and case == cases[0],
        )
        for case in cases
    )
    return Run(
        tenant=TENANT,
        environment="staging",
        suite=SUITE,
        config_hash=config_hash,
        created_at=when,
        git_commit=commit,
        digline_version=version,
        rejudged_from=rejudged_from,
        results=results,
        aggregate=(
            aggregates
            if aggregates is not None
            else (aggregate(score=score, samples=samples),)
        ),
        artifacts={
            path: Artifact(sha=sha, text="x") for path, sha in (artifacts or {}).items()
        },
        target_config=SystemConfig(values={"provider": "fake", "model": model}),
        judge_config=SystemConfig(values={"provider": "fake", "model": judge}),
    )


def read(rows: list[tuple[str, Run]], baseline: tuple[str, Run] | None = None):
    return identity_log(rows, tenant=TENANT, suite=SUITE, baseline=baseline)


def history(*scores: float) -> list[tuple[str, Run]]:
    return [
        (f"k{i}", a_run(f"2026-01-{i + 1:02d}T00:00:00+00:00", score))
        for i, score in enumerate(scores)
    ]


# --------------------------------------------------------------------------- #
# The two that carry the weight
# --------------------------------------------------------------------------- #


def test_the_latest_run_is_never_in_its_own_range() -> None:
    """ADR 0006 §5's asymmetry: a noisy new run must not widen its own excuse.

    The latest score here is the extreme on both counts — far above every other
    run — and the range must not move to accommodate it. A range that contained
    the value it is read against would answer *inside* by construction.
    """
    rows = history(0.71, 0.86, 0.80, 0.99)
    [item] = read(rows).spread

    assert (item.low, item.high) == (0.71, 0.86)
    assert item.latest == 0.99
    assert item.runs == 3, "the latest is excluded from the count as well"


def test_the_inside_clause_is_withheld_and_the_reading_says_so() -> None:
    """Neither branch may be claimed — and the reading states that it is not
    claiming, rather than printing a range and leaving a reader to draw the
    conclusion it refused to draw.

    Ruled permanently on 2026-09-22, and the reason moved: a min-max range is
    monotone in N, so it never converges and *outside* names a value not seen
    before rather than a change. The clause is not waiting for a floor.
    """
    lines = log_text(read(history(0.71, 0.86, 0.80)), locale="en")
    said = "\n".join(lines)

    assert "inside" in said, "the withholding is stated"
    assert "is inside this suite" not in said
    assert "is outside this suite" not in said


def test_no_inside_field_reaches_the_wire() -> None:
    """A boolean here would be read as the verdict the text declines to give."""
    payload = json.dumps(log_json(read(history(0.71, 0.86, 0.80))))
    assert "inside" not in payload
    assert "outside" not in payload


# --------------------------------------------------------------------------- #
# Which runs are comparable (§7.2)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("reason", "odd"),
    [
        ("rejudged", {"rejudged_from": "k0"}),
        ("unjudged", {"errored": True}),
        ("config_hash", {"config_hash": "other"}),
        ("population", {"cases": ("c1", "c2")}),
        ("artifacts", {"artifacts": {"prompt.md": "deadbeef"}}),
        ("target_config", {"model": "m-2"}),
        ("judge_config", {"judge": "j-2"}),
    ],
)
def test_a_run_that_is_not_comparable_is_excluded_by_name(
    reason: ExclusionKind, odd: dict[str, object]
) -> None:
    """Counted by reason and printed: a number excluded silently is a number
    nobody can check (ADR 0016 §3). Nothing here refuses the command."""
    rows = history(0.71, 0.86, 0.80)
    rows.insert(0, ("k9", a_run("2025-12-31T00:00:00+00:00", 0.55, **odd)))  # pyright: ignore[reportArgumentType]
    [item] = read(rows).spread

    assert item.excluded.get(reason) == 1, item.excluded
    assert item.runs == 2, "the two comparable runs, the latest not among them"


@pytest.mark.parametrize("locale", sorted(LOCALES))
def test_the_exclusion_clause_carries_its_own_verb(locale: Locale) -> None:
    """The verb is the clause's, so it reads the same whichever reason is first.

    It used to sit on the `rejudged` string alone, which read correctly only
    while that reason happened to come first. It did not on the store the
    measurement was made from: scout excludes three runs as *not fully judged*
    and nothing else, and the reading ended in a verbless fragment — *"; 3 as
    not fully judged."* (ADR 0024 §7.4, amended 2026-09-22)
    """
    table = strings(locale)

    assert "{excluded}" in table["log.spread.excluded"]
    verb = table["log.spread.excluded"].replace("{excluded}", "").strip("; ")
    assert verb, "the clause carries a verb of its own"
    for kind in EXCLUSIONS:
        reason = table[f"log.spread.excluded.{kind}"]
        assert verb not in reason, (
            f"log.spread.excluded.{kind} repeats the clause's verb; the fragment "
            "defect was this word living on one reason instead of the clause"
        )


@pytest.mark.parametrize("locale", sorted(LOCALES))
def test_a_reading_excluded_only_as_unjudged_is_not_a_fragment(
    locale: Locale,
) -> None:
    """scout's own shape, which is where the defect was found: every exclusion
    is `unjudged`, and `rejudged` — which used to carry the verb — is absent."""
    rows = history(0.71, 0.86, 0.80)
    rows.insert(0, ("k9", a_run("2025-12-31T00:00:00+00:00", 0.55, errored=True)))
    table = strings(locale)
    expected = table["log.spread.excluded"].format(
        excluded=table["log.spread.excluded.unjudged"].format(count=1)
    )

    said = "\n".join(log_text(read(rows), locale=locale))

    assert expected in said, said
    # The word itself, per locale: on the strings this replaced, the clause was
    # bare and the reading said only "; 1 as not fully judged".
    assert {"en": "excluded:", "it": "escluse:"}[locale] in said


def test_a_population_that_differs_only_by_a_suspension_is_excluded() -> None:
    """The counted population is the case ids *and* the three kinds of case that
    leave a denominator without being a failure."""
    rows = history(0.71, 0.86, 0.80)
    rows.insert(
        0,
        ("k9", a_run("2025-12-31T00:00:00+00:00", 0.55, suspended="ticket 412")),
    )
    [item] = read(rows).spread

    assert item.excluded.get("population") == 1


@pytest.mark.parametrize("side", ["target_config", "judge_config"])
def test_a_configuration_not_recorded_is_not_another_system(side: str) -> None:
    """A run that recorded no configuration is not one that asked another
    system, or graded with another instrument: one side recorded nothing, and
    `config_deltas` reads that as `unknown`, never as a change (its second
    rule). Excluded as a mismatch, it was counted as a change nobody measured,
    which is ADR 0056 §2's declared violation on `_add_configs` in its one
    repairable reader.

    It does not join the range in silence either: whether it measured the same
    system cannot be told from here, so it stays out and the reading says why.
    """
    rows = history(0.71, 0.86, 0.80)
    unrecorded = replace(
        a_run("2025-12-31T00:00:00+00:00", 0.55), **{side: SystemConfig()}
    )
    rows.insert(0, ("k9", unrecorded))
    [item] = read(rows).spread

    assert side not in item.excluded, item.excluded
    assert item.excluded.get("config_unrecorded") == 1, item.excluded
    assert item.runs == 2


def test_a_latest_run_that_recorded_no_configuration_excludes_the_same_way() -> None:
    """The rule reads both sides: `unknown` whichever one recorded nothing."""
    rows = history(0.71, 0.86)
    rows.append(
        (
            "k9",
            replace(
                a_run("2026-02-01T00:00:00+00:00", 0.80), target_config=SystemConfig()
            ),
        )
    )
    [item] = read(rows).spread

    assert item.excluded == {"config_unrecorded": 2}, item.excluded


def test_runs_that_all_recorded_no_configuration_are_counted() -> None:
    """Neither side recorded anything: absent is not a change (the first rule),
    and nothing is excluded for it."""
    rows = [
        (key, replace(run, target_config=SystemConfig(), judge_config=SystemConfig()))
        for key, run in history(0.71, 0.86, 0.80)
    ]
    [item] = read(rows).spread

    assert item.excluded == {}, item.excluded
    assert item.runs == 2


def test_a_configuration_that_differs_is_still_another_system() -> None:
    """The control: a mismatch between two recorded configurations stays the
    exclusion it always was, even beside a judge that recorded nothing."""
    rows = history(0.71, 0.86, 0.80)
    odd = replace(
        a_run("2025-12-31T00:00:00+00:00", 0.55, model="m-2"),
        judge_config=SystemConfig(),
    )
    rows.insert(0, ("k9", odd))
    [item] = read(rows).spread

    assert item.excluded == {"target_config": 1}, item.excluded


@pytest.mark.parametrize("locale", sorted(LOCALES))
def test_a_configuration_not_recorded_is_said(locale: Locale) -> None:
    """Out of the range, and named: in the sentence and on the wire."""
    rows = history(0.71, 0.86, 0.80)
    rows.insert(
        0,
        (
            "k9",
            replace(
                a_run("2025-12-31T00:00:00+00:00", 0.55), target_config=SystemConfig()
            ),
        ),
    )
    table = strings(locale)
    expected = table["log.spread.excluded"].format(
        excluded=table["log.spread.excluded.config_unrecorded"].format(count=1)
    )

    said = "\n".join(log_text(read(rows), locale=locale))

    assert expected in said, said
    [row] = cast("list[dict[str, Any]]", log_json(read(rows))["spread"])
    assert row["excluded"] == {"config_unrecorded": 1}


def test_a_run_another_model_answered_is_out_of_the_set() -> None:
    """The set stops at the run before what answered changed.

    **Named `target_config` rather than `identity`, and that is the finding.**
    A sighting is *derived* from the configuration — `resolved_model` is a value
    in it — so a run a different model answered differs in the configuration
    too, and §7.2's table checks that row first. The identity row is therefore
    subsumed in all but one corner: two runs whose configurations are equal and
    whose `digline_version` differs, where the absence reads `not_reported` on
    one and `not_recorded` on the other.

    The intent of the row is met either way, and more strictly. What the row
    contributes that nothing else does is the *reporting* half — how many of the
    counted runs identified the answering model — which `unidentified` carries.
    """
    rows = [
        ("k0", a_run("2026-01-01T00:00:00+00:00", 0.55, model="old")),
        ("k1", a_run("2026-01-02T00:00:00+00:00", 0.60, model="old")),
        ("k2", a_run("2026-01-03T00:00:00+00:00", 0.71)),
        ("k3", a_run("2026-01-04T00:00:00+00:00", 0.86)),
        ("k4", a_run("2026-01-05T00:00:00+00:00", 0.80)),
    ]
    [item] = read(rows).spread

    assert item.runs == 2
    assert (item.low, item.high) == (0.71, 0.86)
    assert item.excluded.get("target_config") == 2
    assert "identity" not in item.excluded


def test_nothing_comparable_is_a_reading_with_no_range() -> None:
    """The exclusions still print: that is exactly when a reader needs them."""
    rows = [
        ("k0", a_run("2026-01-01T00:00:00+00:00", 0.55, config_hash="other")),
        ("k1", a_run("2026-01-02T00:00:00+00:00", 0.80)),
    ]
    [item] = read(rows).spread

    assert (item.low, item.high, item.runs) == (None, None, 0)
    assert item.excluded.get("config_hash") == 1
    said = "\n".join(log_text(read(rows), locale="en"))
    assert "no range to read" in said


# --------------------------------------------------------------------------- #
# The guard (§7.5)
# --------------------------------------------------------------------------- #


def test_a_flip_is_silent() -> None:
    """ADR 0006 §6: a flip carries no interval, and printing one invites the
    reader to argue it away."""
    rows = history(0.71, 0.86)
    rows.append(
        (
            "k9",
            a_run(
                "2026-01-09T00:00:00+00:00",
                aggregates=(aggregate(status="fail", score=0.2),),
            ),
        )
    )
    reference = ("kb", a_run("2025-12-01T00:00:00+00:00", 0.76))

    assert read(rows, reference).spread == ()


def test_a_suite_with_no_run_level_check_says_so() -> None:
    """No suite-wide number invented out of the checks."""
    rows = [("k0", a_run("2026-01-01T00:00:00+00:00", aggregates=()))]
    log = read(rows)

    assert log.spread == ()
    assert "nothing to read across runs" in "\n".join(log_text(log, locale="en"))


@pytest.mark.parametrize("locale", sorted(LOCALES))
def test_no_run_read_never_claims_the_suite_declares_nothing(
    locale: Locale,
) -> None:
    """The other half of the sentence above, and it used to be the same one.

    `spread` is read off the latest run's aggregates, so an empty store leaves
    nothing to read it from — and *this suite declares no run-level check* is a
    claim about the suite that no reading of runs can support. It was false on
    the first real store it met: the reading said `scout-judge` declared none,
    and it declares four. The reading says what it knows, which is that it has
    no run. (ADR 0024 §7.1)
    """
    log = read([])
    table = strings(locale)

    said = "\n".join(log_text(log, locale=locale))

    assert log.runs == 0
    assert table["log.spread.no_runs"] in said
    assert table["log.spread.none"] not in said, (
        "an empty store must not be told what the suite declares"
    )


def test_a_flip_names_itself_rather_than_borrowing_another_sentence() -> None:
    """*Silent on a flip* is **do not report a range**, not print nothing.

    ADR 0006 §6's rule is that a flip carries no interval; naming the flip is
    not printing one. Before 2026-09-22 a run whose every aggregate had flipped
    printed *this suite declares no run-level check*, which is a statement
    about the suite and was false. (ADR 0024 §7.5)
    """
    rows = history(0.71, 0.86)
    rows.append(
        (
            "k9",
            a_run(
                "2026-02-01T00:00:00+00:00",
                aggregates=(aggregate(status="fail", score=0.2),),
            ),
        )
    )
    baseline = ("b", a_run("2026-01-01T00:00:00+00:00"))
    log = read(rows, baseline)
    said = "\n".join(log_text(log, locale="en"))

    assert log.spread == ()
    assert log.spread_absence == {"flipped": 1}
    assert "changed status against the reference" in said
    assert strings("en")["log.spread.none"] not in said


def test_a_scoreless_aggregate_names_itself() -> None:
    """A check that recorded no score is not a suite that declares none."""
    rows = history(0.71, 0.86)
    rows.append(
        (
            "k9",
            a_run(
                "2026-02-01T00:00:00+00:00",
                aggregates=(aggregate(score=None, status="error"),),  # pyright: ignore[reportArgumentType]
            ),
        )
    )
    log = read(rows)

    assert log.spread_absence == {"scoreless": 1}
    assert "recorded no score" in "\n".join(log_text(log, locale="en"))


def test_both_causes_print_where_both_hold() -> None:
    """Two facts about one run, and picking one would be the substitution the
    amendment removed. Counted by cause, never as a total (§7.2's discipline)."""
    rows = history(0.71, 0.86)
    rows.append(
        (
            "k9",
            a_run(
                "2026-02-01T00:00:00+00:00",
                aggregates=(
                    aggregate(name="accuracy", status="fail", score=0.2),
                    aggregate(
                        name="precision",
                        score=None,  # pyright: ignore[reportArgumentType]
                        status="error",
                    ),
                ),
            ),
        )
    )
    baseline = ("b", a_run("2026-01-01T00:00:00+00:00"))
    said = "\n".join(log_text(read(rows, baseline), locale="en"))

    assert read(rows, baseline).spread_absence == {"flipped": 1, "scoreless": 1}
    assert "changed status against the reference" in said
    assert "recorded no score" in said


@pytest.mark.parametrize("locale", sorted(LOCALES))
def test_every_cause_has_a_sentence_of_its_own(locale: Locale) -> None:
    """Four causes, four sentences, and no two of them the same: the defect was
    three causes rendering the fourth's.

    Asserted through the renderer rather than through the lookup table, so what
    is pinned is what a reader sees. (ADR 0024 §7.5)
    """
    empty = read([])

    said = [
        "\n".join(log_text(replace(empty, spread_absence={kind: 1}), locale=locale))
        for kind in SPREAD_ABSENCES
    ]

    assert len(set(said)) == len(SPREAD_ABSENCES), (
        "two causes render the same reading, which is the substitution this closed"
    )


def test_the_wire_names_which_cause_left_the_spread_empty() -> None:
    """`[]` alone cannot tell the four apart, which is why the absences of
    ADR 0020 §3 cross too."""
    payload = log_json(read([]))

    assert payload["spread"] == []
    assert payload["spread_absence"] == {"no_runs": 0}


# --------------------------------------------------------------------------- #
# The two intervals, which must not be read as one (§7.3)
# --------------------------------------------------------------------------- #


def test_the_within_run_interval_is_printed_and_labelled_apart() -> None:
    """The stored spread reads the folded aggregate; the within-run interval is
    the aggregate re-evaluated per sample index. Different quantities, so the
    reading names each and never sets them against each other."""
    rows = history(0.71, 0.86)
    rows.append(("k9", a_run("2026-01-09T00:00:00+00:00", 0.80, samples=(0.6, 0.95))))
    [item] = read(rows).spread

    assert (item.within_low, item.within_high) == (0.6, 0.95)
    said = "\n".join(log_text(read(rows), locale="en"))
    assert "not comparable with the range above" in said


# --------------------------------------------------------------------------- #
# What is reported rather than held (§7.2's last rows)
# --------------------------------------------------------------------------- #


def test_the_commits_are_counted_and_never_a_constraint() -> None:
    """`git_commit` is commonly `-dirty`; excluding on it collapses N to one."""
    rows = [
        ("k0", a_run("2026-01-01T00:00:00+00:00", 0.71, commit="aaa")),
        ("k1", a_run("2026-01-02T00:00:00+00:00", 0.86, commit="bbb")),
        ("k2", a_run("2026-01-03T00:00:00+00:00", 0.80, commit="ccc")),
    ]
    [item] = read(rows).spread

    assert item.runs == 2, "no run was excluded for its commit"
    assert item.commits == 2


def test_the_environment_never_splits_the_set() -> None:
    """Decision 8: the environment is inside the perimeter and out of every
    constraint."""
    import dataclasses

    rows = history(0.71, 0.86, 0.80)
    elsewhere = dataclasses.replace(
        a_run("2025-12-31T00:00:00+00:00", 0.75), environment="production"
    )
    rows.insert(0, ("k9", elsewhere))

    [item] = read(rows).spread
    assert item.runs == 3, "the production run counts with the staging ones"
    assert not item.excluded


def test_the_runs_that_did_not_identify_the_model_are_counted() -> None:
    """A roll inside the set is absorbed into the spread, and where the provider
    does not name the model the canary is the only instrument that sees one. So
    the count is said."""
    [item] = read(history(0.71, 0.86, 0.80)).spread

    assert item.unidentified == 2
    assert "did not identify the answering model" in "\n".join(
        log_text(read(history(0.71, 0.86, 0.80)), locale="en")
    )


# --------------------------------------------------------------------------- #
# The surfaces
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("locale", LOCALES)
def test_the_reading_exists_in_every_locale(locale: Locale) -> None:
    """A document with a recipient who did not choose English."""
    rows = history(0.71, 0.86, 0.80)
    lines = log_text(
        read(rows, ("kb", a_run("2025-12-01T00:00:00+00:00", 0.76))), locale=locale
    )

    assert any("0.710000" in line and "0.860000" in line for line in lines)


def test_the_wire_carries_every_number_the_sentence_uses() -> None:
    """One rendering of the truth: a consumer reading `--json` can rebuild the
    sentence, exclusions included, without parsing prose."""
    rows = history(0.71, 0.86, 0.80)
    rows.insert(0, ("k9", a_run("2025-12-31T00:00:00+00:00", 0.55, config_hash="x")))
    payload = log_json(read(rows, ("kb", a_run("2025-12-01T00:00:00+00:00", 0.76))))
    [row] = cast("list[dict[str, Any]]", payload["spread"])

    assert row["assertion"] == "accuracy"
    assert row["low"] == 0.71 and row["high"] == 0.86
    assert row["runs"] == 2
    assert row["excluded"] == {"config_hash": 1}
    assert row["reference"] == 0.76
    assert "commits" in row and "versions" in row


def test_the_output_version_did_not_move() -> None:
    """An added key beside `spans` and `rolls`: a consumer that ignores it
    parses the bytes it parsed before."""
    from digline.wire import OUTPUT_VERSION

    payload = log_json(read(history(0.71, 0.86)))
    assert payload["output_version"] == OUTPUT_VERSION
    assert "spread" in payload
