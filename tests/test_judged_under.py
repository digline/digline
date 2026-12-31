"""No evidence, no reuse. (ADR 0017 §4.1, #1281)

`execute(done=...)` paired a kept result with a case by its id and with a check
by its identity, and neither moves with a case's `vars`, a threshold or a model.
So a pass outlived a change that made a new run fail. The results now need the
evidence of the run they come from, and it has to match.

Every row of the ADR's table is here, each beside what a new run says, and each
refusal is held to have called nothing. So are the gaps the ADR declares: a test
that reds there means one was closed, and the ADR and `docs/api.md` say it is
open.
"""

from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, fields, replace
from pathlib import Path
from typing import Any

import pytest
from tests.test_journal import SUITE, TENANT, Counting, a_suite, killed, launch

from digline.core import (
    Artifact,
    Assertion,
    AssertionBase,
    CallTotals,
    CaseProgress,
    CaseResult,
    ConfigValue,
    EvaluatorInputs,
    FromAutoevals,
    JudgedUnder,
    JudgeReply,
    LlmRubric,
    Output,
    Repeated,
    Run,
    Verdict,
)
from digline.host import Prepared, measure, prepare
from digline.run import (
    Calibration,
    Case,
    Response,
    ReviewedAnswer,
    Suite,
    Target,
    execute,
)
from digline.store import FileResultStore, JournalHeader, JournalRefusedError, Pending
from digline.targets import Completion, ObservedIdentity, Usage

AT = "2026-01-01T00:00:00+00:00"
#: The module: `digline.host.measure` read as an attribute is the function.
MEASURE = importlib.import_module("digline.host.measure")


# --- the pieces ---------------------------------------------------------------


class Judge:
    """A judge that is a string test, says what it is, and counts.

    Not a dataclass, as no judge a plugin ships is: `canonical` reads a
    dataclass's fields, so its counter would be part of the check's identity.
    """

    def __init__(
        self,
        model: str = "judge-1",
        *,
        accepts: str = "ANSWER-yes",
        passing: float = 0.8,
        settings: Mapping[str, ConfigValue] | None = None,
    ) -> None:
        self.model = model
        self.accepts = accepts
        self.passing = passing
        self.settings = settings or {}
        self.asked: list[str] = []

    @property
    def config(self) -> Mapping[str, ConfigValue]:
        return {"provider": "fake", "model": self.model, **self.settings}

    def __call__(self, prompt: str) -> JudgeReply:
        self.asked.append(prompt)
        good = self.accepts in prompt
        return JudgeReply(score=self.passing if good else 0.0, reason="r")


@dataclass
class Echo:
    """A target that answers with a case's own variable, and counts."""

    model: str = "m-1"
    prefix: str = ""
    called: list[str] = field(default_factory=list[str])

    @property
    def config(self) -> Mapping[str, ConfigValue]:
        return {"provider": "fake", "model": self.model}

    def __call__(self, case: Case) -> Response:
        self.called.append(case.id)
        said = f"{self.prefix}{case.vars.get('a', '')}"
        return Response(output=said, input="q", cost_usd=0.01)


@dataclass(frozen=True)
class SameAsExpected(AssertionBase):
    threshold: float = 1.0
    tolerance: float = 0.0
    name: str = "j"

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        return self._graded(1.0 if inputs.output == inputs.expected else 0.0, "eq")


@dataclass(frozen=True)
class Scored:
    name: str
    score: float | None
    metadata: Mapping[str, object]


@dataclass(frozen=True)
class Scorer:
    wants: str = "ANSWER-yes"

    def __call__(self, output: Output, expected: object = None) -> Scored:
        return Scored("s", 1.0 if self.wants in str(output) else 0.0, {})


def rubric(judge: Judge, threshold: float = 0.7) -> LlmRubric:
    return LlmRubric(
        rubric="right?", judge=judge, threshold=threshold, tolerance=0.0, name="j"
    )


def wrapped(judged: bool | None, scorer: object | None = None) -> Repeated:
    return Repeated(inner=bare(judged, scorer=scorer), samples=2, min_agreement="2/2")


