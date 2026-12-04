"""What every front end that runs a suite says about it before the first call.
(#396; ADR 0024 §6.1, §6.4; #386)

`suite_notes` is the one place the lines are composed: a check whose class
declares no `KIND`, then each tolerance that switches its check off. Until #396
the `KIND` sentence was the CLI's own, so the other front ends could not say
it, and `run --json` and `rejudge` said neither. The MCP `run` tool and
`pytest --digline-run` are held to the same lines in their own packages.
"""

from __future__ import annotations

import json
from pathlib import Path

from tests._helpers import cli

from digline.run import suite_notes
from digline.run.suite import BlindTolerance

SUITE_PY = """
from dataclasses import dataclass

from digline.core import (
    TEXT_ONLY,
    AssertionBase,
    Contains,
    EvaluatorInputs,
    JudgeReply,
    LlmRubric,
    OutputKind,
    Verdict,
)
from digline.run import Case, Response, Suite


@dataclass(frozen=True, slots=True)
class NoKind(AssertionBase):
    name: str = "no_kind"
    threshold: float = 0.5
    tolerance: float = 0.0
    accepts: frozenset[OutputKind] = TEXT_ONLY

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        return self._binary(True, "fine")


def judge(prompt):
    return JudgeReply(score=1.0, reason="looked")


suite = Suite(
    tenant="acme-bank",
    environment="staging",
    name="noted",
    assertions=[
        Contains(needle="Rome"),
        NoKind(),
        NoKind(name="other_kind"),
        LlmRubric(rubric="ok?", judge=judge, threshold=0.5, tolerance=0.5,
                  name="loose"),
    ],
    cases=[Case(id="one")],
    record_responses=True,
)


def target(case):
    return Response(output="Rome", input="capital?")
"""

KIND = (
    "no_kind, other_kind declare no KIND, so the shape reading leaves them out; "
    'declare KIND = "judged" or "deterministic" on their classes to have them read'
)
BLIND = BlindTolerance("loose", 0.5, 0.5).sentence()


def test_the_cli_and_its_json_say_the_same_lines(repo: Path) -> None:
    (repo / "suite_noted.py").write_text(SUITE_PY, encoding="utf-8")

    done = cli(repo, "run", "--suite", "suite_noted.py", "--json")

    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["notes"] == [KIND, BLIND]
    assert f"digline: {KIND}\ndigline: {BLIND}\n" in done.stderr


def test_rejudge_says_them_too(repo: Path) -> None:
    """A re-judge loads the suite and judges with it, and under
    `--judge-samples` a judge whose class declares no `KIND` is not repeated:
    the default decides there as well, so it is said there as well."""
    (repo / "suite_noted.py").write_text(SUITE_PY, encoding="utf-8")
    source = cli(repo, "run", "--suite", "suite_noted.py").stdout.strip()

    done = cli(repo, "rejudge", "--suite", "suite_noted.py", "--run", source, "--json")

    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["notes"] == [KIND, BLIND]
    assert f"digline: {KIND}\ndigline: {BLIND}\n" in done.stderr


BARE_PAIRING = "A bare FromAutoevals keeps its pairing."
IDENTITY_CAVEAT = (
    "If setting judged changes a check's identity, verdicts with the same name on "
    "the same case may not be compared because the reference and this run hold a "
    "different check under that name. Compare can then exit 2."
)


ADAPTER_SUITE_PY = (
    SUITE_PY
    + """
from dataclasses import replace
from types import SimpleNamespace
from digline.core import FromAutoevals, Repeated

def scorer(output, expected):
    return SimpleNamespace(name="local", score=1.0, metadata={})

adapter = FromAutoevals(name="adapter", scorer=scorer, threshold=0.5, tolerance=0.1)
outer = Repeated(inner=adapter, samples=2, min_agreement="2/2", name="outer")
suite = replace(suite, assertions=[
    outer, NoKind(), replace(adapter, name="yes", judged=True),
    replace(adapter, name="no", judged=False),
])
"""
)


def test_mixed_cli_notice_names_the_remedy_for_each_check(repo: Path) -> None:
    (repo / "suite_adapter.py").write_text(ADAPTER_SUITE_PY, encoding="utf-8")
    done = cli(repo, "run", "--suite", "suite_adapter.py", "--json")
    assert done.returncode == 0, done.stderr
    notice = (
        'The shape reading leaves out no_kind (declare KIND = "judged" or '
        '"deterministic" on the check class) and outer (the innermost check '
        "should expose "
        "judged=True if the scorer asks a model, or judged=False otherwise). "
        + IDENTITY_CAVEAT
    )
    assert json.loads(done.stdout)["notes"] == [notice]
    assert f"digline: {notice}\n" in done.stderr


