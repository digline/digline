"""Where a project is, for a program and for the two front ends that lay it
out: the states `digline.host.where` reads, the value it returns, the command
for each state's next step and the pages that say more. (ADR 0011 §6)

The value is built in the host, which reads the store; here it is only held
and rendered. `where_command` is the next step as a person types it, shown and
never run, and `where_json` the same reading for a program: `digline where
--json` prints it, and the MCP server returns it. The view lays the same value
out as a page.
"""

from __future__ import annotations

import shlex
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from digline.core.asked import Unpairable
from digline.core.gate import CauseOfOne
from digline.core.run import SCHEMA_VERSION
from digline.report.render import exit_said, source_said, unpaired_said
from digline.report.text import Locale, phrase
from digline.wire.contract import OUTPUT_VERSION
from digline.wire.recordings import Shape, shape_json
from digline.wire.series import Series, series_json
from digline.wire.text import neutralised

__all__ = [
    "DOCS_SITE",
    "NO_SUITE_ARG",
    "STATES",
    "WHERE_DOCS",
    "State",
    "SuiteState",
    "Where",
    "docs_url",
    "where_cases",
    "where_command",
    "where_json",
    "where_reference",
    "where_roots_json",
    "where_said",
    "where_suites",
    "where_values",
]

State = Literal[
    "nothing_recorded",
    "suites_ran",
    "reference_only",
    "recording_off",
    "unassigned",
    "no_suite_yet",
    "to_import",
    "never_run",
    "cases_changed",
    "judge_disagrees",
    "green_without_red",
    "new_setup",
    "no_reference",
    "worse_than_reference",
    "nothing_to_do",
    "last_run_red",
]

#: Every state, in the order `where` asks them.
STATES: tuple[State, ...] = (
    "nothing_recorded",
    "suites_ran",
    "reference_only",
    "recording_off",
    "unassigned",
    "no_suite_yet",
    "to_import",
    "never_run",
    "cases_changed",
    "judge_disagrees",
    "green_without_red",
    "new_setup",
    "no_reference",
    "worse_than_reference",
    "nothing_to_do",
    "last_run_red",
)


@dataclass(frozen=True, slots=True)
class SuiteState:
    """A suite the tenant's runs are filed under, read without its file: in
    `suites_ran`, where no suite was given and nothing was recorded. Its name,
    how many runs it has, the newest one's key and exit code, whether a
    reference stands, and, where one does, the newest run compared with it.
    Read with no declaration behind it, as a run document with no suite is
    read (`run_exit_code`'s `declared=None`). (#1063)"""

    name: str
    runs: int
    run_key: str
    exit_code: int
    reference: bool
    compared_exit_code: int | None
    #: Why each of the two codes is 1, empty where it is not. (ADR 0012 §2,
    #: as amended 2026-12-17)
    causes: tuple[CauseOfOne, ...] = ()
    compared_causes: tuple[CauseOfOne, ...] = ()


