"""Verdicts about the run, not about a case.

With ground truth the question that decides a release is not "did case 14 pass"
but "is precision still above 0.65" — a statement about the whole run. It is a
`Verdict` like any other, so it has a mandatory threshold and is therefore a
gate by construction, and `compare()` tells you whether it regressed. No new
mechanism.

It earns its place on measured grounds. Four runs of one unchanged prompt agreed
with the human mark on 14, 14, 15, 15 of 21 cases while individual cases moved
by three votes: the aggregate is stable exactly where the per-case is not. The
aggregate is the gate; the per-case is the diagnosis.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, fields, is_dataclass, replace
from fractions import Fraction
from typing import Any, ClassVar, Literal, Protocol, cast

from digline.core.assertions import (
    ASSERTION_MEMBERS,
    AssertionShapeError,
    dataclass_identity,
)
from digline.core.ratio import Ratio, as_ratio
from digline.core.types import CheckKind, Score, Verdict, at_precision, meets

__all__ = [
    "F1",
    "GROUP_MARKER",
    "RUN_ASSERTION_MEMBERS",
    "Accuracy",
    "CaseOutcome",
    "Label",
    "Matrix",
    "PassRate",
    "Precision",
    "Recall",
    "RunAssertion",
    "RunAssertionBase",
    "expand_by_group",
    "grouped_name",
    "split_grouped_name",
    "per_sample_outcomes",
    "with_noise_interval",
]

type Label = Literal["positive", "negative"]


@dataclass(frozen=True, slots=True)
class CaseOutcome:
    """One case as an aggregate sees it: what it was marked, and how it was
    judged.

    **With `samples > 1` the verdict here is the combined one**, not the
    individual samples: its status has already been through the mean and through
    `min_agreement`. That is the answer to "why is precision steady while the
    votes wobble" — the wobble was resolved one level down, and what reaches the
    matrix is a settled verdict per case.

    `verdict` is `None` when the case was suspended, so there is nothing to
    count and the case is excluded rather than guessed at.

    `canary` is the other exclusion, and a different kind: the case ran and was
    judged, and its verdict is a real one — it is simply not evidence about the
    population this aggregate measures. (ADR 0016 §2)

    `calibration` is the third, and the furthest from the population: the target
    was never asked, the answer was written by the author, and the only check
    that ran on it is the one it calibrates. So its verdict for any other `over`
    is `None` without the case being suspended. (ADR 0024 §4.4)

    `reviewed` is the fourth, on the calibration case's mechanics: the target
    was never asked, the answer is one the application gave and a person said
    yes or no about, and only the check it names ran on it. It is in the gate
    and out of every aggregate. (ADR 0059 §1)

    `not_asked` is the fifth: the case ran, and the check `over` names reads a
    key of a case's `expect` this case declares none of, so the driver never
    asked it. Its verdict is `None` without the case being suspended, and
    counting it as suspended would say somebody set it aside. (ADR 0069 §5,
    noted 2026-12-01)

    A verdict that is `not_applicable` is left out as well, and is no flag
    here: the case was asked, and the verdict itself says the check did not
    apply to what it answered. (ADR 0092 §2)
    """

    case_id: str
    label: Label | None
    verdict: Verdict | None
    canary: bool = False
    calibration: bool = False
    reviewed: bool = False
    not_asked: bool = False


@dataclass(frozen=True, slots=True)
class Matrix:
    """The confusion matrix, plus what did not make it in.

    The per-case check named by `over` answers "does this agree with the human
    mark", so a `pass` means agreement: a marked-positive case that passes was
    correctly kept, a marked-negative case that passes was correctly rejected.
    """

    true_positive: int = 0
    false_positive: int = 0
    true_negative: int = 0
    false_negative: int = 0
    suspended_excluded: int = 0
    errored_excluded: int = 0
    unlabelled_excluded: int = 0
    #: Cases that watched the model instead of measuring it. Counted rather than
    #: dropped in silence: a figure whose denominator cannot be reconciled with
    #: the case file is a figure nobody can check. (ADR 0016 §3)
    canary_excluded: int = 0
    #: Cases that calibrated the judge on a fixed answer. Counted for the
    #: canary's reason, beside it. (ADR 0024 §4.4)
    calibration_excluded: int = 0
    #: Reviewed answers, a person's yes or no about an answer the application
    #: gave. Counted for the canary's reason, beside it. (ADR 0059 §1)
    reviewed_excluded: int = 0
    #: Cases not asked the check, because it reads a key of `expect` they
    #: declare none of. Counted for the canary's reason, beside it, and never
    #: as suspended. (ADR 0069 §5, noted 2026-12-01)
    not_asked_excluded: int = 0
    #: Cases the check did not apply to, which it found by reading the answer:
    #: apart from the count above, which is declared in the case and known
    #: before the run. (ADR 0092 §2)
    not_applicable_excluded: int = 0

    @property
    def considered(self) -> int:
        return (
            self.true_positive
            + self.false_positive
            + self.true_negative
            + self.false_negative
        )

    def as_metadata(self) -> dict[str, object]:
        """All integers, so all of it crosses a boundary: the software house
        sees the shape of the errors without seeing a single case."""
        return {
            "true_positive": self.true_positive,
            "false_positive": self.false_positive,
            "true_negative": self.true_negative,
            "false_negative": self.false_negative,
            "considered": self.considered,
            "suspended_excluded": self.suspended_excluded,
            "errored_excluded": self.errored_excluded,
            "unlabelled_excluded": self.unlabelled_excluded,
            "canary_excluded": self.canary_excluded,
            # Silent at zero, unlike the keys above it — and not for tidiness:
            # written always, it would add a key to the metadata of every
            # aggregate verdict in every committed baseline, and a suite with
            # no calibration case would stop producing the bytes it produced
            # before. (ADR 0024 §9)
            **(
                {"calibration_excluded": self.calibration_excluded}
                if self.calibration_excluded
                else {}
            ),
            # Silent at zero, for the reason one line up. (ADR 0059 §1)
            **(
                {"reviewed_excluded": self.reviewed_excluded}
                if self.reviewed_excluded
                else {}
            ),
            # Silent at zero, for the reason two lines up. (ADR 0069 §5)
            **(
                {"not_asked_excluded": self.not_asked_excluded}
                if self.not_asked_excluded
                else {}
            ),
            # Silent at zero, for the same reason. (ADR 0092 §2)
            **(
                {"not_applicable_excluded": self.not_applicable_excluded}
                if self.not_applicable_excluded
                else {}
            ),
        }


def build_matrix(outcomes: Sequence[CaseOutcome]) -> Matrix:
    tp = fp = tn = fn = 0
    suspended = errored = unlabelled = canary = calibration = reviewed = 0
    not_asked = not_applicable = 0
    for outcome in outcomes:
        # Before every other branch, and before the label check in particular: a
        # canary carries no label and is exempt from needing one, so testing it
        # later would count it as unlabelled and file a design decision under an
        # accident. (ADR 0016 §2)
        if outcome.canary:
            canary += 1
        # Before the suspended branch for the same kind of reason: a calibration
        # case carries no verdict for any check but the one it calibrates, and
        # counting that absence as a suspension would say somebody set it aside.
        elif outcome.calibration:
            calibration += 1
        # And a reviewed answer, before the label check for the canary's
        # reason: it carries no label, and is refused one. (ADR 0059 §1)
        elif outcome.reviewed:
            reviewed += 1
        # And a case never asked the check, before the suspended branch for the
        # calibration case's reason: its verdict is absent and nobody set it
        # aside. (ADR 0069 §5)
        elif outcome.not_asked:
            not_asked += 1
        elif outcome.verdict is None:
            suspended += 1
        elif outcome.verdict.status == "error":
            errored += 1
        # Before the label check, as the exclusions above it are: a case the
        # check did not apply to is in no cell whatever its label. (ADR 0092 §2)
        elif outcome.verdict.status == "not_applicable":
            not_applicable += 1
        elif outcome.label is None:
            unlabelled += 1
        elif outcome.label == "positive":
            if outcome.verdict.passed:
                tp += 1
            else:
                fn += 1
        elif outcome.verdict.passed:
            tn += 1
        else:
            fp += 1
    return Matrix(
        tp,
        fp,
        tn,
        fn,
        suspended,
        errored,
        unlabelled,
        canary,
        calibration,
        reviewed,
        not_asked,
        not_applicable,
    )


class RunAssertion(Protocol):
    """A pure function from every case's outcome to one verdict about the run."""

    @property
    def name(self) -> str: ...

    @property
    def identity(self) -> str: ...

    @property
    def threshold(self) -> Ratio: ...

    @property
    def tolerance(self) -> Ratio: ...

    @property
    def over(self) -> str:
        """The **name** of the per-case assertion whose verdict is counted.

        A name rather than an identity because nobody writes
        `Precision(over="7338b721e2cc00b5")`. The cost of a name is that it can
        be absent or ambiguous, so `Suite` refuses both: it must match exactly
        one declared assertion.
        """
        ...

    @property
    def requires_label(self) -> bool:
        """Whether every case must carry a `label`. True for anything built on a
        confusion matrix; a future metric over raw scores would not need one."""
        ...

    def __call__(self, outcomes: Sequence[CaseOutcome]) -> Verdict: ...


