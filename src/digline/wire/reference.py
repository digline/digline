"""What `digline reference` found, for a program and for the terminal.

The question is whether the reference in force still stands for the suite in
force, asked of the reference's document alone: no run is read and no target
is called. The conditions and their sentences are the store's
(`reference_conditions`); here they are held beside what was not asked and
what does not apply, and rendered, as `where` is (ADR 0011 §6). (ADR 0086)

**The answer is partial by construction, and says so.** Three conditions
cannot be asked of a document on any reference, so `not_asked` is never
empty, and the key at the top is `every_asked_holds` rather than `holds`: it
says that every condition asked held, and never that the reference stands.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from digline.core.run import Run, key_of
from digline.store.promotion import ConditionAsked
from digline.wire.contract import OUTPUT_VERSION
from digline.wire.text import neutralised

__all__ = [
    "NOT_APPLICABLE",
    "ReferenceCheck",
    "Unasked",
    "reference_check",
    "reference_check_json",
    "reference_check_lines",
]


@dataclass(frozen=True, slots=True)
class Unasked:
    """A condition not asked, or not applicable, and why."""

    condition: str
    why: str


#: Asked of no document, whatever the reference: what only the cases' text, a
#: run or the target could answer. In the order the terminal says them.
_NEVER_ASKED: tuple[Unasked, ...] = (
    Unasked(
        "cases_text",
        "a run document carries case ids, never their text, and config_hash "
        "never covers cases",
    ),
    Unasked(
        "target_answers",
        "only a run asks the target. digline run, then digline compare",
    ),
    Unasked(
        "target_config",
        "the reference records it, and nothing here reads the target's again",
    ),
)

#: The conditions that are a relation between a run and the reference, or a
#: run and the runs beside it: without a run, there is nothing to ask them of.
NOT_APPLICABLE: tuple[Unasked, ...] = (
    Unasked("moved_reference", "a relation between a run and the reference"),
    Unasked("pin_accepted", "a relation between a run and the reference"),
    Unasked(
        "contradiction_stability",
        "a relation between a run and the runs beside it",
    ),
)

_PROJECTED_CASES = Unasked(
    "cases", "the reference's case ids are tokens, resolved only where the store is"
)
_PROJECTED_PINS = Unasked("pins", "a projection carries no digest of a file")
_REDACTED_PINS = Unasked("pins", "a redacted reference carries no digest of a file")

#: How the terminal names each condition, after its word.
_SAID: dict[str, str] = {
    "config_hash": "config_hash",
    "cases": "cases",
    "pins": "pins",
    "document": "the conditions a promotion asks of a document today",
    "cases_text": "the cases' text",
    "target_answers": "whether the target answers as it did",
    "target_config": "the target's configuration",
}

#: The order the four conditions are said in, asked or not.
_ORDER = ("config_hash", "cases", "pins", "document")


@dataclass(frozen=True, slots=True)
class ReferenceCheck:
    """The reference in force, held against the suite in force from its
    document alone.

    - `reference` is its key; `projected` whether it is a projection.
    - `asked` is every condition asked, in order, with whether it held and its
      sentence; the conditions of a document a promotion asks give one entry
      per refusal.
    - `not_asked` is never empty; `not_applicable` is the conditions that are
      a relation with a run.
    """

    tenant: str
    suite: str
    reference: str
    projected: bool
    asked: tuple[ConditionAsked, ...]
    not_asked: tuple[Unasked, ...]
    not_applicable: tuple[Unasked, ...] = NOT_APPLICABLE

    @property
    def every_asked_holds(self) -> bool:
        """Every condition asked held. Never that the reference stands: the
        conditions in `not_asked` were not asked."""
        return all(item.holds for item in self.asked)


def reference_check(reference: Run, asked: Sequence[ConditionAsked]) -> ReferenceCheck:
    """The check, from the reference and the conditions asked of it: what was
    not asked follows from what kind of document it is. A projection's cases
    and pins are not asked; a redacted reference's pins are not either."""
    unasked: list[Unasked] = []
    if reference.projected:
        unasked += [_PROJECTED_CASES, _PROJECTED_PINS]
    elif reference.redacted:
        unasked.append(_REDACTED_PINS)
    unasked += _NEVER_ASKED
    return ReferenceCheck(
        tenant=reference.tenant,
        suite=reference.suite,
        reference=key_of(reference.created_at, reference.config_hash),
        projected=reference.projected,
        asked=tuple(asked),
        not_asked=tuple(unasked),
    )


def reference_check_json(check: ReferenceCheck) -> dict[str, object]:
    """The check for a program. Neutralised whole, as every document of this
    package is."""
    return neutralised(
        {
            "output_version": OUTPUT_VERSION,
            "tenant": check.tenant,
            "suite": check.suite,
            "reference": check.reference,
            "projected": check.projected,
            "every_asked_holds": check.every_asked_holds,
            "asked": [
                {
                    "condition": item.condition,
                    "holds": item.holds,
                    "message": item.message,
                }
                for item in check.asked
            ],
            "not_asked": [
                {"condition": item.condition, "why": item.why}
                for item in check.not_asked
            ],
            "not_applicable": [
                {"condition": item.condition, "why": item.why}
                for item in check.not_applicable
            ],
        }
    )


def reference_check_lines(check: ReferenceCheck) -> list[str]:
    """The terminal's lines, in English: one per condition, each beginning
    with `holds`, `does not hold`, `not asked` or `not applicable`, then how
    much was asked. (ADR 0086 §2)"""
    lines = [
        f"tenant {check.tenant!r} · {check.suite}: reference {check.reference}, "
        "read from its document alone: no run was read"
    ]
    unasked = {item.condition: item for item in check.not_asked}
    for condition in _ORDER:
        if condition in unasked:
            lines.append(f"not asked · {_SAID[condition]}: {unasked[condition].why}")
            continue
        for item in check.asked:
            if item.condition == condition:
                word = "holds" if item.holds else "does not hold"
                lines.append(f"{word} · {_SAID[condition]}: {item.message}")
    lines.extend(
        f"not asked · {_SAID[item.condition]}: {item.why}"
        for item in check.not_asked
        if item.condition not in _ORDER
    )
    lines.append(
        "not applicable · a moved reference, a pin accepted against it, a "
        "contradiction's stability: each is a relation between a run and the "
        "reference"
    )
    asked = len({item.condition for item in check.asked})
    lines.append(
        f"asked {asked} of {asked + len(check.not_asked)}: what was not asked is "
        'listed above, and "holds" is said of none of it'
    )
    return lines