@dataclass(frozen=True, slots=True)
class Where:
    """One state and the facts that put the project in it.

    `count` is the number the state's sentence names: recordings, calls,
    reviewed answers, disagreements, answers or cases, by state. `suite` is
    the suite the state is about, `None` where it is about the tenant.
    `shapes` are the output shapes of `no_suite_yet`, each with its count.
    `run_key` and `exit_code` are the newest run's, where the state reads it;
    `last_import` the newest `examined_through` a case of the suite holds.
    """

    state: State
    tenant: str
    count: int = 0
    suite: str | None = None
    shapes: tuple[tuple[Shape, int], ...] = ()
    run_key: str | None = None
    exit_code: int | None = None
    last_import: str | None = None
    #: Whether the suite declares a capture source: `--from _unassigned` is
    #: refused without one. `None` where no suite was given.
    capture: bool | None = None
    #: In `no_suite_yet` alone: the proposal `digline suggest` wrote for the
    #: suite and nobody adopted yet, relative to the store's root, or `None`
    #: where none is where `suggest` writes one. A path, never its text.
    proposal: str | None = None
    #: The suite's checks that no case is asked, by name, in the order the
    #: suite declares them (`digline.run.suite.idle_checks`): a fact beside
    #: whichever state holds, since a check that judges nothing gates nothing
    #: in any of them. Empty where every check has a case, or no suite was
    #: given.
    idle_checks: tuple[str, ...] = ()
    #: In `cases_changed` and `new_setup`: the cases the suite declares and
    #: the newest run lacks (`added`), and those the run holds and the suite
    #: no longer declares (`removed`), by id, sorted. A count said which way
    #: nothing moved; these say which cases, and in which direction.
    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    #: In `worse_than_reference` and `nothing_to_do`: the exit code of the
    #: newest run compared with the reference, as `digline compare` would
    #: return it, computed and written nowhere. `count` is then the checks
    #: worse in `worse_than_reference`. (A34)
    compared_exit_code: int | None = None
    #: In `suites_ran` alone: each suite with runs, by name. (#1063)
    suites: tuple[SuiteState, ...] = ()
    #: The series the newest run names, and what its finished runs spent,
    #: beside whichever state holds; `None` where there is no run, or it
    #: names no series. (ADR 0073 §3)
    series: Series | None = None
    #: In `never_run` alone: the suite's stored runs this version does not
    #: read, as `(schema, count)` by schema, where it reads none of them.
    #: The state is still `never_run`, since nothing here read a run, and
    #: the sentence says they are there and what reads them: *never run*
    #: over seventy runs at an older schema sent a person to run a suite
    #: that had run. Off the wire: `next.say` and `next.command` carry it.
    unread: tuple[tuple[int, int], ...] = ()
    #: Where the newest run is a replay, `digline rejudge`'s, which measured
    #: nothing: the run it replayed, and the newest run that did measure with
    #: its exit code, or `None` for each where there is none. The state is
    #: read from the replay, as `--run latest` reads it (ADR 0015 §8), and
    #: the sentence says beside it what the newest measurement exits: a green
    #: replay over a red measurement read as *nothing to do*. Off the wire.
    replayed_from: str | None = None
    #: The suite that run is of, where it is another's. (ADR 0083 §5)
    replayed_suite: str | None = None
    #: In `nothing_to_do` alone: why the newest run is not compared with the
    #: reference there is, and `compared_exit_code` is then `None`. Off the
    #: wire: `next.say` carries it. (ADR 0089 §4)
    unpaired: Unpairable | None = None
    #: The newest run that measured: its key, its exit code, and whether
    #: that code is `digline compare`'s against the reference (`True`) or
    #: the run's alone, where none stands.
    measured: tuple[str, int, bool] | None = None
    #: In `reference_only` alone: the committed reference's key, and the
    #: time it was promoted, `None` where the document records none. (#1175)
    reference: tuple[str, str | None] | None = None
    #: Why each code this holds is 1, empty where it is not: `exit_code`'s,
    #: `compared_exit_code`'s and that of the run in `measured`. Every
    #: sentence that prints one of the three says it beside the number.
    #: (ADR 0012 §2, as amended 2026-12-17)
    causes: tuple[CauseOfOne, ...] = ()
    compared_causes: tuple[CauseOfOne, ...] = ()
    measured_causes: tuple[CauseOfOne, ...] = ()


#: Where the documentation is read, on the site that publishes `docs/`.
DOCS_SITE = "https://digline.dev/product/"

#: The pages that say more about each state, by their path under `docs/`
#: and the anchor on the page; `tests/test_where_page.py` holds each to a
#: page that exists and an anchor it has.
WHERE_DOCS: dict[State, tuple[tuple[str, str], ...]] = {
    "nothing_recorded": (("record.md", ""),),
    "suites_ran": (("view.md", "where-you-are"),),
    "reference_only": (("guide.md", ""),),
    "recording_off": (("record.md", "switching-it-on"),),
    "unassigned": (("record.md", "from-recordings-to-cases-digline-record-import"),),
    "no_suite_yet": (("proposing-a-suite.md", ""), ("declarative.md", "capture")),
    "to_import": (("record.md", "from-recordings-to-cases-digline-record-import"),),
    "never_run": (("guide.md", ""),),
    "cases_changed": (("guide.md", "when-a-case-leaves-the-suite-after-the-run"),),
    "judge_disagrees": (("calibration.md", ""), ("explain.md", "")),
    "green_without_red": (("proposing-a-suite.md", ""),),
    "new_setup": (("record.md", "comparing-setups-digline-record-compare"),),
    "no_reference": (("guide.md", "6-promote-the-median-not-the-first-green-run"),),
    "worse_than_reference": (("guide.md", ""), ("explain.md", "")),
    "nothing_to_do": (("view.md", ""),),
    "last_run_red": (("explain.md", ""),),
}