def bare(
    judged: bool | None,
    *,
    scorer: object | None = None,
    threshold: float = 0.7,
    name: str = "j",
) -> FromAutoevals:
    return FromAutoevals(
        scorer=scorer or Scorer(),  # pyright: ignore[reportArgumentType]
        threshold=threshold,
        tolerance=0.0,
        name=name,
        judged=judged,
    )


def suite(
    *checks: Assertion, case: Case, samples: int = 2, floor: str = "2/2"
) -> Suite:
    return Suite(
        tenant="t",
        environment="dev",
        name="s",
        assertions=checks,
        cases=[case],
        samples=samples,
        min_agreement=floor,
    )


def asks(a: object = "ANSWER-yes", expected: Output | None = None) -> Case:
    return Case(id="c", vars={"a": a}, expected=expected)


def reviewed(output: Output = "ANSWER-yes", check: str | None = "j") -> Case:
    return Case(
        id="c",
        reviewed_answer=ReviewedAnswer(
            output=output, check=check, good=True, input="q"
        ),
    )


def calibrating(output: Output = "ANSWER-yes") -> Case:
    return Case(
        id="c",
        calibration=Calibration(output=output, check="j", low=0.3, high=0.9, input="q"),
    )


@dataclass(frozen=True)
class Kept:
    """What a program that hosts digline keeps of a run."""

    done: Mapping[str, CaseResult]
    spent: CallTotals
    judged_under: JudgedUnder


def keep(
    declared: Suite,
    target: Target,
    *,
    artifacts: Mapping[str, Artifact] | None = None,
    pinned: Sequence[str] | None = None,
    git_commit: str | None = None,
) -> Kept:
    seen: list[CaseProgress] = []
    run = execute(
        declared,
        target,
        created_at=AT,
        on_case=seen.append,
        artifacts=artifacts,
        pinned=pinned,
        git_commit=git_commit,
    )
    assert run.usage is not None
    found = {progress.judged_under for progress in seen}
    assert len(found) == 1, "one value for every case of a run"
    (evidence,) = found
    assert evidence is not None
    return Kept(
        {progress.result.case_id: progress.result for progress in seen},
        run.usage.target,
        evidence,
    )


def reuse(
    kept: Kept,
    declared: Suite,
    target: Target,
    *,
    artifacts: Mapping[str, Artifact] | None = None,
    pinned: Sequence[str] | None = None,
    git_commit: str | None = None,
) -> Run:
    return execute(
        declared,
        target,
        created_at=AT,
        artifacts=artifacts,
        pinned=pinned,
        git_commit=git_commit,
        done=kept.done,
        spent=kept.spent,
        judged_under=kept.judged_under,
    )


def statuses(run: Run) -> list[str]:
    return [v.status for case in run.results for v in case.verdicts]


# --- the table ----------------------------------------------------------------

Launch = tuple[Suite, Target]
JUDGE = Judge()


def _models(model: str) -> Launch:
    """Two judges, one of which refuses everything, told apart by their model
    alone: nothing in the check's identity holds it."""
    refuses = "NOTHING" if model == "judge-2" else "ANSWER-yes"
    judge = Judge(model=model, accepts=refuses)
    return suite(rubric(judge), case=asks()), Echo()