def test_adapter_note_uses_projected_names_and_keeps_undeclared_order(
    tmp_path: Path,
) -> None:
    from dataclasses import replace

    from digline.core import Repeated, project_served
    from digline.host import load_suite
    from digline.run import Response, execute, undeclared_kinds

    path = tmp_path / "suite_adapter.py"
    path.write_text(ADAPTER_SUITE_PY, encoding="utf-8")
    suite = load_suite(str(path))[0]
    assert undeclared_kinds(suite) == ("outer", "no_kind")

    # Repeated already has a KIND. The author can change the class it wraps.
    outer_check, ordinary_check = suite.assertions[:2]
    assert isinstance(outer_check, Repeated)
    wrapped_class = replace(outer_check, inner=ordinary_check, name="repeated_class")
    for checks in ([wrapped_class], [wrapped_class, outer_check]):
        (notice,) = suite_notes(replace(suite, assertions=checks))
        assert "the innermost check in repeated_class" in notice
        assert 'declare KIND = "judged" or "deterministic"' in notice

    tokens: dict[tuple[str, str], str] = {}

    def mint(kind: str, text: str) -> str:
        return tokens.setdefault((kind, text), f"{len(tokens):0>22}")

    suite = replace(
        suite,
        assertions=[replace(outer_check, name="quality[group=retail]"), ordinary_check],
    )
    run = execute(
        suite,
        lambda case: Response(output="Rome", input="capital?"),
        created_at="2026-01-01T00:00:00Z",
    )
    projected = project_served(run, mint)
    outer, ordinary = (verdict.name for verdict in projected.results[0].verdicts)
    assert suite_notes(suite, mint=mint) == (
        f'The shape reading leaves out {ordinary} (declare KIND = "judged" or '
        f'"deterministic" on the check class) and {outer} (the innermost check '
        "should expose "
        "judged=True if the scorer asks a model, or judged=False otherwise). "
        + IDENTITY_CAVEAT,
    )
    wrapped = suite.assertions[0]
    assert isinstance(wrapped, Repeated)
    assert suite_notes(replace(suite, assertions=[wrapped.inner])) == (
        "The shape reading leaves out adapter (the check should expose judged=True "
        "if the scorer asks a model, or judged=False otherwise). " + BARE_PAIRING,
    )

    # Only an undeclared bare adapter earns the promise, even in a mixed suite.
    (mixed,) = suite_notes(replace(suite, assertions=[wrapped.inner, wrapped]))
    assert mixed.endswith(f"{BARE_PAIRING} {IDENTITY_CAVEAT}")


def test_a_custom_adapter_can_include_judged_in_its_identity(tmp_path: Path) -> None:
    from dataclasses import replace

    from digline.core import FromAutoevals
    from digline.host import load_suite

    path = tmp_path / "suite_custom_adapter.py"
    path.write_text(
        ADAPTER_SUITE_PY
        + """
class CustomAdapter(FromAutoevals):
    IDENTITY_EXCLUDED = FromAutoevals.IDENTITY_EXCLUDED - {"judged"}

custom = CustomAdapter(name="custom", scorer=scorer, threshold=0.5, tolerance=0.1)
suite = replace(suite, assertions=[custom])
""",
        encoding="utf-8",
    )
    suite, _ = load_suite(str(path))
    custom = suite.assertions[0]
    assert isinstance(custom, FromAutoevals)
    assert custom.identity != replace(custom, judged=True).identity
    (notice,) = suite_notes(suite)
    assert notice.endswith(IDENTITY_CAVEAT)
    assert BARE_PAIRING not in notice


def test_a_wrapper_can_expose_judged_without_a_constructor_argument(
    tmp_path: Path,
) -> None:
    from digline.host import load_suite

    path = tmp_path / "suite_property.py"
    path.write_text(
        SUITE_PY
        + """
from dataclasses import replace
class Derived(NoKind):
    KIND = "wrapper"

    @property
    def judged(self):
        return None

suite = replace(suite, assertions=[Derived(name="derived")])
""",
        encoding="utf-8",
    )
    (notice,) = suite_notes(load_suite(str(path))[0])
    assert (
        "derived (the check should expose judged=True if the scorer asks a model"
        in notice
    )
    assert "judged=False otherwise" in notice
    assert notice.endswith(IDENTITY_CAVEAT)
    assert BARE_PAIRING not in notice


def test_a_wrapper_without_a_judged_field_needs_an_instance_declaration(
    tmp_path: Path,
) -> None:
    from digline.host import load_suite

    path = tmp_path / "suite_wrapper.py"
    path.write_text(
        SUITE_PY
        + """
from dataclasses import replace
class OpaqueWrapper(NoKind):
    KIND = "wrapper"

suite = replace(suite, assertions=[OpaqueWrapper(name="opaque")])
""",
        encoding="utf-8",
    )
    (notice,) = suite_notes(load_suite(str(path))[0])
    assert "opaque (the check should expose judged=True" in notice
    assert "declare KIND" not in notice
    assert notice.endswith(IDENTITY_CAVEAT)
    assert "FromAutoevals" not in notice
    assert "Repeated" not in notice