#: What a command for a suite says where the server was started without one.
NO_SUITE_ARG = "<suite file>"


def where_command(
    found: Where, suite_arg: str | None, root: Sequence[str]
) -> list[str]:
    """The command for the state's next step, as a person types it, or none
    where the step is an edit: a suite written, a counterexample added. It is
    shown and never run: no button on this page launches a run or a gate.
    Without a suite it names the suite's file as the person's to fill in."""
    tenant = ["--tenant", found.tenant]
    suite = ["--suite", suite_arg or NO_SUITE_ARG]
    words: dict[State, list[str]] = {
        "nothing_recorded": ["record", "on", *tenant],
        "suites_ran": ["where", *tenant, *suite],
        "reference_only": ["reference", *suite],
        "recording_off": ["record", "on", *tenant],
        "unassigned": ["record", "import", *tenant, *suite, "--from", "_unassigned"],
        "to_import": ["record", "import", *tenant, *suite],
        "never_run": ["run", *suite],
        "cases_changed": ["run", *suite],
        "judge_disagrees": ["explain", *suite, "--run", "latest"],
        "new_setup": ["record", "compare", *tenant, *suite],
        "no_reference": ["list", *suite],
        "worse_than_reference": ["compare", *suite, "--run", "latest"],
        "last_run_red": ["explain", *suite, "--run", "latest"],
    }
    if found.unread:
        # An older schema is what `migrate` brings up; a newer one only a
        # newer digline reads, and installing it is not a digline command.
        if not any(version < SCHEMA_VERSION for version, _ in found.unread):
            return []
        return ["digline", "migrate", *suite, *root]
    if found.state not in words:
        return []
    return ["digline", *words[found.state], *root]


def where_values(found: Where, locale: Locale) -> dict[str, object]:
    """What a state's title and sentence are filled with, for every front end
    that lays one out: each exit code with why it is 1, so none prints the
    number alone. (ADR 0012 §2, as amended 2026-12-17)"""
    return {
        "count": found.count,
        "suite": found.suite or "",
        "tenant": found.tenant,
        "exit_code": exit_said(found.exit_code, found.causes, locale),
        "compared_exit_code": exit_said(
            found.compared_exit_code, found.compared_causes, locale
        ),
        "last_import": found.last_import or phrase(locale, "view.where.never"),
    }


def where_said(found: Where, *, suite_named: bool, locale: Locale) -> str:
    """The state's sentence: what holds, and the next step in words, the one
    `digline where` prints under the title. Every state has one, including
    those whose step is an edit and has no command. digline's own words, from
    counts and names; no recorded word. `suite_named` is whether a suite was
    given: without one, `nothing_recorded` speaks of the tenant."""
    values = where_values(found, locale)
    if found.unread:
        return _unread_said(found, locale)
    key = (
        "view.where.nothing_recorded.tenant"
        if found.state == "nothing_recorded" and not suite_named
        # A suite never imported has no import to read the recordings up
        # to, and the sentence said *up to no import yet*.
        else "view.where.nothing_to_do.never_imported"
        if found.state == "nothing_to_do" and found.last_import is None
        else f"view.where.{found.state}.say"
    )
    said = " ".join(
        [
            phrase(locale, key, **values),
            *where_reference(found, locale),
            *where_cases(found, locale),
            *where_suites(found, locale),
            *where_replay(found, locale),
            *where_unpaired(found, locale),
        ]
    )
    if found.state == "no_suite_yet" and found.proposal is not None:
        said += " " + phrase(
            locale, "view.where.no_suite_yet.proposal", proposal=found.proposal
        )
    return said