ROWS: list[tuple[str, Launch, Launch, str, str]] = [
    # what moved, before, after, what a new run says, the field that refuses
    (
        "vars of a case that calls the target",
        (suite(rubric(JUDGE), case=asks("ANSWER-yes")), Echo()),
        (suite(rubric(JUDGE), case=asks("ANSWER-no")), Echo()),
        "fail",
        "cases_digest",
    ),
    (
        "expected of a case that calls the target",
        (suite(SameAsExpected(), case=asks("yes", "yes")), Echo()),
        (suite(SameAsExpected(), case=asks("yes", "no")), Echo()),
        "fail",
        "cases_digest",
    ),
    (
        "the fixed answer of a reviewed case",
        (suite(rubric(JUDGE), case=reviewed()), Echo()),
        (suite(rubric(JUDGE), case=reviewed("ANSWER-no")), Echo()),
        "fail",
        "cases_digest",
    ),
    (
        "the fixed answer of a calibration case",
        (suite(rubric(JUDGE), case=calibrating()), Echo()),
        (suite(rubric(JUDGE), case=calibrating("ANSWER-no")), Echo()),
        "fail",
        "cases_digest",
    ),
    (
        "a threshold",
        (suite(rubric(JUDGE, 0.7), case=asks()), Echo()),
        (suite(rubric(JUDGE, 0.9), case=asks()), Echo()),
        "fail",
        "config_hash",
    ),
    (
        "the judge's model",
        _models("judge-1"),
        _models("judge-2"),
        "fail",
        "judge_config",
    ),
    (
        "the target's model",
        (suite(rubric(JUDGE), case=asks("yes")), Echo("m-1", prefix="ANSWER-")),
        (suite(rubric(JUDGE), case=asks("yes")), Echo("m-2")),
        "fail",
        "target_config",
    ),
    (
        "judged on an adapter inside Repeated",
        (suite(wrapped(None), case=asks()), Echo()),
        (suite(wrapped(False), case=asks()), Echo()),
        "pass",
        "config_hash",
    ),
    (
        "a number below the sixth decimal",
        (suite(rubric(JUDGE), case=asks(0.5000001)), Echo(prefix="ANSWER-yes")),
        (suite(rubric(JUDGE), case=asks(0.4999999)), Echo(prefix="ANSWER-yes")),
        "pass",
        "cases_digest",
    ),
    (
        "the floor of a sampled case",
        (suite(rubric(JUDGE), case=asks(), floor="1/2"), Echo()),
        (suite(rubric(JUDGE), case=asks(), floor="2/2"), Echo()),
        "pass",
        "config_hash",
    ),
]


@pytest.mark.parametrize(
    ("before", "after", "fresh", "refusing"),
    [row[1:] for row in ROWS],
    ids=[row[0] for row in ROWS],
)
def test_one_thing_that_moved_refuses_the_reuse_and_calls_nothing(
    before: Launch, after: Launch, fresh: str, refusing: str
) -> None:
    kept = keep(*before)
    assert [r.verdicts[0].status for r in kept.done.values()] == ["pass"]
    assert statuses(execute(*after, created_at=AT)) == [fresh]

    declared, target = after
    assert isinstance(target, Echo)
    target.called.clear()
    JUDGE.asked.clear()
    with pytest.raises(ValueError) as caught:
        reuse(kept, declared, target)
    said = str(caught.value)
    assert f"judged under other conditions: {refusing} changed since then" in said
    assert "Judge them again, or put back what moved" in said
    assert target.called == [] and JUDGE.asked == []
    # No digest and nothing of the case.
    under = kept.judged_under
    for digest in (
        under.config_hash,
        under.cases_digest,
        under.artifacts,
        under.pinned,
        under.target_config,
        under.judge_config,
    ):
        assert digest and digest not in said
    assert "ANSWER" not in said


@pytest.mark.parametrize(
    "case", [asks(), reviewed(), calibrating()], ids=["asks", "reviewed", "calibrating"]
)
def test_without_evidence_every_case_is_refused_and_nothing_called(case: Case) -> None:
    declared = suite(rubric(JUDGE), case=case)
    kept = keep(declared, Echo())
    target = Echo()
    JUDGE.asked.clear()
    with pytest.raises(ValueError, match="no `judged_under` beside them") as caught:
        execute(declared, target, created_at=AT, done=kept.done, spent=kept.spent)
    assert "Pass the `judged_under` that digline handed to `on_case`" in str(
        caught.value
    )
    assert target.called == [] and JUDGE.asked == []


@pytest.mark.parametrize(
    "case", [asks(), reviewed(), calibrating()], ids=["asks", "reviewed", "calibrating"]
)
def test_evidence_that_matches_keeps_the_pass_and_calls_nothing(case: Case) -> None:
    """On a suite declared again, with a judge and a target built again, as a
    second process has them."""
    kept = keep(suite(rubric(Judge()), case=case), Echo())
    judge, target = Judge(), Echo()
    run = reuse(kept, suite(rubric(judge), case=case), target)
    assert statuses(run) == ["pass"]
    assert target.called == [] and judge.asked == []
    # The control for every refusal above: the evidence is what let it.
    assert run.config_hash == kept.judged_under.config_hash


