"""The four screens of `digline view`, as pure functions.

Each one takes values and returns a string. The server is transport: it reads
the store, calls one of these, and writes the bytes. No test here needs a
socket, and no screen can depend on being served.

The comparison screen does not render a comparison of its own — it calls
`render_html`, the same function `digline report` writes to a file, and adds
a navigation bar; before the first promotion it calls `render_run_html`, which
is what `digline report` writes then. If the page and the exported document ever
disagreed about a run, that would be a defect rather than a difference of
medium, so there is only one function that can be wrong.

The look is the report's, because the stylesheet is one: `SHEET`, which the
report carries inline and every page here links to at `SHEET_ADDRESS`, so the
server's policy can forbid every inline style (ADR 0061 §4.4, §7). Two
deliberate departures, both because a screen is not a document:

- **Wider.** The report is prose with narrow tables and lives at `52rem`; the
  run list is a grid with one column per aggregate and needs the room.
- **Readable dates.** The report keeps ISO, because it is committed and two
  renderings must diff line by line. Here the heading is `26 Aug 08:51` and the
  full key sits under it in monospace — the ISO instant is still there, in the
  one string that is also the address of the run.
"""

from __future__ import annotations

import re
import shlex
import urllib.parse
from collections.abc import Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass
from html import unescape
from typing import cast

from digline.core import (
    DISPOSITIONS,
    NO_BASELINE,
    CauseOfOne,
    CheckDifference,
    Declared,
    Difference,
    Exclusion,
    Run,
    Unpairable,
    Verdict,
    artifacts_sha,
    compare,
    split_grouped_name,
    unjudged_cases,
)
from digline.core import diff as core_diff
from digline.core.declared import not_passing
from digline.report import diff as diff_report
from digline.report.history import CaseEntry, CaseHistory
from digline.report.render import (
    escape,
    excluded_fact,
    exit_one_why,
    not_passing_said,
    render_html,
    render_run_html,
    replayed_run,
)
from digline.report.sheet import SHEET
from digline.report.text import LOCALES, MONTHS, Locale, phrase
from digline.report.views import MenuEntry, address

__all__ = [
    "SHEET_ADDRESS",
    "Against",
    "LaunchForm",
    "LaunchState",
    "command_of_the_suite",
    "launch_fields",
    "launch_page",
    "probe_page",
    "answer_address",
    "case_address",
    "case_page",
    "compare_page",
    "diff_page",
    "extension_page",
    "fmt3",
    "human_time",
    "linked",
    "locale_of",
    "nav",
    "phrase",
    "proposal_address",
    "recorder_address",
    "recordings_address",
    "run_page",
    "runs_page",
    "screen",
    "setups_address",
    "suspend_page",
    "suspension_snippet",
    "with_case_links",
    "with_menu",
    "with_screens",
]

#: Where the server serves `SHEET`, and what every page here links to.
SHEET_ADDRESS = "/static/digline.css"

_LINK = f'<link rel="stylesheet" href="{SHEET_ADDRESS}">\n'
_INLINE = f"<style>\n{SHEET}</style>\n"


def linked(document: str) -> str:
    """A document written to carry the sheet inline, linking to it instead.

    The report is a file opened from disk, so it carries the sheet; the same
    document served by `digline view` links to it, because the server's policy
    admits styles from its own origin and none inline. The document is
    otherwise byte for byte the report's.
    """
    if document.count(_INLINE) != 1:
        raise ValueError("this document does not carry the sheet inline once")
    return document.replace(_INLINE, _LINK, 1)


def with_menu(document: str, entries: Sequence[MenuEntry], *, here: str = "") -> str:
    """A page's navigation bar, with the views other packages added.

    Each entry is its name, linking to its address, with the package that
    declared it beside it, so a reader can tell digline's screens from a
    package's (ADR 0061 §1, §5). They go after digline's own links and before
    the language switch. `here` marks the view being shown.
    """
    if not entries:
        return document
    spacer = '<span class="spacer"></span>'
    if document.count(spacer) != 1:
        raise ValueError("this document has no navigation bar to add a view to")
    links = "".join(
        f'<a class="ext{" here" if entry.name == here else ""}" '
        f'href="{escape(address(entry.name))}">{escape(entry.name)}'
        f"<small>{escape(entry.package)}</small></a>"
        for entry in entries
    )
    return document.replace(spacer, links + spacer, 1)


def _segment(name: str) -> str:
    """One path segment, every character that is not one quoted."""
    return urllib.parse.quote(name, safe="")


#: The port `digline view` binds where `--port` is not given.
VIEW_PORT = 7373


def case_address(case_id: str) -> str:
    """Where one case's history is shown, run by run."""
    return f"/case/{_segment(case_id)}"


#: A case's id as the documents mark it, `<code class="case">`, which the
#: report writes so that a page can find it without guessing which cell is
#: which. The id inside is escaped markup.
_CASE_CODE = re.compile(r'<code class="case">([^<]+)</code>')


def with_case_links(document: str, locale: Locale) -> str:
    """Each case's id, linked to its history. Only on a served page: a report
    opened from disk has no server to answer the address, so the document
    `digline report` writes carries the class and no link, and the byte test
    removes the links as it removes the bar."""

    def linked_case(found: re.Match[str]) -> str:
        case_id = unescape(found.group(1))
        href = f"{case_address(case_id)}?locale={locale}"
        return f'<a href="{escape(href)}">{found.group(0)}</a>'

    return _CASE_CODE.sub(linked_case, document)


def recordings_address(tenant: str, suite: str) -> str:
    """Where a suite's recordings are listed, as the import lists them."""
    return f"/recordings/{_segment(tenant)}/{_segment(suite)}/"


def answer_address(tenant: str, suite: str, answer: str) -> str:
    """Where one recorded answer is shown whole."""
    return recordings_address(tenant, suite) + _segment(answer)


def setups_address(tenant: str, suite: str) -> str:
    """Where a suite's answers are shown by case and by setup."""
    return f"/setups/{_segment(tenant)}/{_segment(suite)}/"


def recorder_address(tenant: str) -> str:
    """Where a tenant's recorder is shown."""
    return f"/recorder/{_segment(tenant)}/"


def proposal_address(tenant: str, suite: str) -> str:
    """Where the proposal `digline suggest` wrote for a suite is shown, read
    only. (ADR 0063, the read-only view ruled 2026-11-09)"""
    return f"/proposal/{_segment(tenant)}/{_segment(suite)}/"


def review_address(tenant: str, suite: str, answer: str = "") -> str:
    """Where a suite's recorded answers are reviewed one at a time: the first
    not yet reviewed, or `answer`. (ADR 0066 §2)"""
    return f"/review/{_segment(tenant)}/{_segment(suite)}/" + (
        _segment(answer) if answer else ""
    )


def state_address(tenant: str, suite: str) -> str:
    """Where the state of a suite is shown, whole. (ADR 0066 §1)"""
    return f"/suite/{_segment(tenant)}/{_segment(suite)}/"


def where_address(tenant: str, suite: str) -> str:
    """Where the view of what comes next is shown, for a suite of a tenant."""
    return f"/where/{_segment(tenant)}/{_segment(suite)}/"


def tenant_where_address(tenant: str) -> str:
    """Where a server started without a suite says where a tenant is."""
    return f"/where/{_segment(tenant)}/"


def with_tenant_screens(
    document: str, *, tenant: str, locale: Locale, here: str = ""
) -> str:
    """The bar of a server started without `--suite`: *Where you are*, which
    is its `/`, and the recorder, the two pages a tenant has without a suite.
    The runs' entry is replaced, since there are no runs to list without a
    suite to read them for."""
    # `[^<>]*`, not `[^>]*`: an attribute never holds a `<`, and a class that
    # may cross one runs from each `<a href="/?locale=…"` to the end of the
    # document, which is quadratic in the number of them.
    runs = re.search(r'<a href="/\?locale=[a-z]+"[^<>]*>[^<]*</a>', document)
    if runs is None or document.count('<nav class="bar">') != 1:
        raise ValueError("this document has no navigation bar to add a view to")
    links: list[str] = []
    for name, href in (("where", "/"), ("recorder", recorder_address(tenant))):
        mark = ' class="here"' if name == here else ""
        label = escape(phrase(locale, f"view.nav.{name}"))
        links.append(f'<a href="{escape(href)}?locale={locale}"{mark}>{label}</a>')
    return document.replace(runs.group(0), "".join(links), 1)