def _unread_said(found: Where, locale: Locale) -> str:
    """`never_run`'s sentence where the suite has runs this version does not
    read: how many, at which schema, and what reads them."""
    held = ", ".join(
        phrase(locale, "view.where.unread.held", count=count, version=version)
        for version, count in found.unread
    )
    said = [
        phrase(
            locale,
            "view.where.never_run.unread.say",
            suite=found.suite or "",
            count=sum(count for _, count in found.unread),
            held=held,
            schema=SCHEMA_VERSION,
        )
    ]
    if any(version < SCHEMA_VERSION for version, _ in found.unread):
        said.append(phrase(locale, "view.where.unread.older"))
    if any(version > SCHEMA_VERSION for version, _ in found.unread):
        said.append(phrase(locale, "view.where.unread.newer"))
    return " ".join(said)


def where_title(found: Where) -> str:
    """The text key of the state's title: `never_run` over runs this version
    does not read has its own, since *never run* is false of it, and
    `worse_than_reference` with no check worse, since *worse* is."""
    if found.unread:
        return "view.where.never_run.unread.title"
    if found.state == "worse_than_reference" and not found.count:
        return "view.where.worse_than_reference.none.title"
    return f"view.where.{found.state}.title"


def where_replay(found: Where, locale: Locale) -> list[str]:
    """Where the newest run is a replay: that it measured nothing, which run
    it replayed, and what the newest run that measured exits. Empty
    otherwise. `where_said` and the view's page both say it."""
    if found.replayed_from is None:
        return []
    source = source_said(found.replayed_from, found.replayed_suite, locale)
    if found.measured is None:
        return [phrase(locale, "view.where.replay.alone", source=source)]
    key, code, compared = found.measured
    return [
        phrase(
            locale,
            "view.where.replay.compared" if compared else "view.where.replay",
            source=source,
            measured=key,
            exit_code=exit_said(code, found.measured_causes, locale),
        )
    ]


def where_unpaired(found: Where, locale: Locale) -> list[str]:
    """Why the newest run is not compared with the reference, where there is
    one `compare` does not pair it with. Empty otherwise. `where_said` and the
    view's page both say it. (ADR 0089 §4)"""
    return [] if found.unpaired is None else [unpaired_said(found.unpaired, locale)]


def where_reference(found: Where, locale: Locale) -> list[str]:
    """In `reference_only`: the committed reference, by its key and, where
    the document records it, the time it was promoted. Empty in every other
    state. `where_said` and the view's page both say it. (#1175)"""
    if found.reference is None:
        return []
    key, promoted_at = found.reference
    if promoted_at is None:
        return [phrase(locale, "view.where.reference_only.undated", reference=key)]
    return [
        phrase(
            locale,
            "view.where.reference_only.reference",
            reference=key,
            promoted_at=promoted_at,
        )
    ]


def where_cases(found: Where, locale: Locale) -> list[str]:
    """Which cases moved, and which way, one sentence a direction, where the
    state is about the cases: a count alone left the reader to diff two lists
    by hand. Empty where none moved. `where_said` and the view's page both
    say these, so the two cannot drift."""
    said: list[str] = []
    if found.added:
        said.append(
            phrase(locale, "view.where.cases.added", cases=", ".join(found.added))
        )
    if found.removed:
        said.append(
            phrase(locale, "view.where.cases.removed", cases=", ".join(found.removed))
        )
    return said


def where_suites(found: Where, locale: Locale) -> list[str]:
    """Each suite with runs, one sentence a suite, in `suites_ran`: its runs,
    the newest one's exit code, and the newest run compared with the
    reference where one stands. Empty in every other state. `where_said` and
    the view's page both say these. (#1063)"""
    said: list[str] = []
    for item in found.suites:
        values = {
            "suite": item.name,
            "runs": item.runs,
            "exit_code": exit_said(item.exit_code, item.causes, locale),
            "compared_exit_code": exit_said(
                item.compared_exit_code, item.compared_causes, locale
            ),
        }
        key = (
            "view.where.suites_ran.compared"
            if item.compared_exit_code is not None
            else "view.where.suites_ran.unpaired"
            if item.reference
            else "view.where.suites_ran.unreferenced"
        )
        said.append(phrase(locale, key, **values))
    return said


def docs_url(page: str, anchor: str) -> str:
    """A page of `docs/` as the site publishes it, with its anchor."""
    slug = page.removesuffix(".md")
    return f"{DOCS_SITE}{slug}/" + (f"#{anchor}" if anchor else "")