def test_the_evidence_goes_to_disk_and_back() -> None:
    """Text, a flag and a commit: a program that writes its results writes them
    too, and JSON is enough."""
    declared = suite(rubric(Judge()), case=asks())
    kept = keep(declared, Echo())
    written = json.loads(json.dumps(asdict(kept.judged_under)))
    back = replace(kept, judged_under=JudgedUnder(**written))
    assert statuses(reuse(back, declared, Echo())) == ["pass"]


def test_every_field_that_moved_is_named() -> None:
    kept = keep(suite(rubric(Judge()), case=asks()), Echo())
    after = suite(rubric(Judge("judge-2"), 0.9), case=asks("ANSWER-no"))
    with pytest.raises(ValueError) as caught:
        reuse(kept, after, Echo("m-2"))
    assert "config_hash, cases_digest, target_config, judge_config changed" in str(
        caught.value
    )


def test_an_empty_done_asks_for_nothing() -> None:
    declared = suite(rubric(Judge()), case=asks())
    kept = keep(suite(rubric(Judge(), 0.9), case=asks()), Echo())
    for given in (None, kept.judged_under):
        run = execute(declared, Echo(), created_at=AT, done={}, judged_under=given)
        assert statuses(run) == ["pass"]


def test_a_declared_price_is_part_of_it() -> None:
    @dataclass
    class Priced(Echo):
        price_digest: str = "0123456789abcdef"

    declared = suite(rubric(Judge()), case=asks())
    kept = keep(declared, Priced())
    assert kept.judged_under.config_hash == declared.config_hash(
        pricing="0123456789abcdef"
    )
    assert statuses(reuse(kept, declared, Priced())) == ["pass"]
    with pytest.raises(ValueError, match="other conditions: config_hash changed"):
        reuse(kept, declared, Echo())


def test_a_price_handed_to_execute_is_the_one_it_carries() -> None:
    declared = suite(rubric(Judge()), case=asks())
    seen: list[CaseProgress] = []
    run = execute(
        declared, Echo(), created_at=AT, pricing="feedfacefeedface", on_case=seen.append
    )
    assert seen[0].judged_under is not None
    assert seen[0].judged_under.config_hash == run.config_hash
    assert run.config_hash == declared.config_hash(pricing="feedfacefeedface")
    assert run.config_hash != declared.config_hash()


def test_one_of_two_judges_that_changes_its_model_is_refused() -> None:
    """Two judges with two models leave `model` with no value, before and after:
    what says it moved is the list of who they are."""

    def declared(second: str) -> Suite:
        one, two = rubric(Judge("judge-1")), rubric(Judge(second))
        return suite(one, replace(two, name="k"), case=asks())

    kept = keep(declared("judge-2"), Echo())
    assert statuses(reuse(kept, declared("judge-2"), Echo())) == ["pass", "pass"]
    with pytest.raises(ValueError, match="other conditions: judge_config changed"):
        reuse(kept, declared("judge-3"), Echo())


def test_an_error_kept_from_before_the_judging_needs_the_evidence_too() -> None:
    """The timeout of #1123's discussion, 2026-12-10: the record is the same
    under both floors, so only the evidence can say."""

    def times_out(case: Case) -> Response:
        raise TimeoutError("too slow")

    def declared(floor: str) -> Suite:
        return suite(rubric(JUDGE), case=asks(), floor=floor)

    seen: list[CaseProgress] = []
    execute(declared("1/2"), times_out, created_at=AT, on_case=seen.append)
    (progress,) = seen
    assert progress.judged_under is not None
    kept = Kept({"c": progress.result}, CallTotals(calls=1), progress.judged_under)

    def never(case: Case) -> Response:
        raise AssertionError("called")

    assert statuses(reuse(kept, declared("1/2"), never)) == ["error"]
    with pytest.raises(ValueError, match="config_hash changed"):
        reuse(kept, declared("2/2"), never)


