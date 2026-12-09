"""A tolerance declared `0` and one never declared are told apart. (#1062,
ADR 0080 §2)

`None` is *declared none*: the default of every per-case check that has one,
omitted by the writer. Every reading takes it as `0` but `uncertain`, which
`tests/test_uncertain.py` holds. Here: the writer, the reader, the wire and the
hash.
"""

from __future__ import annotations

import json
from typing import Any, cast

from digline.core import Contains, Disclosure, Score, Verdict
from digline.core.run import config_hash, run_from_dict, run_to_dict
from digline.run import Case, Response, Suite, execute
from digline.wire.run import (
    _verdict_document,  # pyright: ignore[reportPrivateUsage]
)


def written(*assertions: Contains) -> list[dict[str, Any]]:
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=list(assertions),
        cases=[Case(id="one")],
    )
    run = execute(
        suite, lambda case: Response(output="ok"), created_at="2026-12-09T00:00:00Z"
    )
    results = cast(list[dict[str, Any]], run_to_dict(run)["results"])
    return cast(list[dict[str, Any]], results[0]["verdicts"])


def test_none_declared_is_not_written_and_a_0_declared_is() -> None:
    none, zero, some = written(
        Contains(needle="ok"),
        Contains(needle="ok", name="zero", tolerance=0.0),
        Contains(needle="ok", name="some", tolerance=0.05),
    )
    assert "tolerance" not in none
    assert zero["tolerance"] == 0
    assert some["tolerance"] == 0.05
    assert Contains(needle="ok").tolerance is None


def test_the_reader_keeps_the_difference() -> None:
    suite = Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[
            Contains(needle="ok"),
            Contains(needle="ok", name="zero", tolerance=0.0),
        ],
        cases=[Case(id="one")],
    )
    run = execute(
        suite, lambda case: Response(output="ok"), created_at="2026-12-09T00:00:00Z"
    )
    read = run_from_dict(json.loads(json.dumps(run_to_dict(run))))
    assert [v.tolerance for v in read.results[0].verdicts] == [None, 0.0]


def test_the_wire_writes_0_for_none_and_keeps_the_type_number() -> None:
    """A `null` would be a change of type in `_VERDICT`, and a bump of its
    own: the wire says `0`, which is what every reading but one makes of it."""
    verdict = Verdict(
        score=Score(name="contains", score=1.0),
        threshold=1.0,
        status="pass",
        reason="found",
        assertion_id="a1",
    )
    assert verdict.tolerance is None
    assert _verdict_document(verdict, Disclosure())["tolerance"] == 0.0


def test_the_hash_reads_none_as_0_so_no_suite_moves() -> None:
    """No suite's hash moves with the default: before #1062 it was `0.0`."""
    assert config_hash([Contains(needle="ok")]) == config_hash(
        [Contains(needle="ok", tolerance=0.0)]
    )
