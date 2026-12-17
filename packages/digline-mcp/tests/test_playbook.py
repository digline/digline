"""The descriptions carry AGENTS.md, and this is what keeps them in step.

A tool description reaches the model deciding whether to call the tool, which
makes it the one place the operating rules reach an agent that never read them.
The sibling of `tests/test_agents.py`, which does this for the shipped skill:
between them, a rule reworded in one place cannot stay stale in the other two.
(ADR 0011 §9, §13)
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from digline_mcp.descriptions import DESCRIPTIONS

AGENTS = Path(__file__).resolve().parents[3] / "AGENTS.md"


def flat(text: str) -> str:
    """Whitespace collapsed to single spaces, lowercased.

    Both sides need it: `AGENTS.md` is hard-wrapped at 76 columns, so a phrase
    long enough to be specific is a phrase that spans a newline, and a literal
    `in` would fail on the wrap rather than on the meaning.
    """
    return re.sub(r"\s+", " ", text).lower()


#: The rule each tool's description has to carry, as a phrase that appears in
#: `AGENTS.md` itself. Not the whole sentence — a description rewords for its
#: own context — but a phrase specific enough that it cannot survive the rule
#: being rewritten.
CARRIES: dict[str, tuple[str, ...]] = {
    "list_runs": (
        "never from the first one that goes green",
        "Do not run it on your own initiative",
    ),
    "get_run": (
        "Do not retry it",
        "flipping together",
        "Do not run the suite to make the note go away",
    ),
    "compare": (
        "stop and report why: a check got worse, a canary moved, or the judge "
        "contradicted a person",
        "the measure is not reliable, not that the system got worse",
        "arguing with the instrument",
        "measures your patience rather than the system",
        "Do not run the suite to make the note go away",
        "not that something regressed",
    ),
    "diff": ("Do not run the suite to make the note go away",),
    "explain": ("Do not run the suite to make the note go away",),
    "run": (
        "say the figure out loud in your recommendation",
        "Decide the number of re-runs before running them",
        # #504: a note `run` returns is silenced by moving its gate, and this
        # is the sentence against it, verbatim from AGENTS.md rule 6.
        "Do not move a tolerance, declare a KIND unchecked, or drop a case to "
        "make a note go away.",
    ),
    # The first verbs. (ADR 0011 §1, as noted 2026-11-06)
    "where": ("the command for the next step is a proposal",),
    "record_status": ("the command for the next step is a proposal",),
    "record_listing": (
        "A yes or a no about an answer is a person's too.",
        "never give one on your own initiative",
    ),
    "suggest": (
        "what an assistant costs is said before its call, and a tool has no before",
    ),
}


#: The tools of the first verbs, whose descriptions name the command a person
#: types for the same reading. (ADR 0011 §1, as noted 2026-11-06)
FIRST_VERBS = ("where", "record_status", "record_listing", "record_compare", "suggest")


@pytest.mark.parametrize("tool", FIRST_VERBS)
def test_each_description_names_the_command_a_person_types(tool: str) -> None:
    """What an agent does through one of these tools can be done again by
    hand: its description names the command line that does it."""
    assert "Equivalent on the command line:" in DESCRIPTIONS[tool], tool


def test_agents_md_is_where_this_thinks_it_is() -> None:
    """A guard on the guard: a moved file would make every check below pass over
    an empty string."""
    assert AGENTS.is_file(), AGENTS
    assert "## 1. The prime rule" in AGENTS.read_text(encoding="utf-8")


@pytest.mark.parametrize("tool", sorted(CARRIES))
def test_each_description_carries_its_rule(tool: str) -> None:
    text = flat(DESCRIPTIONS[tool])
    for phrase in CARRIES[tool]:
        assert flat(phrase) in text, (
            f"the {tool!r} description no longer carries {phrase!r}. It is the "
            "rule that governs this tool's misuse, and a description is the "
            "only place an agent that never read AGENTS.md will meet it."
        )


@pytest.mark.parametrize("tool", sorted(CARRIES))
def test_the_rule_is_still_in_agents_md(tool: str) -> None:
    """The other direction, and the half that catches drift.

    If a rule is reworded in `AGENTS.md` and not here, the description is
    quoting a rule the project no longer states — which is worse than not
    quoting one, because it reads as current.
    """
    agents = flat(AGENTS.read_text(encoding="utf-8"))
    for phrase in CARRIES[tool]:
        assert flat(phrase) in agents, (
            f"AGENTS.md no longer says {phrase!r}, which the {tool!r} tool "
            "description quotes. Update both, or the tool teaches a rule the "
            "project has stopped making."
        )


def test_every_tool_has_a_description() -> None:
    assert set(DESCRIPTIONS) == {
        "list_runs",
        "get_run",
        "get_baseline",
        "log",
        "compare",
        "diff",
        "explain",
        "run",
        "where",
        "record_status",
        "record_listing",
        "record_compare",
        "suggest",
    }
    for name, text in DESCRIPTIONS.items():
        assert len(text) > 200, f"{name} has no room for a rule in it"


def test_no_description_tells_an_agent_it_may_promote() -> None:
    """`promote` appears on this surface in exactly one register: as something a
    person runs."""
    for name, text in DESCRIPTIONS.items():
        lowered = text.lower()
        if "promote" in lowered:
            assert "the human runs" in lowered or "recommend" in lowered, name


def test_no_description_tells_an_agent_it_may_migrate() -> None:
    """`migrate` appears on this surface as something a person runs, since a
    step first wrote content (schema 17). The grant it replaced read *you may*,
    and that is the word checked for. (ADR 0032 §4a, amended 2026-09-26)"""
    for name, text in DESCRIPTIONS.items():
        lowered = flat(text)
        if "digline migrate" in lowered:
            assert "you may" not in lowered, name
            assert "do not run it on your own initiative" in lowered, name