#: What digline reads of a run assertion while the suite is assembled and the
#: run is prepared. See `ASSERTION_MEMBERS`. (#420)
RUN_ASSERTION_MEMBERS: tuple[str, ...] = (*ASSERTION_MEMBERS, "over", "requires_label")


class RunAssertionBase:
    """Shared construction, mirroring `AssertionBase` one level up."""

    __slots__ = ()

    name: str
    over: str
    #: `"1/21"` says "one case out of twenty-one" where `0.047619` says nothing.
    #: The denominator here is the number of cases counted, which the suite
    #: knows and the assertion does not, so the fraction is accepted for what it
    #: expresses rather than checked against a reachable set.
    threshold: Ratio
    tolerance: Ratio
    #: Declare one aggregate per group present in the cases, *beside* this one.
    #: A directive to the suite, never read while judging. (ADR 0010 §2)
    by_group: bool
    #: Which group this instance was scoped to, or `None` for the whole run.
    #: Set by `expand_by_group` and by nothing else — it is `init=False` on
    #: every subclass, which is what makes `Precision(group="x")` unwritable in
    #: Python and an unknown parameter in TOML. (ADR 0010 §5)
    group: str | None
    #: Always `aggregate` on the five shipped here; declared without a value
    #: for the reason `AssertionBase.KIND` is.
    KIND: ClassVar[CheckKind]

    #: Same rule as for per-case assertions: threshold and tolerance are *how*
    #: a result is judged, not *what* is measured, so raising a bar leaves the
    #: verdicts paired and `compare()` reports the flip.
    #:
    #: `by_group` and `group` are excluded for a related but distinct reason,
    #: and §2's promise depends on it: neither changes what *this* aggregate
    #: measures. `by_group` declares that others exist alongside; `group` says
    #: which subset this instance was handed, and the **name** already carries
    #: that — `precision[group=travel]` differs from `precision` in a field the
    #: identity does count, so the two are distinguished without either of
    #: these joining it.
    #:
    #: Excluding them is what keeps the whole-run identity where it has always
    #: been. Counted, they would move it: `by_group` the moment the flag was
    #: set, and `group` — as `None` — for **every suite in existence**, the day
    #: this release landed. Either way `compare()` would report the figure that
    #: gates a suite as `missing` with a `new` one beside it, which is the
    #: expansion replacing what it was meant to add. `config_hash` still moves
    #: when the flag is set, because the expanded instances add entries of
    #: their own. (ADR 0010 §4)
    IDENTITY_EXCLUDED: ClassVar[frozenset[str]] = frozenset(
        {"threshold", "tolerance", "by_group", "group", "tolerance_written"}
    )

    @property
    def requires_label(self) -> bool:
        """True for anything built on a confusion matrix. A property rather
        than a class attribute so it satisfies the protocol as declared: a
        subclass that measures raw scores overrides it."""
        return True

    @property
    def identity(self) -> str:
        return dataclass_identity(self, self.IDENTITY_EXCLUDED)

    def _normalize(self) -> None:
        """Called by every subclass: the stored value is always a float, so the
        fraction is a way of writing it and never a second representation to
        carry around.

        **But the tolerance's fraction is kept as written**, in
        `tolerance_written`, where the class declares that field: `"2/21"`
        reads as *two of twenty-one cases*, and it is that only while the
        aggregate counts twenty-one. `compare` reads it back to say so where
        the count moved. Outside the identity and the configuration hash: it
        is how the number was written, not a second number."""
        if any(f.name == "tolerance_written" for f in fields(cast(Any, self))):
            object.__setattr__(
                self, "tolerance_written", written_fraction(self.tolerance)
            )
        object.__setattr__(
            self, "threshold", as_ratio(self.threshold, field="threshold")
        )
        object.__setattr__(
            self, "tolerance", as_ratio(self.tolerance, field="tolerance")
        )

    def _error(self, reason: str, matrix: Matrix) -> Verdict:
        return self._error_with(reason, matrix.as_metadata())

    def _error_with(self, reason: str, metadata: dict[str, object]) -> Verdict:
        return Verdict(
            score=Score(name=self.name, score=None, metadata=metadata),
            threshold=float(self.threshold),
            tolerance=float(self.tolerance),
            status="error",
            reason=reason,
            assertion_id=self.identity,
        )

    def _nothing_to_measure(
        self, what: str, said: str, left_out: Matrix, metadata: dict[str, object]
    ) -> Verdict:
        """The verdict of an aggregate with no case to count.

        **`not_applicable` where the check applied to none of its cases**: at
        least one was left out for that, and none because it could not be
        judged or has no label. Nothing went wrong, so it is no error, and it
        moves no exit code. With one of those two the answer is still owed, and
        it is the `error` an empty denominator always was. A case the suite
        itself leaves out, suspended, a canary, a calibration case, a reviewed
        answer or one not asked, changes neither. (ADR 0092 §3; ADR 0002 §10)
        """
        if (
            left_out.not_applicable_excluded
            and not left_out.errored_excluded
            and not left_out.unlabelled_excluded
        ):
            return Verdict(
                score=Score(name=self.name, score=None, metadata=metadata),
                threshold=float(self.threshold),
                tolerance=float(self.tolerance),
                status="not_applicable",
                reason=(
                    f"{what} does not apply: the check it counts applied to no "
                    f"case ({said})"
                ),
                assertion_id=self.identity,
            )
        return self._error_with(
            f"nothing to measure: {what} has an empty denominator ({said})", metadata
        )

    def _graded(self, value: float, reason: str, matrix: Matrix) -> Verdict:
        # ADR 0009 §1, and this site is the reason the record exists: the
        # rounding arrived here in 0.6.0 as a crash fix (`55e9d2f`) and was a
        # boundary ruling nobody wrote down. An accuracy of 14/21 against a
        # threshold of 0.666667 is `fail` unrounded and `pass` once both are
        # rounded — and the Verdict rightly refuses to exist, turning the run's
        # gate into a traceback. Both sides need it: the threshold arrives from
        # `as_ratio` unrounded too, so "2/3" hits the same edge from the other
        # direction. (friction 34)
        #
        # **An empty denominator is refused here as `_ratio` refuses it**, in the
        # same words. `_ratio` checks its own before it gets here; an aggregate
        # over raw scores reaches this exit directly, and a mean over no score
        # is whatever its author's code says it is, `1.0` included. What it
        # counts is every case that reached it judged, with a label or without
        # one. The refusal reads where the outcomes went, so it needs the matrix
        # `build_matrix` built from them: one that counted nothing at all, a
        # `Matrix()` handed in by an aggregate that never built one, names no
        # outcome and says nothing about a denominator, and grades as before.
        # (#735)
        excluded = (
            matrix.suspended_excluded
            + matrix.errored_excluded
            + matrix.canary_excluded
            + matrix.calibration_excluded
            + matrix.reviewed_excluded
            + matrix.not_asked_excluded
            + matrix.not_applicable_excluded
        )
        if matrix.considered + matrix.unlabelled_excluded == 0 and excluded:
            return self._nothing_to_measure(
                self.name, self._excluded(matrix), matrix, matrix.as_metadata()
            )
        return self._graded_with(at_precision(value), reason, matrix.as_metadata())

    def _graded_with(
        self, value: float, reason: str, metadata: dict[str, object]
    ) -> Verdict:
        """A verdict at `value`, already at precision, with `metadata` as
        written: the exit `_graded` takes, for an aggregate that writes no
        matrix."""
        return Verdict(
            score=Score(name=self.name, score=value, metadata=metadata),
            threshold=float(self.threshold),
            tolerance=float(self.tolerance),
            status="pass" if meets(value, float(self.threshold)) else "fail",
            reason=reason,
            assertion_id=self.identity,
        )

    def _excluded(self, matrix: Matrix) -> str:
        """The two exclusions, always rendered beside the number.

        `suspended_excluded` is the one figure in this product that can be
        improved by doing *less* work — setting aside a case that fails raises
        the ratio without anyone lying. It is never printed on its own.
        """
        # Worded without a noun so it reads at every count: "1 counted" rather
        # than "1 cases counted".
        text = (
            f"{matrix.considered} counted, "
            f"{matrix.suspended_excluded} suspended, "
            f"{matrix.errored_excluded} could not be judged"
        )
        # Silent at zero, and that is not only tidiness: rendered always, this
        # clause would rewrite the recorded `reason` of every aggregate verdict
        # in every committed baseline, in every suite that has no canary at all.
        # (ADR 0016 §3)
        if matrix.canary_excluded:
            text += f", {matrix.canary_excluded} canary"
        if matrix.calibration_excluded:
            text += f", {matrix.calibration_excluded} calibration"
        if matrix.reviewed_excluded:
            text += f", {matrix.reviewed_excluded} reviewed"
        if matrix.not_asked_excluded:
            text += f", {matrix.not_asked_excluded} not asked"
        if matrix.not_applicable_excluded:
            text += f", {matrix.not_applicable_excluded} not applicable"
        return text

    def _ratio(
        self, numerator: int, denominator: int, label: str, matrix: Matrix
    ) -> Verdict:
        if denominator == 0:
            if matrix.considered:
                # Some case was counted, and none in the cells this figure
                # divides by: a precision where the system kept nothing. The
                # check did apply, so the answer is owed. (ADR 0092 §3)
                return self._error(
                    f"nothing to measure: {label} has an empty denominator "
                    f"({self._excluded(matrix)})",
                    matrix,
                )
            return self._nothing_to_measure(
                label, self._excluded(matrix), matrix, matrix.as_metadata()
            )
        value = numerator / denominator
        return self._graded(
            value,
            f"{label} {value:.6f} = {numerator}/{denominator} "
            f"({self._excluded(matrix)})",
            matrix,
        )


