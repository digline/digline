"""`where`'s sentence about the cases that moved is composed from the `Where`
value's own fields, and from nothing else.

digline-mcp's `where` names the cases by their tokens under `--names project`
by replacing `added` and `removed` before `where_json` composes the answer
(the delta-pass over 1.5.0, F1). That holds only while `next.say` reads the
cases from those two fields: a sentence that read them from anywhere else
would carry the ids past the replacement. So the sentence is held here to
whatever the fields hold.
"""

from __future__ import annotations

from typing import cast

from digline.wire.where import Where, where_json

TOKENS = ("tok-added-aaaaaaaaaaaaaa", "tok-removed-bbbbbbbbbbbb")


def test_the_cases_in_next_say_are_the_ones_the_fields_hold() -> None:
    found = Where(
        "cases_changed",
        "acme",
        count=2,
        suite="caps",
        run_key="k",
        exit_code=0,
        added=(TOKENS[0],),
        removed=(TOKENS[1],),
    )
    document = where_json(found, suite_arg="suite.py", root=[])
    assert document["cases_added"] == [TOKENS[0]]
    assert document["cases_removed"] == [TOKENS[1]]
    nxt = document["next"]
    assert isinstance(nxt, dict)
    say = cast(dict[str, object], nxt)["say"]
    assert isinstance(say, str)
    assert TOKENS[0] in say and TOKENS[1] in say
