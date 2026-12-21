"""What is declared: the cases, and the suite that judges them.

A `Suite` is a declaration, not an execution. It says who the results belong to,
where they were produced, what is checked and on what — and nothing about how to
produce them, which is the `Target`'s business.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Container, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, fields, is_dataclass, replace
from pathlib import Path
from typing import Literal, cast

from digline.core import (
    GROUP_MARKER,
    NOTHING_EXTRA,
    Assertion,
    Before,
    CalibrationBand,
    CaseKinds,
    Composite,
    Declared,
    Disclosure,
    EachStep,
    Faithfulness,
    FromAutoevals,
    Label,
    LlmRubric,
    MaxSteps,
    Minter,
    Never,
    Output,
    Repeated,
    RunAssertion,
    Subsequence,
    ToolCalledWith,
    ToolsCalled,
    canonical,
    config_hash,
    expand_by_group,
    judged,
    project_check_name,
    tolerance_is_blind,
    tolerance_or_zero,
)
from digline.core.aggregate import RUN_ASSERTION_MEMBERS
from digline.core.assertions import (
    ASSERTION_MEMBERS,
    AssertionBase,
    check_shape,
    expectation_key,
)
from digline.core.ratio import Ratio, as_agreement
from digline.core.refused import NameRef, RefusedError, Written
from digline.core.run import ProposalMeasured, RecordedStep
from digline.core.sampling import declared_at_least, judgements_per_answer
from digline.core.tokens import TokenKind
from digline.core.types import OMITTED_WHILE_NONE, ExpectValue, floor_width_refusal

__all__ = [
    "BlindTolerance",
    "Calibration",
    "CaptureSource",
    "CallPlan",
    "Case",
    "HeldIn",
    "PartialOf",
    "Revised",
    "ReviewedAnswer",
    "judged_names",
    "ReviewedCounts",
    "TRAJECTORY_CHECKS",
    "Suite",
    "blind_tolerances",
    "checks_asked",
    "idle_checks",
    "planned_calls",
    "reviewed_counts",
    "suite_notes",
    "undeclared_kinds",
]


@dataclass(frozen=True, slots=True)
class PartialOf:
    """The mark `Suite.partial` puts on the suite it derives: the suite as
    declared, and the `min_agreement` given beside the sample count, as given.
    The driver stamps `Run.partial` from it, and a journal's header records it
    so that `--resume` rebuilds the same measurement. (ADR 0076 §1, §4)"""

    whole: Suite
    min_agreement: Ratio | None = None
    #: Set where the checks are a proposal's and not the suite's: which file and
    #: which of its checks. (ADR 0081 §10)
    proposal: ProposalMeasured | None = None


def _watching(case: Case) -> bool:
    """Whether `case` watches the model or the judge rather than measuring the
    system: a canary, a calibration case or a reviewed answer. Counted in no
    aggregate, and asked for no label. (ADR 0016 §1, ADR 0024 §4.2, ADR 0059
    §1)"""
    return (
        case.canary or case.calibration is not None or case.reviewed_answer is not None
    )


def case_kinds_of(cases: Iterable[Case]) -> CaseKinds:
    """The ids of `cases`, one set per kind. The kinds are exclusive, which
    `Case` holds, so each id is in one set: a canary first, then a
    calibration case, then a reviewed answer, else the subject. (ADR 0049 §3,
    ADR 0059 §1)"""
    listed = list(cases)
    return CaseKinds(
        subject=frozenset(c.id for c in listed if not _watching(c)),
        canaries=frozenset(c.id for c in listed if c.canary),
        calibration=frozenset(c.id for c in listed if c.calibration is not None),
        reviewed=frozenset(c.id for c in listed if c.reviewed_answer is not None),
    )


def _listed(kind: TokenKind, names: Iterable[str]) -> tuple[str | NameRef, ...]:
    """Names in a sentence, comma-separated and unquoted as `", ".join` wrote
    them, each one a name a front end that projects can mint. (ADR 0054 §8)"""
    parts: list[str | NameRef] = []
    for name in names:
        if parts:
            parts.append(", ")
        parts.append(NameRef(kind, name, quoted=False))
    return tuple(parts)


@dataclass(frozen=True, slots=True)
class CaptureSource:
    """Where captured cases are written, and the regime they are written
    under. (ADR 0023 §3, §7, §8)

    The minimal declaration: the file and the regime, and none of §3's
    `read`, `explicit` or `ambiguous`. What fills it today is `digline record
    import`, which reads the recorder's recordings itself (ADR 0058 §4).

    `cases_file` is capture's own file, never the suite's other cases: the
    import appends to it and nothing else, and **the suite loads it**, with
    `digline.host.read_cases`, beside its own cases. A relative path is read
    from the suite file's directory.

    `repository` has no default, because the regime is declared, never
    looked up (§8): `"private"` means readable only inside the perimeter of
    whoever owns the text, and the input is written whole; `"public"` means
    the import writes no third-party text, and a recorded case is that text,
    so under it the import lists and refuses to write.

    Outside `config_hash`, like `record_responses`: declaring a source moves
    no score; what moves a baseline is the cases it adds, and they move
    `cases_digest`.

    `check` is the judged assertion the cases written from it are reviewed
    for: a person's yes or no at the import becomes a `ReviewedAnswer` for
    that check, and only that check runs on it (ADR 0059 §1). A source without
    one lists, and refuses to write, by name. The suite refuses a `check` that
    is not one of its judged assertions when it is loaded.
    """

    cases_file: Path
    repository: Literal["private", "public"]
    check: str | None = None

    def __post_init__(self) -> None:
        # `str` accepted and made a `Path` here, the rule `artifacts` follows.
        object.__setattr__(self, "cases_file", Path(self.cases_file))
        if not str(self.cases_file).strip():
            raise RefusedError("CaptureSource.cases_file must name a file")
        if self.repository not in ("private", "public"):
            raise RefusedError(
                'CaptureSource.repository must be "private" or "public", and '
                "has no default: whether the text may be written is declared, "
                "never looked up (ADR 0023 §8)"
            )
        if self.check is not None and (
            not isinstance(self.check, str) or not self.check  # pyright: ignore[reportUnnecessaryIsInstance]
        ):
            raise RefusedError(
                "CaptureSource.check must name a judged assertion of the suite, "
                "or be left unset: an empty name is a check nobody can run"
            )


@dataclass(frozen=True, slots=True)
class Calibration:
    """A fixed answer, known to be partially correct, and the band a judge that
    still has a scale places it in.

    The canary watches whether the model is still that model; this watches
    whether the scale is still a scale. A judge that has gone binary is *more*
    repeatable, not less, so no amount of repetition sees the collapse — an
    answer the author knows to be half right, scored at 1.0, does. (ADR 0024 §1)

    It is a **fixed answer, not a flag on a generated one**: an answer the target
    generates today is not known to be partial. So the target is never called
    for this case. The driver hands `output` and `input` to the suite's mapper
    as a `Response`, which keeps the judge on the path the real cases take —
    the mapper is where a context is built, and so where a truncation would sit.
    (ADR 0024 §4.1)

    `output` and `input` are **payload**. Neither *field* is ever written into a
    run, recorded responses or not: they are in the committed cases file
    already, and a second copy under `runs/` would be a second record of the
    same data. What the run holds is the band `Suite.band` builds: the check's
    identity, its name and two numbers.
    A judge's own `reason` may still quote them inside the perimeter, as any
    reason may quote any answer, and every boundary drops it. (ADR 0024 §4.7,
    amended 2026-09-17)

    `input` is `None` when it is not declared and `""` when it is declared
    empty, and the two are different facts. A check that shows the judge the
    question refuses the first — see `Suite` — because a control instrument
    graded blind would fail for a reason unrelated to what it controls. (ADR
    0024 §4.2, amended 2026-09-17)

    Whether an answer makes a good calibration — four claims, two supported; a
    reply that satisfies half a rubric — is the author's craft, and nothing here
    checks it.
    """

    output: Output
    #: The name of the judged assertion this case calibrates. Only that check
    #: runs on the case (ADR 0024 §4.3).
    check: str
    low: float
    high: float
    input: str | None = None

    def __post_init__(self) -> None:
        if not self.output:
            # The `expected=""` refusal, for the same reason: an empty answer
            # is not partially correct, it is nothing, and a band placed around
            # the score of nothing calibrates nothing.
            raise RefusedError(
                Written.said(
                    "the calibration of ",
                    NameRef("calibration_check", self.check),
                    " declares an empty output: a "
                    "calibration answer is one known to be partially correct, and "
                    "an empty one is not an answer at all",
                )
            )
        # Checked here so a malformed band is refused at declaration, with the
        # core's own sentence, and not first at the end of a paid run. The band
        # itself waits for the suite: only it knows which assertion `check` is.
        _ = CalibrationBand.bounds(self.check, self.low, self.high)


#: The checks that read a trajectory, the core's seven: what a reviewed answer
#: with steps is asked beside its check, and what a replay refuses where the
#: steps were not recorded. Named types, because a check of the user's own
#: that reads `metadata["response"]["steps"]` cannot be told from here.
#: (ADR 0060 §4; ADR 0059 §1, amended 2026-11-05; ADR 0091)
TRAJECTORY_CHECKS: tuple[type[AssertionBase], ...] = (
    ToolsCalled,
    ToolCalledWith,
    Subsequence,
    Before,
    Never,
    MaxSteps,
    EachStep,
)


def _names(failing: object) -> tuple[str, ...]:
    """`failing` as a tuple of check names, or a refusal: a list of names, each
    a non-empty string, none twice, and never empty where it is given."""
    if isinstance(failing, str) or not isinstance(failing, (list, tuple)):
        raise RefusedError(
            f"failing={failing!r}: it is a list of the names of the judged "
            "checks the person expected to fail"
        )
    names = tuple(cast("Sequence[object]", failing))
    if not names:
        raise RefusedError(
            "failing is empty: a no about the whole answer names the checks "
            "that failed, and an empty list names none"
        )
    if not all(isinstance(name, str) and name for name in names):
        raise RefusedError(
            f"failing={failing!r}: each entry is the name of a judged check"
        )
    if len(set(names)) != len(names):
        raise RefusedError(f"failing={failing!r} names a check twice")
    return cast("tuple[str, ...]", names)


def _verdict_rules(
    good: object, failing: object, *, whole: bool, about: str
) -> tuple[str, ...] | None:
    """The rules `good` and `failing` keep together, in a verdict and in its
    revision alike (ADR 0067 §4): `good` true or false; `failing` only on a no
    about the whole answer, where it is required."""
    if type(good) is not bool:
        raise RefusedError(
            f"the reviewed answer for {about} gives good={good!r}: good is "
            "true or false, the person's yes or no, and a value that is merely "
            "truthy is not one a person said"
        )
    if failing is None:
        if whole and not good:
            raise RefusedError(
                f"the reviewed answer for {about} says no about the whole "
                "answer and names no check that failed: give failing, the "
                "names of the judged checks the person expected to fail. A no "
                "that does not say which part was wrong expects nothing of any "
                "check"
            )
        return None
    if not whole:
        raise RefusedError(
            f"the reviewed answer for {about} names failing beside a check: a "
            "verdict about one check is that check's, and failing belongs to a "
            "verdict about the whole answer"
        )
    if good:
        raise RefusedError(
            f"the reviewed answer for {about} names failing beside a yes: a "
            "yes about the whole answer expects every judged check to pass"
        )
    return _names(failing)


@dataclass(frozen=True, slots=True)
class Revised:
    """The person's verdict after she read the judge's disagreements.
    (ADR 0067 §2)

    Written only where she changes her mind, never copied from the verdict it
    revises, and never in place of it: both are kept. The gate holds this one.
    `good` and `failing` keep the verdict's own rules; `by` is her name, given
    with the revision and never read from a machine; `at` is when, as the host
    read the clock, in ISO 8601.
    """

    good: bool
    by: str
    at: str
    failing: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.by, str) or not self.by.strip():  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError(
                "a revised verdict names nobody: `by` is the name of the "
                "person who changed it, never read from git or the environment"
            )
        if not isinstance(self.at, str) or not self.at:  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError("a revised verdict says no `at`, when it was given")
        if self.failing is not None:
            object.__setattr__(self, "failing", _names(self.failing))


@dataclass(frozen=True, slots=True)
class HeldIn:
    """A held-out answer moved among the held-in ones, by a person, at a time.
    (ADR 0067 §1 (e), by the ruling of 2026-11-23, P-1719)

    Recorded as a revision is: `by` is her name, given with the move and never
    read from a machine, and `at` is when, as the host read the clock. The
    answer is held in from then on, and its verdicts join the held-in
    figures: once read before the rubric is frozen, it no longer tests it.
    """

    by: str
    at: str

    def __post_init__(self) -> None:
        if not isinstance(self.by, str) or not self.by.strip():  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError(
                "a move to the held-in answers names nobody: `by` is the name "
                "of the person who moved it, never read from git or the "
                "environment"
            )
        if not isinstance(self.at, str) or not self.at:  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError(
                "a move to the held-in answers says no `at`, when it was made"
            )


@dataclass(frozen=True, slots=True)
class ReviewedAnswer:
    """An answer the application gave, and a person's yes or no about it.
    (ADR 0059 §1)

    The mechanics are a calibration case's, and the verdict is its own. **The
    answer is fixed**: the recorded response, which the person read, so the
    target is never called for the case. **Only `check` runs on it**, a judged
    assertion of the suite. **The expected verdict is the person's**: for a
    yes, `good=True`, the check passes; for a no it does not. A judge that
    contradicts the person fails the case, in the gate, and the case is kept out
    of the aggregate accuracy, as a canary and a calibration case are.

    It is **not a calibration case**: a calibration band lies strictly between
    0 and 1, so that a judge collapsed onto an extreme is seen, and a yes or a
    no asks for exactly an extreme. So it is a kind of its own, beside ADR 0024
    §4, and never a band at its edge.

    `input` is the question the answer replies to, as the recording carries
    it: the judge reads the question beside the answer, and the target that
    would render it is not called. Both are **payload**, in the cases file and
    nowhere else.

    `good` is a `bool` and nothing else: a person's yes or no is said, and a
    `1`, a `"yes"` or a list that happens to be truthy says nothing a person
    said.

    **An episode's answer carries its steps** (ADR 0059 §1, amended
    2026-11-05): the trajectory the person read beside the answer, in the run
    document's form. Then the suite's checks on a trajectory run on it too,
    and on a yes each of them must pass, as `check` must: a red one is a
    contradiction. `None`, the default, is an answer whose steps were not
    kept, which only `check` is asked about.
    """

    output: Output
    #: The name of the judged assertion this answer was reviewed for. It runs
    #: on the case, with the suite's trajectory checks where `steps` is given.
    #: `None` is a verdict about the whole answer: every judged check of the
    #: suite runs on it (ADR 0067 §4).
    check: str | None
    #: The person's yes or no, given blind. `None` is an answer awaiting it,
    #: chosen for review: the judge judges it and no gate reads that verdict
    #: (ADR 0067 §1 (a)).
    good: bool | None
    input: str
    steps: Sequence[RecordedStep] | None = None
    #: On a no about the whole answer, the names of the judged checks the
    #: person expected to fail; every other judged check is expected to pass.
    #: Required there, refused everywhere else. (ADR 0067 §4)
    failing: Sequence[str] | None = None
    #: The person's verdict after reading the disagreements, kept beside
    #: `good` and never in its place. The gate holds it. (ADR 0067 §2)
    revised: Revised | None = None
    #: Chosen to test the rubric rather than to tune it. Held in by default:
    #: one who forgets reports no test, which is said out loud, rather than a
    #: tuning reported as a test. (ADR 0067 §1 (e))
    held_out: bool = False
    #: Where the answer was held out and was moved among the held-in ones:
    #: who moved it and when. Refused beside `held_out`, which it ended.
    #: (ADR 0067 §1 (e), P-1719)
    held_in: HeldIn | None = None

    def __post_init__(self) -> None:
        if self.check is not None and (
            not isinstance(self.check, str) or not self.check  # pyright: ignore[reportUnnecessaryIsInstance]
        ):
            raise RefusedError(
                "a reviewed answer names no check: `check` is the judged "
                "assertion the person's yes or no is about, and empty is none. "
                "Leave it out for a verdict about the whole answer"
            )
        about = "the whole answer" if self.check is None else repr(self.check)
        if type(self.held_out) is not bool:  # pyright: ignore[reportUnnecessaryComparison]
            raise RefusedError(
                f"the reviewed answer for {about} gives held_out="
                f"{self.held_out!r}: it is true or false"
            )
        if self.held_in is not None:
            if not isinstance(self.held_in, HeldIn):  # pyright: ignore[reportUnnecessaryIsInstance]
                raise RefusedError(
                    f"the reviewed answer for {about} gives held_in="
                    f"{self.held_in!r}: it is an object with by and at"
                )
            if self.held_out:
                raise RefusedError(
                    f"the reviewed answer for {about} is held out and says it "
                    "was moved among the held-in answers: it is one or the other"
                )
        if self.good is None:
            if self.failing is not None or self.revised is not None:
                raise RefusedError(
                    f"the reviewed answer for {about} awaits a verdict, and "
                    "names failing or a revision: there is no verdict yet to "
                    "say which checks failed, or to revise"
                )
        else:
            failing = _verdict_rules(
                self.good, self.failing, whole=self.check is None, about=about
            )
            object.__setattr__(self, "failing", failing)
        if self.revised is not None:
            if not isinstance(self.revised, Revised):  # pyright: ignore[reportUnnecessaryIsInstance]
                raise RefusedError(
                    f"the reviewed answer for {about} gives revised="
                    f"{self.revised!r}: it is an object with good, by and at"
                )
            failing = _verdict_rules(
                self.revised.good,
                self.revised.failing,
                whole=self.check is None,
                about=about,
            )
            if (self.revised.good, failing) == (self.good, self.failing):
                raise RefusedError(
                    f"the reviewed answer for {about} is revised to the verdict "
                    "it already has: a revision is written only where the "
                    "person changed her mind"
                )
        if not self.output:
            raise RefusedError(
                Written.said(
                    "the reviewed answer for ",
                    NameRef("verdict_name", self.check or "the whole answer"),
                    " declares an empty output: the answer is the one the "
                    "person read, and an empty one is no answer to say yes or "
                    "no about",
                )
            )
        if not isinstance(self.input, str) or not self.input:  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError(
                Written.said(
                    "the reviewed answer for ",
                    NameRef("verdict_name", self.check or "the whole answer"),
                    " declares no input: the judge reads the question beside "
                    "the answer, the target that would render it is not "
                    "called, and the recording carries it",
                )
            )
        if self.steps is not None:
            steps = tuple(self.steps) if not isinstance(self.steps, str) else ()
            if (
                isinstance(self.steps, str)
                or not all(isinstance(step, RecordedStep) for step in steps)  # pyright: ignore[reportUnnecessaryIsInstance]
                or [step.index for step in steps] != list(range(len(steps)))
            ):
                raise RefusedError(
                    Written.said(
                        "the reviewed answer for ",
                        NameRef("verdict_name", self.check or "the whole answer"),
                        " declares steps that are not the steps of one "
                        "trajectory, in order from 0",
                    )
                )
            # A tuple, so the answer stays a value: a list given here and
            # changed later changes nothing the run reads.
            object.__setattr__(self, "steps", steps)

    @property
    def held(self) -> tuple[bool | None, tuple[str, ...]]:
        """The verdict the gate holds, and the checks it expects to fail: the
        revision where there is one, else the blind verdict. `None` while the
        answer awaits the person. (ADR 0067 §2)"""
        if self.revised is not None:
            return self.revised.good, tuple(self.revised.failing or ())
        return self.good, tuple(self.failing or ())


@dataclass(frozen=True, slots=True)
class Case:
    """One test case: data, never execution.

    `id` is the key `compare()` pairs on, so it deserves the same care as an
    assertion name: renaming it shows up in the diff as a `new` plus a
    `missing`. In world 1 the developer chooses it and answers for it — these
    are their own test data. On the production-to-repository bridge nobody
    chooses it: digline generates it, and there is no parameter through
    which an application identifier could be passed (ADR 0002 §5).

    `expected` is the value the output is compared against, and it is either
    absent or a real expectation: `None` says the case has nothing to compare
    against, while `""` claims an expectation that every empty output meets.
    The empty one is refused — absence is not emptiness.

    `metadata` is payload unless the suite's `Disclosure` says otherwise, and it
    never reaches a `Score`: an assertion writes its own metadata from what it
    measured.

    `suspended` sets the case aside with a stated reason. The driver does not
    invoke the assertions on it — the skip belongs to the driver, per ADR 0001 —
    but the run records it, so the suspension travels through the store and
    reaches the report instead of showing up as coverage that quietly shrank.

    The reason is mandatory: an empty one is refused for the same cause as an
    empty `Verdict.reason`. And it is payload — a developer writes things like
    "fails on the Rossi account" — so it is redacted at a boundary.
    """

    id: str
    vars: Mapping[str, object] = field(default_factory=dict[str, object])
    expected: Output | None = None
    context: Sequence[str] = ()
    metadata: Mapping[str, object] = field(default_factory=dict[str, object])
    suspended: str | None = None
    #: The human mark, when the suite has ground truth. Required on every case
    #: as soon as a `RunAssertion` counts a confusion matrix.
    label: Label | None = None
    #: Which class this case belongs to — an expense category, a language, a
    #: customer segment. **Descriptive, never behavioural**: nothing about
    #: execution changes, no target and no assertion is given it, and a suite
    #: that sets `by_group` nowhere behaves as if the field did not exist. It is
    #: read in one place, `Suite.__post_init__`, and read there as a label.
    #:
    #: `None` means the case belongs to no group, and is counted only in the
    #: whole-run aggregate: there is no implicit "ungrouped" bucket, which would
    #: be a gate nobody declared, appearing and vanishing as cases were
    #: labelled. (ADR 0010 §1, §2)
    group: str | None = None
    #: This case is here to watch the model, not to measure it.
    #:
    #: A declaration and nothing more: whether a fixed question with a
    #: near-deterministic answer makes a good canary is the author's craft, and
    #: an engine that tried to check it would be inventing a judgement nobody
    #: asked for. What the flag changes is which denominators the case is in
    #: (none) and what its movement means (the model behind the alias probably
    #: changed, which is a reason to stop). (ADR 0016 §1)
    canary: bool = False
    #: This case calibrates the judge on a fixed answer instead of asking the
    #: target. Excluded from every aggregate, like the canary, and gated by its
    #: own band rather than by a comparison. (ADR 0024 §4)
    calibration: Calibration | None = None
    #: This case is an answer the application gave and a person's yes or no
    #: about it: the target is not called, only the check it names runs, and a
    #: judge that contradicts the person fails the case. Out of every
    #: aggregate. (ADR 0059 §1)
    reviewed_answer: ReviewedAnswer | None = None
    #: What this case expects of the checks that read it, by name: a check
    #: declared with `needle_from="must"` looks for `expect["must"]` in this
    #: case's output, and is not asked of a case that declares no `must`.
    #:
    #: **Apart from `vars`**, which are the target's inputs: a template
    #: renders them and an `HttpTarget` sends them, and an expectation kept
    #: among them is one edit away from being sent to the model it judges.
    #: This reaches the checks and nothing else. Payload, as `expected` is,
    #: and outside `config_hash`, as every case is. Omitted while `None`, so a
    #: case that declares none digests as it did before the field existed.
    #: (ADR 0069 §2)
    expect: Mapping[str, ExpectValue] | None = field(
        default=None, metadata={OMITTED_WHILE_NONE: True}
    )

    def __post_init__(self) -> None:
        if not self.id:
            raise RefusedError("Case.id must not be empty")
        if self.expect is not None:
            self._check_expect(self.expect)
        if self.suspended is not None and not self.suspended:
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    " is suspended without a stated reason: "
                    "a suspension nobody can justify is a case quietly dropped",
                )
            )
        if self.expected is not None and not self.expected:
            # `None` says "this case has no expected value"; `""` claims there
            # *is* one and that it is nothing. The second is the vacuously
            # green assertion by another route: `levenshtein` scores an empty
            # expected against an empty output as a perfect 1.0 — both
            # behaviours defensible on their own, composing into a check that
            # cannot fail. Refused here rather than in the assertions, because
            # it is the case that is malformed. (fixed decision 3)
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    " declares an empty expected: an empty "
                    "expectation is a perfect match against an empty output. "
                    "Leave it unset if the case has nothing to compare against — "
                    "absence is not emptiness",
                )
            )
        if self.group is not None and not self.group:
            # `None` and `""` would otherwise be two spellings of "no group"
            # with different consequences: the empty one names a group, so it
            # would expand into `precision[group=]`, a gate nobody can read.
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    " declares an empty group: leave it unset to "
                    "put the case in no group",
                )
            )
        if self.canary and self.group is not None:
            # A canary is excluded from every aggregate, so a group it named
            # would either count nothing or — where it is the only member —
            # produce a per-group aggregate with an empty denominator, which is
            # an `error` gate nobody declared, appearing because a case was
            # flagged. (ADR 0016 §1)
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    " is a canary and declares the group ",
                    NameRef("group", self.group),
                    ": a canary is counted in no aggregate, so the "
                    "group would be a gate with nothing in it. Leave the group unset",
                )
            )
        if self.calibration is not None and self.canary:
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    " is both a canary and a calibration case: a "
                    "canary asks the target and a calibration case bypasses it, so "
                    "one case cannot be both. Declare two cases",
                )
            )
        if self.calibration is not None and self.group is not None:
            # The canary's refusal, for the canary's reason. (ADR 0024 §4.2)
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    " is a calibration case and declares the group ",
                    NameRef("group", self.group),
                    ": a calibration case is counted in no aggregate, "
                    "so the group would be a gate with nothing in it. Leave the "
                    "group unset",
                )
            )
        if self.reviewed_answer is not None:
            self._check_reviewed_answer()

    def _check_reviewed_answer(self) -> None:
        """A reviewed answer is a case of a kind of its own, and each field
        that would make it another kind is refused, naming both. (ADR 0059 §1)
        """
        clashes: tuple[tuple[str, bool, str], ...] = (
            (
                "calibration",
                self.calibration is not None,
                "a calibration band lies strictly between 0 and 1 and a yes "
                "or a no asks for an extreme, so one case cannot be both. "
                "Declare two cases",
            ),
            (
                "canary",
                self.canary,
                "a canary asks the target and a reviewed answer never does. "
                "Declare two cases",
            ),
            (
                "label",
                self.label is not None,
                "label is the class of the input, read by an aggregate that "
                "counts a confusion matrix, and the person's yes or no is "
                "`good`. Leave the label unset",
            ),
            (
                "group",
                self.group is not None,
                "a reviewed answer is counted in no aggregate, so the group "
                "would be a gate with nothing in it. Leave the group unset",
            ),
            (
                "expected",
                self.expected is not None,
                "the target is never called for a reviewed answer, so an "
                "expected would compare nothing. A yes that is also the "
                "expected answer is a case of its own (ADR 0059 §2)",
            ),
        )
        for name, given, why in clashes:
            if given:
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", self.id),
                        f" declares both reviewed_answer and {name}: {why}",
                    )
                )

    def _check_expect(self, expect: Mapping[str, ExpectValue]) -> None:
        """An `expect` that names something, with text for every name.

        Empty is refused for `expected`'s reason: `{}` and no `expect` would be
        two spellings of one thing. An empty value is refused because the
        check would read it as its needle, and `''` is in every output: the
        refusal `Contains` makes of `needle=''`, made where the case is.
        (ADR 0069 §2)
        """
        # First, because a cases file is JSON and `"expect": "Northwind"` is
        # valid JSON: without this a string reached `.items()` and the loader
        # raised an AttributeError instead of naming the case.
        if not isinstance(expect, Mapping):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    f" declares expect as {type(expect).__name__}: expect is a "
                    "table of names to text, one per key a check's _from reads",
                )
            )
        if not expect:
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    " declares an empty expect: leave it unset if the case "
                    "expects nothing of any check",
                )
            )
        for key, value in expect.items():
            # Read at run time from a file as often as from code, so the types
            # are checked here and not only by pyright.
            if not isinstance(key, str) or not key:  # pyright: ignore[reportUnnecessaryIsInstance]
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", self.id),
                        f" declares expect with the key {key!r}: a key is the "
                        "non-empty name a check's _from reads",
                    )
                )
            if isinstance(value, list):
                self._check_choices(key, cast("list[object]", value))
                continue
            if not isinstance(value, str) or not value:  # pyright: ignore[reportUnnecessaryIsInstance]
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", self.id),
                        f" declares expect.{key} as "
                        f"{'empty text' if value == '' else type(value).__name__}: "
                        "it is the text a check looks for or judges against, "
                        "or a list of texts, and '' is in every output",
                    )
                )

    def _check_choices(self, key: str, values: list[object]) -> None:
        """A list under `expect`: texts a check looks for one of, each held to
        what a single text is held to. Empty is refused, since *one of none*
        is a check nothing passes, and a text repeated in one list is refused,
        since it says nothing a single mention does not. (ADR 0069 §2, as
        amended 2026-12-06)"""
        if not values:
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", self.id),
                    f" declares expect.{key} as an empty list: a list is the "
                    "texts an output must be one of, and one of none is a "
                    "check nothing passes",
                )
            )
        seen: set[str] = set()
        for position, value in enumerate(values, start=1):
            if not isinstance(value, str) or not value:
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", self.id),
                        f" declares expect.{key} with entry {position} as "
                        f"{'empty text' if value == '' else type(value).__name__}:"
                        " every entry of the list is a text, and '' is in "
                        "every output",
                    )
                )
            if value in seen:
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", self.id),
                        f" declares expect.{key} with entry {position} "
                        "repeating an earlier one: each text is listed once",
                    )
                )
            seen.add(value)


@dataclass(frozen=True, slots=True)
class Suite:
    """The declared suite: whose results these are, where they were produced,
    what is checked and on what.

    `tenant` and `environment` live here rather than on `execute()` because they
    are properties of *what is being evaluated and for whom*, not of a single
    launch. Passing them per call would make it possible to run one declared
    suite under two different perimeters by a slip of the hand, which is exactly
    the boundary ADR 0002 exists to make uncrossable by accident.

    `disclosure` lives here for the same reason, and literally: the ADR says it
    must be declared in the suite's code and never read from data.

    `samples` asks the target more than once per case and folds the verdicts,
    which is how *system* noise — the same input answered differently — becomes
    a measurement instead of a surprise. For *judge* noise, wrap the assertion
    in `Repeated`: that is the same output graded repeatedly, a different
    question.

    `min_agreement` is mandatory as soon as `samples > 1`, for the same reason
    `LlmRubric.tolerance` is: a threshold on a noisy value that nobody chose is
    a green light nobody gave.
    """

    tenant: str
    environment: str
    name: str
    assertions: Sequence[Assertion]
    cases: Sequence[Case]
    disclosure: Disclosure = NOTHING_EXTRA
    samples: int = 1
    #: A count of samples, so `"2/3"` and `Fraction(2, 3)` are accepted and a
    #: float that no `k/samples` can produce is refused at construction.
    min_agreement: Ratio | None = None
    #: Verdicts about the run rather than about a case — precision, recall.
    #: Each one names, in `over`, the per-case check whose verdict it counts.
    run_assertions: Sequence[RunAssertion] = ()
    #: The files that *are* the thing under test — the prompt above all.
    #: Declared, never discovered: a file that counts as evidence is a file
    #: someone named. Nothing here opens them; the CLI reads them and hands the
    #: contents to `execute()`, as it already does for the clock and for git.
    #: They do not enter `config_hash`: changing a prompt must stay comparable,
    #: because that comparison is the experiment. (ADR 0003)
    #:
    #: A `str` is accepted where a `Path` is meant and coerced on construction,
    #: as the TOML loader already coerces by declared type; anything else is
    #: refused here, by field name, rather than at read time.
    artifacts: Sequence[Path] = ()
    #: The declared files that **must not drift** — a third party's tool
    #: definitions above all, where changing the file is the thing being watched
    #: for rather than the experiment being run.
    #:
    #: A subset of the artifact set, and the artifact set is the union of this
    #: suite's and what the target answers through `HasArtifacts`, so a path
    #: naming nothing recorded cannot be refused here: `read_artifacts` is the
    #: one place that holds both halves and the only one that can resolve a
    #: declared path to the key a run files it under. It refuses there, the way
    #: it already refuses an artifact that is not a file (ADR 0029 §4).
    #:
    #: Outside `config_hash`, by the precedent one field up: declaring that a
    #: file is watched moves no bar and unpromotes no baseline. The price is that
    #: deleting this line disarms the check with nothing to stop it, which is
    #: stated in ADR 0029 §9 and guarded only by code review.
    pinned: Sequence[Path] = ()
    #: Whether the run records what the target answered, one entry per sample.
    #:
    #: Off by default and never inferred. It is **not** a member of `Disclosure`
    #: and the distinction is the whole safety of the feature: `Disclosure`
    #: governs what crosses a boundary, this governs what is written inside the
    #: perimeter. Two verbs, two decisions — and a flag living in the type whose
    #: every other member is a licence to send would read as the licence it is
    #: not. Nothing recorded here ever crosses: `redact()` drops it and
    #: `digline.wire` does not know its name.
    #:
    #: It does not enter `config_hash`, by the precedent one field up:
    #: recording changes no score, pairs no verdict differently and moves no
    #: bar, and `disclosure` has never been in the fingerprint either.
    #: (ADR 0015 §2)
    record_responses: bool = False
    #: Where captured cases are written, and under which regime: the one
    #: thing `digline record import` needs from the suite. Python suites only
    #: in this release (ADR 0023 §3). Outside `config_hash`, for the reason
    #: `record_responses` is. (ADR 0058 §4)
    capture: CaptureSource | None = None
    #: Whether the target's output is deterministic: the same input gives the
    #: same answer. Declared, **never deduced from the checks' `KIND`**: a
    #: suite of deterministic checks over a sampled model has a deterministic
    #: check and an output that is not. Read by `digline record import` alone:
    #: where it is true, a yes at the import also writes the answer as a case's
    #: `expected`, with the person's mark. Outside `config_hash`, for the reason
    #: `capture` is. (ADR 0059 §2)
    deterministic_output: bool = False
    #: What a person's yes means for this suite's reviewed answers, in her
    #: words: the review page shows it above the two buttons of every answer.
    #: `None` loads, and the page says the suite does not say what a yes means.
    #: Outside `config_hash`, for the reason `capture` is: it is what a person
    #: reads before judging, not how a check judges. (ADR 0067 §2)
    review_rule: str | None = None
    #: Which judged checks are a composite's criteria, by name: `{"overall":
    #: ["accurate", "polite"]}` says `overall` asks in one rubric what the two
    #: ask apart. The agreement reading then names each reviewed answer about
    #: the whole answer on which the composite is not the conjunction of its
    #: criteria. Outside `config_hash` and every identity, for the reason
    #: `review_rule` is: it changes how a run is read, not what is checked.
    #: (ADR 0067 §5, P-1713)
    criteria: Mapping[str, Sequence[str]] | None = None
    #: The names of the timings the target reports under
    #: `Response.metadata["timings"]` that this suite reads: each is
    #: summarised on the run, as `{samples, median_ms, max_ms}`, and kept by
    #: the reference. A name the target reports and this does not declare stays
    #: on the recorded answer and is said once by `run`: only a name the code
    #: declares crosses. Outside `config_hash`, for the reason `review_rule`
    #: is: it declares what is read, not a rule. (ADR 0077 §2)
    timings: Sequence[str] = ()
    #: Set by `Suite.partial` alone, on the suite it derives: the suite as
    #: declared. `None` on every suite a person declares. Outside
    #: `config_hash`: the derived suite's own hash is computed at its own
    #: sample count, and the declared one is carried here. (ADR 0076 §1)
    partial_of: PartialOf | None = None

    def __post_init__(self) -> None:
        # **Frozen first, because every check below is made once.** A list
        # appended to after construction skipped all of them, not only the
        # shape of what was appended: a second case under an id already
        # declared, an aggregate over a name now shared. A tuple has no
        # `append`, so that mistake is an `AttributeError` on the suite's own
        # line, which the loader refuses with its location. `run_assertions`
        # needs no line here: `expand_by_group` replaces it with a tuple at the
        # end of this method, and nothing reads it after construction before
        # then. (#420)
        object.__setattr__(self, "assertions", tuple(self.assertions))
        object.__setattr__(self, "cases", tuple(self.cases))
        if not self.tenant:
            raise RefusedError("Suite.tenant must not be empty")
        if not self.environment:
            raise RefusedError("Suite.environment must not be empty")
        if not self.name:
            raise RefusedError("Suite.name must not be empty")
        # A string is a sequence of names one character long, which is never
        # what was meant. (ADR 0077 §2)
        if isinstance(self.timings, str) or not all(
            isinstance(name, str) and name  # pyright: ignore[reportUnnecessaryIsInstance]
            for name in self.timings
        ):
            raise RefusedError(
                f"suite {self.name!r}: timings is a list of non-empty names, "
                'such as ["decision"]'
            )
        object.__setattr__(self, "timings", tuple(self.timings))
        if len(set(self.timings)) != len(self.timings):
            raise RefusedError(
                f"suite {self.name!r} declares a timing twice: a name is "
                "summarised once"
            )
        if self.capture is not None and not isinstance(self.capture, CaptureSource):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError(
                "Suite.capture must be a CaptureSource(cases_file=..., "
                'repository="private" or "public"), or None'
            )
        if not self.assertions:
            raise RefusedError(
                f"suite {self.name!r} declares no assertions: a run that checks "
                "nothing passes vacuously, which is what fixed decision 3 forbids"
            )
        if not self.cases and self.capture is None:
            # With `capture` there may be none yet: the first `digline record
            # import` is what writes them. Without it nothing ever will.
            raise RefusedError(
                f"suite {self.name!r} declares no cases, and no capture to "
                "import them into"
            )
        # Before anything below reads a member of them, and before anything is
        # paid for. (#420)
        for assertion in self.assertions:
            check_shape(assertion, ASSERTION_MEMBERS, "an assertion")
            # Read with a default: the protocol carries no width, so a check
            # that predates the field declares none. Refused before anything
            # is paid for, as a tolerance that is not finite would be. (ADR 0050)
            width: object = getattr(assertion, "floor_standard_errors", None)
            if (refusal := floor_width_refusal(width)) is not None:
                raise RefusedError(
                    Written.said(
                        f"suite {self.name!r}, check ",
                        NameRef("verdict_name", assertion.name),
                        f": {refusal}",
                    )
                )
        for aggregate in self.run_assertions:
            check_shape(aggregate, RUN_ASSERTION_MEMBERS, "a run assertion")
        # Before the duplicate check below, so `"prompt.md"` and
        # `Path("prompt.md")` are one artifact declared twice rather than two.
        object.__setattr__(
            self, "artifacts", _as_paths(self.artifacts, suite=self.name)
        )
        if len({str(p) for p in self.artifacts}) != len(self.artifacts):
            raise RefusedError(
                f"suite {self.name!r} declares the same artifact twice: the "
                "path is the key a run files it under"
            )
        # Coerced by the same rule and refused by the same sentence as
        # `artifacts`. Duplicates are refused here on the written path; two
        # spellings of one file — `tools.json` and `./tools.json` — resolve to
        # one key and are deduplicated by `read_artifacts`, which is where
        # resolution happens. (ADR 0029 §4)
        object.__setattr__(
            self, "pinned", _as_paths(self.pinned, suite=self.name, field="pinned")
        )
        if len({str(p) for p in self.pinned}) != len(self.pinned):
            raise RefusedError(
                f"suite {self.name!r} pins the same path twice: a path that must "
                "not drift is named once, and naming it again says nothing more"
            )
        if self.samples < 1:
            raise RefusedError(
                f"suite {self.name!r} asks for {self.samples} samples: at least "
                "one call per case is needed to judge anything"
            )
        if any(case.canary for case in self.cases) and self.samples < 2:
            # The mirror image of the refusal below. There, a threshold on a
            # noisy value that nobody chose would be a green light nobody gave;
            # here, a canary with no measured interval turns every wobble into a
            # stop — a red light nobody chose, and the one a team learns to
            # ignore. The cost is stated rather than buried: `samples` is
            # suite-wide, so a canary multiplies every case's calls.
            # (ADR 0016 §6)
            raise RefusedError(
                f"suite {self.name!r} declares a canary and samples "
                f"{self.samples} time(s). A canary is read by whether it moved "
                "beyond its own noise, and at one sample there is no noise to "
                "measure: every wobble would stop a release. Set samples to at "
                "least 2 (with min_agreement), or drop the canary flag"
            )
        if (
            any(case.calibration is not None for case in self.cases)
            and self.samples < 2
        ):
            # The canary's refusal, and cheaper to meet: on this case the target
            # is not called, so `samples` repeats the judge alone. A single
            # judgement landing outside the band on a noisy judge would be a
            # red light nobody chose. (ADR 0024 §4.2)
            raise RefusedError(
                f"suite {self.name!r} declares a calibration case and samples "
                f"{self.samples} time(s). A calibration case is read by where the "
                "judge places a known answer, and one judgement of it is one "
                "draw of a noisy instrument: every wobble outside the band would "
                "stop a release. Set samples to at least 2 (with min_agreement) "
                "— on this case it costs judge calls only — or drop the "
                "calibration case"
            )
        if (
            any(case.reviewed_answer is not None for case in self.cases)
            and self.samples < 2
        ):
            # The calibration case's refusal, for its reason: the target is not
            # called, so `samples` repeats the judge alone, and one judgement
            # that disagrees with the person would fail the gate for a draw of
            # a noisy instrument. (ADR 0059 §1, ADR 0024 §4.2)
            raise RefusedError(
                f"suite {self.name!r} declares a reviewed answer and samples "
                f"{self.samples} time(s). A reviewed answer is read by whether "
                "the judge agrees with a person, and one judgement of it is one "
                "draw of a noisy instrument: a single disagreement would fail "
                "the gate for noise nobody chose. Set samples to at least 2 "
                "(with min_agreement) — on this case it costs judge calls only "
                "— or drop the reviewed answer"
            )
        if self.samples > 1 and self.min_agreement is None:
            raise RefusedError(
                f"suite {self.name!r} samples {self.samples} times without "
                "declaring min_agreement. Sampling measures how much the system "
                "wobbles; without a stated floor nobody has said how much wobble "
                "is acceptable, and the answer would default to 'any'"
            )
        if self.min_agreement is not None:
            object.__setattr__(
                self,
                "min_agreement",
                as_agreement(
                    self.min_agreement,
                    samples=self.samples,
                    field=f"suite {self.name!r} min_agreement",
                ),
            )
        for assertion in self.assertions:
            self._refuse_a_count_that_does_not_match(assertion)

        # Two cases sharing an id collide in the key `compare()` pairs on, and
        # the second would silently replace the first. It is the family of
        # positional mistakes already closed on the assertion side, reopened
        # from the case side.
        seen: set[str] = set()
        for case in self.cases:
            if case.id in seen:
                raise RefusedError(
                    Written.said(
                        f"suite {self.name!r} declares case id ",
                        NameRef("case_id", case.id),
                        " twice: "
                        "ids are how a result finds its counterpart in the baseline",
                    )
                )
            seen.add(case.id)

        self._check_calibrations()
        self._check_trajectories()
        self._check_reviewed_answers()
        self._check_expectations()
        self._check_capture()
        self._check_criteria()
        # Validated on the *declared* set, so a refusal names what the author
        # wrote rather than a copy the expansion made.
        self._check_aggregates()
        # And expanded after, into the field the rest of the product reads:
        # `config_hash()` below, and the driver. So a data suite gets §2 with
        # no line in the loader, and `run_assertions` is longer than what was
        # written — deterministically, whole-run instance first. (ADR 0010 §6)
        object.__setattr__(
            self,
            "run_assertions",
            expand_by_group(self.run_assertions, self.groups()),
        )

    def partial(
        self,
        *,
        cases: Sequence[str] | None = None,
        samples: int | None = None,
        min_agreement: Ratio | None = None,
    ) -> Suite:
        """A partial measurement of this suite: the cases named, in the order
        the suite declares them, each `samples` times. (ADR 0076 §1)

        Either alone makes the measurement partial: `samples` without `cases`
        is every case at that count, and `cases` without `samples` is those
        cases at the suite's count. The suite it returns carries the mark the
        driver stamps on the run, so the run says it is not a run of the suite.

        **Refused by name, before anything is called, and never rescaled:**
        an id the suite does not declare, a case it declares suspended, a
        `min_agreement` the count cannot reach (`min_agreement` is then
        mandatory, and enters the measurement's `config_hash`), an `at_least`
        whose n is not the count times the repeats, and a canary, a
        calibration case or a reviewed answer under fewer than two samples.
        """
        if self.partial_of is not None:
            raise RefusedError(
                f"suite {self.name!r} is already a partial measurement: derive "
                "the partial measurement from the suite as declared"
            )
        if cases is None and samples is None:
            raise RefusedError(
                f"suite {self.name!r}: a partial measurement chooses its cases, "
                "its samples, or both"
            )
        declared = {case.id: case for case in self.cases}
        if cases is not None:
            if isinstance(cases, str) or not cases:
                raise RefusedError(
                    f"suite {self.name!r}: a partial measurement names its cases "
                    "as a list of ids, at least one"
                )
            unknown = [case_id for case_id in cases if case_id not in declared]
            if unknown:
                raise RefusedError(
                    Written.said(
                        f"suite {self.name!r} declares no case ",
                        *_listed("case_id", unknown),
                        ": a partial measurement measures cases the suite declares",
                    )
                )
            if len(set(cases)) != len(cases):
                raise RefusedError(
                    f"suite {self.name!r}: a partial measurement names a case twice"
                )
            suspended = [c for c in cases if declared[c].suspended is not None]
            if suspended:
                raise RefusedError(
                    Written.said(
                        f"suite {self.name!r} declares ",
                        *_listed("case_id", suspended),
                        " suspended: measuring a case the suite sets aside "
                        "would measure nothing",
                    )
                )
            wanted = set(cases)
            selected = tuple(case for case in self.cases if case.id in wanted)
        else:
            selected = tuple(self.cases)
        count = self.samples if samples is None else samples
        if count < 1:
            raise RefusedError(
                f"suite {self.name!r}: --samples is {count}; at least one call "
                "per case is needed to judge anything"
            )
        watching = [c for c in selected if _watching(c)]
        if count < 2 and watching:
            raise RefusedError(
                Written.said(
                    f"suite {self.name!r}: ",
                    *_listed("case_id", [c.id for c in watching]),
                    f" watches the model or the judge (a canary, a calibration "
                    f"case or a reviewed answer), and at {count} sample there "
                    "is no noise to measure. Give --samples 2 or more",
                )
            )
        agreement = min_agreement
        if agreement is None and count > 1:
            agreement = self.min_agreement
            if agreement is not None:
                try:
                    as_agreement(agreement, samples=count, field="min_agreement")
                except RefusedError as exc:
                    raise RefusedError(
                        f"suite {self.name!r} declares min_agreement "
                        f"{float(agreement):.6g}, which {count} samples cannot "
                        "reach, and a floor is never rescaled: give "
                        "--min-agreement for this measurement"
                    ) from exc
            else:
                # The format and what a floor is, in the refusal itself: the
                # help says `e.g. "7/10"`, and a newcomer reads the refusal.
                raise RefusedError(
                    f"suite {self.name!r}: {count} samples need a floor, how "
                    f"many of the {count} must pass for the check to pass, and "
                    "the suite declares none: give one, for example "
                    f"--min-agreement {count // 2 + 1}/{count}"
                )
        elif agreement is not None:
            as_agreement(agreement, samples=count, field="--min-agreement")
        # An `at_least` whose n is not `count` times the repeats is refused by
        # the derived suite's own load, naming the check, as at load: the same
        # sentence, so it is not written twice. (ADR 0067 §7)
        return replace(
            self,
            cases=selected,
            samples=count,
            min_agreement=agreement,
            # The aggregates as declared, and expanded again over the groups
            # the selected cases hold.
            run_assertions=tuple(
                a for a in self.run_assertions if getattr(a, "group", None) is None
            ),
            partial_of=PartialOf(whole=self, min_agreement=min_agreement),
        )

    def groups(self) -> tuple[str, ...]:
        """The groups the cases declare, sorted and without repetition.

        Sorted here rather than in `expand_by_group`, which takes the order it
        is given: the core is not the layer that decides a group set exists at
        all. Sorted at all because it fixes the expansion's order, and with it
        the identity set, the `config_hash` and the report's columns.
        """
        return tuple(sorted({c.group for c in self.cases if c.group is not None}))

    def _check_expectations(self) -> None:
        """A calibration case or a reviewed answer that names a check reading
        a key of `expect` declares that key.

        Refused, where an ordinary case is not asked the check: these two name
        the check they are asked, or ask every judged one, so a missing key is
        the case's mistake, and a case left unasked would leave a calibration
        band or a person's yes with nothing to hold. Run after the two checks
        that refuse a name that is absent or shared. (ADR 0069 §2, point 3)
        """
        for case in self.cases:
            if case.calibration is not None:
                named: tuple[Assertion, ...] = (self.calibrated(case.calibration),)
                kind = "a calibration case"
            elif case.reviewed_answer is not None:
                named = self.reviewed(case.reviewed_answer)
                kind = "a reviewed answer"
            else:
                continue
            for check in named:
                if not declares(case, check):
                    raise RefusedError(
                        Written.said(
                            "case ",
                            NameRef("case_id", case.id),
                            f" is {kind} for {check.name}, which reads "
                            f"expect.{reads_key(check)}, and declares no "
                            f"{reads_key(check)}: give it one, for the check "
                            "to judge this answer against",
                        )
                    )

    def calibrated(self, calibration: Calibration) -> Assertion:
        """The one declared assertion `calibration` names.

        The only place the declared name is matched. `_check_calibrations` has
        already refused a name that is absent or shared, so this cannot miss;
        everything after it — the dispatch, the reconcile pass, the band written
        into the run — works on the identity it returns. (ADR 0024 §4.7,
        amended 2026-09-26)
        """
        return next(a for a in self.assertions if a.name == calibration.check)

    def band(self, calibration: Calibration) -> CalibrationBand:
        """The half of `calibration` that is written into the run: bound to the
        assertion by identity, and named for the sentence."""
        return CalibrationBand(
            check=calibration.check,
            low=calibration.low,
            high=calibration.high,
            assertion_id=self.calibrated(calibration).identity,
        )

    def _check_trajectories(self) -> None:
        """Two trajectory checks that cannot both hold, refused before a call
        is paid for: every case that is not a calibration case is asked every
        check. Some pairs fail every case; `never` beside a `before` on its
        tool, and two `before`s each other's reverse, fail every turn that
        calls the tool they disagree on, and the sentence says which.
        (ADR 0060 §4)

        The sentence names the two checks and how they collide, never the tool,
        which is a name of the suite's that no projection mints."""
        checks = self.assertions
        for never in (check for check in checks if isinstance(check, Never)):
            for other in checks:
                if isinstance(other, Before) and never.tool in (
                    other.first,
                    other.then,
                ):
                    raise _contradicting(
                        self.name, never, other, _never_before(never.tool, other)
                    )
                why = _against_never(never.tool, other)
                if why is not None:
                    raise _colliding(self.name, never, other, why)
        befores = [check for check in checks if isinstance(check, Before)]
        for one in befores:
            for other in befores:
                if one.first == other.then and one.then == other.first:
                    raise _contradicting(
                        self.name,
                        one,
                        other,
                        "a turn that calls both tools: each asks for the other's "
                        "tool first",
                    )
        for limit in (
            check
            for check in checks
            if isinstance(check, MaxSteps) and check.count == "tool"
        ):
            for other in checks:
                if isinstance(other, Subsequence) and limit.limit < len(other.tools):
                    raise _colliding(
                        self.name,
                        limit,
                        other,
                        f"the first allows {limit.limit} tool step(s) and the "
                        f"second asks for {len(other.tools)}",
                    )

    def _check_calibrations(self) -> None:
        """Each calibration names one judged check of this suite, and gives it
        what it shows the judge.

        Absent and ambiguous are refused for the reason `_check_aggregates`
        refuses them. A check that is not judged is refused because a
        calibration of a deterministic check is a calibration of arithmetic.

        **What is read is `KIND`**, the declaration every shipped check already
        carries, followed through `Repeated` to what it wraps. A check whose
        class declares nothing is not judged as far as anything here can know,
        and is refused rather than guessed at. (ADR 0024 §4.2, amended
        2026-09-17)
        """
        for case in self.cases:
            calibration = case.calibration
            if calibration is None:
                continue
            matches = [a for a in self.assertions if a.name == calibration.check]
            if not matches:
                available = sorted({a.name for a in self.assertions})
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", case.id),
                        " calibrates ",
                        NameRef("calibration_check", calibration.check),
                        f", which no assertion in suite {self.name!r} is called. "
                        "Declared: ",
                        *_listed("verdict_name", available),
                    )
                )
            if len(matches) > 1:
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", case.id),
                        " calibrates ",
                        NameRef("calibration_check", calibration.check),
                        f", which {len(matches)} assertions in suite {self.name!r} "
                        "share. Give the one you mean a distinct `name`: a band "
                        "read against whichever came first is a band nobody placed",
                    )
                )
            check = _unwrapped(matches[0])
            if not judged(check):
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", case.id),
                        " calibrates ",
                        NameRef("calibration_check", calibration.check),
                        ", which is "
                        "not a judged check: nothing places its score on a scale, so "
                        "there is no scale for a calibration case to watch",
                    )
                )
            if calibration.input is None and isinstance(
                check, LlmRubric | Faithfulness
            ):
                # Named types, like the replay's trajectory refusal: these two
                # put the input in front of the judge on every real case, and
                # the target that renders it is not called here. Graded without
                # it, the calibration would measure a different question. `""`
                # declares that the real cases have none either.
                raise RefusedError(
                    Written.said(
                        "case ",
                        NameRef("case_id", case.id),
                        " calibrates ",
                        NameRef("calibration_check", calibration.check),
                        " and "
                        "declares no input. That check shows the judge the question "
                        "beside the answer, and the target that would render it is "
                        "not called for a calibration case, so the judge would grade "
                        "the known answer blind. Declare `input` — the question the "
                        'answer replies to, or "" if the real cases have none',
                    )
                )

    def on_the_steps(self, answer: ReviewedAnswer) -> tuple[Assertion, ...]:
        """The suite's trajectory checks a reviewed answer is asked beside its
        check: all of them where it carries steps, none where it does not.
        (ADR 0059 §1, amended 2026-11-05)"""
        if answer.steps is None:
            return ()
        return tuple(a for a in self.assertions if isinstance(a, TRAJECTORY_CHECKS))

    def reviewed(self, answer: ReviewedAnswer) -> tuple[Assertion, ...]:
        """The judged assertions a reviewed answer asks, in the suite's order:
        the one it names, as `calibrated` is for a calibration, or, for a
        verdict about the whole answer, every judged check of the suite.
        `_check_reviewed_answers` has refused a name that is absent or shared,
        so this cannot miss. (ADR 0059 §1, ADR 0067 §4)"""
        if answer.check is None:
            return tuple(a for a in self.assertions if judged(_unwrapped(a)))
        return (next(a for a in self.assertions if a.name == answer.check),)

    def _check_reviewed_answers(self) -> None:
        """Each reviewed answer names one judged check of this suite, or is
        about the whole answer of a suite that has one; and each check it
        expects to fail, in its verdict or its revision, is a judged check of
        this suite. (ADR 0059 §1, ADR 0067 §4)

        Absent and ambiguous are refused for `_check_calibrations`' reason. A
        check that is not judged is refused because a person's yes or no about
        an answer is a measure of the judge, and a deterministic check has
        none: it is arithmetic, and agrees with nobody. `KIND` is read as there,
        through `Repeated`, and a class that declares none is not judged as far
        as anything here can know.
        """
        for case in self.cases:
            answer = case.reviewed_answer
            if answer is None:
                continue
            if answer.check is None:
                if not any(judged(_unwrapped(a)) for a in self.assertions):
                    raise RefusedError(
                        Written.said(
                            "case ",
                            NameRef("case_id", case.id),
                            " is a reviewed answer about the whole answer, and "
                            f"suite {self.name!r} declares no judged check: "
                            "every judged check runs on it, and with none it "
                            "would check nothing",
                        )
                    )
            else:
                self._one_judged(case, answer.check, "is a reviewed answer for ")
            for named in (
                *(answer.failing or ()),
                *((answer.revised.failing or ()) if answer.revised else ()),
            ):
                self._one_judged(
                    case, named, "is a reviewed answer that expects to fail "
                )

    def _one_judged(self, case: Case, name: str, said: str) -> None:
        """`name` is one judged assertion of this suite, or a refusal naming
        `case` with `said` before the check's name."""
        matches = [a for a in self.assertions if a.name == name]
        if not matches:
            available = sorted({a.name for a in self.assertions})
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", case.id),
                    f" {said}",
                    NameRef("verdict_name", name),
                    f", which no assertion in suite {self.name!r} is called. "
                    "Declared: ",
                    *_listed("verdict_name", available),
                )
            )
        if len(matches) > 1:
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", case.id),
                    f" {said}",
                    NameRef("verdict_name", name),
                    f", which {len(matches)} assertions in suite {self.name!r} "
                    "share. Give the one you mean a distinct `name`: a yes or "
                    "no read against whichever came first is one nobody gave",
                )
            )
        if not judged(_unwrapped(matches[0])):
            raise RefusedError(
                Written.said(
                    "case ",
                    NameRef("case_id", case.id),
                    f" {said}",
                    NameRef("verdict_name", name),
                    ", which is not a judged check: a person's yes or no "
                    "measures a judge, and a check that nothing judges has "
                    "no judge to agree or disagree with them",
                )
            )

    def _check_capture(self) -> None:
        """A capture source's `check` names one judged assertion of this suite,
        for the reasons a reviewed answer's must: the cases written from it are
        reviewed answers for that check. Refused when the suite is loaded, so a
        mistyped name is met before an import writes a case the suite would
        then refuse. (ADR 0059 §1)"""
        if self.review_rule is not None and (
            not isinstance(self.review_rule, str) or not self.review_rule.strip()  # pyright: ignore[reportUnnecessaryIsInstance]
        ):
            raise RefusedError(
                f"suite {self.name!r} declares review_rule={self.review_rule!r}: "
                "it is the text that says what a yes means, shown above every "
                "verdict, and an empty one says nothing; leave it out instead "
                "(ADR 0067 §2)"
            )
        if type(self.deterministic_output) is not bool:  # pyright: ignore[reportUnnecessaryComparison]
            raise RefusedError(
                f"suite {self.name!r} declares deterministic_output="
                f"{self.deterministic_output!r}: it is true or false, and is "
                "declared, never read off a value that is merely truthy"
            )
        # The same for the switch that writes the target's answers to disk:
        # from a data suite `record_responses = "no"` was a string, which is
        # truthy, so it recorded. (ADR 0015 §2)
        if type(self.record_responses) is not bool:  # pyright: ignore[reportUnnecessaryComparison]
            raise RefusedError(
                f"suite {self.name!r} declares record_responses="
                f"{self.record_responses!r}: it is true or false, and is "
                "declared, never read off a value that is merely truthy"
            )
        check = None if self.capture is None else self.capture.check
        if check is None:
            return
        matches = [a for a in self.assertions if a.name == check]
        if len(matches) != 1:
            available = sorted({a.name for a in self.assertions})
            raise RefusedError(
                Written.said(
                    f"suite {self.name!r} declares a capture source for ",
                    NameRef("verdict_name", check),
                    ", which "
                    + (
                        "no assertion is called. Declared: "
                        if not matches
                        else f"{len(matches)} assertions share. Declared: "
                    ),
                    *_listed("verdict_name", available),
                )
            )
        if not judged(_unwrapped(matches[0])):
            raise RefusedError(
                Written.said(
                    f"suite {self.name!r} declares a capture source for ",
                    NameRef("verdict_name", check),
                    ", which is not a judged check: the cases it writes are a "
                    "person's yes or no about an answer, which measures a judge",
                )
            )

    def _check_criteria(self) -> None:
        """Each composite and each of its criteria names one judged check of
        this suite; a check is not its own criterion, and is a criterion of
        one composite at most. Refused when the suite is loaded, each by
        name. (ADR 0067 §5, ruled 2026-11-19, P-1713)"""
        if self.criteria is None:
            return
        if not isinstance(self.criteria, Mapping):  # pyright: ignore[reportUnnecessaryIsInstance]
            raise RefusedError(
                f"suite {self.name!r} declares criteria={self.criteria!r}: it maps "
                "a composite check's name to the names of its criteria"
            )
        held: dict[str, tuple[str, ...]] = {}
        owner: dict[str, str] = {}
        for composite, listed in self.criteria.items():
            if isinstance(listed, str) or not isinstance(listed, Sequence):  # pyright: ignore[reportUnnecessaryIsInstance]
                raise RefusedError(
                    Written.said(
                        f"suite {self.name!r} declares the criteria of ",
                        NameRef("verdict_name", str(composite)),
                        " as something other than a list of check names",
                    )
                )
            names = tuple(listed)
            if not names:
                raise RefusedError(
                    Written.said(
                        f"suite {self.name!r} declares ",
                        NameRef("verdict_name", composite),
                        " a composite with no criteria: a composite is read "
                        "against the checks it asks in one rubric, and none "
                        "says nothing; leave `criteria` out instead",
                    )
                )
            for name in (composite, *names):
                self._criterion_judged(name, "criteria")
            for name in names:
                if name == composite:
                    raise RefusedError(
                        Written.said(
                            f"suite {self.name!r} declares ",
                            NameRef("verdict_name", name),
                            " a criterion of itself: a composite is read "
                            "against the other checks it asks in one rubric",
                        )
                    )
                if name in owner:
                    raise RefusedError(
                        Written.said(
                            f"suite {self.name!r} declares ",
                            NameRef("verdict_name", name),
                            " a criterion of two composites, ",
                            NameRef("verdict_name", owner[name]),
                            " and ",
                            NameRef("verdict_name", composite),
                            ": a check is a criterion of one composite at most",
                        )
                    )
                owner[name] = composite
            held[composite] = names
        object.__setattr__(self, "criteria", held)

    def _criterion_judged(self, name: str, key: str) -> None:
        """`name` is one judged assertion of this suite, or the suite is
        refused naming `key`, what declared it."""
        matches = [a for a in self.assertions if a.name == name]
        if len(matches) != 1:
            available = sorted({a.name for a in self.assertions})
            raise RefusedError(
                Written.said(
                    f"suite {self.name!r} names ",
                    NameRef("verdict_name", name),
                    f" in `{key}`, which "
                    + (
                        "no assertion is called. Declared: "
                        if not matches
                        else f"{len(matches)} assertions share. Declared: "
                    ),
                    *_listed("verdict_name", available),
                )
            )
        if not judged(_unwrapped(matches[0])):
            raise RefusedError(
                Written.said(
                    f"suite {self.name!r} names ",
                    NameRef("verdict_name", name),
                    f" in `{key}`, which is not a judged check: a composite "
                    "and its criteria are rubrics a judge reads",
                )
            )

    def composites(self) -> tuple[Composite, ...]:
        """`criteria` resolved to identities, in the order declared: what the
        agreement reading reads a run with. Empty where none is declared.
        (ADR 0067 §5)"""
        if not self.criteria:
            return ()
        by_name = {a.name: a.identity for a in self.assertions}
        return tuple(
            Composite(
                assertion_id=by_name[composite],
                criteria=tuple(by_name[name] for name in names),
            )
            for composite, names in self.criteria.items()
        )

    def _check_aggregates(self) -> None:
        """`over` must name exactly one declared assertion, and labels must be
        there when something counts them.

        Absent and ambiguous are the same mistake seen from two sides. A name
        that matches nothing aggregates over an empty set; a name that matches
        two — and two `contains` in one suite is the ordinary case, which is why
        `compare()` pairs on identity rather than on names — aggregates over
        whichever came first. Both produce a number that looks like an answer.
        """
        for aggregate in self.run_assertions:
            if GROUP_MARKER in aggregate.name:
                raise RefusedError(
                    Written.said(
                        "aggregate ",
                        NameRef("verdict_name", aggregate.name),
                        f" writes {GROUP_MARKER!r} in "
                        "its own name, which is the form an expanded aggregate "
                        "takes. Two checks could then arrive under one name, which "
                        "is what identity exists to prevent and what the run grid "
                        "would silently merge. Set by_group=True and let the "
                        "expansion name them",
                    )
                )
            matches = [a for a in self.assertions if a.name == aggregate.over]
            if not matches:
                available = sorted({a.name for a in self.assertions})
                raise RefusedError(
                    Written.said(
                        NameRef("verdict_name", aggregate.name),
                        " aggregates over ",
                        NameRef("verdict_name", aggregate.over),
                        f", which no assertion in suite {self.name!r} is called. "
                        "Declared: ",
                        *_listed("verdict_name", available),
                    )
                )
            if len(matches) > 1:
                raise RefusedError(
                    Written.said(
                        NameRef("verdict_name", aggregate.name),
                        " aggregates over ",
                        NameRef("verdict_name", aggregate.over),
                        f", which {len(matches)} assertions in suite {self.name!r} "
                        "share. Give the one you mean a distinct `name`: an "
                        "aggregate cannot choose between them, and picking the "
                        "first would be a number that looks like an answer",
                    )
                )

        if not any(a.requires_label for a in self.run_assertions):
            return
        # A canary is exempt: it is not in the population being measured, so a
        # mark for it would be a mark nobody counts. (ADR 0016 §1)
        # So is a calibration case, for the same reason (ADR 0024 §4.2), and a
        # reviewed answer, which is refused a label (ADR 0059 §1).
        unlabelled = sorted(
            c.id for c in self.cases if c.label is None and not _watching(c)
        )
        if unlabelled:
            raise RefusedError(
                Written.said(
                    f"suite {self.name!r} declares an aggregate that counts a "
                    "confusion matrix, so every case needs a label. Missing on: ",
                    *_listed("case_id", unlabelled),
                )
            )

    def declared(self) -> Declared:
        """The cases this suite declares, by kind: what a run of it is about.

        Handed by the front end to every path that turns a run into a code or a
        reference, because a run document does not record it. (ADR 0049 §3)
        """
        return Declared(
            subject=frozenset(c.id for c in self.cases if not _watching(c)),
            watching=frozenset(c.id for c in self.cases if _watching(c)),
        )

    def case_kinds(self) -> CaseKinds:
        """The cases this suite declares, one set per kind: subject, canary,
        calibration case and reviewed answer. Its `declared` is `declared()`.
        For a program that counts them; nothing digline decides reads it.
        """
        return case_kinds_of(self.cases)

    def _refuse_a_count_that_does_not_match(self, assertion: Assertion) -> None:
        """Refuse, at load and naming both numbers, an `at_least` whose n is
        not the judgements this suite produces for the check, its `samples`
        times the repeats, and one on a check nothing judges. (ADR 0067 §7)"""
        at_least = declared_at_least(assertion)
        if at_least is None:
            return
        k, n = at_least
        if not judged(assertion):
            raise RefusedError(
                Written.said(
                    f"suite {self.name!r}: check ",
                    NameRef("verdict_name", assertion.name),
                    f' declares at_least "{k}/{n}", and nothing judges it: '
                    "at_least counts a judge's judgements",
                )
            )
        each = judgements_per_answer(assertion)
        produced = self.samples * each
        if n == produced:
            return
        how = (
            f"samples {self.samples}"
            if each == 1
            else f"samples {self.samples} × repeats {each}"
        )
        raise RefusedError(
            Written.said(
                f"suite {self.name!r}: check ",
                NameRef("verdict_name", assertion.name),
                f' declares at_least "{k}/{n}", n = {n}, and the suite gives '
                f"it {produced} judgements a case ({how}): n is that number",
            )
        )

    def config_hash(self, *, pricing: str = "") -> str:
        """Fingerprint of the configuration — assertions, aggregates,
        thresholds, tolerances, and how many times each case is sampled. Not the
        cases: they change on their own schedule.

        `pricing` is the target's declared-price digest, passed in because the
        target is not part of the suite (ADR 0022 §4). Every caller that computes
        the hash reads it off the target it is using, and empty means nothing was
        declared."""
        return config_hash(
            self.assertions,
            samples=self.samples,
            min_agreement=(
                None if self.min_agreement is None else float(self.min_agreement)
            ),
            run_assertions=self.run_assertions,
            pricing=pricing,
        )

    def cases_digest(self) -> str:
        """Fingerprint of the declared cases, in the order they are declared.

        A **journal** field and nothing else (ADR 0017 §6). It is never written
        to a run document, never crosses a boundary, and above all it never
        joins `config_hash`: cases are deliberately outside the hash, and a
        digest that crept into it would unpromote every baseline in the world
        the first time somebody fixed a typo in a case.

        What it answers is the one question `config_hash` cannot: a run killed
        half way and resumed against an edited case file would be half a run
        about one set of questions and half about another. Order is part of it,
        because the order of the cases is the order of the results.

        `canonical` rather than `repr`: the default `repr` of a plain object
        embeds a memory address, so a digest built on it would differ between
        two processes that declared the same suite — which is precisely the
        comparison this exists for.
        """
        payload = json.dumps(
            canonical(list(self.cases)), sort_keys=True, separators=(",", ":")
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _unwrapped(assertion: Assertion) -> Assertion:
    """What a `Repeated` repeats, however deep.

    `Repeated` declares `KIND = "wrapper"` because its nature is the thing it
    wraps, so a judged check inside one is read through it.
    """
    current = assertion
    while isinstance(current, Repeated):
        current = current.inner
    return current


def undeclared_kinds(suite: Suite) -> tuple[str, ...]:
    """Names of assertions whose kind is unknown, read through `Repeated`.

    The shape reading cannot know whether a model scores them, so it leaves
    them out — and says so where the author is, rather than guessing either
    way: defaulting to *judged* would read every binary check as a collapsed
    judge, and defaulting to *not judged* would silence a third-party judge
    without a word. `KIND` stays optional; it is no longer unread. (ADR 0024
    §6.1, §6.4)
    """
    return tuple(
        assertion.name
        for assertion in suite.assertions
        if _missing_kind_declaration(assertion) is not None
    )


def _missing_kind_declaration(assertion: Assertion) -> Literal["KIND", "judged"] | None:
    """The declaration that would tell the reading what kind of check this is.

    Two ways it cannot. The class declares **no** `KIND` — the original case.
    Or it declares `wrapper` and wraps something with no kind of its own, so
    there is nothing to read through: `wrapper` is a declaration that *points*,
    and a pointer into a scorer digline cannot inspect is unresolvable rather
    than absent. That second case was silent until 0.16.0, because the
    machinery took `wrapper` for an answer. (ADR 0024 §6.4, amended
    2026-09-19)
    """
    inner = _unwrapped(assertion)
    kind = getattr(type(inner), "KIND", None)
    if kind is None:
        return "KIND"
    if kind == "wrapper" and not isinstance(getattr(inner, "judged", None), bool):
        return "judged"
    return None


@dataclass(frozen=True, slots=True)
class BlindTolerance:
    """A check whose declared tolerance holds every movement its score can make
    without crossing its threshold, so `compare()` reports it only on a flip.

    Said, never refused. A tolerance is a choice written in the suite, and
    digline does not tell anybody how much movement matters to them. But one
    that covers the whole range is not a threshold on movement, it switches
    the check off, and whoever wrote it most likely does not know. (#386)
    """

    name: str
    threshold: float
    tolerance: float

    def sentence(self) -> str:
        """One line for a terminal, the same in every front end that prints it,
        which is why it lives here and not in one of them."""
        return (
            f"tolerance {self.tolerance:g} on {self.name!r} (threshold "
            f"{self.threshold:g}) covers every movement its score can make "
            "without crossing the threshold: compare will report this check "
            "only when it flips between pass and fail"
        )


def blind_tolerances(suite: Suite) -> tuple[BlindTolerance, ...]:
    """The checks, per case and over the run, whose tolerance is blind by
    `tolerance_is_blind`.

    Read off the declaration, which is where the author is, before the first
    call: the `Assertion` and `RunAssertion` protocols both require a
    threshold and a tolerance, so a check of your own is read like a built-in
    one. **Silence is not a clean bill.** Four ways to a blind check cannot be
    seen from a declaration — a tolerance wide for how the scores actually
    move, scores on a grid, the noise floor, a threshold that moved — and
    `tolerance_is_blind` names each one.
    """
    return (*_blind(suite.assertions), *_blind(suite.run_assertions))


def _blind(
    checks: Sequence[Assertion] | Sequence[RunAssertion],
) -> tuple[BlindTolerance, ...]:
    """`blind_tolerances` over one kind of check, so that `suite_notes` can
    name a per-case check and an aggregate each by its own rule. (#1106)"""
    return tuple(
        BlindTolerance(check.name, float(check.threshold), _margin(check))
        for check in checks
        if tolerance_is_blind(float(check.threshold), _margin(check))
    )


def _margin(check: Assertion | RunAssertion) -> float:
    """A check's tolerance as a number: an aggregate's `Ratio`, or a per-case
    check's, where `None` is *declared none* and reads `0`. (#1062)"""
    tolerance = check.tolerance
    return tolerance_or_zero(None if tolerance is None else float(tolerance))


def checks_asked(suite: Suite, case: Case) -> frozenset[str]:
    """The identities the driver puts to `case`, read off the same conditions
    that choose its branch, in the same order.

    A suspended case is asked nothing, a calibration case its one check, a
    reviewed answer the check it names and those on its steps, and every
    other case — a canary included — every declared assertion. This is the
    dispatch read back rather than a list of exclusions, so a new kind of
    case is a new branch here and in the driver's `_run_case`, side by side,
    and nothing else has to learn about it. (ADR 0027 §1)

    On that last branch a check that reads a key of the case's `expect` is
    asked only of a case that declares it: a case with no `must` is not asked
    `Contains(needle_from="must")`, and is neither failed nor passed by it.
    (ADR 0069 §2, point 3) A calibration case and a reviewed answer that would
    meet such a check without its key are refused when the suite is
    assembled, so they are never here.
    """
    if case.suspended is not None:
        return frozenset()
    if case.calibration is not None:
        return frozenset({suite.calibrated(case.calibration).identity})
    if case.reviewed_answer is not None:
        answer = case.reviewed_answer
        return frozenset(
            a.identity for a in (*suite.reviewed(answer), *suite.on_the_steps(answer))
        )
    return frozenset(a.identity for a in suite.assertions if declares(case, a))


def reads_key(check: Assertion) -> str | None:
    """The key of a case's `expect` that `check` reads, through `Repeated`,
    or `None`. (ADR 0069 §2)"""
    return expectation_key(_unwrapped(check))


def declares(case: Case, check: Assertion) -> bool:
    """Whether `case` gives `check` what it reads: always, for a check that
    reads no key. (ADR 0069 §2, point 3)"""
    key = reads_key(check)
    return key is None or (case.expect is not None and key in case.expect)


@dataclass(frozen=True, slots=True)
class ReviewedCounts:
    """The reviewed answers among some cases, by the person's yes and no, the
    verdict the gate holds, and those still awaiting one (ADR 0067 §1 (a))."""

    good: int
    bad: int
    awaiting: int = 0


def judged_names(suite: Suite) -> tuple[str, ...]:
    """The names of the suite's judged checks, in its order: what a no about
    the whole answer may name as failing. (ADR 0067 §4)"""
    return tuple(a.name for a in suite.assertions if judged(_unwrapped(a)))


def reviewed_counts(cases: Iterable[Case]) -> ReviewedCounts:
    """How many of `cases` are a reviewed answer a person said yes to, and how
    many one they said no to. A case of another kind counts in neither.

    One count, read by `digline suggest --assist`'s material and by the state
    of a suite in `digline view`, so the two cannot count it twice two ways.
    (ADR 0066 §1)
    """
    answers = [case.reviewed_answer for case in cases if case.reviewed_answer]
    held = [answer.held[0] for answer in answers]
    return ReviewedCounts(
        good=held.count(True),
        bad=held.count(False),
        awaiting=sum(1 for verdict in held if verdict is None),
    )


def idle_checks(suite: Suite) -> tuple[str, ...]:
    """The names of the declared checks no case is asked, in the order the
    suite declares them: every case of the suite is suspended, or is a
    calibration case or a reviewed answer for another check. Such a check
    judges nothing in any run of the suite, and its name in the suite reads as
    if it did. Empty when every check is asked of a case.

    Read from the suite, never from a run: the same dispatch the driver
    follows (`checks_asked`), so what this names is what a run will not ask.
    """
    asked = frozenset[str]().union(*(checks_asked(suite, case) for case in suite.cases))
    return tuple(a.name for a in suite.assertions if a.identity not in asked)


def suite_notes(suite: Suite, *, mint: Minter | None = None) -> tuple[str, ...]:
    """What every front end that runs `suite` says before the first call: the
    checks `undeclared_kinds` names, in one sentence, then each blind
    tolerance in one sentence of its own, then the checks `idle_checks` names,
    in one sentence. Empty when there is nothing to say.

    Here, beside the two readings, so that `digline run`, `digline rejudge`,
    MCP's `run` and `pytest --digline-run` say the same lines in the same
    order. The `KIND` sentence was the CLI's own until #396, which is why the
    other two front ends could not say it: nothing may import `digline.cli`,
    and a plugin composing it again is a second copy that drifts. (ADR 0024
    §6.1, §6.4; #386)

    Said, never refused: nothing here moves an exit code.

    `mint` names each check by its token, the one its run carries, so the
    lines carry no name of the suite's: the sentence composed from the
    projected names, never a sentence with the names taken out. `None` names
    them in clear, as every caller before ADR 0054 did. (ADR 0054 §7)
    """

    def named(check: str) -> str:
        return check if mint is None else project_check_name(check, mint)

    # A per-case verdict is served under one token minted from its whole name,
    # even when that name contains "[group=...]"; `named` is the rule for an
    # aggregate's. (#1106)
    def per_case(check: str) -> str:
        return check if mint is None else mint("verdict_name", check)

    notes: list[str] = []
    class_names: list[str] = []
    instance_names: list[str] = []
    repeated_names: list[str] = []
    has_bare_adapter = False
    has_other_wrapper = False
    for check in suite.assertions:
        declaration = _missing_kind_declaration(check)
        if declaration is None:
            continue
        name = per_case(check.name)
        if declaration == "KIND":
            if isinstance(check, Repeated):
                name = f"the innermost check in {name}"
            class_names.append(name)
        else:
            names = repeated_names if isinstance(check, Repeated) else instance_names
            names.append(name)
            if type(check) is FromAutoevals:
                has_bare_adapter = True
            else:
                has_other_wrapper = True
    if class_names or instance_names or repeated_names:
        notes.append(
            _undeclared_sentence(
                class_names,
                instance_names,
                repeated_names,
                has_bare_adapter=has_bare_adapter,
                has_other_wrapper=has_other_wrapper,
            )
        )
    notes.extend(
        replace(blind, name=per_case(blind.name)).sentence()
        for blind in _blind(suite.assertions)
    )
    notes.extend(
        replace(blind, name=named(blind.name)).sentence()
        for blind in _blind(suite.run_assertions)
    )
    idle = idle_checks(suite)
    if idle:
        # `idle_checks` reads `suite.assertions` alone: every name is a
        # per-case check's.
        notes.append(_idle_sentence([per_case(check) for check in idle]))
    return tuple(notes)


def _idle_sentence(names: Sequence[str]) -> str:
    listed = ", ".join(names)
    if len(names) == 1:
        return (
            f"{listed} judges no case: every case is suspended, or is a "
            "calibration case or a reviewed answer for another check, so it "
            "measures nothing in this suite; give it a case, or remove it"
        )
    return (
        f"{listed} judge no case: every case is suspended, or is a calibration "
        "case or a reviewed answer for another check, so they measure nothing "
        "in this suite; give them a case, or remove them"
    )


def _undeclared_sentence(
    class_names: Sequence[str],
    instance_names: Sequence[str],
    repeated_names: Sequence[str],
    *,
    has_bare_adapter: bool,
    has_other_wrapper: bool,
) -> str:
    listed = ", ".join(class_names)
    if instance_names or repeated_names:
        groups: list[str] = []
        if class_names:
            groups.append(
                f'{listed} (declare KIND = "judged" or "deterministic" '
                "on the check class)"
            )
        remedy = (
            "should expose judged=True if the scorer asks a model, "
            "or judged=False otherwise"
        )
        if instance_names:
            groups.append(f"{', '.join(instance_names)} (the check {remedy})")
        if repeated_names:
            groups.append(f"{', '.join(repeated_names)} (the innermost check {remedy})")
        notice = "The shape reading leaves out " + " and ".join(groups) + "."
        if has_bare_adapter:
            notice += " A bare FromAutoevals keeps its pairing."
        if has_other_wrapper:
            notice += (
                " If setting judged changes a check's identity, verdicts with the "
                "same name on the same case may not be compared because the reference "
                "and this run hold a different check under that name. Compare can then "
                "exit 2."
            )
        return notice
    if len(class_names) == 1:
        return (
            f"{listed} declares no KIND, so the shape reading leaves it out; "
            'declare KIND = "judged" or "deterministic" on its class to have it read'
        )
    return (
        f"{listed} declare no KIND, so the shape reading leaves them out; declare "
        'KIND = "judged" or "deterministic" on their classes to have them read'
    )


def _against_never(tool: str, other: Assertion) -> str | None:
    """How `other` collides with a check that `tool` is never called, or
    `None` where it does not. (ADR 0060 §4)"""
    if isinstance(other, Subsequence) and tool in other.tools:
        return "the second asks for the tool the first forbids"
    if isinstance(other, ToolsCalled) and tool in other.expected:
        return "the second expects the tool the first forbids"
    if isinstance(other, ToolCalledWith) and other.tool == tool:
        return "the second asks for a call to the tool the first forbids"
    return None


def _never_before(tool: str, before: Before) -> str:
    """Where `never` on `tool` and `before` disagree, and how: the turn that
    calls the tool `before` allows after another, or the tool `before` needs
    the forbidden one ahead of. (ADR 0060 §4)"""
    if before.then == tool:
        return (
            "a turn that calls the tool the first forbids: the second allows it "
            "after another, and the first forbids it"
        )
    return (
        "a turn that calls the second's later tool: the second needs the tool "
        "the first forbids before it, so that one is forbidden too, under "
        "another name"
    )


def _colliding(suite: str, one: Assertion, other: Assertion, why: str) -> RefusedError:
    return RefusedError(
        Written.said(
            f"suite {suite!r} declares ",
            NameRef("verdict_name", one.name),
            " and ",
            NameRef("verdict_name", other.name),
            f", which cannot both pass: {why}. Every case is asked every check, "
            "so the suite would fail every case. Remove one of the two",
        )
    )


def _contradicting(
    suite: str, one: Assertion, other: Assertion, turn: str
) -> RefusedError:
    """Two checks that both pass where the tool they disagree on is never
    called, and contradict each other on `turn`, which says where and how."""
    return RefusedError(
        Written.said(
            f"suite {suite!r} declares ",
            NameRef("verdict_name", one.name),
            " and ",
            NameRef("verdict_name", other.name),
            f", which contradict each other on {turn}. Every case is asked "
            "every check, so the suite would fail every such turn. Remove one "
            "of the two",
        )
    )


def _as_paths(
    values: object, *, suite: str, field: str = "artifacts"
) -> tuple[Path, ...]:
    """`artifacts=["prompt.md"]` is what a reader writes; `Sequence[Path]` is
    what the field declares.

    `field` is what the error calls itself, because two fields now take this
    shape — `artifacts` and `pinned` — and an error that named the wrong one
    would send a reader to the wrong line. It is the locator the docstring
    below insists on, so it cannot be a constant.

    The same rule the TOML loader applies — a field that declares a `Path`
    accepts a `str` — extended from the data form to the Python constructor
    rather than written a second time. Without it the `str` travels: nothing
    here refuses it, and it surfaces later and elsewhere as `AttributeError:
    'str' object has no attribute 'is_absolute'`, raised inside
    `read_artifacts` at run time, naming neither the suite nor the field.

    What cannot be coerced is refused **by field name**, which is the fallback
    the loader's own errors model: a locator, a cause, a way out.
    """
    if not isinstance(values, Iterable) or isinstance(values, str | bytes):
        # A `str` is itself a `Sequence` — of characters — so `artifacts="p.md"`
        # would iterate into five one-letter paths instead of failing. It is the
        # one wrong value this rule would otherwise accept enthusiastically,
        # and it is grouped here with what cannot be iterated at all so that
        # neither escapes as a bare `TypeError` from the loop below.
        raise RefusedError(
            f"suite {suite!r} declares `{field}` as `{type(values).__name__}`"
            ": it is a list of the files under test, one str or Path each — "
            'write ["p.md"]'
        )
    coerced: list[Path] = []
    for entry in cast("Sequence[object]", values):
        if isinstance(entry, str):
            coerced.append(Path(entry))
        elif isinstance(entry, Path):
            coerced.append(entry)
        else:
            raise RefusedError(
                f"suite {suite!r} declares `{field}` entry {len(coerced)} "
                f"as `{type(entry).__name__}`: an artifact is the file that is "
                "the thing under test, and it is named by a str or a Path"
            )
    return tuple(coerced)


@dataclass(frozen=True, slots=True)
class CallPlan:
    """What a run is about to cost in calls, before the first one is made.

    Arithmetic over the declared suite — no provider, no price list, no protocol
    change — and it is the figure that surprises people: twenty cases at
    `samples=5` is a hundred calls, not twenty. (ADR 0006 §8)

    A **money** estimate is deliberately not here. `Pricing.cost` needs a
    `Usage`, which does not exist before the call, so an estimate would have to
    come from the target — an optional `estimate_usd(...)` alongside
    `preflight()` — and that is a change to the `digline.run` protocols and
    therefore a release of every plugin. Deferred to an ADR of its own, not
    refused. What was *actually* spent is already recorded and the report shows
    it.

    *Decided 2026-11-12, in ADR 0064:* the estimate is not here and not the
    target's. `digline.host.estimate` reads it from the suite's newest stored
    run, per case, and says it as an estimate; `execute(max_cost=…)` is the
    ceiling, read on what the run measures.
    """

    #: Cases that will actually be called: a suspended one is never asked, and
    #: neither is one a journal already holds a verdict for.
    cases: int
    samples: int
    #: The perimeter the run is about to be filed under, named first in the
    #: sentence. **Mandatory, with no default**: a suite copied between customers
    #: keeps the other customer's `tenant=` line, and until this was said here
    #: no terminal line of `run`, `compare`, `list` or `promote` named it, so the
    #: run was filed, compared and promoted in the wrong perimeter with exit 0
    #: (friction 64). A default would make *not said* the ordinary outcome —
    #: which is the defect.
    tenant: str
    #: Cases a resumed run will **not** call because a journal already holds
    #: them. Announced beside the bill rather than folded into it: the reader is
    #: owed both figures, since the suite they declared has `cases + reused`
    #: cases in it and a sentence that named only the smaller number would look
    #: like a suite that had shrunk. (ADR 0017 §11)
    reused: int = 0
    #: Of the cases that *will* be called, how many are being paid for a second
    #: time because they errored in an earlier leg.
    retried: int = 0
    #: `(assertion name, how many times it repeats)` for every `Repeated` in the
    #: suite, sorted. Named rather than summed into one multiplier, because
    #: "each answer is judged 3 times" is only true of the assertion that says
    #: so — and nothing here claims to know which of the others call a model.
    repeats: tuple[tuple[str, int], ...] = ()
    #: Calibration cases that will be judged. Not in `cases`, because the target
    #: is not called for them — the announced bill has to match the invoice —
    #: and announced beside it, because each is judged `samples` times and a
    #: judge call is still a call somebody pays for. (ADR 0024 §4.4)
    calibration: int = 0
    #: The judge calls those cases make, summed over the cases: each case's
    #: samples, times `judge_samples`, times the multiplier of the check it
    #: calibrates, a `Repeated` of 3 being 3. One multiplication for every case
    #: said a number true of none where two cases calibrate different checks.
    #: `0` on a plan built by hand, which reads the old way. (#565)
    calibration_calls: int = 0
    #: Whether a calibrated check calls its judge a number of times digline
    #: cannot know before the run, a judged check it did not write: then the
    #: figure above is a floor, and the sentence says so rather than printing a
    #: figure that may be too low. (#565)
    calibration_minimum: bool = False
    #: Reviewed answers that will be judged, and the judge calls they make,
    #: counted as the calibration cases' are and for their reason: the target
    #: is not called for them, and each is judged `samples` times by the check
    #: it names. (ADR 0059 §1)
    reviewed: int = 0
    reviewed_calls: int = 0
    reviewed_minimum: bool = False
    #: How many times a replay asks each judged check per recorded answer, and
    #: which checks those are, by name. Announced for the reason `repeats` is:
    #: the multiplication is the part that surprises people, and it is only
    #: true of the checks it names. (ADR 0024 §5)
    judge_samples: int = 0
    judged: tuple[str, ...] = ()
    #: `(check name, key, cases)` for each check that reads a key of a case's
    #: `expect` and that some of the cases called declare no value for: those
    #: cases are not asked it. Said before the run, because a check asked of
    #: twelve cases of twenty reads, in a suite, as asked of twenty. (ADR 0069
    #: §2, point 3)
    unasked: tuple[tuple[str, str, int], ...] = ()

    @property
    def target_calls(self) -> int:
        return self.cases * self.samples

    def sentence(self, *, replayed: bool = False) -> str:
        """One line for a terminal, in English like every other runtime string.

        The report is the declared exception to that rule because it is a
        document with a recipient; this is a diagnostic on the way to a run.

        `replayed` is the same announcement for a re-judge, and it exists
        because the figure that surprises people is different there: the target
        is not called at all, and what is about to be paid for is the judging.
        A replay that printed the ordinary sentence would announce a bill that
        never arrives. (ADR 0015 §6)

        The tenant leads, **inside** the sentence and not on a line of its own:
        this is the line read before anything is paid for, and a tenant on a
        line nobody reads is what the HTML report's header already was
        (friction 64).
        """
        if replayed:
            text = (
                f"{_count(self.cases, 'case')} × "
                f"{_count(self.samples, 'recorded answer')} = "
                f"{_count(self.target_calls, 'answer')} replayed; "
                "no call to the target"
            )
        else:
            declared = self.cases + self.reused
            scope = (
                f"{self.cases} of {_count(declared, 'case')}"
                if self.reused
                else _count(self.cases, "case")
            )
            text = (
                f"{scope} × {_count(self.samples, 'sample')} = "
                f"{_count(self.target_calls, 'call')} to the target"
            )
            if self.reused:
                text += f"; {_count(self.reused, 'case')} already judged"
            if self.retried:
                text += f"; {_count(self.retried, 'case')} retried after an error"
        if self.calibration:
            judgements = self.calibration_calls or self.samples * max(
                self.judge_samples, 1
            )
            floor = "at least " if self.calibration_minimum else ""
            text += (
                f"; {_count(self.calibration, 'calibration case')} judged "
                f"{floor}{_count(judgements, 'time')}, with no call to the target"
            )
        if self.reviewed:
            judgements = self.reviewed_calls or self.samples * max(
                self.judge_samples, 1
            )
            floor = "at least " if self.reviewed_minimum else ""
            text += (
                f"; {_count(self.reviewed, 'reviewed answer')} judged "
                f"{floor}{_count(judgements, 'time')}, with no call to the target"
            )
        if self.judge_samples and self.judged:
            answer = "recorded answer" if replayed else "answer"
            text += (
                f"; each {answer} is judged {self.judge_samples} times by "
                f"{', '.join(self.judged)}"
            )
        # Per answer, and per case where a case has more than one answer: a
        # `Repeated` of 3 under `samples=2` is 6 judgements a case, which is the
        # number the report counts beside the mean, and "3 times" alone reads
        # as the whole of it.
        for name, count in self.repeats:
            text += f"; each answer is judged {count} times by {name}"
            if self.samples > 1:
                text += f", {self.samples * count} judgements a case"
        for name, key, cases in self.unasked:
            which = "which declares" if cases == 1 else "which declare"
            text += (
                f"; {name} is not asked of {_count(cases, 'case')}, {which} "
                f"no expect.{key}"
            )
        return f"tenant {self.tenant!r} · {text}"


def _count(number: int, noun: str) -> str:
    """`1 case`, `20 cases`. A line printed on every run is worth the three
    lines it takes not to say "1 cases"."""
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _repeats(assertions: Sequence[Assertion]) -> tuple[tuple[str, int], ...]:
    """Every `Repeated` in the suite, wrappers followed through.

    The same walk `judge_config` performs, and for the same reason: a `Repeated`
    may sit inside another wrapper, and a count that only looked at the top level
    would announce a bill smaller than the one that arrives.
    """
    found: list[tuple[str, int]] = []
    seen: set[int] = set()
    stack: list[object] = list(assertions)
    while stack:
        current = stack.pop()
        if (
            id(current) in seen
            or not is_dataclass(current)
            or isinstance(current, type)
        ):
            continue
        seen.add(id(current))
        if isinstance(current, Repeated):
            found.append((current.name, current.samples))
        for declared in fields(current):
            value = getattr(current, declared.name, None)
            if is_dataclass(value) and not isinstance(value, type):
                stack.append(value)
    return tuple(sorted(found))


def _judge_calls(check: Assertion) -> tuple[int, bool]:
    """How many judge calls one evaluation of `check` makes, and whether that is
    known before the run.

    A `Repeated` multiplies what it wraps by its samples, however deep. Under
    it, `LlmRubric` and `Faithfulness` call their judge once per evaluation,
    which is what the core writes. A judged check digline did not write may
    call it any number of times, so its count is `1` and not known. (#565)
    """
    calls, current = 1, check
    while isinstance(current, Repeated):
        calls *= current.samples
        current = current.inner
    return calls, isinstance(current, LlmRubric | Faithfulness)


def planned_calls(
    suite: Suite,
    *,
    done: Container[str] = (),
    retried: int = 0,
    judge_samples: int = 0,
) -> CallPlan:
    """How many calls `suite` is about to make. Pure, and declared-only.

    A suspended case is not counted because it is not called — the driver
    returns its `CaseResult` without touching the target — and announcing a
    number that includes it would be an announcement nobody could reconcile with
    the invoice.

    `done` is the same subtraction for the same reason. A resumed run does not
    call a case a journal already holds (ADR 0017 §4), so the old sentence would
    announce a bill that never arrives — and the rule it would break is the one
    that says the announced bill has to match the invoice (ADR 0016 §2).
    `retried` is carried rather than derived: which errored cases are being paid
    for again is the caller's decision, not this function's.
    """
    pending = [
        case for case in suite.cases if case.suspended is None and case.id not in done
    ]
    # A calibration case is judged and not called, so it is announced on its
    # own and kept out of the target's bill. (ADR 0024 §4.4)
    # So is a reviewed answer, for the same reason. (ADR 0059 §1)
    called = [
        case
        for case in pending
        if case.calibration is None and case.reviewed_answer is None
    ]
    # Each calibration case is billed for the check it calibrates (#565), and
    # each reviewed answer for the check it names.
    calibration_calls, calibration_minimum = 0, False
    reviewed_calls, reviewed_minimum, reviewed = 0, False, 0
    for case in pending:
        if case.calibration is not None:
            per_evaluation, known = _judge_calls(suite.calibrated(case.calibration))
            calibration_calls += suite.samples * max(judge_samples, 1) * per_evaluation
            calibration_minimum = calibration_minimum or not known
        elif case.reviewed_answer is not None:
            # A verdict about the whole answer asks every judged check: judged
            # checks times samples, the dearer form for the judge. (ADR 0067 §4)
            for check in suite.reviewed(case.reviewed_answer):
                per_evaluation, known = _judge_calls(check)
                reviewed_calls += suite.samples * max(judge_samples, 1) * per_evaluation
                reviewed_minimum = reviewed_minimum or not known
            reviewed += 1
    return CallPlan(
        cases=len(called),
        samples=suite.samples,
        tenant=suite.tenant,
        repeats=_repeats(suite.assertions),
        reused=sum(1 for case in suite.cases if case.suspended is None) - len(pending),
        retried=retried,
        calibration=len(pending) - len(called) - reviewed,
        calibration_calls=calibration_calls,
        calibration_minimum=calibration_minimum,
        reviewed=reviewed,
        reviewed_calls=reviewed_calls,
        reviewed_minimum=reviewed_minimum,
        judge_samples=judge_samples,
        judged=tuple(a.name for a in suite.assertions if judged(a))
        if judge_samples
        else (),
        unasked=tuple(
            (check.name, key, without)
            for check in suite.assertions
            if (key := reads_key(check)) is not None
            and (without := sum(1 for case in called if not declares(case, check)))
        ),
    )