@dataclass(frozen=True, slots=True)
class Precision(RunAssertionBase):
    """Of the cases the system kept, how many should have been kept.

    `TP / (TP + FP)`. Empty denominator — the system kept nothing — is `error`,
    not a perfect score.
    """

    over: str
    threshold: Ratio
    tolerance: Ratio
    name: str = "precision"
    KIND: ClassVar[CheckKind] = "aggregate"
    by_group: bool = False
    group: str | None = field(init=False, default=None)
    #: The tolerance as a fraction `"k/n"`, where it was written as one;
    #: `None` otherwise. (`RunAssertionBase._normalize`)
    tolerance_written: str | None = field(init=False, default=None, repr=False)

    def __post_init__(self) -> None:
        self._normalize()

    def __call__(self, outcomes: Sequence[CaseOutcome]) -> Verdict:
        m = build_matrix(outcomes)
        return self._ratio(
            m.true_positive, m.true_positive + m.false_positive, "precision", m
        )


@dataclass(frozen=True, slots=True)
class Recall(RunAssertionBase):
    """Of the cases that should have been kept, how many were.

    `TP / (TP + FN)`. Empty denominator — nothing was marked positive — is
    `error`: a recall over no positives is a number with no meaning.
    """

    over: str
    threshold: Ratio
    tolerance: Ratio
    name: str = "recall"
    KIND: ClassVar[CheckKind] = "aggregate"
    by_group: bool = False
    group: str | None = field(init=False, default=None)
    #: The tolerance as a fraction `"k/n"`, where it was written as one;
    #: `None` otherwise. (`RunAssertionBase._normalize`)
    tolerance_written: str | None = field(init=False, default=None, repr=False)

    def __post_init__(self) -> None:
        self._normalize()

    def __call__(self, outcomes: Sequence[CaseOutcome]) -> Verdict:
        m = build_matrix(outcomes)
        return self._ratio(
            m.true_positive, m.true_positive + m.false_negative, "recall", m
        )