# --- the rest of what a resume compares ------------------------------------------


def files(text: str) -> dict[str, Artifact]:
    sha = hashlib.sha256(text.encode()).hexdigest()
    return {"prompt.txt": Artifact(sha=sha, text=text)}


def _refused(field_name: str, kept: Kept, declared: Suite, **handed: Any) -> None:
    target = Echo()
    JUDGE.asked.clear()
    with pytest.raises(ValueError, match=f"conditions: {field_name} changed"):
        reuse(kept, declared, target, **handed)
    assert target.called == [] and JUDGE.asked == []


def test_a_prompt_file_that_changed_refuses_the_reuse() -> None:
    declared = replace(suite(rubric(JUDGE), case=asks()), artifacts=("prompt.txt",))
    kept = keep(declared, Echo(), artifacts=files("one"))
    assert statuses(reuse(kept, declared, Echo(), artifacts=files("one"))) == ["pass"]
    _refused("artifacts", kept, declared, artifacts=files("two"))
    renamed = {"other.txt": files("one")["prompt.txt"]}
    _refused("artifacts", kept, declared, artifacts=renamed)


def test_a_file_that_was_pinned_since_refuses_the_reuse() -> None:
    declared = replace(suite(rubric(JUDGE), case=asks()), artifacts=("prompt.txt",))
    kept = keep(declared, Echo(), artifacts=files("one"))
    pinned = replace(declared, pinned=("prompt.txt",))
    handed = {"artifacts": files("one"), "pinned": ["prompt.txt"]}
    _refused("pinned", kept, pinned, **handed)
    kept = keep(pinned, Echo(), **handed)  # pyright: ignore[reportArgumentType]
    assert statuses(reuse(kept, pinned, Echo(), **handed)) == ["pass"]  # pyright: ignore[reportArgumentType]


def test_another_commit_refuses_the_reuse() -> None:
    declared = suite(rubric(JUDGE), case=asks())
    kept = keep(declared, Echo(), git_commit="a" * 40)
    assert statuses(reuse(kept, declared, Echo(), git_commit="a" * 40)) == ["pass"]
    _refused("git_commit", kept, declared, git_commit="b" * 40)
    # Handed over once and not the second time is a difference, not an absence.
    _refused("git_commit", kept, declared)


def test_another_digline_refuses_the_reuse(monkeypatch: pytest.MonkeyPatch) -> None:
    declared = suite(rubric(JUDGE), case=asks())
    kept = keep(declared, Echo())
    monkeypatch.setattr("digline.run.driver.__version__", "0.0.1")
    _refused("digline_version", kept, declared)


def test_answers_recorded_for_half_the_cases_are_refused() -> None:
    declared = suite(rubric(JUDGE), case=asks())
    kept = keep(declared, Echo())
    _refused("record_responses", kept, replace(declared, record_responses=True))


@pytest.mark.parametrize(
    ("name", "moved"),
    [
        ("tenant", {"tenant": "u"}),
        ("environment", {"environment": "prod"}),
        ("suite", {"name": "z"}),
    ],
)
def test_another_perimeter_or_another_suite_refuses_the_reuse(
    name: str, moved: dict[str, str]
) -> None:
    """The same checks and cases under another client's name are another
    client's results. `config_hash` says nothing of whose they are."""
    declared = suite(rubric(JUDGE), case=asks())
    other = replace(declared, **moved)  # pyright: ignore[reportArgumentType]
    assert other.config_hash() == declared.config_hash()
    _refused(name, keep(declared, Echo()), other)


def test_files_declared_and_not_handed_over_refuse_the_reuse() -> None:
    """Neither run was told what the prompt held, so the evidence agrees and
    proves nothing."""

    class Prompted(Echo):
        def artifacts(self) -> Sequence[Path]:
            return [Path("/prompt.txt")]

    plain = suite(rubric(JUDGE), case=asks())
    declared = replace(plain, artifacts=("prompt.txt",))
    for one, target, whose in (
        (declared, Echo(), "the suite declares files"),
        (plain, Prompted(), "the target declares files"),
    ):
        kept = keep(one, target)
        target.called.clear()
        with pytest.raises(ValueError, match=whose) as caught:
            reuse(kept, one, target)
        assert "digline.host.read_artifacts" in str(caught.value)
        assert target.called == []


