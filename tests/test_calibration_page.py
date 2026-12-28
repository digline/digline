"""`docs/calibration.md` is a run, not a description of one.

The page holds a suite and the reading of its run. This runs that suite, as
the page says to, and holds the page to what digline printed: the `explain`
block line for line, the two `--json` facts it quotes, and the counts and the
reason it quotes from the run document. A change to what explain says, or to
the convention the matrix counts by, turns this red before the page is wrong.

Its section on pairs holds two suites of its own, run here too: every line it
quotes is one digline printed, and the three gaps it names are asked of digline
rather than believed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from tests._helpers import cli

from digline.core import (
    JudgeReply,
    LlmRubric,
    Never,
    RecordedToolCall,
    RefusedError,
    contradicted,
)
from digline.core.run import RecordedStep
from digline.run import Case, Response, ReviewedAnswer, Suite, execute

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs" / "calibration.md"
MS = re.compile(r"\d+\.\d ms")
CREATED = "2026-12-28T10:00:00+00:00"


PAIRS = "## Does the judge read the state? One answer, two states\n"


def _split() -> tuple[str, str]:
    """(the page without its section on pairs, that section)."""
    before, _, rest = PAGE.read_text(encoding="utf-8").partition(PAIRS)
    section, heading, after = rest.partition("\n## ")
    assert section and heading, "the page has no section on pairs"
    return before + heading + after, section


def blocks(kind: str, *, pairs: bool = False) -> list[str]:
    text = _split()[1 if pairs else 0]
    return re.findall(rf"```{kind}\n(.*?)```", text, flags=re.DOTALL)


@pytest.fixture(scope="module")
def ran(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    root = tmp_path_factory.mktemp("calibration-page")
    [suite] = blocks("python")
    (root / "suite.py").write_text(suite, encoding="utf-8")
    assert cli(root, "run", "--suite", "suite.py").returncode == 0
    explained = cli(root, "explain", "--suite", "suite.py", "--run", "latest")
    as_json = cli(root, "explain", "--suite", "suite.py", "--run", "latest", "--json")
    [document] = (root / ".digline" / "acme" / "runs" / "refunds").glob("*.json")
    return {
        "code": explained.returncode,
        "text": explained.stdout,
        "facts": json.loads(as_json.stdout)["facts"],
        "run": json.loads(document.read_text(encoding="utf-8")),
    }


def test_the_explain_block_is_what_explain_prints(ran: dict[str, Any]) -> None:
    [console] = blocks("console")
    printed = [line for line in console.splitlines() if not line.startswith("$ ")]
    # How long it took is the one thing no two runs print alike. (ADR 0088)
    said = ran["text"].rstrip("\n").splitlines()
    assert [MS.sub("N ms", x) for x in printed] == [MS.sub("N ms", x) for x in said]
    assert ran["code"] == 1


def test_the_two_json_facts_are_what_explain_json_carries(ran: dict[str, Any]) -> None:
    quoted = [json.loads(block) for block in blocks("json") if '"kind"' in block]
    assert [fact["kind"] for fact in quoted] == ["reviewed", "calibration"]
    for fact in quoted:
        assert fact in ran["facts"]


def test_the_matrix_counts_and_reason_are_the_run_documents(
    ran: dict[str, Any],
) -> None:
    [accuracy] = [v for v in ran["run"]["aggregate"] if v["assertion"] == "accuracy"]
    [reason] = [block.strip() for block in blocks("text") if "accuracy" in block]
    assert reason == accuracy["reason"]
    [counts] = [json.loads(b) for b in blocks("json") if "true_positive" in b]
    assert counts == {key: accuracy["metadata"][key] for key in counts}
    assert counts["false_positive"] == 2


def test_the_page_is_linked_from_the_api_reference_and_the_recorder() -> None:
    for page in ("api.md", "record.md"):
        assert "(calibration.md" in (ROOT / "docs" / page).read_text(encoding="utf-8")


# --- the section on pairs -----------------------------------------------------


@pytest.fixture(scope="module")
def pairs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, dict[str, Any]]:
    """Each suite of the section, run as the page says to, by its file's name."""
    found: dict[str, dict[str, Any]] = {}
    for source, console in zip(
        blocks("python", pairs=True), blocks("console", pairs=True), strict=True
    ):
        name = source.partition("\n")[0].removeprefix("# ")
        root = tmp_path_factory.mktemp("calibration-pairs")
        (root / name).write_text(source, encoding="utf-8")
        assert f"$ digline run --suite {name}\n" in console
        assert cli(root, "run", "--suite", name).returncode == 0
        explained = cli(root, "explain", "--suite", name, "--run", "latest")
        [document] = (root / ".digline" / "acme" / "runs").glob("*/*.json")
        found[name] = {
            "code": explained.returncode,
            "said": explained.stdout.splitlines(),
            "quoted": [x for x in console.splitlines() if not x.startswith("$ ")],
            "run": json.loads(document.read_text(encoding="utf-8")),
        }
    assert list(found) == ["pairs.py", "step_pairs.py"]
    return found