@dataclass(frozen=True, slots=True)
class Accuracy(RunAssertionBase):
    """How often the system agreed with the mark: `(TP + TN) / considered`.

    This is the figure that measured 14, 14, 15, 15 out of 21 across four runs
    of an unchanged prompt — the observation that made aggregates the gate.
    """

    over: str
    threshold: Ratio
    tolerance: Ratio
    name: str = "accuracy"
    KIND: ClassVar[CheckKind] = "aggregate"
    by_group: bool = False
    group: str | None = field(init=False, default=None)
    #: The tolerance as a fraction `"k/n"`, where it was written as one;
    #: `None` otherwise. (`RunAssertionBase._normalize`)
    tolerance_written: str | None = field(init=False, default=None, repr=False)

    def __post_init__(self) -> None:
        self._normalize()

    def __call__(self, outcomes: Sequence[CaseOutcome]) -> Verdict:
        m = build_matrix(outcomes)
        return self._ratio(
            m.true_positive + m.true_negative, m.considered, "accuracy", m
        )


@dataclass(frozen=True, slots=True)
class F1(RunAssertionBase):
    """The harmonic mean of precision and recall: `2TP / (2TP + FP + FN)`.

    Written in that form rather than as `2PR / (P + R)` because the two are the
    same number and only this one has a single denominator to check: computing
    it from the two ratios means handling three empty denominators instead of
    one, and deciding what `F1` means when precision itself errored.

    Why it is worth having next to the other three: precision and recall trade
    against each other, so a change that moves both — a stricter prompt that
    keeps fewer items and gets more of them right — makes each of them tell half
    the story. `F1` is the one number that goes down when the trade was a bad
    one. It is a gate on the balance, not a replacement for either.

    Empty denominator means no true positives and no mistakes of either kind —
    nothing was kept and nothing should have been — which is `error`, not a
    perfect score, for the same reason as `Precision`.
    """

    over: str
    threshold: Ratio
    tolerance: Ratio
    name: str = "f1"
    KIND: ClassVar[CheckKind] = "aggregate"
    by_group: bool = False
    group: str | None = field(init=False, default=None)
    #: The tolerance as a fraction `"k/n"`, where it was written as one;
    #: `None` otherwise. (`RunAssertionBase._normalize`)
    tolerance_written: str | None = field(init=False, default=None, repr=False)

    def __post_init__(self) -> None:
        self._normalize()

    def __call__(self, outcomes: Sequence[CaseOutcome]) -> Verdict:
        m = build_matrix(outcomes)
        tp = m.true_positive
        return self._ratio(
            2 * tp, 2 * tp + m.false_positive + m.false_negative, "f1", m
        )