def test_gap_a_commit_nobody_hands_over() -> None:
    """Held as it is: `execute()` reads no repository, and `docs/api.md` says
    what the caller has to do."""
    declared = suite(rubric(JUDGE), case=asks())
    kept = keep(declared, Echo())
    assert kept.judged_under.git_commit is None
    assert statuses(reuse(kept, declared, Echo())) == ["pass"]


def test_the_evidence_and_the_journal_compare_the_same_facts() -> None:
    """One rule for both: a field the journal's header gains and compares is a
    field here, or is named below with its reason."""
    source = inspect.getsource(JournalHeader.differences)
    compared = set(re.findall(r'^ +"(\w+)",$', source, re.M))
    assert {"config_hash", "git_commit", "partial"} <= compared
    apart = {
        # The format of a file `execute()` does not read.
        "journal_version",
        # The cases and the samples it chose are in `cases_digest` and
        # `config_hash`, which are taken from the suite cut down to them.
        "partial",
        "partial_min_agreement",
    }
    assert {f.name for f in fields(JudgedUnder)} == compared - apart


def test_measure_finishes_with_the_files_prepare_was_shown(tmp_path: Path) -> None:
    held = files("one")

    def ready(target: Counting, resume: Pending | None) -> Prepared:
        return prepare(
            a_suite(),
            target,
            now=AT,
            git_commit=None,
            artifacts=held,
            resume=resume,
        )

    store = FileResultStore(tmp_path)
    dying = Counting(die_at=2)
    with pytest.raises(SystemExit):
        measure(
            a_suite(),
            dying,
            store=store,
            prepared=ready(dying, None),
            artifacts=held,
            marker_root=None,
        )
    (pending,) = store.pending(TENANT, SUITE)
    target = Counting()
    prepared = ready(target, pending)
    before = sorted(p.name for p in tmp_path.rglob("*.jsonl"))
    with pytest.raises(JournalRefusedError, match="other `artifacts` or `pinned`"):
        measure(a_suite(), target, store=store, prepared=prepared, marker_root=None)
    with pytest.raises(JournalRefusedError, match="other `artifacts` or `pinned`"):
        measure(
            a_suite(),
            target,
            store=store,
            prepared=prepared,
            artifacts=held,
            pinned=["prompt.txt"],
            marker_root=None,
        )
    assert target.calls == []
    assert sorted(p.name for p in tmp_path.rglob("*.jsonl")) == before
    done = measure(
        a_suite(),
        target,
        store=store,
        prepared=prepared,
        artifacts=held,
        marker_root=None,
    )
    assert done.run.artifacts == held


# --- what a target and a judge learn by answering ------------------------------


class Learning:
    """A target or a judge whose provider says which model answered."""

    def __init__(self) -> None:
        self.observed = ObservedIdentity("alias")

    @property
    def config(self) -> Mapping[str, ConfigValue]:
        seen = {k: v for k, v in self.observed.values.items() if v is not None}
        return {"provider": "fake", "model": "alias", **seen}

    def see(self) -> None:
        self.observed.see(
            Completion(text="", usage=Usage(1, 1), model="m-2026", fingerprint="fp")
        )


class LearningTarget(Learning):
    def __call__(self, case: Case) -> Response:
        self.see()
        return Response(output="ANSWER-yes", input="q")


class LearningJudge(Learning):
    def __call__(self, prompt: str) -> JudgeReply:
        self.see()
        return JudgeReply(score=0.8, reason="r")