def with_screens(
    document: str, *, tenant: str, suite: str, locale: Locale, here: str = ""
) -> str:
    """A page's navigation bar, with the state of the suite and the view of
    where the project is first, and the recorder's three views after the runs.

    They are digline's own and sit beside the runs, before the suite's name:
    the recordings, the answers across setups and the recorder (ADR 0061 §1).
    *The suite* opens the bar, the state of the suite whole, and *Where you
    are* follows it, the one to read when you do not know which of the others
    comes next (ADR 0066 §1); the runs stay at `/`. `here` names the one being
    shown.
    """
    marker = '<span class="suite">'
    bar = '<nav class="bar">'
    if document.count(marker) != 1 or document.count(bar) != 1:
        raise ValueError("this document has no navigation bar to add a view to")
    opening: list[str] = []
    for name, href in (
        ("state", state_address(tenant, suite)),
        ("where", where_address(tenant, suite)),
    ):
        mark = ' class="here"' if name == here else ""
        label = escape(phrase(locale, f"view.nav.{name}"))
        opening.append(f'<a href="{escape(href)}?locale={locale}"{mark}>{label}</a>')
    document = document.replace(bar, bar + "".join(opening), 1)
    links: list[str] = []
    for name, href in (
        ("recordings", recordings_address(tenant, suite)),
        ("review", review_address(tenant, suite)),
        ("setups", setups_address(tenant, suite)),
        ("proposal", proposal_address(tenant, suite)),
        ("recorder", recorder_address(tenant)),
    ):
        mark = ' class="here"' if name == here else ""
        label = escape(phrase(locale, f"view.nav.{name}"))
        links.append(f'<a href="{escape(href)}?locale={locale}"{mark}>{label}</a>')
    return document.replace(marker, "".join(links) + marker, 1)


# --------------------------------------------------------------------------- #
# Shared formatting
# --------------------------------------------------------------------------- #


@dataclass(frozen=True, slots=True)
class LeftOutPart:
    """One part of what a read of runs left out, as a page lays it out.

    `lead` says what the part is and carries its own label, as it does on a
    terminal, in `--json` and in an error, where nothing frames it. `items`
    are the files it names, one sentence each, in clear only. A page shows the
    parts as a list and adds no frame of its own: a frame said twice what each
    lead says, and over a piece of advice it said something false. (#440)

    Built by `digline.host.left_out_parts`. It lives here and not in `host/`
    because the pages render it and may import nothing above them.
    """

    lead: str
    items: tuple[str, ...] = ()


def _left_out(ignored: str | Sequence[LeftOutPart]) -> str:
    """What a read left out, under a list of runs or a case's history.

    A string is the one line `digline.host.left_out` writes, shown as it is.
    Parts are one item each, and a part's files one sub-item each: the
    structure `left_out` flattens with a join, which the page puts back.
    """
    if isinstance(ignored, str):
        return f'<p class="note">{escape(_capital(ignored))}</p>\n' if ignored else ""
    if not ignored:
        return ""
    items: list[str] = []
    for part in ignored:
        inner = "".join(f"<li>{escape(item)}</li>" for item in part.items)
        nested = f"<ul>{inner}</ul>" if inner else ""
        items.append(f"<li>{escape(_capital(part.lead))}{nested}</li>")
    return f'<ul class="note">{"".join(items)}</ul>\n'


def _capital(text: str) -> str:
    """The first letter up, because a line on a page starts a sentence. Only
    the first: a lead's own words, and the flag in an advice, stay as written.
    """
    return text[:1].upper() + text[1:]


def human_time(created_at: str, locale: Locale, *, seconds: bool = False) -> str:
    """`2026-08-26T08:51:04.123456+00:00` becomes `26 Aug 08:51`.

    Sliced rather than parsed: `digline.report` may not import `datetime`,
    and the layering gate enforces it. That rule is about the clock, and it
    holds here for a better reason than compliance — this function formats a
    string that was *recorded*, and it must never be able to ask what time it
    is now.

    Anything not shaped like the timestamps we write is returned untouched. A
    screen that showed `26 Aug 08:51` for a value it had not understood would
    be worse than one that showed the raw string.
    """
    date, _, rest = created_at.partition("T")
    parts = date.split("-")
    if len(parts) != 3 or len(rest) < 5:
        return created_at
    _year, month, day = parts
    if not (month.isdigit() and day.isdigit() and 1 <= int(month) <= 12):
        return created_at
    clock = rest[:8] if seconds and len(rest) >= 8 else rest[:5]
    return f"{int(day)} {MONTHS[locale][int(month) - 1]} {clock}"


def _when_labels(
    created: Sequence[tuple[str, str]], locale: Locale
) -> Mapping[str, str]:
    """A readable label per run, at the coarsest resolution that separates them.

    Minutes are what a person wants to read, and minutes are enough — except in
    the one situation this page exists for. A calibration is four runs of an
    unchanged configuration launched back to back, so they land in the same
    minute and every heading reads `26 Aug 12:40`. Found by looking at the
    screenshot, not by thinking about it.

    When any two collide the *whole column* moves to seconds, not just the pair.
    Mixed precision down one column reads as data — as though those two runs
    were somehow more precisely known — when it is only formatting.

    It escalates once and stops. Two runs within one second are possible and the
    label will repeat; the key underneath is what separates them, and that is
    the job the key has. Going to microseconds would trade a duplicate nobody
    reads for a heading nobody can.
    """
    plain = {key: human_time(at, locale) for key, at in created}
    rendered = list(plain.values())
    if len(set(rendered)) == len(rendered):
        return plain
    return {key: human_time(at, locale, seconds=True) for key, at in created}


def fmt3(value: float) -> str:
    """Three decimals on a screen, six in a document.

    The report writes six because a baseline is diffed and the seventh digit of
    a float is where a spurious change hides. A column read down to pick a
    median is read, not diffed, and `0.619` is read faster than `0.619048`.
    """
    return f"{value:.3f}"


def _delta(now: float, before: float | None, locale: Locale) -> str:
    """The signed change against the baseline, beneath the number.

    This is the whole "which run do I promote" reading, done in one glance:
    without it the columns are four absolute numbers and the comparison happens
    in the reader's head.
    """
    if before is None:
        return ""
    change = round(now - before, 3)
    note = escape(phrase(locale, "view.column.aggregate_note"))
    if change == 0:
        return f'<span class="delta same" title="{note}">±0.000</span>'
    kind = "up" if change > 0 else "down"
    return f'<span class="delta {kind}" title="{note}">{change:+.3f}</span>'


def _score(verdict: Verdict) -> str:
    return "—" if verdict.score.score is None else fmt3(verdict.score.score)


def _votes(verdict: Verdict) -> str:
    """The raw per-sample scores of a sampled check, or empty.

    This is the column the calibration table was built by hand for: a combined
    score of `0.667` says the samples disagreed, and only the votes say how.
    """
    raw = verdict.score.metadata.get("scores")
    if not isinstance(raw, Sequence) or isinstance(raw, str) or not raw:
        return ""
    items = cast(Sequence[object], raw)
    values = [float(v) for v in items if isinstance(v, int | float)]
    if not values:
        return ""
    return " · ".join(fmt3(v) for v in values)


def _stamp(run: Run, locale: Locale) -> str:
    """`prompt a1b2c3` — the digest of the files that were under test.

    Short on purpose: it is read to tell two prompts apart at a glance, and
    twelve hex characters do that as well as sixty-four while fitting beside a
    date. The full digests are in the run file. Nothing at all when the suite
    declared no artifacts. (ADR 0003)
    """
    if not run.artifacts:
        return ""
    told = phrase(locale, "view.artifacts.stamp", sha=artifacts_sha(run.artifacts))
    title = phrase(locale, "view.artifacts.title", count=len(run.artifacts))
    return f'<span class="stamp" title="{escape(title)}">{escape(told)}</span>'