@dataclass(frozen=True, slots=True)
class PassRate(RunAssertionBase):
    """Of the cases counted, how many passed the check named by `over`:
    `passed / counted`. **No label**: nothing is marked, the check's own
    verdict is the whole question.

    - **A case that could not be judged is counted, as not passed.** Where
      `Accuracy` leaves it out of the matrix, a pass rate keeps it in: a check
      that errored did not pass, and a rate that rose because a case stopped
      being judged would be the one figure improved by doing less. The reason
      says how many, as *"N could not be judged and count as not passed"*.
    - **Left out as for `Accuracy`:** a suspended case, a canary, a
      calibration case and a reviewed answer. They are not evidence about the
      population this rate measures.
    - **A case the check did not apply to is left out too**, under
      `not_applicable_excluded`: it neither passed nor failed. Where the check
      applied to no case, the rate is `not_applicable` itself. (ADR 0092 §2,
      §3)
    - **The count is written as `considered`**, the cases the rate was computed
      over, so a comparison against a reference counted over another number of
      cases reads as not a movement, in both directions (ADR 0012 §3). There
      are no matrix cells: `passed`, `not_passed` and `errored_counted` are
      written instead, and `passed + not_passed` is `considered`.
    - **Empty denominator — every case left out — is `error`**, not a perfect
      score (ADR 0002 §10).

    For a rate over every check of a case, name as `over` a check of the
    suite's own that combines them, or declare one `PassRate` per check.
    """

    over: str
    threshold: Ratio
    tolerance: Ratio
    name: str = "pass_rate"
    KIND: ClassVar[CheckKind] = "aggregate"
    by_group: bool = False
    group: str | None = field(init=False, default=None)
    #: The tolerance as a fraction `"k/n"`, where it was written as one;
    #: `None` otherwise. (`RunAssertionBase._normalize`)
    tolerance_written: str | None = field(init=False, default=None, repr=False)

    def __post_init__(self) -> None:
        self._normalize()

    @property
    def requires_label(self) -> bool:
        """False: a pass rate reads the check's verdict and no mark."""
        return False

    def __call__(self, outcomes: Sequence[CaseOutcome]) -> Verdict:
        passed = failed = errored = 0
        left_out: list[CaseOutcome] = []
        for outcome in outcomes:
            verdict = outcome.verdict
            if (
                outcome.canary
                or outcome.calibration
                or outcome.reviewed
                or outcome.not_asked
                or verdict is None
                or verdict.status == "not_applicable"
            ):
                left_out.append(outcome)
            elif verdict.status == "error":
                errored += 1
            elif verdict.passed:
                passed += 1
            else:
                failed += 1
        # The exclusions as `build_matrix` counts them, over the cases left out
        # alone: every one of them lands in an exclusion, none in a cell.
        exclusions = build_matrix(left_out)
        counted = passed + failed + errored
        metadata: dict[str, object] = {
            key: value
            for key, value in exclusions.as_metadata().items()
            if key not in _MATRIX_CELLS
        }
        metadata.update(
            considered=counted,
            passed=passed,
            not_passed=failed + errored,
            errored_counted=errored,
        )
        said = self._counted_said(counted, errored, exclusions)
        if counted == 0:
            return self._nothing_to_measure(self.name, said, exclusions, metadata)
        value = passed / counted
        return self._graded_with(
            at_precision(value),
            f"{self.name} {value:.6f} = {passed}/{counted} ({said})",
            metadata,
        )

    def _counted_said(self, counted: int, errored: int, left_out: Matrix) -> str:
        """`_excluded`'s clause, for cases counted rather than left out: an
        errored case is in the count, and said to be."""
        text = f"{counted} counted, {left_out.suspended_excluded} suspended"
        if errored:
            verb = "counts" if errored == 1 else "count"
            text += f", {errored} could not be judged and {verb} as not passed"
        if left_out.canary_excluded:
            text += f", {left_out.canary_excluded} canary"
        if left_out.calibration_excluded:
            text += f", {left_out.calibration_excluded} calibration"
        if left_out.reviewed_excluded:
            text += f", {left_out.reviewed_excluded} reviewed"
        if left_out.not_asked_excluded:
            text += f", {left_out.not_asked_excluded} not asked"
        if left_out.not_applicable_excluded:
            text += f", {left_out.not_applicable_excluded} not applicable"
        return text