def test_what_is_learned_by_answering_is_not_a_change() -> None:
    """One target and one judge used twice say more the second time, and nothing
    moved."""
    target, judge = LearningTarget(), LearningJudge()
    declared = suite(rubric(judge), case=asks())  # pyright: ignore[reportArgumentType]
    before = dict(target.config), dict(judge.config)
    kept = keep(declared, target)
    assert (dict(target.config), dict(judge.config)) != before
    assert "resolved_model" in target.config and "fingerprint" in judge.config
    assert statuses(reuse(kept, declared, target)) == ["pass"]


def test_a_configuration_the_application_reports_is_not_a_change() -> None:
    class Application:
        """The shape of an `HttpTarget` with a `config_path`."""

        def __init__(self) -> None:
            self.config: dict[str, ConfigValue] = {}

        @property
        def config_reviewed(self) -> Sequence[str]:
            return ("model",)

        def __call__(self, case: Case) -> Response:
            self.config = {"provider": "app", "model": "m-1"}
            return Response(output="ANSWER-yes", input="q")

    target = Application()
    declared = suite(rubric(Judge()), case=asks())
    kept = keep(declared, target)
    assert target.config
    assert statuses(reuse(kept, declared, target)) == ["pass"]

    # Beside a target that declares nothing at all, it is still another target.
    def silent(case: Case) -> Response:
        return Response(output="ANSWER-yes", input="q")

    with pytest.raises(ValueError, match="other conditions: target_config changed"):
        reuse(kept, declared, silent)


# --- the journal's side ---------------------------------------------------------


def test_the_run_hands_out_what_the_journal_s_header_records(tmp_path: Path) -> None:
    from digline.run.driver import evidence

    @dataclass
    class Priced(Counting):
        price_digest: str = "0123456789abcdef"

        def __post_init__(self) -> None:
            Counting.__init__(self)

    for target in (Counting(), Priced()):
        declared = a_suite(cases=2)
        root = tmp_path / type(target).__name__
        root.mkdir()
        _, prepared = launch(root, declared, target)
        header = prepared.header
        assert keep(declared, target, git_commit="deadbeef").judged_under == evidence(
            tenant=header.tenant,
            environment=header.environment,
            suite=header.suite,
            config_hash=header.config_hash,
            cases_digest=header.cases_digest,
            artifacts=header.artifacts,
            pinned=header.pinned,
            target=header.target_config,
            judge=header.judge_config,
            record_responses=header.record_responses,
            git_commit=header.git_commit,
            digline_version=header.digline_version,
        )