def _run_cell(
    key: str, when: str, *, stamp: str = "", href: str = "", mark: str = ""
) -> str:
    """A moment a person can read, and the address underneath it.

    The key used to be the heading, wrapped over four lines, and was also a
    link — three jobs for one string, none of them done. Now the moment names
    the run and the key identifies it; `user-select: all` makes one click
    select the whole thing, which is what it is for.

    It carries no marker any more: what a run can and cannot do is answered in
    the column where the doing happens, not beside its name. **One exception,
    `mark`**: what a run *is*, a partial measurement, which `digline list`
    marks `%` beside the key, and which no column answers. (ADR 0076 §3)
    """
    # Only the moment is a link. Wrapping the key too made it blue and
    # underlined, and put a click that navigates on top of a click that selects.
    moment = f'<span class="when">{escape(when)}</span>'
    if href:
        moment = f'<a href="{escape(href)}">{moment}</a>'
    return f'<td>{moment}{mark}{stamp}<code class="key">{escape(key)}</code></td>'


def _partial_mark(run: Run, locale: Locale) -> str:
    """`%`, the mark `digline list` gives a partial measurement, with the
    sentence behind it. Empty for a run of the suite."""
    return _mark(None if run.partial is None else run.partial.samples, locale)


def _mark(samples: int | None, locale: Locale) -> str:
    if samples is None:
        return ""
    why = escape(phrase(locale, "view.mark.partial", samples=samples))
    return f' <span class="mark" title="{why}">%</span> '


def _commit_cell(run: Run, locale: Locale) -> str:
    """The short commit, and what a missing one means.

    A dash said nothing. There are two ways to have no clean commit and they
    call for different reactions: a dirty tree means this run is not
    reproducible from the repository, and no commit recorded means the run
    names none to reproduce it from. That is a directory outside git or a
    repository with no commit yet, and the run does not say which, so the
    chip says what is known and not "no git repository".
    """
    if run.git_commit is None:
        note = phrase(locale, "view.commit.none")
        return f'<td class="commit"><span class="chip plain">{escape(note)}</span></td>'
    commit = run.git_commit
    dirty = commit.endswith("-dirty")
    short = commit.removesuffix("-dirty")[:7]
    chip = (
        f'<span class="chip warn">{escape(phrase(locale, "view.commit.dirty"))}</span>'
        if dirty
        else ""
    )
    return f'<td class="commit"><code>{escape(short)}</code>{chip}</td>'


def nav(locale: Locale, *, here: str, suite: str, note: str = "") -> str:
    """The bar every screen carries: where you are, and the language switch.

    The switch is a link and not a preference: the view is a developer's tool
    with no state of its own, so nothing is remembered between requests. The
    document a customer receives still takes its locale from `report --locale`,
    which is mandatory there and defaulted here — a terminal and a document are
    different things (see `CLAUDE.md`).

    `note` is markup already rendered, placed beside the suite name. It is how
    a fact about the **server** reaches the page — as against a fact about a
    run, which belongs in that run's row. Empty by default because only the
    run list has one to say. (ADR 0032 §2)
    """
    runs_class = ' class="here"' if here == "runs" else ""
    parts: list[str] = [
        f'<a href="/?locale={locale}"{runs_class}>'
        f"{escape(phrase(locale, 'view.nav.runs'))}</a>",
        f'<span class="suite">{escape(suite)}</span>',
        *([note] if note else []),
        '<span class="spacer"></span>',
    ]
    for candidate in LOCALES:
        mark = ' class="here"' if candidate == locale else ""
        parts.append(f'<a href="?locale={candidate}"{mark}>{candidate}</a>')
    return f'<nav class="bar">{"".join(parts)}</nav>\n'


def _document(title: str, locale: Locale, body: str, *, wide: bool = False) -> str:
    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{escape(locale)}">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escape(title)}</title>\n"
        f"{_LINK}"
        "</head>\n"
        f"<body{' class="wide"' if wide else ''}>\n"
        f"{body}"
        "</body>\n"
        "</html>\n"
    )


# --------------------------------------------------------------------------- #
# 1. The runs
# --------------------------------------------------------------------------- #


@dataclass(frozen=True, slots=True)
class Against:
    """One run of the list held against the reference, as the front end read
    it with `digline compare`'s own reading: the exit code, how many checks
    got worse, and the sentence `compare` prints first. A comparison that was
    refused has no code, and `said` is the refusal's sentence.

    The page decides none of it, as it decides none of `refused`'s answers:
    it draws what it is handed."""

    exit_code: int | None
    regressed: int = 0
    said: str = ""
    #: Why the code is 1, by `digline.core.causes_of_one`: the cell says it
    #: beside the number. (ADR 0012 §2, as amended 2026-12-17)
    causes: tuple[CauseOfOne, ...] = ()


def runs_page(
    runs: Sequence[tuple[str, Run]],
    *,
    baseline_key: str | None,
    config_hash: str,
    locale: Locale,
    suite: str,
    allow_promote: bool,
    refused: Mapping[str, str],
    partial: AbstractSet[str],
    launch: LaunchForm | None,
    ignored: str | Sequence[LeftOutPart] = "",
    excluded: Sequence[Exclusion] = (),
    state: str = "",
    against: Mapping[str, Against] | None = None,
) -> str:
    """Every readable run, newest first, with its aggregates beside it.

    `against` is each run held against the reference, by key, as `digline
    compare` reads the pair: a column *Against the reference* says the exit
    code, with how many checks got worse beside a 1 and the sentence behind
    every code as the cell's title. The baseline's own row says `reference`.
    A partial measurement says `—` with the sentence its mark carries, as it
    has no difference from the baseline either (ADR 0076 §3). A refused
    comparison says so, with its sentence as the title, and only that row.
    `None`, the default, draws no column: a list with no reference has
    nothing to hold a run against. (ADR 0066 §1, as noted 2026-12-12)

    `partial` is the keys of the runs that are partial measurements, as
    `digline.host.suite_runs` marks them: each such row carries the mark `%`,
    the one `digline list` gives it, and no difference from the baseline,
    which a measurement of a few cases is not held against (ADR 0076 §3).
    Mandatory, with no default, for `refused`'s reason: a default would say
    that no run is one.

    `launch` is the form that plans a partial measurement, on a server
    started with `--allow-run`, and `None` on every other: mandatory for
    `allow_promote`'s reason, which follows, so the page and the route
    `/run` cannot disagree (ADR 0081 §2, §3).

    `state` is the address of the suite's state, linked under the heading,
    where the server serves one; empty, no link (ADR 0066 §1).

    `excluded` is what the reference records of the cases a person left out
    of it by name at its promotion, said under the table in the sentence a
    comparison against it says. Empty where the reference holds every case
    its run did, or there is none (ADR 0065 §1).

    The aggregates are the point. Choosing which run to promote means reading
    precision and accuracy down a column and taking the median — with key, date
    and commit alone the choice cannot be made, and the first green run gets
    promoted instead, which is how an unlucky baseline gets frozen.

    **Every action belongs to a row.** There is no selection to make first and
    no control above the table acting on whatever is ticked: a row compares
    itself with the baseline, and a row that may become the baseline says so
    with a button. Where the button is absent the marker in its place names the
    refusal that would have come — `BASELINE`, `OLDER CONFIG`, `NOT JUDGED` —
    so the rule is met before the click and not through one.

    **`refused` is the store's answer, not this page's.** It names, by run
    key, the type of the refusal the promotion would raise first, as
    `digline.host.promotion_refusal` asks it of the store's own functions; a
    key absent from it is promotable. The page draws the marker for that
    type and decides nothing: a condition the store adds reaches the page
    without a line here, under the generic marker until it is given its own.
    Mandatory for `config_hash`'s reason: a default would tell every row it
    is promotable. Type names and not the types, because the report imports
    nothing from the store.

    `config_hash` is the configuration currently in force, and it is mandatory
    for the reason `environment` is: a screen that had to guess it would tell
    every run it is current, or none of them, and either answer is confidently
    wrong.

    **`allow_promote` is mandatory for exactly that reason, one step further
    up.** It says whether the server drawing this page promotes at all, and a
    default would answer that question for a caller who never asked it: `True`
    hands a button to a server that will 404 the click, `False` hides one that
    would have worked. Either is the page and the route disagreeing, which is
    the thing they must never do. Where it is false the button is **not
    rendered** — not rendered and disabled — because a control that is present
    and refuses teaches every reader that promotion is something this surface
    does, subject to a policy (ADR 0011's argument, ADR 0032 §2).

    The marker for it goes **once, in the header**, and not in the rows: the
    three markers above are facts about a run — *this* run cannot be promoted —
    and this one is a fact about the server, which nothing on any row is. It
    also names the flag, because this line is the whole discovery path for
    somebody who did not know `--allow-promote` existed.
    """
    ordered = sorted(runs, key=lambda pair: (pair[1].created_at, pair[0]), reverse=True)
    measures = _measure_columns(ordered)

    baseline_scores: dict[str, float] = {}
    for key, run in ordered:
        if key == baseline_key:
            baseline_scores = {
                v.score.name: v.score.score
                for v in run.aggregate
                if v.score.score is not None
            }

    body: list[str] = [
        nav(
            locale,
            here="runs",
            suite=suite,
            note=_read_only(locale, allow_promote, allow_run=launch is not None),
        )
    ]
    title = phrase(locale, "view.title.runs", suite=suite)
    body.append(f"<h1>{escape(title)}</h1>\n")
    if state:
        body.append(
            f'<p><a href="{escape(state)}?locale={locale}">'
            f"{escape(phrase(locale, 'view.runs.state'))}</a></p>\n"
        )

    if not ordered:
        body.append(f'<p class="empty">{escape(phrase(locale, "view.no_runs"))}</p>\n')
    else:
        labels = _when_labels([(k, r.created_at) for k, r in ordered], locale)
        body.append(
            _runs_table(
                ordered,
                measures,
                baseline_scores,
                baseline_key,
                config_hash,
                labels,
                locale,
                allow_promote,
                refused,
                partial,
                against,
            )
        )
        if not measures:
            body.append(
                f'<p class="note">{escape(phrase(locale, "view.no_aggregates"))}</p>\n'
            )
        # Below the table, because it answers a question the table raises. Only
        # when there are two runs to put on either side of it: with one, the
        # bar could ask nothing a comparison would answer.
        if len(ordered) > 1:
            body.append(_compare_form(ordered, labels, locale))

    said = excluded_fact(excluded, locale)
    if said:
        body.append(f'<p class="note">{escape(said)}</p>\n')
    body.append(_left_out(ignored))
    if launch is not None:
        body.append(_launch_form(launch, locale))
    return _document(title, locale, "".join(body), wide=True)


