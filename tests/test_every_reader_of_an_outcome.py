"""Every place that reads a verdict's outcome says what it does with the third
one. (ADR 0092 §8)

Before 2026-12-19 a reader could ask whether a status is `pass` and take
everything else for a failure, or find no score and take it for an error. A
place added so would read `not_applicable` as one of them, in silence. So the
places are found by reading the source, and each is here with what it does.
**A read added, moved or taken away turns this red until its line is
written.** The answer is prose and no test can check it: what is checked is that
somebody was asked.

A read is a comparison with one of the four words or of a `.status`, a `.passed`
taken from a verdict, and a score held against `None`. *What this does not find:*
a status put in a variable and compared with another variable, a `match` on it,
a score tested for truth.
"""

from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path
from typing import get_args

from digline.core import Status

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    ROOT / "src" / "digline",
    ROOT / "packages" / "pytest-digline" / "src",
    ROOT / "packages" / "digline-mcp" / "src" / "digline_mcp",
)
WORDS = frozenset(get_args(Status.__value__))

#: A `status` that is not a verdict's: a tool call's or an HTTP reply's.
NOT_A_VERDICT = "not a verdict's status"

#: `file`, then the function: how many reads it holds, and what it does where
#: the outcome is `not_applicable`.
ANSWERS: dict[str, dict[str, tuple[int, str]]] = {
    "core/adapters.py": {
        "FromAutoevals.__call__": (
            1,
            "a scorer that skipped stays an error",
        ),
    },
    "core/aggregate.py": {
        "build_matrix": (4, "left out, under not_applicable_excluded"),
        "PassRate.__call__": (3, "left out, under not_applicable_excluded"),
        "per_sample_outcomes": (
            1,
            "counts in no sample's figure",
        ),
        "with_noise_interval": (2, "no score, so no interval"),
    },
    "core/calibration.py": {
        "scale_lost": (2, "no score, so no band left"),
    },
    "core/compare.py": {
        "_judged_outcomes": (1, "not a case both runs judged"),
        "_recount": (2, "an aggregate with no figure is not recounted"),
        "unapplied_passes": (1, "an aggregate with no figure counted none"),
        "_whole_runs": (2, "reached by two figures alone"),
        "false_worse": (2, "no samples, so no floor to speak of"),
        "_run_noise": (2, "a pair without two scores has no spread"),
        "_floor": (2, "no score, so no floor"),
        "compare": (11, "its own branch, before any score is read"),
        "_not_applicable": (4, "the table of ADR 0092 §7"),
        "_stopped": (2, "judged there, and not applicable here"),
        "_samples_of": (1, "one sample, as any verdict that was not folded"),
    },
    "core/declared.py": {
        "not_passing": (2, "not a failure: it is not named among them"),
        "all_not_applicable": (1, "the reason a run judged nothing, said as such"),
        "nothing_judged": (1, "judged nothing: a pass or a fail is asked for"),
    },
    "core/diff.py": {
        "Difference.not_applicable": (1, "counted apart"),
        "_check": (8, "its own branch, favouring neither run"),
    },
    "core/gate.py": {
        "case_judged": (1, "judged: the check answered, and nothing went wrong"),
        "awaiting_unjudged": (1, "could be judged, so not among them"),
    },
    "core/naming.py": {
        "misnamed": (1, "asks for an error alone"),
    },
    "core/reconcile.py": {
        "unreconciled": (1, "asks for an error alone"),
    },
    "core/rejudged.py": {
        "rubric_comparison": (1, "a change of word like any other"),
        "_toward": (3, "toward neither"),
    },
    "core/reviewed.py": {
        "contradicted": (3, "neither agrees nor contradicts"),
        "reviewed_agreement": (3, "counted apart, outside the tallies"),
        "_mismatches": (5, "a criterion it does not apply to decides nothing"),
    },
    "core/run.py": {
        "RecordedToolCall.__post_init__": (1, NOT_A_VERDICT),
        "_verdict_to_dict": (1, "written with a null score"),
        "_checked_nothing": (1, "asks for the pass an older digline wrote for it"),
        "_tool_call_to_dict": (1, NOT_A_VERDICT),
    },
    "core/sampling.py": {
        "_agreement": (2, "not a vote"),
        "_judgement_counts": (3, "counted apart from the judgements"),
        "_causes": (1, "asks for an error alone"),
        "_errored_clause": (1, "asks for an error alone"),
        "_rendered": (1, "reached by the samples it applied to"),
        "_none_applied": (2, "is what it decides"),
        "combine_samples": (5, "left out of the mean, and its place recorded"),
        "said_each_sample": (1, "asks for a fail alone"),
        "_folded_reason": (1, "reached by the samples it applied to"),
        "_said": (2, "reached by the samples it applied to"),
        "fold_judgements": (4, "chosen only where no judgement scored or errored"),
        "counted": (3, "no k of n over a check that did not apply"),
    },
    "core/stability.py": {
        "reviewed_stability": (2, "no verdict to have moved"),
        "_judgements": (3, "no judgement either way"),
    },
    "core/suggest.py": {
        "measured": (1, "proposes from scores alone"),
    },
    "core/types.py": {
        "Score.__post_init__": (1, "a score may be absent"),
        "Verdict.__post_init__": (8, "no score and no samples, and a reason"),
        "Verdict.passed": (1, "did not pass"),
    },
    "core/uncertain.py": {
        "uncertain_cases": (2, "no score, so nothing near its bar"),
    },
    "host/assistant.py": {
        "refused_by": (1, "refuses nothing"),
    },
    "host/proxy.py": {
        "_Handler._forward": (2, NOT_A_VERDICT),
    },
    "host/where.py": {
        "_failed": (1, "not a failure"),
    },
    "report/diff.py": {
        "_detail_text": (8, "its own sentence, with the other side's score"),
    },
    "report/explain.py": {
        "_errored": (1, "asks for an error alone"),
        "_check_fact": (2, "stopped_applying and started_applying"),
        "_checks_alone": (4, "named, under its own kind"),
        "judge_words": (2, "said the same in every sample, so not quoted"),
    },
    "report/judged.py": {
        "_calibration": (2, "said: the check does not apply to that case"),
    },
    "report/log.py": {
        "_spread": (3, "no score, so no range, and that is said"),
    },
    "report/pages.py": {
        "_score": (1, "a dash"),
        "runs_page": (1, "no figure to set a delta against"),
        "_runs_table": (1, "a dash"),
    },
    "report/render.py": {
        "run_tally": (1, "counted apart, among the checks"),
        "errored_verdicts": (2, "asks for an error alone"),
        "_unpaired_state": (1, "said by its word"),
        "_flipped": (2, "asks for a pass that became a fail"),
        "_failed_before": (1, "asks whether the reference failed"),
        "_unapplied": (1, "is what it asks"),
        "unscored_text": (1, "said as not applicable, not as could not run"),
        "reviewed_section": (5, "neither agrees nor contradicts, and the cell says it"),
        "rubric_lines": (2, "toward neither, and the line says why"),
        "calibration_section": (1, "said in the cell"),
        "_samples_passed": (2, "passed in no sample"),
        "unfailed_lines": (1, "a case of nothing else passed nothing"),
        "_canary_side": (1, "said by its word"),
        "_detail_text": (8, "its own sentences, before any score is read"),
        "_unapplied_text": (5, "the table of ADR 0092 §7, in words"),
        "_summarized": (1, "listed by its outcome"),
        "_reason": (1, "its reason is shown as any other"),
        "_worse_after": (1, "neither passes nor fails now"),
        "_errored_now": (1, "asks for an error alone"),
        "_aggregates": (2, "said in the cell"),
        "_run_verdict_row": (2, "said in the cell, with its reason"),
        "_run_section": (3, "a section of its own"),
        "_pointed_down": (2, "pointed nowhere"),
        "common_text": (2, "reached by two figures alone"),
    },
    "report/shape.py": {
        "_raw": (1, "reached by a score alone"),
        "shape": (2, "no score to place"),
    },
    "run/driver.py": {
        "_earlier_legs_unseen": (1, "answered: the judge was called"),
        "_run_case": (1, "asks for an error alone"),
        "_calibrate": (1, "asks for an error alone"),
        "_review": (1, "asks for an error alone"),
    },
    "store/file_store.py": {
        "FileResultStore._read_journal": (1, "kept on a resume, as any answer"),
    },
    "store/promotion.py": {
        "refusals_for": (2, "does not refuse: a run of nothing else does"),
    },
    "targets/http.py": {
        "reported_tool_calls": (1, NOT_A_VERDICT),
    },
    "pytest_digline/plugin.py": {
        "Check.setup": (1, "skipped, with its reason"),
        "_errored": (1, "asks for an error alone"),
    },
}


