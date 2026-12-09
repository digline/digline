"""What a run is likely to cost, read from a stored run of the suite.

An estimate, never a bound. Nothing before the first call can say what a run
will cost **at most**: a judge reads the target's answer, which does not exist
yet; a token count is bounded by bytes only within one tokenizer; and a target
that is an agent makes a number of calls per case nobody knows in advance. So
the figure is what the newest run of this suite measured, per case, times the
cases this run will call, and it says which run it was read from. Without a
stored run there is no figure, and the sentence says so. The figure is
scaled on cases times samples, both sides: a run measured at one sample and a
run about to ask for three are three times apart, and a sentence that said
"26 cases scaled to 26" there would claim the bill does not move. The ceiling that
holds is `--max-cost`, read against what the run measures as it goes, and it
is never compared with this. (ADR 0064 §1)

Which run: the newest of the series this run names, where the suite has one;
otherwise the suite's newest; never a replay, which calls no target and so
measured nothing of what calling it costs. The line names the run, its series
and its configuration. (ADR 0064 §1, as amended 2026-12-06)
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from digline.core.run import SCHEMA_VERSION, Run, key_of
from digline.host.series import series_named
from digline.run.suite import CallPlan, Suite
from digline.store.protocol import ResultStore, skipped_advice

__all__ = ["Estimate", "estimate"]


@dataclass(frozen=True, slots=True)
class Estimate:
    """The figure and the run it was read from, or `key` `None` and `why`
    there is none."""

    key: str | None
    #: Where `key` is `None`: why no figure was read.
    why: str = "this suite has no stored run to read one from"
    usd: float = 0.0
    #: What that run measured, and over how many cases that were not
    #: suspended.
    spent_usd: float = 0.0
    measured_cases: int = 0
    #: The cases this run will call, the figure is scaled to.
    planned_cases: int = 0
    #: The samples a case that run asked of the target, read off its bill as
    #: its target calls over its cases; `None` where the bill cannot say, a
    #: replay that called no target or a count that does not divide.
    measured_samples: int | None = 1
    #: The samples a case this run will ask for.
    planned_samples: int = 1
    #: Whether that run was made under the configuration this one runs under.
    same_config: bool = True
    #: `False` where that run did not price every call, `None` where it did
    #: not record whether it did.
    every_cost_known: bool | None = True
    #: The series that run names, and the one this run asks for, `None` for
    #: none: said where they differ, since a series is a person's way of
    #: saying which runs are alike. The run read is the newest of this run's
    #: series where the suite has one, so they differ only where it has none
    #: and the suite's newest was read instead. (ADR 0064 §1, as amended
    #: 2026-12-06)
    read_series: str | None = None
    series: str | None = None
    #: That run's configuration hash, and this run's.
    read_config_hash: str = ""
    config_hash: str = ""

    def sentence(self) -> str:
        """The line `digline run` prints before the first call."""
        if self.key is None:
            return (
                f"no cost estimate: {self.why}, and nothing before the first "
                "call can say what a run will cost"
            )
        cases = f"{self.measured_cases} case{'' if self.measured_cases == 1 else 's'}"
        if self.measured_samples is None or (
            self.measured_samples == self.planned_samples == 1
        ):
            # Neither side sampled, or that run's samples unknown: the line
            # says the cases alone, as it always did.
            over, scaled = cases, f"{self.planned_cases}"
        else:
            samples = self.measured_samples
            over = f"{cases} × {samples} sample{'' if samples == 1 else 's'}"
            scaled = f"{self.planned_cases} × {self.planned_samples}"
        of = "" if self.read_series is None else f", of series {self.read_series}"
        # The configuration always, and not only where it differs from this
        # run's: what was read is a run, a series and a configuration, and a
        # reader weighing the figure is owed all three. (ADR 0064 §1, as
        # amended 2026-12-06)
        under = (
            f", configuration {self.read_config_hash}" if self.read_config_hash else ""
        )
        text = (
            f"estimated from run {self.key}{of}{under}: {self.usd:.4f} USD, its "
            f"{self.spent_usd:.4f} USD over {over} scaled to {scaled}; an "
            "estimate, not a ceiling"
        )
        if self.measured_samples is None and self.planned_samples != 1:
            text += (
                "; that run's bill does not say how many samples a case asked "
                f"for, so the figure is not scaled to this run's {self.planned_samples}"
            )
        if self.series is not None and self.read_series != self.series:
            text += f"; this run is of series {self.series}, that run of " + (
                "none" if self.read_series is None else self.read_series
            )
        if not self.same_config:
            text += "; that run was made under another configuration"
            if self.read_config_hash and self.config_hash:
                text += f", {self.read_config_hash}, not this run's {self.config_hash}"
        if self.every_cost_known is False:
            text += "; that run did not price every call, so the figure is low"
        elif self.every_cost_known is None:
            text += "; that run did not record whether it priced every call"
        return text


def estimate(
    store: ResultStore,
    suite: Suite,
    plan: CallPlan,
    config_hash: str,
    *,
    series: str | None = None,
) -> Estimate:
    """The estimate for a run of `suite` about to make `plan`, under
    `config_hash`, read from the newest readable run of `series` where the
    suite has one, else from its newest, and never from a replay. `series` is
    the series this run asks for, which the sentence names where that run is
    of another."""
    listing = store.scan_runs(suite.tenant, suite.name)
    if not listing.runs:
        if listing.skipped:
            return Estimate(key=None, why=_unread(listing.skipped))
        return Estimate(key=None)
    runs = [store.read_run(ref) for ref in listing.runs]
    # A replay judged answers it read off another run and called no target,
    # so its bill is a judge's alone and says nothing of what a run costs: it
    # read as 0 USD where it was the newest. (ADR 0064 §1, as amended)
    # And a partial measurement measured a case mix nobody chose for the
    # suite, at a count nobody declared for it. (ADR 0076 §3)
    measured_runs = [
        run for run in runs if run.rejudged_from is None and run.partial is None
    ]
    if not measured_runs:
        newest_other = max(runs, key=lambda r: r.created_at)
        key = key_of(newest_other.created_at, newest_other.config_hash)
        if all(run.partial is None for run in runs):
            return Estimate(
                key=None,
                why=(
                    f"its stored runs are replays, the newest {key}, and a "
                    "replay calls no target"
                ),
            )
        return Estimate(
            key=None,
            why=(
                f"its stored runs are partial measurements or replays, the "
                f"newest {key}, and neither is a run of the suite"
            ),
        )
    # The newest of this run's series where the suite has one: a series is a
    # person's way of saying which runs are alike, and the suite's newest can
    # be of another, a different size. Else the suite's newest, as before.
    alike = [r for r in measured_runs if series_named(r.metadata) == series]
    newest: Run = max(
        alike if series is not None and alike else measured_runs,
        key=lambda r: r.created_at,
    )
    read_series = series_named(newest.metadata)
    key = key_of(newest.created_at, newest.config_hash)
    measured = sum(1 for case in newest.results if case.suspended is None)
    if measured == 0:
        return Estimate(key=None, why=f"its newest run, {key}, ran no case")
    if newest.usage is None:
        return Estimate(key=None, why=f"its newest run, {key}, recorded no bill")
    lines = (newest.usage.target, newest.usage.judge)
    spent = sum(line.spent_usd for line in lines)
    known = [line.every_cost_known for line in lines if line.calls]
    every_cost_known = False if False in known else None if None in known else True
    planned = plan.cases + plan.calibration + plan.reviewed
    # Every sample is one call to the target, so the bill's target calls over
    # the cases it ran is how many samples a case asked for. Read only where
    # it divides: a count that does not is not a sample count, and a value
    # that was not established is not guessed. (ADR 0028 §1)
    calls = newest.usage.target.calls
    samples = calls // measured if calls and calls % measured == 0 else None
    per_case = spent / measured / (samples or 1)
    return Estimate(
        key=key,
        usd=per_case * planned * (plan.samples if samples else 1),
        spent_usd=spent,
        measured_cases=measured,
        planned_cases=planned,
        measured_samples=samples,
        planned_samples=plan.samples,
        same_config=newest.config_hash == config_hash,
        every_cost_known=every_cost_known,
        read_series=read_series,
        series=series,
        read_config_hash=newest.config_hash,
        config_hash=config_hash,
    )


def _unread(skipped: Mapping[int, int]) -> str:
    """Why there is no figure where the suite has runs and none at a schema
    this version reads: they are there, at which schema, and what reads them.
    *No stored run* would send a person who has seventy of them looking for
    a store that is not missing. (ADR 0014 §5)"""
    held = ", ".join(
        f"{count} at schema {version}" for version, count in sorted(skipped.items())
    )
    total = sum(skipped.values())
    runs = "run" if total == 1 else "runs"
    are = "is" if total == 1 else "are"
    return (
        f"this suite's stored {runs} ({held}) {are} not at the schema this "
        f"version reads, {SCHEMA_VERSION}: {'; '.join(skipped_advice(skipped))}"
    )