def _read_only(locale: Locale, allow_promote: bool, *, allow_run: bool) -> str:
    """The one line that has to teach `--allow-promote`.

    Not a `_chip`: those are uppercased by the stylesheet, and this one carries
    a flag somebody has to be able to type. A flag is not localised, for the
    reason an ISO date is not — the sentence around it is the document, the
    eight characters are the product.

    A server started with `--allow-run` and not `--allow-promote` writes runs
    and is not read-only, so it does not say it is: it says that it promotes
    nothing, and the same flag (ADR 0081 §1).
    """
    if allow_promote:
        return ""
    key = "view.read_only.runs" if allow_run else "view.read_only"
    why = escape(phrase(locale, f"{key}.why"))
    return f'<span class="readonly" title="{why}">{escape(phrase(locale, key))}</span>'


def _measure_columns(ordered: Sequence[tuple[str, Run]]) -> list[str]:
    """One column per aggregate, in an order that does not move between runs.

    **Whole-run figure first, then its groups alphabetically**, per declared
    aggregate. The figure that gates the release stays leftmost, where it was
    before groups existed, and a reader scanning down a class finds it in the
    same place every time (ADR 0010 §9).

    Sorted rather than taken in arrival order, which is what this was. Arrival
    order is the newest run's order, so a group that only older runs carry
    lands after everything — and the columns rearrange themselves as runs come
    and go, which is the one thing a table read by eye must not do.

    The family is recovered from the name because a stored run carries the
    group nowhere else: `split_grouped_name` is the reader for the grammar
    `grouped_name` writes. Families keep first-arrival order, so the author's
    declaration order survives; only the groups within one are sorted.
    """
    families: list[str] = []
    names: set[str] = set()
    for _key, run in ordered:
        for verdict in run.aggregate:
            family, _group = split_grouped_name(verdict.score.name)
            if family not in families:
                families.append(family)
            names.add(verdict.score.name)

    def place(name: str) -> tuple[int, int, str]:
        family, group = split_grouped_name(name)
        # `group is not None` as the middle key is what puts the whole-run
        # instance ahead of every group of its family, whatever they are called.
        return (families.index(family), group is not None, group or "")

    return sorted(names, key=place)


def _runs_table(
    ordered: Sequence[tuple[str, Run]],
    measures: Sequence[str],
    baseline_scores: Mapping[str, float],
    baseline_key: str | None,
    config_hash: str,
    labels: Mapping[str, str],
    locale: Locale,
    allow_promote: bool,
    refused: Mapping[str, str],
    partial: AbstractSet[str],
    against: Mapping[str, Against] | None = None,
) -> str:
    head = (
        "".join(
            f"<th>{escape(phrase(locale, key))}</th>"
            for key in (
                "view.column.key",
                "view.column.env",
                "view.column.commit",
            )
        )
        + f'<th class="num">{escape(phrase(locale, "view.column.cases"))}</th>'
        + "".join(f'<th class="num">{escape(name)}</th>' for name in measures)
        + (
            ""
            if against is None
            else f"<th>{escape(phrase(locale, 'view.column.against'))}</th>"
        )
        + f'<th class="act">{escape(phrase(locale, "view.column.actions"))}</th>'
    )

    rows: list[str] = []
    for key, run in ordered:
        is_baseline = key == baseline_key
        # Only a run that is *not* the baseline is attenuated for an old
        # configuration: the dimming is the row-wide half of the `OLDER CONFIG`
        # marker, and the baseline does not carry that marker — it already
        # carries its own, and the report is where a reference under changed
        # rules is called out.
        stale = not is_baseline and run.config_hash != config_hash
        classes = " ".join(
            name for name, on in (("is-baseline", is_baseline), ("stale", stale)) if on
        )
        rows.append(f'<tr class="{classes}">' if classes else "<tr>")
        is_partial = key in partial
        rows.append(
            _run_cell(
                key,
                labels.get(key, run.created_at),
                stamp=_stamp(run, locale),
                mark=_partial_mark(run, locale) if is_partial else "",
            )
        )
        rows.append(f"<td>{escape(run.environment)}</td>")
        rows.append(_commit_cell(run, locale))
        rows.append(f'<td class="num">{len(run.results)}</td>')

        by_name = {v.score.name: v for v in run.aggregate}
        for measure in measures:
            verdict = by_name.get(measure)
            if verdict is None or verdict.score.score is None:
                rows.append('<td class="num absent">—</td>')
                continue
            # No difference beside a partial measurement: it measured a few
            # cases, and the baseline measured the suite. (ADR 0076 §3)
            delta = (
                ""
                if is_baseline or is_partial
                else _delta(verdict.score.score, baseline_scores.get(measure), locale)
            )
            rows.append(f'<td class="num">{_score(verdict)}{delta}</td>')
        if against is not None:
            rows.append(
                _against_cell(
                    against.get(key),
                    run,
                    is_baseline=is_baseline,
                    is_partial=is_partial,
                    locale=locale,
                )
            )
        rows.append(
            _actions_cell(
                key,
                run,
                is_baseline=is_baseline,
                refusal=refused.get(key),
                baseline_key=baseline_key,
                locale=locale,
                allow_promote=allow_promote,
            )
        )
        rows.append("</tr>")
    return (
        f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>\n"
    )


def _against_cell(
    reading: Against | None,
    run: Run,
    *,
    is_baseline: bool,
    is_partial: bool,
    locale: Locale,
) -> str:
    """One run against the reference, in one cell. The sentence behind the
    code, or the refusal's, is the title, the way the mark of a partial
    measurement carries its own."""
    if is_baseline:
        return f"<td>{escape(phrase(locale, 'view.against.reference'))}</td>"
    if is_partial:
        why = phrase(
            locale,
            "view.mark.partial",
            samples=run.partial.samples if run.partial is not None else 0,
        )
        return f'<td class="absent" title="{escape(why)}">—</td>'
    if reading is None:
        return '<td class="absent">—</td>'
    if reading.exit_code is None:
        told = phrase(locale, "view.against.refused")
    elif reading.exit_code == 1 and reading.regressed:
        told = phrase(locale, "view.against.worse", count=reading.regressed)
    else:
        told = phrase(locale, "view.against.exit", code=reading.exit_code)
    # The count above is the check that got worse; what else exits 1 is said
    # here too, and a 1 with no count is never alone in the cell.
    why = exit_one_why(reading.causes, locale, worse=not reading.regressed)
    if why:
        told = f"{told} · {why}"
    title = f' title="{escape(reading.said)}"' if reading.said else ""
    return f"<td{title}>{escape(told)}</td>"


