"""`OneOf`: the output is exactly one of a list of texts.

The list is the check's own, `choices`, or the case's, `choices_from`, read
from `expect` as a list or a single text. On a structured output `field` is
the dotted path of the text to read, and a path the output does not hold is
an error, never a fail. (ADR 0069 §2, as amended 2026-12-06)
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from tests._tags import archived_source

from digline.core import (
    CHECK_TYPES,
    Contains,
    EvaluatorInputs,
    Message,
    OneOf,
    check_type,
)
from digline.core.assertions import EXPECT_DIGEST, expect_digest
from digline.core.refused import RefusedError
from digline.core.run import SCHEMA_VERSION, run_to_json
from digline.run import Case, Response, Suite, execute
from digline.run.suite import checks_asked

ROUTES = ("refund", "shipping", "other")


def test_an_answer_in_the_list_passes_and_one_outside_fails() -> None:
    check = OneOf(choices=ROUTES)
    passed = check(EvaluatorInputs(output="refund"))
    failed = check(EvaluatorInputs(output="refnd"))
    assert (passed.status, passed.reason) == (
        "pass",
        "'refund' is one of the 3 choices",
    )
    assert (failed.status, failed.reason) == (
        "fail",
        "'refnd' is none of the 3 choices",
    )


def test_equality_is_exact_unless_case_is_folded() -> None:
    """Exact: a label with a trailing word, a space or another case is not
    the label. Mutation: comparing with `in` on the joined list, or folding
    case by default, turns it red."""
    check = OneOf(choices=ROUTES)
    for near in ("Refund", "refund ", "refunds", "ref"):
        assert check(EvaluatorInputs(output=near)).status == "fail", near
    folded = OneOf(choices=ROUTES, case_sensitive=False)
    assert folded(EvaluatorInputs(output="Refund")).status == "pass"
    assert folded(EvaluatorInputs(output="Refund ")).status == "fail"


def test_a_field_of_a_structured_output_is_read_by_its_path() -> None:
    check = OneOf(choices=ROUTES, field="data.label")
    output = {"data": {"label": "shipping", "confidence": 0.9}}
    assert check(EvaluatorInputs(output=output)).status == "pass"
    assert check(EvaluatorInputs(output={"data": {"label": "x"}})).status == "fail"


@pytest.mark.parametrize(
    ("check", "output", "said"),
    [
        (
            OneOf(choices=ROUTES, field="data.label"),
            {"data": {}},
            "has no 'data.label'",
        ),
        (
            OneOf(choices=ROUTES, field="data.label"),
            {"data": "x"},
            "has no 'data.label'",
        ),
        (OneOf(choices=ROUTES, field="data.label"), {"data": {"label": 3}}, "is int"),
        (OneOf(choices=ROUTES, field="label"), "refund", "this output is text"),
        (OneOf(choices=ROUTES), {"label": "refund"}, "names no field"),
    ],
    ids=["absent", "not a mapping", "not text", "field on text", "no field"],
)
def test_what_cannot_be_read_is_an_error_never_a_fail(
    check: OneOf, output: object, said: str
) -> None:
    """As `Equals` on two kinds of output: the check could not read what it
    was asked to. Mutation: returning `_binary(False, …)` for an absent path
    turns it red."""
    verdict = check(EvaluatorInputs(output=output))  # type: ignore[arg-type]
    assert verdict.status == "error"
    assert said in verdict.reason


def test_a_conversation_is_not_accepted() -> None:
    verdict = OneOf(choices=ROUTES)(
        EvaluatorInputs(output=[Message(role="assistant", content="refund")])
    )
    assert verdict.status == "error"


@pytest.mark.parametrize(
    ("build", "said"),
    [
        (lambda: OneOf(), "neither choices and choices_from"),
        (lambda: OneOf(choices=ROUTES, choices_from="labels"), "both choices"),
        (lambda: OneOf(choices=()), "must not be empty"),
        (lambda: OneOf(choices=("a", "")), "entry 2 is empty text"),
        (lambda: OneOf(choices=("a", "a")), "entry 2 repeats"),
        (lambda: OneOf(choices=("a", "A"), case_sensitive=False), "case is folded"),
        (lambda: OneOf(choices="refund"), "not one text"),
        (lambda: OneOf(choices_from=""), "must not be empty"),
        (lambda: OneOf(choices=ROUTES, field=""), "no key in it may be empty"),
        (lambda: OneOf(choices=ROUTES, field="data..label"), "no key in it"),
    ],
)
def test_a_check_that_cannot_fail_or_says_nothing_is_refused(
    build: object, said: str
) -> None:
    """Fixed decision 3: no vacuously green check. One of none passes
    nothing, a repeated choice says nothing, and a text where a list goes
    would be read letter by letter."""
    with pytest.raises(RefusedError, match=said):
        build()  # type: ignore[operator]


def test_the_identity_is_the_list_however_it_was_written() -> None:
    """A tuple whether it came from Python or from a suite.toml's array, and
    the identity of what is checked: another list, field or folding is
    another check; a threshold is not."""
    assert OneOf(choices=list(ROUTES)).identity == OneOf(choices=ROUTES).identity
    assert OneOf(choices=list(ROUTES)).choices == ROUTES
    assert OneOf(choices=ROUTES).identity != OneOf(choices=ROUTES[:2]).identity
    assert OneOf(choices=ROUTES).identity != OneOf(choices=ROUTES, field="x").identity
    assert (
        OneOf(choices=ROUTES).identity
        != OneOf(choices=ROUTES, case_sensitive=False).identity
    )
    assert (
        OneOf(choices=ROUTES, threshold=0.5).identity == OneOf(choices=ROUTES).identity
    )


def test_its_kind_is_declared_and_its_type_recorded_since_26() -> None:
    """`one_of` is a word of `CheckType` since schema 26 (ADR 0080 §1). It
    was held out at 25, because a reader of 25 refuses a word it does not
    know and refused the whole run; at 26 an older reader refuses the run on
    its version first, which the old-reader test below holds. Mutation:
    taking `OneOf` out of `TYPE_OF_CLASS` turns it red."""
    assert OneOf.KIND == "deterministic"
    assert check_type(OneOf(choices=ROUTES)) == "one_of"
    assert "one_of" in CHECK_TYPES
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="route",
        assertions=[OneOf(choices=ROUTES)],
        cases=[Case(id="a")],
    )
    run = execute(
        suite, lambda case: Response(output="refund"), created_at="2026-12-09T00:00:00Z"
    )
    assert '"check_type": "one_of"' in run_to_json(run)


# ── The case's own list ──────────────────────────────────────────────────── #


def test_the_case_s_list_is_read_and_its_digest_recorded() -> None:
    check = OneOf(choices_from="labels")
    verdict = check(EvaluatorInputs(output="b", expect={"labels": ["a", "b"]}))
    assert verdict.status == "pass"
    assert verdict.score.metadata[EXPECT_DIGEST] == expect_digest(["a", "b"])


def test_a_single_text_in_expect_is_a_list_of_one() -> None:
    check = OneOf(choices_from="labels")
    assert check(EvaluatorInputs(output="a", expect={"labels": "a"})).status == "pass"
    verdict = check(EvaluatorInputs(output="b", expect={"labels": "a"}))
    assert verdict.reason == "'b' is none of the 1 choice"


def test_a_list_digests_in_a_canonical_order_and_a_text_as_before() -> None:
    """The same texts in another order are the same expectation, and a text
    digests as it did before lists existed, so no recorded digest moves.
    Mutation: dropping `sorted` turns it red."""
    assert expect_digest(["b", "a"]) == expect_digest(["a", "b"])
    assert expect_digest(["a", "b"]) != expect_digest(["a", "c"])
    assert expect_digest("Northwind") == "f99297d29d2aabe6"


def test_a_check_written_for_one_text_meets_a_list_as_an_error() -> None:
    """Never the list's first text: a pass on it would be a pass for a reason
    nobody wrote."""
    verdict = Contains(needle_from="must")(
        EvaluatorInputs(output="a b", expect={"must": ["a", "b"]})
    )
    assert verdict.status == "error"
    assert "a list of 2 texts" in verdict.reason


def test_a_case_without_the_key_is_not_asked() -> None:
    check = OneOf(choices_from="labels")
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="route",
        assertions=[check],
        cases=[
            Case(id="a", expect={"labels": ["refund", "other"]}),
            Case(id="b"),
        ],
    )
    assert [check.identity in checks_asked(suite, c) for c in suite.cases] == [
        True,
        False,
    ]
    run = execute(
        suite, lambda case: Response(output="refund"), created_at="2026-12-06T00:00:00Z"
    )
    statuses = {r.case_id: [v.status for v in r.verdicts] for r in run.results}
    assert statuses == {"a": ["pass"], "b": []}


@pytest.mark.parametrize(
    ("expect", "said"),
    [
        ({"labels": []}, "as an empty list"),
        ({"labels": ["a", ""]}, "entry 2 as empty text"),
        ({"labels": ["a", 3]}, "entry 2 as int"),
        ({"labels": ["a", "a"]}, "entry 2 repeating"),
    ],
)
def test_a_case_s_list_is_held_as_its_texts_are(
    expect: dict[str, object], said: str
) -> None:
    with pytest.raises(RefusedError, match=said):
        Case(id="a", expect=expect)  # type: ignore[arg-type]


@pytest.mark.parametrize("tag", ["v1.5.3", "v1.6.1"])
def test_an_old_reader_refuses_a_run_with_one_of_on_its_version(
    tag: str, tmp_path: Path
) -> None:
    """Turned at schema 26 (ADR 0080 §5). Until then `one_of` recorded no type,
    so that digline 1.5.3's reader, built from its tag, read a run with a
    `OneOf` in it: with the word recorded at 25, it refused the whole document,
    *check_type is not one of digline's words* (ADR 0069 §2, as amended
    2026-12-06). At 26 the run is refused **on its version**, by 1.5.3 and by
    1.6.1, before any word is read: the refusal names a newer schema, never a
    damaged check. Skipped where the tags are absent, as every reader built
    from a tag is."""
    archived_source(tag, tmp_path / "old")
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="route",
        assertions=[OneOf(choices=ROUTES)],
        cases=[Case(id="a")],
    )
    run = execute(
        suite, lambda case: Response(output="refund"), created_at="2026-12-06T00:00:00Z"
    )
    document = tmp_path / "run.json"
    document.write_text(run_to_json(run), encoding="utf-8")
    read = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-c",
            "import sys, digline.core as c; print(c.__file__); "
            "c.run_from_json(open(sys.argv[1], encoding='utf-8').read())",
            str(document),
        ],
        env={**os.environ, "PYTHONPATH": str(tmp_path / "old" / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    # Proof the old source is what ran, not this checkout's editable install.
    # `digline.__version__` cannot say it: it reads the installed
    # distribution, which names this tree's version, whatever source ran.
    assert read.stdout.startswith(str(tmp_path / "old")), read.stdout
    assert read.returncode != 0
    # Both releases wrote 25 (`RELEASED` in tests/test_example_caps.py).
    assert f"schema_version {SCHEMA_VERSION} is not supported (expected 25)" in (
        read.stderr
    ), read.stderr
    assert "check_type" not in read.stderr, read.stderr