#: The four cells `Matrix.as_metadata()` writes, which a pass rate has none of.
_MATRIX_CELLS = frozenset(
    {"true_positive", "false_positive", "true_negative", "false_negative"}
)


def grouped_name(name: str, group: str) -> str:
    """The name an aggregate takes once it is scoped to one group.

    `precision` becomes `precision[group=travel]`. Written here, once, because
    it is a **public string**: it lands in `Run.aggregate[].assertion` in every
    run file and promoted baseline, in `compare --json` and `diff --json`, and
    in both rendered documents. Changing the grammar later is a diff of every
    artifact anyone kept. (ADR 0010 §3)

    Brackets rather than `precision.travel` or `precision/travel` because a
    group name is user data: it may contain a dot, and a slash already reads as
    a path in a product that writes `anthropic/claude-haiku-4-5` for a model
    label. `[group=…]` also says *which* axis was split, which is what lets a
    second axis be added one day rather than replacing this one.
    """
    return f"{name}[group={group}]"


#: The marker `grouped_name` writes and `split_grouped_name` looks for. Named
#: so the two cannot drift, and so `Suite` can refuse a declared name that
#: forges it.
GROUP_MARKER = "[group="


def split_grouped_name(name: str) -> tuple[str, str | None]:
    """`grouped_name` read backwards: `("precision", "travel")`, or
    `("precision", None)` for a whole-run aggregate.

    It exists because a **stored** run carries the group only inside the name:
    `CaseResult` records no group and `Verdict` has no field for one, which is
    ADR 0010 §1 keeping membership in the repository. So a report rendering a
    run off disk has the name and nothing else, and parsing it is the only way
    back. Here rather than in the renderer, for §3's reason: the grammar is a
    public format and it is written once.

    The tail is taken to the **last** bracket, so a group whose name itself
    ends in one survives the round trip. This is used for ordering and never
    for identity — that is `assertion_id`'s job — so a name nothing produced
    simply reads as ungrouped.
    """
    prefix, marker, rest = name.partition(GROUP_MARKER)
    if not marker or not rest.endswith("]"):
        return name, None
    return prefix, rest[:-1]