def _actions_cell(
    key: str,
    run: Run,
    *,
    is_baseline: bool,
    refusal: str | None,
    baseline_key: str | None,
    locale: Locale,
    allow_promote: bool,
) -> str:
    """What this row can do — and, where it can do less, why.

    Two actions, both belonging to the run they sit beside. Comparing is a
    `GET`, so it is a link; promoting writes, so it is a form of its own with
    the key already in it. Nothing here reads a selection, which is what lets
    the promotion of one run and the comparison of another be one click each
    rather than two clicks and a tick.

    The button appears only where `promote_baseline` would accept, and where it
    does not the marker names the refusal that would have come. The order is
    `promote_baseline`'s own — configuration before errors — so the page can
    never announce a different reason from the one the call would give. The
    refusal in the store stays: it is the second line, not the first way the
    rule is met. *Not for a pin, since ADR 0053*: a drifted or lost pin is read
    against the reference, which this row does not compare with, so the button
    is drawn and the store's refusal is the first line. It names the command
    line and the paths to accept.

    **The three markers survive `allow_promote=False` and nothing replaces the
    button.** They answer *why not this run*, which is still a true and useful
    thing to say on a server that promotes nothing; the server's own answer is
    in the header and is not repeated twenty times down a column, where it
    would read as twenty per-run refusals. So a promotable row on a read-only
    server carries its comparison link and nothing else. (ADR 0032 §2)
    """
    parts: list[str] = []
    # No link on the baseline's own row — a run compared with itself has
    # nothing to report. Before there is a baseline the same route shows the
    # run on its own, and the link says that rather than "Compare": the first
    # promotion is chosen from this table, and the cases behind a row are one
    # click away or nowhere.
    if not is_baseline:
        # A partial measurement is read alone at the same address, reference or
        # not, so its link says so rather than "Compare". (ADR 0076 §3)
        action = (
            "view.action.read"
            if run.partial is not None
            else "view.action.compare"
            if baseline_key is not None
            else "view.action.open"
        )
        parts.append(
            f'<a class="action" href="/compare?run={escape(key)}&amp;locale={locale}"'
            f' title="{escape(phrase(locale, f"{action}.title"))}">'
            f"{escape(phrase(locale, action))}</a>"
        )

    if is_baseline:
        parts.append(_chip("view.baseline", locale))
    elif refusal is not None:
        parts.append(_refusal_chip(refusal, run, locale))
    elif allow_promote:
        parts.append(
            '<form method="post" action="/promote">'
            f'<input type="hidden" name="locale" value="{locale}">'
            f'<input type="hidden" name="run" value="{escape(key)}">'
            # The reference this page was drawn against, never the one present
            # when the click arrives: a second tab, or a second person on the
            # same server, can promote in between, and this is what lets the
            # store say so instead of replacing theirs. (ADR 0031 §2)
            '<input type="hidden" name="replacing" '
            f'value="{escape(baseline_key or NO_BASELINE)}">'
            f'<button type="submit">'
            f"{escape(phrase(locale, 'view.promote.button'))}</button>"
            "</form>"
        )
        # Beside the button, what the reference it would sign does not pass,
        # by name, in the sentence `promote` says: from that click on,
        # `compare` reads these failures as the norm. A warning, never a
        # reason to withhold the button, and every name escaped: a case id
        # and a check's name are written by the suite. (ADR 0072 §2)
        warning = not_passing_said(not_passing(run), locale)
        if warning:
            parts.append(f'<p class="note warn">{escape(warning)}</p>')
    return f'<td class="act">{"".join(parts)}</td>'


#: The marker for each refusal a promotion can raise before its write, by the
#: refusal's type name, in the order the store asks them: `refusals_for`'s,
#: then the pins'. `tests/test_view.py` holds it equal to the types
#: `promotion_refusal` can return.
REFUSAL_CHIPS: Mapping[str, tuple[str, str]] = {
    "PartialMeasurementError": ("view.chip.partial", "view.promote.partial"),
    "CrossingRefusedError": ("view.chip.crossing", "view.promote.crossing"),
    "ConfigMismatchError": ("view.chip.older_config", "view.promote.older"),
    "ReplayedRunError": ("view.chip.replayed", "view.promote.replayed"),
    "CasesChangedError": ("view.chip.cases_changed", "view.promote.cases_changed"),
    "ErroredRunError": ("view.chip.errored", "view.promote.errored"),
    "NothingJudgedError": ("view.chip.nothing_judged", "view.promote.nothing_judged"),
    "UncalibratedRunError": ("view.chip.uncalibrated", "view.promote.uncalibrated"),
    "ContradictedRunError": ("view.chip.contradicted", "view.promote.contradicted"),
    "UnacceptedPinsError": ("view.chip.pinned", "view.promote.pinned"),
}


def _refusal_chip(refusal: str, run: Run, locale: Locale) -> str:
    """The marker for `refusal`, a type name from `REFUSAL_CHIPS`, or the
    generic one for a type the table does not hold yet.

    `ErroredRunError` is two conditions sharing a type: cases that could not
    be judged, counted, and a run that does not reconcile or a run-level
    check that could not be computed, where there is no case to count."""
    chip, why = REFUSAL_CHIPS.get(
        refusal, ("view.chip.refused", "view.promote.unnamed")
    )
    if refusal == "ErroredRunError":
        # How many cases this run could not judge, for the marker's words, by
        # the one definition the headline counts with. It decides nothing:
        # whether the row offers a promotion is the store's answer, in
        # `refused`. (ADR 0049 §3, as amended 2026-12-07)
        count = unjudged_cases(run)
        if not count:
            chip, why = "view.chip.unmeasured", "view.promote.unmeasured"
        return _chip(chip, locale, warn=True, why=why, count=count)
    return _chip(chip, locale, warn=True, why=why, run_key=replayed_run(run, locale))


def _chip(
    key: str, locale: Locale, *, warn: bool = False, why: str = "", **params: object
) -> str:
    """A marker, and the sentence behind it.

    The chip is three words because a column of them has to be scannable; the
    `title` is the paragraph, because "why can't I" deserves a fact about this
    run and not a shorter version of the same three words.
    """
    tooltip = f' title="{escape(phrase(locale, why, **params))}"' if why else ""
    label = escape(phrase(locale, key, **params))
    return f'<span class="chip{" warn" if warn else ""}"{tooltip}>{label}</span>'


def _compare_form(
    runs: Sequence[tuple[str, Run]], labels: Mapping[str, str], locale: Locale
) -> str:
    """Free comparison of any two runs, under the table it draws from.

    Comparing against the baseline is the release question, and it is now a
    button on every row — so it is gone from here: an `against` list that
    offered "baseline" alongside the runs would be two ways to ask one
    question, and the shorter one is already on the row.

    What is left is the question no row can ask: run 1 against run 3 of a
    calibration, which is the noise reading, and the one that says what
    tolerance to set.

    The options read as moments, not as keys: a select whose entries are
    forty-nine characters of slug is a select nobody chooses from.
    """
    options = "".join(
        f'<option value="{escape(key)}">'
        f"{escape(labels.get(key, run.created_at))} · {escape(run.environment)}"
        "</option>"
        for key, run in runs
    )
    return (
        '<form method="get" action="/compare" class="picker">\n'
        f'<input type="hidden" name="locale" value="{locale}">\n'
        f"<label>{escape(phrase(locale, 'view.compare.pick'))} "
        f'<select name="run">{options}</select></label>\n'
        f"<label>{escape(phrase(locale, 'view.compare.against'))} "
        f'<select name="against">{options}</select></label>\n'
        f'<button type="submit">{escape(phrase(locale, "view.compare.go"))}</button>\n'
        "</form>\n"
    )