def _reads(node: ast.AST) -> bool:
    if isinstance(node, ast.Attribute):
        return node.attr == "passed"
    if not isinstance(node, ast.Compare):
        return False
    sides = [node.left, *node.comparators]
    if any(isinstance(side, ast.Attribute) and side.attr == "status" for side in sides):
        return True
    for side in sides:
        held = side.elts if isinstance(side, ast.Tuple | ast.Set | ast.List) else [side]
        if any(isinstance(one, ast.Constant) and one.value in WORDS for one in held):
            return True
        if any(isinstance(one, ast.Attribute) and one.attr == "status" for one in held):
            return True
    score = (
        node.left.attr
        if isinstance(node.left, ast.Attribute)
        else node.left.id
        if isinstance(node.left, ast.Name)
        else ""
    )
    against = node.comparators[0]
    return (
        score == "score" and isinstance(against, ast.Constant) and against.value is None
    )


def found(source: str) -> Counter[str]:
    """How many reads each function of `source` holds, by its dotted name."""
    counts: Counter[str] = Counter()

    def walk(node: ast.AST, inside: str) -> None:
        for child in ast.iter_child_nodes(node):
            where = inside
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                where = f"{inside}.{child.name}" if inside else child.name
            if _reads(child):
                counts[where] += 1
            walk(child, where)

    walk(ast.parse(source), "")
    return counts


def test_every_read_of_an_outcome_has_its_answer() -> None:
    places = {
        (str(path.relative_to(base)), where): count
        for base in SOURCES
        for path in sorted(base.rglob("*.py"))
        for where, count in found(path.read_text(encoding="utf-8")).items()
    }
    answered = {
        (file, where): count
        for file, functions in ANSWERS.items()
        for where, (count, _) in functions.items()
    }
    assert places == answered, (
        "a place that reads a verdict's outcome was added, moved or taken away. "
        "Say in ANSWERS what it does where the check does not apply"
    )


def test_the_reader_finds_each_shape_it_claims() -> None:
    """The positive control: a search that found nothing would agree with an
    empty table."""
    source = (
        "def one(v):\n    return v.status == 'pass'\n"
        "def two(v):\n    return v.status in ('pass', 'fail')\n"
        "def three(a, b):\n    return 'error' in (a.status, b.status)\n"
        "def four(v):\n    return v.passed\n"
        "def five(v):\n    return v.score.score is None\n"
        "def six(status):\n    return status != 'error'\n"
        "class C:\n    def seven(self, score):\n        return score is not None\n"
        "def none(v):\n    return v.name == 'x' and v.score.name is None\n"
    )
    assert found(source) == {
        **dict.fromkeys(("one", "two", "three", "four", "five", "six"), 1),
        "C.seven": 1,
    }
