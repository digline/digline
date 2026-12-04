"""`promote --check --json` writes a hostile name escaped, as every other
document of `digline.wire` does. (The delta-pass over 1.5.0, F2)

Before, `promotion_check_json` was the one builder that did not call
`neutralised()`, and the only belt left was `emit()`'s, over the serialised
text. A case id holding U+202E (a right-to-left override) came back raw out of
a JSON parser, and one holding U+E0041 (a tag character) made output that a
JSON parser refuses. Here both, in a case id, a check name and an exclusion,
go through the builder and `emit()`'s serialisation, and the document parses
with neither character left in any value.
"""

from __future__ import annotations

import json
from typing import cast

import pytest

from digline.core.declared import NotPassing
from digline.wire.promotion import PromotionCheck, promotion_check_json

HOSTILE = ("case\u202eevil", "case\U000e0041tag")


def check(case: str) -> PromotionCheck:
    return PromotionCheck(
        tenant="acme",
        suite="support",
        run="k",
        replacing="none",
        config_hash="c",
        run_config_hash="c",
        excluding=(case,),
        accepting_pins=(),
        accepting_contradictions=(),
        cases=2,
        checks=1,
        refusal=None,
        failing=NotPassing(cases=((case, (f"check-{case}",)),), run_level=()),
    )


def strings(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        items = cast(dict[str, object], value)
        return [s for v in items.values() for s in strings(v)]
    if isinstance(value, list):
        return [s for v in cast(list[object], value) for s in strings(v)]
    return []


@pytest.mark.parametrize("case", HOSTILE, ids=["U+202E", "U+E0041"])
def test_a_hostile_name_parses_and_comes_back_escaped(case: str) -> None:
    text = json.dumps(
        promotion_check_json(check(case)), sort_keys=True, ensure_ascii=False
    )
    document = json.loads(text)
    found = strings(document)
    assert found, "the walk found no string: it would pass on nothing"
    for value in found:
        assert "\u202e" not in value and "\U000e0041" not in value
    assert document["failing"]["cases"][0]["case_id"] != case