# --------------------------------------------------------------------------- #
# 2. The comparison
# --------------------------------------------------------------------------- #


def compare_page(
    run: Run,
    against: Run,
    *,
    locale: Locale,
    suite: str,
    declared: Declared | None,
    register: Sequence[str],
    exit_code: int | None = None,
) -> str:
    """The exported report, with a navigation bar in front of it, and the
    commands that record what a person decided about it.

    `exit_code` is handed to `render_html`, which says it under the answer:
    the front end computes it, as `digline report` does, so the two say the
    same code. `None` says none.

    `render_html` is called, not reimplemented, and nothing else is touched —
    not the width, not the dates. This page *is* the document, so it keeps the
    document's rules: ISO timestamps, six decimals, `52rem`. Removing the bar,
    and putting the sheet back inline where the page links to it, yields
    exactly what `digline report` writes, which is what the test asserts byte
    for byte. The bar needs no rules of its own: the sheet is one. The block of
    `register` commands is not part of the document, and the test removes it
    by its name, as it removes the bar. (ADR 0082 §1)

    **The block follows the verdict**, not the bar: under the bar it was the
    first thing a reader met, before the answer it records a decision about,
    and read as a step owed. (ADR 0082, as noted 2026-12-11)
    """
    document = render_html(
        compare(run, against),
        run,
        against,
        locale=locale,
        declared=declared,
        exit_code=exit_code,
    )
    bar = nav(locale, here="compare", suite=suite)
    page = linked(document).replace("<body>\n", f"<body>\n{bar}", 1)
    answer = page.index('<section class="answer')
    after = page.index("</section>\n", answer) + len("</section>\n")
    page = page[:after] + register_block(register, locale) + page[after:]
    return with_case_links(page, locale)


#: The page that says what the register is for, as the site publishes it.
REGISTER_DOCS = "https://digline.dev/product/register/#from-the-page"


def register_block(register: Sequence[str], locale: Locale) -> str:
    """`digline register` for each disposition, under the sentence the CLI
    prints: the page writes nothing, the person runs one and commits the line,
    and the reason goes in that commit's message. None is marked chosen, and
    there is no form: a disposition is a person's, given at a terminal where
    the commit is made. Only on the comparison against the reference, the one
    verdict `register` records. (ADR 0082 §1, §2)

    `register` is the command up to `--disposition`, as the server was
    started: `digline register --suite S --run KEY [--root R]`."""
    lines = "".join(
        '<pre class="snippet command">'
        f"{escape(shlex.join([*register, '--disposition', value]))}</pre>\n"
        for value in DISPOSITIONS
    )
    optional = escape(phrase(locale, "view.register.optional"))
    return (
        '<section class="register">\n'
        f"<h2>{escape(phrase(locale, 'view.register.title'))}</h2>\n"
        f'<p class="note">{optional} <a href="{REGISTER_DOCS}">register.md</a></p>\n'
        f'<p class="note">{escape(phrase(locale, "view.register.note"))}</p>\n'
        f"{lines}"
        "</section>\n"
    )


def run_page(
    run: Run, *, locale: Locale, suite: str, unpaired: Unpairable | None = None
) -> str:
    """One run on its own, because the suite has no baseline yet.

    What `/compare` serves before the first promotion, and the reason is not
    the 404 it replaces: it is that the run list shows aggregates and nothing
    else, so without this page the first baseline was chosen from a row of
    numbers by somebody who had not seen one case. `render_run_html` is the
    document `digline report` writes in the same situation, called and not
    reimplemented, with the bar in front of it — `compare_page`'s rule, and
    its byte-for-byte test, for the single-run document.
    """
    document = render_run_html(run, locale=locale, unpaired=unpaired)
    bar = nav(locale, here="compare", suite=suite)
    page = linked(document).replace("<body>\n", f"<body>\n{bar}", 1)
    return with_case_links(page, locale)


def diff_page(
    left: Run,
    right: Run,
    *,
    locale: Locale,
    suite: str,
    keys: tuple[str, str],
) -> str:
    """Two runs, neither of them a reference.

    The screen this ADR was written to fix. `/compare?against=` shipped in
    0.4.0 rendering `compare_page` for **any** pair a developer picked off the
    list, so two candidates arrived under a heading asking *"Did it get
    worse?"*, in a table with a column called *Reference*. That was the diff's
    need served with the verdict's semantics; this is the answer to the
    question that was actually being asked. (ADR 0008 §6)

    Against the baseline the other page is still right and still used: a run
    held against an approved reference *is* `compare()`'s question. The route
    chooses on that and on nothing else.
    """
    difference = core_diff(left, right)
    labels = diff_report.run_labels(
        left.created_at, right.created_at, left_key=keys[0], right_key=keys[1]
    )
    title = phrase(locale, "diff.title", suite=suite)

    heads = "".join(
        f"<th>{escape(column)}</th>"
        for column in (
            phrase(locale, "diff.column.case"),
            phrase(locale, "diff.column.check"),
            phrase(locale, "diff.column.what"),
        )
    )
    rows = "".join(
        "<tr>"
        + (
            f'<td><a href="{escape(case_address(check.case_id))}?locale={locale}">'
            f'<code class="case">{escape(check.case_id)}</code></a></td>'
            if check.case_id
            else "<td><code></code></td>"
        )
        + f"<td><code>{escape(check.assertion)}</code></td>"
        f"<td>{escape(diff_report.detail(check, locale=locale, labels=labels))}</td>"
        "</tr>"
        for check in _diff_order(difference)
    )

    runs = "".join(
        f"<dt>{escape(label)}</dt>"
        f"<dd><code>{escape(key)}</code> — {escape(run.environment)} — "
        f"{escape(run.created_at)}</dd>"
        for label, key, run in (
            (labels[0], keys[0], left),
            (labels[1], keys[1], right),
        )
    )
    opening = "".join(
        f"<p>{escape(line)}</p>\n"
        for line in diff_report.header_lines(difference, locale=locale, labels=labels)
    )
    body = (
        nav(locale, here="compare", suite=suite)
        + f"<h1>{escape(title)}</h1>\n"
        + f'<dl class="meta">{runs}</dl>\n'
        + opening
        + '<p class="verdict">'
        + escape(diff_report.sentence(difference, locale=locale, labels=labels))
        + "</p>\n"
        + f"<h2>{escape(phrase(locale, 'diff.section.differ'))}</h2>\n"
        + f"<table><thead><tr>{heads}</tr></thead><tbody>{rows}</tbody></table>\n"
    )
    return _document(title, locale, body, wide=True)


def _diff_order(difference: Difference) -> Sequence[CheckDifference]:
    """The differing checks, in the order the terminal lists them.

    Only the differing ones: the agreeing checks are the count in the sentence
    above, and sixty rows saying "these two agree" would bury the seven the
    reader opened the page for.
    """
    order = {outcome: n for n, outcome in enumerate(diff_report.SUMMARY_OUTCOMES)}
    return sorted(
        (c for c in difference.checks if c.differs),
        key=lambda c: (order[c.outcome], c.scope != "case", c.case_id, c.assertion),
    )


# --------------------------------------------------------------------------- #
# 3. One case, down the runs
# --------------------------------------------------------------------------- #