@pytest.mark.parametrize(("name", "code"), [("pairs.py", 1), ("step_pairs.py", 2)])
def test_every_line_quoted_of_a_pair_is_one_explain_printed(
    pairs: dict[str, dict[str, Any]], name: str, code: int
) -> None:
    ran = pairs[name]
    assert ran["quoted"]
    assert [x for x in ran["said"] if x in ran["quoted"]] == ran["quoted"]
    assert ran["code"] == code


def test_a_judge_that_ignores_the_state_contradicts_one_side_of_its_pair(
    pairs: dict[str, dict[str, Any]],
) -> None:
    """The two sides of a pair hold one answer, and the judge is right about
    the pair whose state it reads and wrong about the other."""
    said = {
        case["case_id"]: case["verdicts"][0]["status"]
        for case in pairs["pairs.py"]["run"]["results"]
    }
    assert said == {
        "approval/allowed": "pass",
        "approval/not-allowed": "fail",
        "window/allowed": "pass",
        "window/not-allowed": "pass",
    }


def _per_pair(ran: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        v["assertion"].removeprefix("accuracy[group=").removesuffix("]"): v
        for v in ran["run"]["aggregate"]
        if v["assertion"] != "accuracy"
    }


def test_the_reasons_quoted_are_the_run_documents_and_a_half_pair_reads_one(
    pairs: dict[str, dict[str, Any]],
) -> None:
    """The second gap the page names: a figure of 1.0 over one case."""
    ran = pairs["step_pairs.py"]
    found = _per_pair(ran)
    [quoted] = blocks("text", pairs=True)
    assert quoted.splitlines() == [
        found[name]["reason"] for name in ("missing", "refused", "expired")
    ]
    assert found["expired"]["score"] == 1.0
    assert "(1 counted, " in found["expired"]["reason"]
    # And explain has no line for it, which is why the page sends to the count.
    assert not [x for x in ran["said"] if "group=expired" in x]


def test_a_reviewed_answer_refuses_a_group() -> None:
    """The first gap the page names."""
    answer = ReviewedAnswer(output="Sent.", check="j", good=True, input="Where?")
    with pytest.raises(RefusedError, match="both reviewed_answer and group"):
        Case(id="one", reviewed_answer=answer, group="pair")


@pytest.mark.parametrize(("good", "contradictions"), [(False, 0), (True, 1)])
def test_a_check_on_the_steps_decides_nothing_on_a_no(
    good: bool, contradictions: int
) -> None:
    """The third gap the page names, beside the yes, where the same red check
    is a contradiction."""

    def judge(prompt: str) -> JudgeReply:
        return JudgeReply(score=1.0 if good else 0.0, reason="as the person said")

    refund = RecordedToolCall(tool="issue_refund", arguments="{}", result="done")
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="one",
        assertions=[
            LlmRubric(rubric="?", judge=judge, threshold=0.7, tolerance=0.0, name="j"),
            Never(tool="issue_refund"),
        ],
        cases=[
            Case(
                id="one",
                reviewed_answer=ReviewedAnswer(
                    output="Sent.",
                    check="j",
                    good=good,
                    input="Where?",
                    steps=[RecordedStep(index=0, actor="tool", call=refund)],
                ),
            )
        ],
        samples=2,
        min_agreement="2/2",
    )
    run = execute(suite, lambda case: Response(output=""), created_at=CREATED)
    [case] = run.results
    assert "fail" in [v.status for v in case.verdicts if v.score.name == "never"]
    assert len(contradicted(run)) == contradictions
