"""What `digline diff` says about two runs, composed once for every reader.

`digline diff` printed what it composed, and a program that read the same
two runs from a store had `diff()` and the functions under it, but not the
command's reading: its labels, its lines and their order. Composed here, the
command prints what this returns, and a program reads the same thing.
(ADR 0008; ADR 0011 §7)

**Nothing new is decided here.** Every line comes from the function the
command called before: `diff()` for the difference, a partial measurement on
either side included (ADR 0076 §3, ADR 0078 §6), and `digline.report` for
every sentence.
"""

from __future__ import annotations

from dataclasses import dataclass

from digline.core import Difference, Run, diff
from digline.host.errors import UsageError
from digline.report import Locale
from digline.report import diff as diff_report
from digline.report.per_sample import diff_per_sample
from digline.report.render import commits_fact
from digline.report.timings import diff_timing_lines

__all__ = ["SUMMARY_LIMIT", "Diffed", "diffed"]

#: How many regressions a terminal shows before pointing at the report, and
#: how many differing checks a diff lists. Not a silent cut: the summary says
#: how many it left out.
SUMMARY_LIMIT = 20


@dataclass(frozen=True, slots=True)
class Diffed:
    """Two runs as `digline diff` reads them, in the locale asked for.

    `difference` is `diff(left, right)`, and every other field is a part of
    what the command prints, in the order `lines` puts them in:

    - `sides`: one line per run, its label, its key where the label is not
      the key, and its environment;
    - `header`: what differs about the two systems, the commits first, and
      which side is a partial measurement;
    - `sentence`: the counts;
    - `summary`: the differing checks, at most `SUMMARY_LIMIT`, then how many
      were left out;
    - `per_sample`: each side's cost and time per sample, or `None`;
    - `timing`: the timing lines `compare` also prints.

    `labels` are the two names every line uses for the runs.
    """

    difference: Difference
    labels: tuple[str, str]
    sides: tuple[str, str]
    header: tuple[str, ...]
    sentence: str
    summary: tuple[str, ...]
    per_sample: str | None
    timing: tuple[str, ...]

    def lines(self) -> tuple[str, ...]:
        """What `digline diff` prints on standard output, line by line, blank
        lines included. `--json` prints none of them."""
        out: list[str] = [*self.sides]
        if self.header:
            out += ["", *(f"  {line}" for line in self.header)]
        out += ["", self.sentence]
        if self.summary:
            out += ["", *self.summary]
        if self.per_sample is not None:
            out += ["", self.per_sample]
        if self.timing:
            out += ["", *self.timing]
        return tuple(out)


def refuse_one_run(keys: tuple[str, str]) -> None:
    """Refuse two keys that name one run, before either is read: what
    `diffed` refuses first, and what `digline diff` asks before it reads."""
    if keys[0] == keys[1]:
        raise UsageError(
            f"both arguments resolve to the run {keys[0]}: a run diffed with "
            "itself has nothing to report, because every line of the answer "
            "would be a tautology"
        )


def diffed(left: Run, right: Run, *, keys: tuple[str, str], locale: Locale) -> Diffed:
    """`digline diff`'s reading of `left` beside `right`, the run stored
    under `keys[0]` beside the one stored under `keys[1]`.

    **The same outcome as the command.** Where this returns, `digline diff`
    exits 0, and the reading is no verdict: neither run is a reference, so no
    exit code is derived from it (ADR 0008 §1). Where it raises, the command
    refuses with the same sentence and exits 64: `UsageError` for two keys
    that name one run, and `diff()`'s refusals for two runs not measured the
    same way, among them two partial measurements at different sample counts.
    Each of those is in `REFUSALS`.
    """
    refuse_one_run(keys)
    left_key, right_key = keys
    difference = diff(left, right)
    labels = diff_report.run_labels(
        left.created_at, right.created_at, left_key=left_key, right_key=right_key
    )
    # No word in front of either run: "run 1" and "run 2" would be a rank, and
    # the order of two columns is not one. The key is dropped where the label
    # already is the key.
    sides = tuple(
        f"{label}{'' if label == key else f'  {key}'}  {run.environment}"
        for key, label, run in (
            (left_key, labels[0], left),
            (right_key, labels[1], right),
        )
    )
    # What differs about the systems, before what it did to the scores. The
    # code first: two runs at different commits differ by more than any line
    # below can name. In argument order, as every pair in a diff is.
    header = list(diff_report.header_lines(difference, locale=locale, labels=labels))
    commits = commits_fact(left.git_commit, right.git_commit, locale, key="diff")
    if commits:
        header.insert(0, commits)
    return Diffed(
        difference=difference,
        labels=labels,
        sides=(sides[0], sides[1]),
        header=tuple(header),
        sentence=diff_report.sentence(difference, locale=locale, labels=labels),
        summary=tuple(
            diff_report.summary_lines(
                difference, locale=locale, labels=labels, limit=SUMMARY_LIMIT
            )
        ),
        # Each side per sample, from its recorded answers where it kept them.
        # (P-1794)
        per_sample=diff_per_sample(left, right, labels=labels, locale=locale),
        # The same timing lines as `compare`'s, from both runs. (ADR 0077 §5)
        timing=tuple(diff_timing_lines(difference, labels=labels, locale=locale)),
    )