def case_page(
    history: CaseHistory,
    *,
    baseline_key: str | None,
    locale: Locale,
    suite: str,
    ignored: str | Sequence[LeftOutPart] = "",
) -> str:
    """The calibration table: one row per run, one column per assertion.

    Every run's moment links to its comparison with the baseline, except the
    baseline's own: that is a run compared with itself, which the view refuses,
    and the page does not offer a comparison the server then refuses. The runs
    page leaves the same row without its button. `baseline_key` has no default
    for that reason: a caller that forgot it would keep the link. (#498)

    `ignored` is what the read left out, in `locale`: the parts from
    `digline.host.left_out_parts`, or the one line from `left_out`. A run left
    out is no row at all, so whoever shows a history shows it.

    Sampled checks show their raw votes under the combined score. That is the
    view that was built by hand with a script to decide which run to promote,
    and building it by hand is what put it on this list.
    """
    names = history.assertion_names
    head = (
        f"<th>{escape(phrase(locale, 'view.column.run'))}</th>"
        f"<th>{escape(phrase(locale, 'view.column.env'))}</th>"
        + "".join(f'<th class="num">{escape(name)}</th>' for name in names)
    )

    labels = _when_labels([(e.run_key, e.created_at) for e in history.entries], locale)
    rows = "".join(
        _case_row(entry, history, names, labels, locale, baseline_key=baseline_key)
        for entry in history.entries
    )
    title = phrase(locale, "view.title.case", case_id=history.case_id, suite=suite)
    heading = phrase(locale, "view.case.title", case_id=history.case_id)
    note = phrase(locale, "view.case.votes_note")
    set_aside = phrase(locale, "view.suspend.title", case_id=history.case_id)
    body = (
        nav(locale, here="case", suite=suite)
        + f"<h1>{escape(title)}</h1>\n"
        + f"<h2>{escape(heading)}</h2>\n"
        + f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>\n"
        + f'<p class="note">{escape(note)}</p>\n'
        + f'<p class="note"><a href="/suspend/{escape(history.case_id)}'
        + f'?locale={locale}">{escape(set_aside)}</a></p>\n'
    )
    body += _left_out(ignored)
    return _document(title, locale, body, wide=True)


def _case_row(
    entry: CaseEntry,
    history: CaseHistory,
    names: Sequence[str],
    labels: Mapping[str, str],
    locale: Locale,
    *,
    baseline_key: str | None,
) -> str:
    prefix = (
        "<tr>"
        + _run_cell(
            entry.run_key,
            labels.get(entry.run_key, entry.created_at),
            href=""
            if entry.run_key == baseline_key
            else f"/compare?run={entry.run_key}&locale={locale}",
            mark=_mark(entry.partial_samples, locale),
        )
        + f"<td>{escape(entry.environment)}</td>"
    )
    if not entry.present or entry.suspended is not None:
        # A partial measurement that left the case out did not choose it: the
        # suite did not drop it. (ADR 0076 §3)
        key = (
            ("view.case.not_chosen" if entry.partial else "view.case.absent")
            if not entry.present
            else "view.case.suspended"
        )
        span = len(names) or 1
        return (
            prefix
            + f'<td class="absent" colspan="{span}">'
            + f"{escape(phrase(locale, key))}</td></tr>"
        )

    by_name = history.scores(entry)
    cells: list[str] = []
    for name in names:
        verdict = by_name.get(name)
        if verdict is None:
            cells.append('<td class="num absent">—</td>')
            continue
        votes = _votes(verdict)
        extra = f'<div class="votes">{escape(votes)}</div>' if votes else ""
        cells.append(f'<td class="num">{_score(verdict)}{extra}</td>')
    return prefix + "".join(cells) + "</tr>"


# --------------------------------------------------------------------------- #
# 4. Suspension — which shows, and does not write
# --------------------------------------------------------------------------- #


def suspension_snippet(case_id: str, reason: str) -> str:
    """The line to add to the suite. Produced, never applied.

    A suspension is a field on `Case`, and `Case` is Python in the user's
    repository. A page that edited it would be writing code from a browser, and
    the reason would land outside the review where every other decision about
    the suite is made. So the page hands over the edit and the developer
    commits it.

    Both strings go in through `repr`, which writes a literal Python reads
    back as the same string, whatever it holds. Escaping by hand covered two
    characters of the reason and none of the case id, so a quote in the id or
    a line break in the reason wrote a line that did not parse (#352).
    """
    return f"Case(id={case_id!r}, suspended={reason!r})"


def suspend_page(
    case_id: str, *, reason: str, locale: Locale, suite: str, error: str = ""
) -> str:
    title = phrase(locale, "view.title.suspend", case_id=case_id, suite=suite)
    body: list[str] = [
        nav(locale, here="suspend", suite=suite),
        f"<h1>{escape(phrase(locale, 'view.suspend.title', case_id=case_id))}</h1>\n",
        f'<p class="note">{escape(phrase(locale, "view.suspend.explain"))}</p>\n',
        '<form method="get" class="picker">\n',
        f'<input type="hidden" name="locale" value="{locale}">\n',
        f"<label>{escape(phrase(locale, 'view.suspend.reason'))} "
        f'<input type="text" name="reason" size="44" '
        f'value="{escape(reason)}"></label>\n',
        f'<button type="submit">{escape(phrase(locale, "view.suspend.show"))}'
        "</button>\n",
        "</form>\n",
    ]
    if error:
        body.append(f'<p class="empty">{escape(error)}</p>\n')
    elif reason:
        snippet = suspension_snippet(case_id, reason)
        body.append(f'<pre class="snippet">{escape(snippet)}</pre>\n')
        hint = phrase(locale, "view.copy_snippet")
        body.append(f'<p class="note">{escape(hint)}</p>\n')
    return _document(title, locale, "".join(body))


def locale_of(
    raw: Mapping[str, Sequence[str]] | None, default: Locale = "en"
) -> Locale:
    """The requested locale, or the default.

    `en` by default because this is a developer's screen, not a document: the
    mandatory `--locale` of `report` exists because a customer did not choose
    English, and nobody receives this page.
    """
    if not raw:
        return default
    values = raw.get("locale") or ()
    candidate = values[0] if values else ""
    return candidate if candidate in LOCALES else default  # pyright: ignore[reportReturnType]


# --------------------------------------------------------------------------- #
# 5. A view another package added
# --------------------------------------------------------------------------- #


def extension_page(name: str, body: str, *, locale: Locale, suite: str) -> str:
    """The body a view returned, in digline's document: the sheet, the bar.

    The view escapes what it puts in `body` (ADR 0061 §5); this escapes the
    name, which is the page's title. The server adds the menu and its headers.
    """
    return screen(name, body, locale=locale, suite=suite, here=name)


def screen(title: str, body: str, *, locale: Locale, suite: str, here: str) -> str:
    """A body already rendered, in digline's document: the sheet and the bar.
    `title` is escaped here; `body` is markup its caller escaped."""
    bar = nav(locale, here=here, suite=suite)
    return _document(title, locale, f"{bar}{body}", wide=True)


# --------------------------------------------------------------------------- #
# 6. A partial measurement launched from the page, under --allow-run
# --------------------------------------------------------------------------- #


@dataclass(frozen=True, slots=True)
class LaunchForm:
    """What the form that plans a partial measurement offers (ADR 0081 §3).

    `cases` are the cases the suite declares and does not hold suspended, in
    its order: a suspended case is refused by `Suite.partial`, so it is not
    offered. `samples` is the suite's own count, said beside the field.
    `max_cost` is the server's ceiling, said and never a field. `base` is the
    command line's words before the form's fields, `digline run --suite …`
    with the ceiling and the options that move where it looks, which the line
    under the button starts from (ADR 0061 §2)."""

    cases: tuple[str, ...]
    samples: int
    max_cost: float
    base: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LaunchState:
    """The run this page launched, as its state page says it.

    `state` is `none` before any launch, `running`, then `done`, `stopped`
    where the ceiling stopped it, or `failed`. `said` is the ceiling's
    sentence or the refusal's; `resume` the command that finishes a stopped
    run; `diff_against` the newest other partial measurement at the same
    samples and configuration, empty where there is none. No verdict and no
    exit code are among the fields: a partial measurement decides nothing
    (ADR 0081 §6)."""

    state: str
    cases: int = 0
    samples: int = 0
    command: str = ""
    run_key: str = ""
    said: str = ""
    resume: str = ""
    diff_against: str = ""
    #: Whether the checks it asks are a proposal's, which `command` does not
    #: ask: no command line measures a proposal. (ADR 0081, Consequences)
    proposal: bool = False


def launch_words(
    base: Sequence[str], cases: Sequence[str], samples: str, min_agreement: str
) -> list[str]:
    """The command a launch runs: `base`, each case chosen, and the samples
    and the floor where given, in the form's order."""
    words = list(base)
    for case in cases:
        words += ["--case", case]
    if samples:
        words += ["--samples", samples]
    if min_agreement:
        words += ["--min-agreement", min_agreement]
    return words