def where_json(
    found: Where, *, suite_arg: str | None, root: Sequence[str]
) -> dict[str, object]:
    """Where the project is, for a program: the state, the counts that put it
    there, the next step's command where there is one, and the pages that say
    more. Counts, shapes, a run's key and an instant: no recorded word. No
    `exit_code` of its own: the reading is not a gate, and the newest run's
    is a field.

    `next.say` is the sentence `digline where` prints under the title, in
    English, so a program reads the next step where `next.command` is `null`
    because the step is an edit. (`where_said`)"""
    command = where_command(found, suite_arg, root)
    return neutralised(
        {
            "output_version": OUTPUT_VERSION,
            "tenant": found.tenant,
            "suite": found.suite,
            "state": found.state,
            "count": found.count,
            "shapes": [
                {**shape_json(shape), "recordings": count}
                for shape, count in found.shapes
            ],
            "run_key": found.run_key,
            "run_exit_code": found.exit_code,
            # Why it is 1, empty where it is not; and beside the compared
            # code below, the same. (ADR 0012 §2, as amended 2026-12-17)
            "run_exit_one_causes": list(found.causes),
            "last_import": found.last_import,
            "capture": found.capture,
            # Additive, and in the one state that reads it: a proposal written
            # and not adopted is a fact of `no_suite_yet`. (ADR 0063, ruled
            # 2026-11-09)
            **({"proposal": found.proposal} if found.state == "no_suite_yet" else {}),
            "idle_checks": list(found.idle_checks),
            # Additive: the newest run's series and what it spent, or null.
            # (ADR 0073 §3)
            "series": series_json(found.series),
            # Additive, and in the two states that read them: which cases the
            # newest run lacks and which it holds that the suite dropped.
            **(
                {
                    "cases_added": list(found.added),
                    "cases_removed": list(found.removed),
                }
                if found.state in ("cases_changed", "new_setup")
                else {}
            ),
            # Additive, and in the two states that compared the newest run
            # with the reference: the exit code `digline compare` would return.
            # (A34)
            **(
                {
                    "compared_exit_code": found.compared_exit_code,
                    "compared_exit_one_causes": list(found.compared_causes),
                }
                if found.state in ("worse_than_reference", "nothing_to_do")
                and found.compared_exit_code is not None
                else {}
            ),
            # Additive, and in `reference_only` alone: the committed reference
            # of a suite with no run in this store. (#1175)
            **(
                {
                    "reference": {
                        "key": found.reference[0],
                        "promoted_at": found.reference[1],
                    }
                }
                if found.state == "reference_only" and found.reference is not None
                else {}
            ),
            # Additive, and in `suites_ran` alone: each suite with runs. (#1063)
            **(
                {
                    "suites": [
                        {
                            "name": item.name,
                            "runs": item.runs,
                            "run_key": item.run_key,
                            "run_exit_code": item.exit_code,
                            "run_exit_one_causes": list(item.causes),
                            "reference": item.reference,
                            "compared_exit_code": item.compared_exit_code,
                            "compared_exit_one_causes": list(item.compared_causes),
                        }
                        for item in found.suites
                    ]
                }
                if found.state == "suites_ran"
                else {}
            ),
            "next": {
                "say": where_said(
                    found, suite_named=suite_arg is not None, locale="en"
                ),
                "command": shlex.join(command) if command else None,
                "docs": [
                    {"page": page, "anchor": anchor, "url": docs_url(page, anchor)}
                    for page, anchor in WHERE_DOCS[found.state]
                ],
            },
        }
    )


def where_roots_json(
    file: str, answers: Sequence[tuple[str, Mapping[str, object]]]
) -> dict[str, object]:
    """`where` once per root, where `digline.toml` declares several and no
    root was named: the file, as a path from where the command ran, and for
    each root, in the file's order, its path and the document `where --root`
    gives there. (ADR 0070 §2)"""
    return neutralised(
        {
            "output_version": OUTPUT_VERSION,
            "file": file,
            "roots": [
                {"path": path, "where": dict(answer)} for path, answer in answers
            ],
        }
    )