def test_a_resume_passes_the_header_s_evidence_and_not_the_suite_s(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    key = killed(tmp_path, a_suite(), Counting(die_at=3))
    store, prepared = launch(tmp_path, a_suite(), Counting(), resume_key=key)
    given: list[JudgedUnder | None] = []

    def watched(*args: object, **kwargs: object) -> Run:
        given.append(kwargs["judged_under"])  # pyright: ignore[reportArgumentType]
        return execute(*args, **kwargs)  # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(MEASURE, "execute", watched)
    # A suite that is not the one `prepare` compared: were the evidence read off
    # it, this would match, and the run would be written.
    other = a_suite(samples=3, min_agreement="2/3")
    # Nor is it this launch's own header, which describes what is about to run.
    mine = replace(prepared.header, config_hash=other.config_hash())
    prepared = replace(prepared, header=mine)
    target = Counting()
    with pytest.raises(ValueError, match="config_hash changed"):
        measure(other, target, store=store, prepared=prepared, marker_root=None)
    assert target.calls == []
    assert given[0] is not None
    assert prepared.resume is not None and prepared.resume.header is not None
    assert given[0].config_hash == prepared.resume.header.config_hash


def test_a_fresh_measure_passes_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store, prepared = launch(tmp_path, a_suite(cases=1), Counting())
    given: list[object] = []

    def watched(*args: object, **kwargs: object) -> Run:
        given.append(kwargs["judged_under"])
        return execute(*args, **kwargs)  # pyright: ignore[reportArgumentType]

    monkeypatch.setattr(MEASURE, "execute", watched)
    measure(
        a_suite(cases=1), Counting(), store=store, prepared=prepared, marker_root=None
    )
    assert given == [None]


# --- a value nothing can tell apart ---------------------------------------------


def test_a_case_that_holds_an_opaque_value_is_not_reused() -> None:
    def declared(value: object) -> Suite:
        case = Case(id="c", vars={"a": "ANSWER-yes", "b": value})
        return suite(rubric(JUDGE), case=case)

    held = declared(object())
    kept = keep(held, Echo())
    target = Echo()
    with pytest.raises(ValueError, match="case 'c' holds a value of type") as caught:
        reuse(kept, held, target)
    assert 'vars["b"]' in str(caught.value)
    assert target.called == []
    known = declared(Path("a"))
    assert statuses(reuse(keep(known, Echo()), known, Echo())) == ["pass"]


# --- the gaps the ADR declares ---------------------------------------------------


def _accepted(before: Launch, after: Launch) -> tuple[list[str], list[str]]:
    """What a new run says, and what the reuse says."""
    kept = keep(*before)
    return statuses(execute(*after, created_at=AT)), statuses(reuse(kept, *after))


def test_gap_judged_on_an_adapter_used_alone() -> None:
    """#1190: a reviewed answer that names no check is asked whichever is
    judged, and the evidence is the same for both."""

    def declared(strict: bool) -> Launch:
        half = _HalfScorer()
        checks: list[Callable[[], Assertion]] = [
            lambda: bare(not strict, scorer=half, threshold=0.5, name="rule"),
            lambda: bare(strict, scorer=half, threshold=0.8, name="rule"),
        ]
        return suite(*(make() for make in checks), case=reviewed(check=None)), Echo()

    fresh, reused = _accepted(declared(False), declared(True))
    assert (fresh, reused) == (["fail"], ["pass"])


@dataclass(frozen=True)
class _HalfScorer:
    def __call__(self, output: Output, expected: object = None) -> Scored:
        return Scored("s", 0.7, {})


class Opaque:
    """A scorer that is not a dataclass: digline sees its type's name."""

    def __init__(self, wants: str) -> None:
        self.wants = wants

    def __call__(self, output: Output, expected: object = None) -> Scored:
        return Scored("s", 1.0 if self.wants in str(output) else 0.0, {})


def test_gap_a_scorer_that_is_not_a_dataclass() -> None:
    def declared(scorer: object) -> Launch:
        return suite(bare(True, scorer=scorer), case=asks()), Echo()

    fresh, reused = _accepted(declared(Opaque("yes")), declared(Opaque("no")))
    assert (fresh, reused) == (["fail"], ["pass"])
    # The way out, in one line: a frozen dataclass.
    with pytest.raises(ValueError, match="config_hash changed"):
        _accepted(declared(Scorer("yes")), declared(Scorer("no")))


@dataclass(frozen=True)
class Longer(AssertionBase):
    limit: float = 0.5
    threshold: float = 1.0
    tolerance: float = 0.0
    name: str = "j"

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        return self._graded(1.0 if float(str(inputs.output)) > self.limit else 0.0, "x")


def test_gap_a_check_s_own_number_below_the_sixth_decimal() -> None:
    def declared(limit: float) -> Launch:
        return suite(Longer(limit=limit), case=asks("0.5")), Echo()

    fresh, reused = _accepted(declared(0.4999999), declared(0.5000001))
    assert (fresh, reused) == (["fail"], ["pass"])


def test_gap_how_each_of_several_judges_was_set_up() -> None:
    """Judges that disagree on a setting record no value for it, so the setting
    of one of them can move unseen. A model that moved is seen."""

    def declared(temperature: float, model: str = "judge-1") -> Launch:
        cold = Judge(settings={"temperature": 0.0})
        warm = Judge(
            model=model,
            settings={"temperature": temperature},
            passing=0.8 if temperature < 1 else 0.0,
        )
        return (
            suite(rubric(cold), replace(rubric(warm), name="k"), case=asks()),
            Echo(),
        )

    fresh, reused = _accepted(declared(0.5), declared(1.0))
    assert (fresh, reused) == (["pass", "fail"], ["pass", "pass"])
    with pytest.raises(ValueError, match="judge_config changed"):
        _accepted(declared(0.5), declared(0.5, "judge-2"))