def written_fraction(value: Ratio) -> str | None:
    """`"k/n"` where `value` was written as a fraction, a string with a slash
    or a `Fraction`, and `None` where it was written as a number. As written:
    `"4/42"` stays `4/42`, which `Fraction` would reduce to `2/21`."""
    if isinstance(value, str) and "/" in value:
        head, _slash, tail = (part.strip() for part in value.partition("/"))
        return f"{head}/{tail}"
    if isinstance(value, Fraction):
        return f"{value.numerator}/{value.denominator}"
    return None


def expand_by_group(
    assertions: Sequence[RunAssertion], groups: Sequence[str]
) -> tuple[RunAssertion, ...]:
    """Every declared aggregate, plus one per group for those that asked.

    **The expansion adds; it never replaces.** The whole-run instance comes
    through untouched — same identity, same threshold, same baseline — and the
    scoped ones follow it. A suite that sets the flag loses no figure it had.

    Order is fixed and total: per declared aggregate, the whole-run instance
    first, then its groups in the order given (the caller sorts). That is what
    makes two identical suites produce identical `config_hash`es, and it is
    also where the report's column order comes from — the grid inherits it
    instead of sorting again. (ADR 0010 §6, §9)

    `groups` is a sequence of names rather than the cases they came from: the
    core imports nothing from `digline.run`, and a `Case` is that package's.
    Whoever holds the cases derives the set and passes it.

    The flag is read with `getattr` on purpose. `RunAssertion` is a structural
    `Protocol`, so adding a member to it would unmatch every third-party
    aggregate that satisfies it without subclassing `RunAssertionBase`. One
    that never heard of groups answers `False`, never expands, and keeps
    working — which is also the honest outcome, since nothing has told it how
    to name itself per group.
    """
    out: list[RunAssertion] = []
    for assertion in assertions:
        out.append(assertion)
        if not getattr(assertion, "by_group", False):
            continue
        _check_expandable(assertion)
        for group in groups:
            scoped = replace(
                cast(Any, assertion), name=grouped_name(assertion.name, group)
            )
            # After `replace`, because `group` is `init=False`: the constructor
            # will not take it, which is the whole of §5's refusal. Same
            # `object.__setattr__` on a frozen dataclass that `_normalize` uses.
            object.__setattr__(scoped, "group", group)
            # And the fraction as written, which `replace` re-normalized away
            # from the float it was handed.
            written = getattr(assertion, "tolerance_written", None)
            if written is not None:
                object.__setattr__(scoped, "tolerance_written", written)
            out.append(cast(RunAssertion, scoped))
    return tuple(out)


def _check_expandable(assertion: RunAssertion) -> None:
    """Refuse a `by_group` the expansion could not honour, and say why.

    Both failures are the same mistake — an aggregate that opted in without
    inheriting what opting in needs — and both are worth a sentence rather than
    the `TypeError` from `replace()` or the `AttributeError` from setting a
    slot that does not exist.
    """
    if not is_dataclass(assertion) or isinstance(assertion, type):
        raise AssertionShapeError(
            f"{type(assertion).__name__} sets by_group but is not a dataclass, "
            "so it cannot be copied per group. Subclass RunAssertionBase and "
            "declare it with @dataclass(frozen=True)"
        )
    if not any(f.name == "group" for f in fields(assertion)):
        raise AssertionShapeError(
            f"{type(assertion).__name__} sets by_group but declares no `group` "
            "field, so an expanded copy would have nowhere to record which "
            "group it counts. Add "
            "`group: str | None = field(init=False, default=None)`"
        )