def test_a_suite_with_nothing_to_say_has_an_empty_list(repo: Path) -> None:
    """The control, and why the key is always present: an empty list is a
    suite that was read, not a digline that did not look."""
    done = cli(repo, "run", "--suite", "suite_qa.py", "--json")

    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["notes"] == []
    assert "KIND" not in done.stderr
    assert "covers every movement" not in done.stderr


def test_an_ordinary_suite_has_no_notes() -> None:
    """The function itself, without a front end: every check declares its kind
    and no tolerance is blind."""
    from digline.core import Contains, JudgeReply, LlmRubric
    from digline.run import Case, Suite

    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=1.0, reason="looked")

    suite = Suite(
        tenant="acme-bank",
        environment="staging",
        name="plain",
        assertions=[
            Contains(needle="Rome"),
            LlmRubric(rubric="ok?", judge=judge, threshold=0.5, tolerance=0.05),
        ],
        cases=[Case(id="one")],
    )
    assert suite_notes(suite) == ()


def test_projected_the_lines_name_each_check_by_its_token(tmp_path: Path) -> None:
    """With a minter the lines are composed from the tokens, never from the
    names: the sentence digline writes, with the checks it names projected as
    a projection names them. Without one they are the lines above. (ADR 0054
    §7)"""
    from digline.core import project_check_name
    from digline.host import load_suite

    path = tmp_path / "suite_noted.py"
    path.write_text(SUITE_PY, encoding="utf-8")
    suite = load_suite(str(path))[0]
    minted: dict[str, str] = {}

    def mint(kind: str, text: str) -> str:
        return minted.setdefault(f"{kind}:{text}", f"{len(minted):0>22}")

    projected = suite_notes(suite, mint=mint)
    said = " ".join(projected)
    assert len(projected) == len(suite_notes(suite)) == 2
    for name in ("no_kind", "other_kind", "loose"):
        assert name not in said, said
        assert project_check_name(name, mint) in said
    assert "declare no KIND" in said


def test_projected_a_blind_note_names_each_check_as_its_run_serves_it() -> None:
    """A per-case check is served under one `verdict_name` token minted from its
    whole name, `[group=...]` and all, and an aggregate under
    `project_check_name`, the family and the group apart. So the blind
    tolerance note names each the way its verdict is served, and a per-case
    check reads by the same token in the KIND notice and in its own blind
    note. (#1106)"""
    from dataclasses import dataclass

    from digline.core import (
        TEXT_ONLY,
        AssertionBase,
        Contains,
        EvaluatorInputs,
        OutputKind,
        Precision,
        Verdict,
        project_check_name,
        project_served,
    )
    from digline.run import Case, Response, Suite, execute

    @dataclass(frozen=True, slots=True)
    class Graded(AssertionBase):
        name: str = "quality[group=retail]"
        threshold: float = 0.5
        tolerance: float = 0.5
        accepts: frozenset[OutputKind] = TEXT_ONLY

        def __call__(self, inputs: EvaluatorInputs) -> Verdict:
            return self._binary(True, "fine")

    suite = Suite(
        tenant="t",
        environment="staging",
        name="served",
        assertions=[Contains(needle="Rome"), Graded()],
        run_assertions=[
            Precision(over="contains", threshold=0.5, tolerance=0.5, by_group=True)
        ],
        cases=[Case(id="one", group="retail", label="positive")],
    )
    minted: dict[tuple[str, str], str] = {}

    def mint(kind: str, text: str) -> str:
        return minted.setdefault((kind, text), f"{len(minted):0>22}")

    run = execute(
        suite,
        lambda case: Response(output="Rome", input="capital?"),
        created_at="2026-01-01T00:00:00Z",
    )
    served = project_served(run, mint)
    per_case = {v.name for v in served.results[0].verdicts}
    aggregate = {v.score.name for v in served.aggregate}
    graded = mint("verdict_name", "quality[group=retail]")
    assert graded in per_case
    # The control: the aggregate rule names this check by other tokens.
    assert project_check_name("quality[group=retail]", mint) != graded

    kind, *blind = suite_notes(suite, mint=mint)
    assert f"{graded} declares no KIND" in kind
    names = [project_check_name(c.name, mint) for c in suite.run_assertions]
    assert set(names) == aggregate
    assert len(blind) == 3
    assert f"on '{graded}'" in blind[0]
    for note, name in zip(blind[1:], names, strict=True):
        assert f"on '{name}'" in note