def _command_under(base: Sequence[str], words: Sequence[str], locale: Locale) -> str:
    """The line under a button: the command that does the same, which the
    page's script keeps equal to the form where it runs (ADR 0061 §2, §7)."""
    return (
        f'<pre class="snippet command" data-base="{escape(shlex.join(base))}">'
        f"{escape(shlex.join(words))}</pre>\n"
        f'<p class="note">{escape(phrase(locale, "view.command.note"))}</p>\n'
    )


def command_of_the_suite(
    base: Sequence[str], words: Sequence[str], locale: Locale
) -> str:
    """The line under a button that measures a proposal: the same cases and
    samples with the suite's checks, said as not the same thing, because no
    command line measures a proposal. (ADR 0081, Consequences)"""
    return (
        f'<p class="note">{escape(phrase(locale, "view.bench.command"))}</p>\n'
        f'<pre class="snippet command" data-base="{escape(shlex.join(base))}">'
        f"{escape(shlex.join(words))}</pre>\n"
    )


def _usd(value: float) -> str:
    return f"{value:g}"


def launch_fields(form: LaunchForm, locale: Locale) -> str:
    """What every form that plans a run asks: the cases, the samples, and the
    floor where these samples cannot reach the suite's."""
    boxes = "".join(
        "<label>"
        f'<input type="checkbox" name="case" value="{escape(case)}" '
        f'data-flag="--case" data-value="{escape(case)}"> '
        f"{escape(case)}</label>\n"
        for case in form.cases
    )
    return (
        f'<input type="hidden" name="locale" value="{locale}">\n'
        f"<fieldset><legend>{escape(phrase(locale, 'view.launch.cases'))}</legend>\n"
        f"{boxes}</fieldset>\n"
        "<label>"
        f"{escape(phrase(locale, 'view.launch.samples', samples=form.samples))} "
        '<input type="text" inputmode="numeric" name="samples" '
        'data-flag="--samples" value=""></label>\n'
        f"<label>{escape(phrase(locale, 'view.launch.min_agreement'))} "
        '<input type="text" name="min_agreement" data-flag="--min-agreement" '
        'value=""></label>\n'
    )


def _launch_form(form: LaunchForm, locale: Locale) -> str:
    """The form under the runs. Its button plans the run and calls nothing; the
    page it leads to says what the run will be."""
    return (
        '<section class="launch">\n'
        f"<h2>{escape(phrase(locale, 'view.launch.title'))}</h2>\n"
        f'<p class="note">{escape(phrase(locale, "view.launch.intro"))}</p>\n'
        '<form method="post" action="/run" data-writes>\n'
        f"{launch_fields(form, locale)}"
        f'<button type="submit">{escape(phrase(locale, "view.launch.button"))}'
        "</button>\n"
        f"{_command_under(form.base, form.base, locale)}"
        "</form>\n"
        '<p class="note">'
        f"{escape(phrase(locale, 'view.launch.ceiling', usd=_usd(form.max_cost)))}"
        "</p>\n"
        "</section>\n"
        '<script src="/static/chart.js"></script>\n'
    )


def probe_page(
    *,
    suite: str,
    locale: Locale,
    plan: str,
    partial: str,
    estimate: str,
    max_cost: float,
    base: Sequence[str],
    cases: Sequence[str],
    samples: str,
    min_agreement: str,
    proposal: tuple[str, Sequence[int]] | None = None,
) -> str:
    """What the run will be, before any call: the plan of calls, what this
    measurement is, the estimate in the words *an estimate, not a ceiling*,
    and the server's ceiling. Its form carries the choice back unchanged and
    asks for the count of calls to the target, typed: the run starts only
    when it matches the plan (ADR 0081 §4, ADR 0011 §2). The field is served
    empty, because a count the page filled in would be a count nobody typed.
    `plan`, `partial` and `estimate` are the sentences `digline run` prints
    before its first call. `proposal` is the file's digest and the checks of it
    chosen, carried back too, and the line under the button then says that it
    does not ask them."""
    hidden = "".join(
        f'<input type="hidden" name="case" value="{escape(case)}">\n' for case in cases
    )
    if samples:
        hidden += f'<input type="hidden" name="samples" value="{escape(samples)}">\n'
    if min_agreement:
        hidden += (
            '<input type="hidden" name="min_agreement" '
            f'value="{escape(min_agreement)}">\n'
        )
    if proposal is not None:
        drawn, checks = proposal
        hidden += f'<input type="hidden" name="proposal" value="{escape(drawn)}">\n'
        hidden += "".join(
            f'<input type="hidden" name="check" value="{number}">\n'
            for number in checks
        )
    words = launch_words(base, cases, samples, min_agreement)
    title = phrase(locale, "view.probe.title")
    body = (
        nav(locale, here="run", suite=suite)
        + f"<h1>{escape(title)}</h1>\n"
        + f"<p>{escape(phrase(locale, 'view.probe.plan'))}</p>\n"
        + f'<p class="plan">{escape(plan)}</p>\n'
        + (f'<p class="note">{escape(partial)}</p>\n' if partial else "")
        + f"<p>{escape(phrase(locale, 'view.probe.estimate'))}</p>\n"
        + f'<p class="estimate">{escape(estimate)}</p>\n'
        + '<p class="note">'
        + escape(phrase(locale, "view.probe.ceiling", usd=_usd(max_cost)))
        + "</p>\n"
        + '<form method="post" action="/run">\n'
        + f'<input type="hidden" name="locale" value="{locale}">\n'
        + hidden
        + f"<label>{escape(phrase(locale, 'view.probe.count'))} "
        + '<input type="text" inputmode="numeric" name="calls" value=""></label>\n'
        + f'<button type="submit">{escape(phrase(locale, "view.probe.button"))}'
        + "</button>\n"
        + (
            _command_under(base, words, locale)
            if proposal is None
            else command_of_the_suite(base, words, locale)
        )
        + "</form>\n"
    )
    return _document(title, locale, body, wide=True)


def launch_page(state: LaunchState, *, suite: str, locale: Locale) -> str:
    """The state of the run this page launched: running, then the run alone
    and a diff against the newest partial measurement at the same samples, or
    where the ceiling stopped it and the command that finishes it, which the
    page does not run (ADR 0081 §5, §6). No verdict and no exit code."""
    title = phrase(locale, "view.run.title")
    parts: list[str] = [
        nav(locale, here="run", suite=suite),
        f"<h1>{escape(title)}</h1>\n",
    ]
    if state.state == "none":
        parts.append(
            f'<p class="empty">{escape(phrase(locale, "view.run.none"))}</p>\n'
        )
    elif state.state == "running":
        said = phrase(
            locale, "view.run.running", cases=state.cases, samples=state.samples
        )
        parts.append(f"<p>{escape(said)}</p>\n")
    elif state.state == "done":
        parts.append(
            f"<p>{escape(phrase(locale, 'view.run.done', run_key=state.run_key))}</p>\n"
            f'<p><a href="/compare?run={escape(state.run_key)}&amp;locale={locale}">'
            f"{escape(phrase(locale, 'view.run.alone'))}</a></p>\n"
        )
        if state.diff_against:
            said = phrase(locale, "view.run.diff", run_key=state.diff_against)
            parts.append(
                f'<p><a href="/compare?run={escape(state.run_key)}'
                f"&amp;against={escape(state.diff_against)}&amp;locale={locale}"
                f'">{escape(said)}</a></p>\n'
            )
        else:
            parts.append(
                f'<p class="note">{escape(phrase(locale, "view.run.no_diff"))}</p>\n'
            )
    elif state.state == "stopped":
        parts.append(
            f"<p>{escape(phrase(locale, 'view.run.stopped', said=state.said))}</p>\n"
            f"<p>{escape(phrase(locale, 'view.run.resume'))}</p>\n"
            f'<pre class="snippet command">{escape(state.resume)}</pre>\n'
        )
    else:
        failed = phrase(locale, "view.run.failed", why=state.said)
        parts.append(f'<p class="warn">{escape(failed)}</p>\n')
    if state.command and state.proposal:
        parts.append(
            f'<p class="note">{escape(phrase(locale, "view.bench.command"))}</p>\n'
        )
    if state.command:
        parts.append(f'<pre class="snippet command">{escape(state.command)}</pre>\n')
    parts.append(f'<p class="note">{escape(phrase(locale, "view.run.note"))}</p>\n')
    return _document(title, locale, "".join(parts), wide=True)