def _at(verdict: Verdict, index: int) -> Verdict:
    """The verdict one sample would have produced on its own.

    `score >= threshold` on a verdict that already carries both, which is why
    §7 costs nothing: no call to a target, no call to a judge, arithmetic over
    numbers the run already recorded. The comparison is the one rule of
    ADR 0009 §1, like every other in this file — both operands are already at
    storage precision here, and it is spelled that way so the next reader does
    not have to establish that before trusting it.
    """
    if index in verdict.score.not_applicable_at:
        # What this sample said on its own, and no vote. (ADR 0092 §4)
        return Verdict(
            score=Score(name=verdict.score.name, score=None),
            threshold=verdict.threshold,
            tolerance=verdict.tolerance,
            status="not_applicable",
            reason=f"the check did not apply to sample {index + 1}",
            assertion_id=verdict.assertion_id,
        )
    # The scores leave out the samples the check did not apply to, so the one
    # at `index` comes as many places earlier as there are of them before it.
    skipped = sum(1 for at in verdict.score.not_applicable_at if at < index)
    score = verdict.score.samples[index - skipped]
    return Verdict(
        score=Score(name=verdict.score.name, score=score),
        threshold=verdict.threshold,
        tolerance=verdict.tolerance,
        status="pass" if meets(score, verdict.threshold) else "fail",
        reason=f"sample {index + 1} scored {score:.6f}",
        assertion_id=verdict.assertion_id,
    )


def per_sample_outcomes(
    outcomes: Sequence[CaseOutcome],
) -> tuple[tuple[CaseOutcome, ...], ...]:
    """The same cases as each single sample saw them: one list per sample index.

    Empty — meaning *there is no interval to compute* — unless every case that
    was judged carries the same number of samples. Reading across lists of
    different lengths would align sample 2 of one case with sample 3 of another
    and call the result a measurement, and an aggregate is a statement about the
    whole run: it is either the same run N times or it is nothing.

    A case with no verdict was suspended, and a case whose verdict errored could
    not be judged at all — neither has samples and both pass straight through,
    to be excluded by `build_matrix` exactly as they are in the folded run. So
    does a case the check applied to in no sample.

    A sample the check did not apply to is counted among a case's samples and
    put back in its place, so a case the rule reached in two samples of three
    does not delete the interval of every aggregate. (ADR 0092 §4)
    """
    counts = {
        len(outcome.verdict.score.samples)
        + len(outcome.verdict.score.not_applicable_at)
        for outcome in outcomes
        # A canary is left out of the length check as well as out of the matrix,
        # and this is the trap the flag would otherwise walk into: a canary
        # sampled differently from the rest would silently delete the noise
        # interval of **every aggregate in the run**, and the loss would look
        # exactly like a suite that had not been sampled. It passes through to
        # `build_matrix`, which excludes it anyway — the treatment suspended and
        # errored cases already get here, for the same reason: they are not in
        # the count being aligned. (ADR 0016 §4)
        if outcome.verdict is not None
        and outcome.verdict.status in ("pass", "fail")
        and not outcome.canary
        # And the calibration case for the same trap: it samples the judge alone,
        # and nothing obliges its count to match. (ADR 0024 §4.4)
        and not outcome.calibration
        # And a reviewed answer, for the calibration case's reason. (ADR 0059 §1)
        and not outcome.reviewed
    }
    if len(counts) != 1:
        return ()
    total = counts.pop()
    if total < 2:
        return ()
    return tuple(
        tuple(
            outcome
            if outcome.verdict is None
            or outcome.canary
            or outcome.calibration
            or outcome.reviewed
            or not outcome.verdict.score.sampled
            else CaseOutcome(
                case_id=outcome.case_id,
                label=outcome.label,
                verdict=_at(outcome.verdict, index),
            )
            for outcome in outcomes
        )
        for index in range(total)
    )


def with_noise_interval(
    assertion: RunAssertion, outcomes: Sequence[CaseOutcome]
) -> Verdict:
    """The aggregate's verdict, and how far it moves.

    An aggregate is computed once per run from the folded per-case verdicts, so
    it has no samples of its own and the per-case floor of ADR 0006 §5 would
    never reach it. But the event this ADR was written for *is* an aggregate:
    accuracy moved by one case in twenty-one and came back. So the assertion is
    evaluated once more per sample index, and the N results supply the interval.

    **The recorded score does not change.** It stays what it is today — computed
    from the folded per-case verdicts, which are the suite's answers. The
    per-sample values answer a different question, "what would a single run have
    said", and that question's only job here is to size the noise. Keeping the
    two apart is also what leaves every threshold measured against the current
    definition still valid. (ADR 0006 §7)
    """
    verdict = assertion(outcomes)
    if verdict.score.score is None:
        return verdict
    slices = per_sample_outcomes(outcomes)
    if not slices:
        return verdict
    # A sample index whose aggregate could not be computed at all — precision
    # over a sample where the system kept nothing — contributes no value, for
    # the same reason an errored sample contributes none to a per-case interval.
    scores = [
        sampled.score.score
        for sampled in (assertion(one) for one in slices)
        if sampled.score.score is not None
    ]
    if not scores:
        return verdict
    return replace(
        verdict,
        score=Score(
            name=verdict.score.name,
            score=verdict.score.score,
            metadata=verdict.score.metadata,
            samples=tuple(scores),
            sample_min=min(scores),
            sample_max=max(scores),
        ),
    )
