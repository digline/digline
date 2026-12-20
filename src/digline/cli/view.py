"""`digline view`: the four screens over `.digline/`, served locally, and the
recorder's three views beside them.

Transport only. Every screen is a pure function in `digline.report.pages`,
so what is tested is the page and not the socket, and what is served can never
disagree with what `digline report` writes to a file. The recorder's views are
pure functions too, in `digline.cli.recorder_pages`, over the structures the
commands' own host functions return (ADR 0061 §1). Views other packages
declare in `digline.views` are served at `/x/<name>/`, read-only, in the same
document (ADR 0061 §5).

Six properties are deliberate:

- **Loopback, and nowhere else.** It binds 127.0.0.1, and there is no option
  to bind anything else: `--host` went with ADR 0061 §4.1.
- **Nothing inline.** Every response carries `POLICY`: the sheet and the
  scripts come from this server's own files, and no page carries a style or a
  script inline (ADR 0061 §4.4).

- **No state of its own.** It reads the store and holds nothing between
  requests — not a session, not a preference, not a cache. Restarting it loses
  nothing because there was nothing to lose.
- **Nothing here writes, unless `--allow-promote` was typed.** On the default
  server `/promote` is not a route: a POST to it gets the 404 any unknown path
  gets, and no row offers a button. With the flag it is the route it always
  was, writing exactly what `digline promote` writes, through the same
  `promote_baseline` with the same refusals.

  **The default is the refusing one, and the asymmetry is why.** Forgetting the
  flag costs a restart — the header names it. Forgetting a `--read-only` would
  cost an unreviewed baseline, silently, which is the whole of what the
  perimeter exists to prevent. (ADR 0032 §1)
- **The request does not get to say who this server is.** Binding to loopback is
  not enough: any page in the developer's browser can reach `localhost`, and the
  reading routes need no credential at all. So `Host` is
  checked against the address this server actually bound to, on **every** route,
  and `Origin` is checked against that same known value.

  **This used to read "`Origin` is checked on that route ... five lines close
  the category", and that sentence was wrong for the life of the project.**
  Those five lines compared `Origin` with the request's own `Host` header —
  two values describing one request. A page served from a hostname its author
  controls that resolves to the loopback address is same-origin with this
  server, so the comparison agreed and one request read the whole store or
  promoted a baseline. The claim is recorded here rather than deleted because a
  confident docstring is why nobody looked again: the code was one defect, and
  the sentence telling everyone it was handled was the other.
- **The server that promotes, promotes for one browser.** `--allow-promote`
  decides that this server may write; it cannot decide *who* is asking, and a
  person's `digline view --allow-promote` answered a `curl` from any shell on
  the machine — an agent's included — with no `Origin` and nothing else. So
  that server mints a **launch key** when it starts: random, held in memory,
  never written, never configurable. It reaches a browser once, on the address
  the startup line prints, and is **spent** there: the browser gets a second
  secret as a cookie, and `/promote` refuses a request without that. (ADR 0033
  §11: the address reaches the browser's history, and a key that still worked
  there would promote for whoever read the file.) The flag stays the only
  control a person operates — the key is how the flag's decision stays with
  the person who made it, not a second thing to set. (ADR 0033)
"""

from __future__ import annotations

import hmac
import secrets
import shlex
import threading
import urllib.parse

# `collections.abc.Set` is the read-only set protocol — the abstract one, not
# the builtin `set`. Aliased because the bare name reads as the builtin at every
# use site, and `serve()` deliberately passes a mutable set it fills after the
# bind while the handler only ever reads it.
from collections.abc import Callable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from dataclasses import dataclass, field
from dataclasses import replace as dataclasses_replace
from email.message import Message
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import EntryPoint, entry_points
from importlib.resources import files
from pathlib import Path
from types import ModuleType

from digline.cli import recorder_pages
from digline.cli.output import flush, say
from digline.core import RefusedError, Run, key_of
from digline.core.asked import unpairable
from digline.host import (
    REFUSALS,
    Planned,
    ProposalFile,
    SuiteRuns,
    UsageError,
    change_numbers,
    compared,
    count_refusal,
    found_proposal,
    import_elect,
    import_listing,
    imported_since,
    left_out_parts,
    promote_priced,
    promotion_refusal,
    proposal_places,
    read_proposal,
    record_compare,
    recorder_status,
    rejected_of,
    revise,
    revise_file,
    run_planned,
    suggest_lines,
    suite_file_of,
    suite_runs,
    suite_state,
    suites_of,
    switch_off,
    switch_on,
    utc_now_iso,
    where,
)
from digline.host.measure import JournallingStore
from digline.report import (
    SHEET,
    Locale,
    MenuEntry,
    View,
    ViewContext,
    case_history,
    escape,
    pages,
)
from digline.report.pages import VIEW_PORT
from digline.report.partial import partial_line
from digline.report.render import accepted_fact, excluded_fact
from digline.report.views import GROUP, NAME, address
from digline.run import Suite
from digline.run.driver import CostCeilingReached
from digline.run.suite import judged_names
from digline.store import PathRefusedError, ResultStore, RunRef, checked_name

__all__ = [
    "Extension",
    "Launch",
    "ViewHandler",
    "cookie_values",
    "installed_extensions",
    "serve",
]

# `_ROUTES` used to stand here, a tuple commented *"everything this server
# answers"*, with zero readers anywhere in the tree and two routes missing —
# `do_GET` dispatches on literals and serves `/case/` and `/suspend/`, neither
# of which it listed. A list that describes the server incorrectly and is
# consulted by nothing is worse than no list: it is where a change lands that
# reads correctly in review and does nothing. ADR 0032 §2 gave it the choice of
# becoming the real dispatch table or going; it goes. The routes are the
# `if` chain in `do_GET`, which is the only thing that was ever true.


#: The one address this server binds. `--host` is gone: a page that will
#: write the recorder's switch and a suite's cases must not be one flag away
#: from another network (ADR 0061 §4.1, closing ADR 0032 §4a's finding). It
#: took the wildcard binds with it, and the exception `_is_self` made for them.
HOST = "127.0.0.1"

#: What every response says a browser may load and run: this server's own
#: sheet and scripts, nothing inline, nothing from elsewhere, no frame, no image
#: (ADR 0061 §4.4). A page that carried an inline style or script would be
#: broken by this line, and `tests/test_view_policy.py` parses every page the
#: server sends to hold that none does.
POLICY = (
    "default-src 'none'; style-src 'self'; script-src 'self'; "
    "form-action 'self'; frame-ancestors 'none'"
)

#: The `Referrer-Policy` every response carries. `same-origin`, measured
#: 2026-11-04 in HeadlessChrome 156 on a same-origin form POST: under
#: `no-referrer` the browser sends `Origin: null`, which the origin check
#: refuses, so no form on any page could write; under `same-origin` it sends
#: the page's own origin, and to any other origin no referrer at all, which is
#: what kept a run key in an address from leaving with a link (ADR 0061 §4.4,
#: as noted 2026-11-04). `strict-origin-when-cross-origin` also sends the
#: origin, and sends it to other origins too: the stricter of the two is this.
REFERRER_POLICY = "same-origin"

#: Where the views other packages declare are served, one name each.
EXTENSION_PREFIX = "/x/"


def _package_file(name: str) -> str:
    """A file shipped in `digline.report`'s `static/`, read when it is asked
    for: the server holds nothing between requests."""
    return files("digline.report").joinpath("static", name).read_text(encoding="utf-8")


#: The server's own files, by address: the one sheet, uPlot (MIT, its licence
#: beside it in the package) and digline's one script (ADR 0061 §7). The
#: dispatch reads this table, and a path that is not in it is not served.
STATIC: Mapping[str, Callable[[], tuple[str, str]]] = {
    pages.SHEET_ADDRESS: lambda: ("text/css", SHEET),
    "/static/uPlot.iife.min.js": lambda: (
        "text/javascript",
        _package_file("uPlot.iife.min.js"),
    ),
    "/static/chart.js": lambda: ("text/javascript", _package_file("chart.js")),
}


@dataclass(frozen=True)
class Extension:
    """A view another package declared: its name, its distribution, and how to
    load it. Built from the installed metadata without importing anything."""

    name: str
    package: str
    load: Callable[[], object] = field(repr=False)


def _entry_points() -> Sequence[EntryPoint]:
    """Every entry point in `digline.views`, read from the installed metadata.

    One function, so a test can replace it and declare a view without
    installing a package, as `tests/test_registry.py` does for targets.
    """
    return tuple(entry_points(group=GROUP))


def installed_extensions() -> dict[str, Extension]:
    """The views installed packages declare, by name, refused when the server
    starts if a name is not one `NAME` allows or two share one, every
    offender named (ADR 0061 §5)."""
    found: dict[str, list[EntryPoint]] = {}
    for entry in _entry_points():
        found.setdefault(entry.name, []).append(entry)
    problems: list[str] = []
    for name, entries in sorted(found.items()):
        owners = ", ".join(sorted(_package_of(entry) for entry in entries))
        if not NAME.fullmatch(name):
            problems.append(
                f"{name!r} from {owners}: a view's name is lowercase letters, "
                "digits and hyphens, because it is its address"
            )
        elif len(entries) > 1:
            problems.append(f"{name!r} is declared by more than one entry: {owners}")
    if problems:
        raise RefusedError(
            f"refused: the entry point group {GROUP} declares views digline view "
            "cannot serve: " + "; ".join(problems)
        )
    return {
        name: Extension(name=name, package=_package_of(entry), load=entry.load)
        for name, (entry,) in found.items()
    }


def _package_of(entry: EntryPoint) -> str:
    """The distribution that declared `entry`, or its module where the metadata
    does not say."""
    dist = entry.dist
    return dist.name if dist is not None else entry.module


#: The query parameter that carries the launch key on the printed address, once.
LAUNCH = "launch"

#: The largest `POST /promote` body this server reads. The form is two run keys
#: and a locale, well under 200 bytes, so 4 KiB is twenty times what a real one
#: needs. `Content-Length` was read and then honoured with no ceiling: one
#: request that declared a gigabyte held a thread reading for as long as the
#: caller kept sending, and a caller that sent less held it forever. Refused
#: before a byte of the body is read.
MAX_FORM_BYTES = 4096

#: Seconds a connection may take to send its request, and to take its answer.
#: `ThreadingHTTPServer` starts a thread per connection and, with the
#: stdlib's default of no timeout, a connection that opened and then went quiet
#: held its thread for the life of the server: every such caller was one more
#: thread nobody would ever reclaim. A browser on loopback sends a request in
#: milliseconds; thirty seconds leaves room for anything slower that is still a
#: person.
REQUEST_TIMEOUT_S = 30.0


def launch_cookie(port: int) -> str:
    """The cookie's name, which carries the port.

    A browser keeps cookies by host and **not by port**, so two views on one
    machine — two suites, two terminals — would otherwise overwrite each other's
    key, and the first person would find their server refusing them after the
    second one started.
    """
    return f"digline-view-{port}"


#: What a reload hands back: the suite, the module it was loaded from, and the
#: declared-price digest of its target.
Loaded3 = tuple[Suite, ModuleType | None, str]


class LiveSuite:
    """The suite a server reads, loaded again when its files change.

    A server started with `--suite` used to load the suite once, at launch, and
    then describe that suite for as long as it ran: a `[capture]` written while
    it was up read as *no suite yet*, and a case imported from its own page
    read as none. A person who edits a suite does not expect to restart the
    page that shows it.

    **Loaded again when a file beside the suite changes, not at every request.**
    Measured on two projects of a user pass, a load costs about a millisecond
    once the suite's own imports are cached (median 0.88 ms for a `suite.toml`,
    1.04 ms for a `suite.py`), and the first load of that `suite.py` took 3.2 s.
    The cost is not what decides: loading a `suite.py` executes the user's
    module, and a module with a side effect would perform it on every page, the
    reason `_load` in the command loads once. So the signature is the name, the
    modification time and the size of each file in the suite file's directory,
    one `stat` each per request: the suite, its cases files and its capture
    file sit there in every layout the documentation shows. A file the suite
    imports from elsewhere is not watched.

    A reload that fails keeps nothing stale: it raises, and the page says why,
    as the command would.
    """

    def __init__(
        self, first: Loaded3, *, watched: Path | None, load: Callable[[], Loaded3]
    ) -> None:
        self._load = load
        self._watched = watched
        self._lock = threading.Lock()
        self._current = first
        self._signature = self._sign()

    def _sign(self) -> tuple[tuple[str, int, int], ...]:
        if self._watched is None or not self._watched.is_dir():
            return ()
        found: list[tuple[str, int, int]] = []
        for entry in sorted(self._watched.iterdir()):
            if entry.is_file():
                stat = entry.stat()
                found.append((entry.name, stat.st_mtime_ns, stat.st_size))
        return tuple(found)

    def current(self) -> Loaded3:
        """The suite as its files are now: the one held, or a fresh load when
        a file beside it changed since the last."""
        with self._lock:
            signature = self._sign()
            if signature != self._signature:
                self._current = self._load()
                self._signature = signature
            return self._current


@dataclass(frozen=True, slots=True)
class Launchable:
    """A partial measurement planned for the page, with what its run needs:
    the store it is written to, the modules the suite's import left
    unchecked, and the root the gate's marker goes under. Built by the front
    end that started the server, as `digline run` builds its own."""

    planned: Planned
    store: JournallingStore
    modules_unchecked: tuple[str, ...]
    marker_root: Path
    #: How many cases the suite declares, for the line that says what this
    #: measurement is: *1 of 4 cases*.
    declared: int


@dataclass(frozen=True, slots=True)
class ProposalChoice:
    """Which checks of the proposal a form chose, by their number in the file,
    and the digest of the file its page showed. (ADR 0081 §9)"""

    drawn: str
    checks: tuple[int, ...]


#: How a front end plans a partial measurement for the page: the cases, the
#: samples, the floor, as the form carries them, and the checks of a proposal
#: where the form chose some. It loads the suite as it
#: stands, the way `digline run` would, and raises what `Suite.partial` and
#: the readers of a suite's files refuse.
Planner = Callable[
    [Sequence[str], "int | None", "str | None", "ProposalChoice | None"], Launchable
]


class Runner:
    """The runs one server launches from its page: one at a time, each under
    the server's ceiling, in a thread of their own (ADR 0081 §5, §6).

    **The ceiling is the server's, `--max-cost`, and nothing a request
    carries reaches it.** A form that names one is refused before anything
    is read. **One run at a time**: a second launch while one is in flight is
    refused by name, and the page that says the state is `/run`.

    The suite's code runs inside this process. What it prints reaches
    standard error, because the whole command runs under `own_stdout`
    (decision 9, ADR 0043 §8); a refusal or a crash in it reaches the state
    page as a sentence, never as a connection closed with no answer.
    """

    def __init__(
        self,
        *,
        max_cost: float,
        plan: Planner,
        base: Sequence[str],
        finishing: Callable[[str], str],
    ) -> None:
        self.max_cost = max_cost
        self.plan = plan
        #: The command line's words before a form's fields: `digline run
        #: --suite …`, the ceiling, and the options that move where it looks.
        self.base = tuple(base)
        self._finishing = finishing
        self._lock = threading.Lock()
        self._state: pages.LaunchState = pages.LaunchState(state="none")

    def state(self) -> pages.LaunchState:
        with self._lock:
            return self._state

    def start(self, launchable: Launchable, *, command: str) -> bool:
        """Start `launchable` in a thread, or `False` where one is in flight."""
        plan = launchable.planned.plan
        with self._lock:
            if self._state.state == "running":
                return False
            self._state = pages.LaunchState(
                state="running",
                cases=plan.cases,
                samples=plan.samples,
                command=command,
                proposal=_of_a_proposal(launchable),
            )
        thread = threading.Thread(
            target=self._run,
            args=(launchable, command),
            name="digline-view-run",
            # A server stopped with ctrl-c does not wait for a run: its
            # journal holds what was paid for, and `--resume` finishes it.
            daemon=True,
        )
        thread.start()
        return True

    def _run(self, launchable: Launchable, command: str) -> None:
        prepared = launchable.planned.prepared
        plan = prepared.plan
        base = pages.LaunchState(
            state="running",
            cases=plan.cases,
            samples=plan.samples,
            command=command,
            proposal=_of_a_proposal(launchable),
        )
        try:
            measured = run_planned(
                launchable.planned,
                store=launchable.store,
                marker_root=launchable.marker_root,
                modules_unchecked=launchable.modules_unchecked,
                max_cost=self.max_cost,
            )
        except CostCeilingReached as stopped:
            # ADR 0064 §2's stop, and the command that finishes it, said and
            # never run: a resume spends money, and the page asks for that
            # count anew. (ADR 0081 §5)
            key = key_of(prepared.created_at, prepared.header.config_hash)
            ended = dataclasses_replace(
                base, state="stopped", said=str(stopped), resume=self._finishing(key)
            )
        except Exception as exc:  # noqa: BLE001 — the page says it, whatever it is
            ended = dataclasses_replace(base, state="failed", said=str(exc))
        else:
            ended = dataclasses_replace(
                base,
                state="done",
                run_key=measured.ref.key,
                diff_against=_diff_against(
                    launchable.store, measured.ref.key, measured.run
                ),
            )
        with self._lock:
            self._state = ended


def _of_a_proposal(launchable: Launchable) -> bool:
    partial = launchable.planned.prepared.header.partial
    return partial is not None and partial.proposal is not None


def _diff_against(store: ResultStore, key: str, run: Run) -> str:
    """The newest other partial measurement of the same suite at the same
    samples and configuration, which `diff` pairs with this one, or empty.
    `diff` refuses two runs under two configurations (ADR 0008 §3), so a
    partial at the same samples under another floor is not offered."""
    if run.partial is None:
        return ""
    listed = suite_runs(store, run.tenant, run.suite, mint=None)
    found = [
        (other.created_at, other_key)
        for other_key, other in listed.runs
        if other_key != key
        and other.partial is not None
        and other.partial.samples == run.partial.samples
        and other.config_hash == run.config_hash
    ]
    return max(found)[1] if found else ""


@dataclass
class Launch:
    """One start's launch key, and the session it is traded for — once.

    **Spent on its first hand-over** (ADR 0033 §11). The printed address reaches
    the browser's history, a plaintext file every process of the user reads, and
    it gets there when the browser exits: measured, not on disk for the first
    sixty seconds the browser ran. The hand-over happens the moment the address
    is opened. So a key that works once has opened its browser before any file
    holds it, and a key that worked for the server's life opened a second one
    for whoever read the file.

    **The cookie carries the session, never the key.** Otherwise a spent key in
    the history would still be a valid cookie: skip the hand-over, send it, and
    promote. The two secrets come from the same generator and serve different
    things — the key names a start, the session names a browser.
    """

    # Out of the repr, both: a dataclass prints its fields by default, so the
    # object that holds the secrets would hand them to any exception log, `%r`
    # or debugger that ever formats it. The bare `str` this replaced had no
    # such default. (0.21.1 delta-pass, D-1)
    key: str = field(repr=False)
    session: str = field(default="", repr=False)
    #: The name the person typed at the review, kept beside the session for
    #: as long as this start runs, and nowhere else: not in a file, a cookie
    #: or an address. Empty until a press wrote with one; a start again asks
    #: for it again. (ADR 0066 §3)
    reviewer: str = field(default="", repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @classmethod
    def minted(cls) -> Launch:
        return cls(key=secrets.token_urlsafe(32))

    def trade(self, offered: str) -> str:
        """`issued`, `spent` or `foreign` — and on `issued`, `session` is set.

        Under a lock, because `ThreadingHTTPServer` answers two hand-overs on two
        threads and only one of them may win the key.
        """
        with self._lock:
            if not hmac.compare_digest(
                offered.encode("utf-8"), self.key.encode("utf-8")
            ):
                return "foreign"
            if self.session:
                return "spent"
            self.session = secrets.token_urlsafe(32)
            return "issued"

    def remember(self, name: str) -> None:
        """Keep the name a press wrote with, in place of the one before."""
        with self._lock:
            self.reviewer = name

    def admits(self, value: str) -> bool:
        """Whether `value` is the session this start issued. Before the hand-over
        there is none, and nothing is admitted."""
        session = self.session
        return bool(session) and hmac.compare_digest(
            value.encode("utf-8"), session.encode("utf-8")
        )


def cookie_values(headers: Message, name: str) -> list[str]:
    """Every value the request sends under the cookie `name`, read pair by pair.

    Not `http.cookies.SimpleCookie`: it stops at the first value it cannot
    parse — a JSON value, a space — so a cookie another app on the same host had
    set before ours hid ours, and the person who *had* opened the address was
    told they had not (ADR 0033 §11, K-3). A browser sends every cookie of the
    host, whoever set it, so what this reads has to survive other people's.
    """
    found: list[str] = []
    for header in headers.get_all("Cookie") or []:
        for pair in header.split(";"):
            key, sep, value = pair.strip().partition("=")
            if sep and key.strip() == name:
                found.append(value.strip())
    return found


def self_netlocs(host: str, port: int) -> frozenset[str]:
    """The `Host` values that name this server, derived from where it bound.

    `localhost` and the loopback literals are in the set beside the configured
    address because a browser sends whichever the developer typed, and all of
    them reach the same socket when the bind is loopback.

    The port is part of every entry: `Host` carries it, and a set without it
    would accept the right name at the wrong port — which is a different server
    on the same machine.
    """
    names = {host, "localhost", "127.0.0.1", "[::1]"}
    return frozenset(f"{name}:{port}" for name in names)


def _is_self(netloc: str, known: AbstractSet[str]) -> bool:
    """Whether `netloc` names this server: one of the names it bound to.

    This check exists to stop a request whose `Host` is a **name** an attacker
    controls: pointing a name at the loopback address is what makes their page
    same-origin with this server.
    """
    return netloc in known


def _allowed_origin(origin: str, known: AbstractSet[str]) -> bool:
    """Whether a request carrying this `Origin` may be acted on.

    A browser sends `Origin` on cross-site posts, so a page on any site the
    developer happens to have open could otherwise promote a baseline. The rule
    is the conservative one: no `Origin` at all is allowed — that is a curl or
    an old browser, neither of which is the attack — but an `Origin` that is
    not ours is refused rather than ignored.

    **That door is only safe because another one is shut behind it.** A caller
    with a shell *is* an attack on the flagged server — an agent's `curl`
    promoted a person's baseline through exactly this `return True` — and what
    refuses it is the launch key, which `curl` does not have. The origin check
    stops a page; the key stops a process. (ADR 0033 §2)

    **It is compared with what this server knows itself to be**, never with the
    request's own `Host`. That comparison was the defect: both headers describe
    one request, so it asked the sender whether the sender was allowed.
    """
    if not origin:
        return True
    return _is_self(urllib.parse.urlparse(origin).netloc, known)


#: Each locale as a 303's `Location` writes it, from the closed list.
_LOCALE_PARAMETER: dict[str, str] = {"en": "en", "it": "it"}


class ViewHandler(BaseHTTPRequestHandler):
    """One request, one page. Constructed per request by `http.server`."""

    server_version = "digline-view"
    sys_version = ""
    #: Read by `StreamRequestHandler.setup()`, which puts it on the socket: every
    #: read and write on this connection then raises `TimeoutError` past it.
    #: While the request line and headers are read, the stdlib catches that and
    #: closes the connection; while the body is read, `do_POST` answers 408.
    timeout = REQUEST_TIMEOUT_S

    def __init__(
        self,
        *args: object,
        suite: Suite | None = None,
        store: ResultStore,
        pricing: str = "",
        known: AbstractSet[str] = frozenset(),
        launch: Launch | None = None,
        promote: bool = True,
        allow_record: bool = False,
        extensions: Mapping[str, Extension] | None = None,
        root: str = "",
        module: ModuleType | None = None,
        suite_arg: str = "",
        live: LiveSuite | None = None,
        tenant: str = "",
        runner: Runner | None = None,
        **kwargs: object,
    ) -> None:
        #: The suite as it stood when this request began: `live` refreshes it
        #: at the start of each request, from the files beside it. `None` on a
        #: server started without `--suite`, which serves the tenant's pages
        #: alone and never reads it.
        self._suite = suite
        self.live = live
        #: The tenant every page is about: the suite's, or the one a server
        #: started without a suite was given.
        self.tenant = tenant or (suite.tenant if suite is not None else "")
        self.store = store
        #: The module the suite was loaded from, which says where its capture
        #: file is when the suite names it relative to its own file.
        self.module = module
        #: Whether this server writes the recorder's switch and a suite's
        #: cases: `--allow-record` was typed, and there is a key for it to
        #: answer to. Like promotion, **one fact read twice**, by the page that
        #: draws the forms and by `do_POST` that finds the routes (ADR 0061
        #: §4, ADR 0032 §1-2).
        self.allow_record = allow_record and launch is not None
        #: `--suite` as the person gave it, which the line under a button
        #: repeats, so the command it shows is the one they would type.
        self.suite_arg = suite_arg
        #: The views other packages declared, by name, read when the server
        #: started and loaded only when one is asked for (ADR 0061 §5).
        self.extensions: Mapping[str, Extension] = extensions or {}
        #: The directory that holds `.digline/`, as a view's context carries it.
        self.root = root
        #: The key this start minted and the session it was traded for, or
        #: `None` on the server that does not promote. **There is no separate
        #: switch beside it**: a server that promotes without a key cannot be
        #: constructed, so the key cannot become the optional half of two
        #: controls. (ADR 0033)
        self.launch = launch
        #: Whether this server promotes at all — **one fact, read twice**: the
        #: page asks it to decide whether to draw a button, and `do_POST` asks
        #: it to decide whether `/promote` exists. Two decisions computed
        #: separately is a page that eventually offers a button the route
        #: rejects. Empty by default is the same asymmetry as the flag's: the
        #: cheap mistake is the one a default should make. (ADR 0032 §1-2)
        #: `promote` is false on a server started with `--allow-record` alone,
        #: where the key serves the recorder's writes and not promotion.
        self.allow_promote = launch is not None and promote
        #: The runs this server launches, under `--allow-run`, or `None`:
        #: **one fact read twice** again, by the runs page that draws the form
        #: and by `do_POST` that finds `/run`, and only with a key to answer
        #: to and a suite to measure (ADR 0081 §1, §2).
        self.runner = runner if launch is not None and suite is not None else None
        #: The netlocs that name this server, from where it bound — not from
        #: anything the request says. `serve()` computes them once.
        self.known = known
        #: The declared-price digest of the target this view promotes for, so a
        #: promotion from the browser checks the same hash the CLI does.
        #: (ADR 0022 §5)
        self.pricing = pricing
        # `BaseHTTPRequestHandler.__init__` handles the request, so every
        # attribute this class needs must be set before calling it.
        super().__init__(*args, **kwargs)  # pyright: ignore[reportArgumentType]

    @property
    def suite(self) -> Suite:
        """The suite this server serves. Only the pages of a server started
        with `--suite` read it; a server started without one routes to the
        tenant's pages before any of them is reached."""
        if self._suite is None:
            raise RefusedError(
                "this page belongs to a suite, and digline view was started "
                "without --suite: start it with --suite and the suite's file"
            )
        return self._suite

    def _refresh(self) -> bool:
        """The suite as its files stand now, for the rest of this request; a
        suite that no longer loads is said on the page, and nothing stale is
        served in its place."""
        if self.live is None:
            return True
        try:
            self._suite, self.module, self.pricing = self.live.current()
        except Exception as exc:  # noqa: BLE001 — the page says it, whatever it is
            self._error(400, f"the suite no longer loads: {exc}")
            return False
        return True

    # -- plumbing ----------------------------------------------------------- #

    def log_message(self, format: str, *args: object) -> None:
        """Silent by default. A view left open all afternoon should not fill a
        terminal the developer is also using for the CLI."""

    def _send(self, status: int, body: str, *, content_type: str = "text/html") -> None:
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        # Nothing here is cacheable: the store changes under the page whenever
        # the developer runs the suite in the terminal next door.
        self.send_header("Cache-Control", "no-store")
        self._policy()
        self.end_headers()
        self.wfile.write(payload)

    def _policy(self) -> None:
        """The headers every response carries, whatever it answers.

        Styles and scripts from this server's own files and from nowhere else:
        nothing inline, no other origin, no frame, no image. With nothing inline
        on any page, a markup a run or a view smuggled in has nothing to run
        (ADR 0061 §4.4). `nosniff` keeps a browser from reading a page as a
        script, and `REFERRER_POLICY` keeps a run key in an address from
        leaving with a link to anywhere but this server, while a form posted
        here still says where it came from.
        """
        self.send_header("Content-Security-Policy", POLICY)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", REFERRER_POLICY)

    def _page(self, document: str, *, locale: Locale, here: str = "") -> None:
        """A screen, with the recorder's views and those other packages added
        in its menu."""
        self._send(
            200, pages.with_menu(self._screens(document, here, locale), self._menu())
        )

    def _screens(self, document: str, here: str, locale: Locale) -> str:
        if self._suite is None:
            return pages.with_tenant_screens(
                document, tenant=self.tenant, locale=locale, here=here
            )
        return pages.with_screens(
            document,
            tenant=self.suite.tenant,
            suite=self.suite.name,
            locale=locale,
            here=here,
        )

    def _menu(self) -> tuple[MenuEntry, ...]:
        if self._suite is None:
            # Another package's view is about a suite, and there is none here.
            return ()
        return tuple(
            MenuEntry(name=name, package=extension.package)
            for name, extension in sorted(self.extensions.items())
        )

    def _error(self, status: int, message: str) -> None:
        self._plain(status, message)

    def _plain(self, status: int, *paragraphs: str) -> None:
        # `escape`, the report's, and not `html.escape`: the second covers what
        # changes how a browser *parses* the page and leaves C0, C1 and the
        # bidi overrides alone, so a refusal quoting a committed baseline's
        # `promoted_at` wrote them raw — an RLO reversing the sentence that
        # names which key was found. Every other page already went through
        # this one; this was the page friction 59 added. (0.20.0 delta-pass,
        # F-2)
        body = "".join(f"<p>{escape(text)}</p>" for text in paragraphs)
        self._send(
            status,
            f"<!DOCTYPE html><html><body>{body}"
            '<p><a href="/">back</a></p></body></html>\n',
        )

    def _query(self) -> tuple[str, Mapping[str, Sequence[str]]]:
        parsed = urllib.parse.urlparse(self.path)
        return parsed.path, urllib.parse.parse_qs(parsed.query)

    # -- the launch key ------------------------------------------------------ #

    def _cookie(self) -> str:
        # The port the request arrived on, which is the one this server bound:
        # read off the socket because `server_address` is typed for every
        # address family, a Unix path included, and has no port to index.
        return launch_cookie(int(self.connection.getsockname()[1]))

    def _without_the_session(self, act: str = "promotes") -> str:
        """Why this request may not write, or empty when it may. `act` says
        what this server does for the browser that opened its address.

        **What the request carried, never what the browser did** (ADR 0033 §11,
        K-3). The server cannot see a browser; it sees a header. It used to say
        *"only from the browser that opened the address"* whenever the cookie
        did not match, and a foreign cookie that broke the parser made that
        sentence false for the one person it was addressed to.
        """
        assert self.launch is not None
        values = cookie_values(self.headers, self._cookie())
        if any(self.launch.admits(value) for value in values):
            return ""
        if not values:
            return (
                f"refused: this request carries no cookie from this server. It "
                f"{act} only for the browser that opened the address digline "
                "view printed when it started; a script or another browser has "
                "none."
            )
        return (
            "refused: this request's cookie was not issued by this start of "
            "digline view: it is from an earlier start, or not from this "
            "server. Open the address this start printed, or start it again."
        )

    def _hand_over(self, query: Mapping[str, Sequence[str]]) -> bool:
        """Turn the printed address into a cookie, and send the browser to `/`.

        True when the request was answered here. The key is checked, set as an
        `HttpOnly`, `SameSite=Strict` cookie, and the browser is sent to `/`
        **without** it — so the key does not sit in the address bar, and no
        page this server renders ever contains it. That last part is the whole
        of the design: every reading route answers anybody with a shell, so a
        key written into a page, a form or a link would be handed to exactly
        the caller it exists to refuse.

        **`Location` is the constant `/`, and that is the property, not a
        simplification: no header this server sends carries anything the
        request said.** It used to be the request's own path plus its
        re-encoded query, so `?locale=it` survived the hand-over. That was safe
        against response splitting, and the reasons were three facts about
        code this file does not own: `http.server` strips the request line's
        CR/LF and refuses a line whose CR splits it into extra words (400);
        `urlparse().path` does not decode `%0D%0A`; and `urlencode` re-encodes
        what `parse_qs` decoded. `send_header` itself checks nothing. And it
        was not safe against a *meaning*: `/\\evil.example` went out verbatim,
        and a browser reads that backslash as a slash — a redirect off the
        machine, reachable only with the key. A constant needs none of those
        facts to stay true. (ADR 0033 §2, CodeQL alert 89)

        On the server that does not promote there is nothing to hand over and
        the parameter is ignored: the header already says what that server is.
        """
        if LAUNCH not in query or self.launch is None:
            return False
        offered = query[LAUNCH][0] if query[LAUNCH] else ""
        outcome = self.launch.trade(offered)
        if outcome == "foreign":
            self._error(
                403,
                "refused: this address carries a launch key from another start "
                "of digline view. Open the address this start printed.",
            )
            return True
        if outcome == "spent":
            # The case §11 exists for: the address read back out of a browser's
            # history, or opened a second time. It opens one browser, once.
            # What the browser that opened it may do is what this server
            # does: a server that does not promote says nothing of promoting.
            # (P-1588; it said "Promote from the browser that opened it" on a
            # server started with --allow-record alone)
            if self.allow_promote and self.allow_record:
                act = (
                    "Promote, or write the recorder's switch and a suite's "
                    "cases, from the browser that opened it"
                )
            elif self.allow_record:
                act = (
                    "Write the recorder's switch and a suite's cases from the "
                    "browser that opened it"
                )
            else:
                act = "Promote from the browser that opened it"
            self._error(
                403,
                "refused: this address has already been opened, and it opens "
                f"one browser once. {act}, or stop digline view and start it "
                "again for a new address.",
            )
            return True
        self.send_response(303)
        self.send_header(
            "Set-Cookie",
            f"{self._cookie()}={self.launch.session}; "
            "Path=/; HttpOnly; SameSite=Strict",
        )
        self.send_header("Location", "/")
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self._policy()
        self.end_headers()
        return True

    # -- reading the store -------------------------------------------------- #

    def _runs(self) -> SuiteRuns:
        # In clear: this server serves the unredacted store to world 1. A run
        # the store refuses is left out and named, rather than answering 400
        # for the whole page. (#314)
        return suite_runs(self.store, self.suite.tenant, self.suite.name, mint=None)

    # -- the screens -------------------------------------------------------- #

    def _addressed_to_us(self) -> bool:
        """Whether this request named this server, rather than a name that
        merely resolves to it.

        On **every** route and not only the one that writes: the reading routes
        serve the unredacted store, which is the larger of the two losses. A
        page that can read `/` has every run key, environment and commit in the
        project, held by a party ADR 0002 exists to keep them from.
        """
        if _is_self(self.headers.get("Host", ""), self.known):
            return True
        # 403 and not 404: the request reached the right server, and a reply
        # that pretended otherwise would be a different lie than the one being
        # refused.
        self._error(
            403,
            "refused: this request was addressed to a name this server does "
            "not answer to. digline view serves the address it bound to.",
        )
        return False

    def do_GET(self) -> None:  # noqa: N802 — the name http.server dispatches on
        if not self._addressed_to_us():
            return
        path, query = self._query()
        if self._hand_over(query):
            return
        if not self._refresh():
            return
        locale: Locale = pages.locale_of(query)
        if self._suite is None:
            self._tenant_screens(locale, path)
            return
        try:
            if path == "/":
                self._screen_runs(locale)
            elif path == "/compare":
                self._screen_compare(locale, query)
            elif path.startswith("/case/"):
                self._screen_case(locale, urllib.parse.unquote(path[len("/case/") :]))
            elif path.startswith("/suspend/"):
                self._screen_suspend(
                    locale, urllib.parse.unquote(path[len("/suspend/") :]), query
                )
            elif path.startswith("/recordings/"):
                self._screen_recordings(locale, path)
            elif path.startswith("/setups/"):
                self._screen_setups(locale, path, query)
            elif path.startswith("/recorder/"):
                self._screen_recorder(locale, path)
            elif path.startswith("/suite/"):
                self._screen_state(locale, path)
            elif path.startswith("/review/"):
                self._screen_review(locale, path, query)
            elif path.startswith("/where/"):
                self._screen_where(locale, path)
            elif path.startswith("/proposal/"):
                self._screen_proposal(locale, path)
            elif path == "/run" and self.runner is not None:
                # Under `--allow-run` alone, like the POST. (ADR 0081 §2, §6)
                self._page(
                    pages.launch_page(
                        self.runner.state(), suite=self.suite.name, locale=locale
                    ),
                    locale=locale,
                )
            elif path in STATIC:
                self._static(path)
            elif path.startswith(EXTENSION_PREFIX):
                self._screen_extension(locale, path, query)
            else:
                self._error(404, f"no such page: {path}")
        except FileNotFoundError as exc:
            self._error(404, str(exc))
        # Every refusal digline raises on purpose, derived rather than listed.
        # A bare `ValueError` is no longer one: it is a failure nobody
        # anticipated, as on the command line. (friction 59, ADR 0041 §4.2)
        except REFUSALS as exc:
            self._error(400, str(exc))

    def _screen_runs(self, locale: Locale) -> None:
        """The runs, or, when they cannot be drawn, the baseline and why.

        **The baseline is the part that must arrive.** A promotion answers
        with a 303 to this page (ADR 0061 §4.2), so this is where a person
        who has just promoted reads whether it happened. The list is read
        from the whole store, and a list that raises used to leave that
        person with a closed connection after the baseline had been written:
        a promotion that looks failed and is not, which is worse than one
        that failed. So the list is optional here and the baseline is not.
        (friction 59)

        **So this catches every exception**, which classifies nothing: the
        handlers in `do_GET` classify a failure, and this one keeps a page
        that can say the state of the reference from being lost with the
        list. Catching only `REFUSALS` would let every failure that is not a
        refusal close the connection again (ADR 0041 §4.2).
        """
        try:
            listed = self._runs()
            config_hash = self.suite.config_hash(pricing=self.pricing)
            declared = self.suite.declared()
            # The baseline's own run, for the pins: the same document the
            # baseline was promoted from, but for the time it was signed.
            baseline = dict(listed.runs).get(listed.baseline_key or "")
            # The reference itself, for what only it records: the cases a
            # person left out of it by name. (ADR 0065 §1)
            reference = self.store.read_baseline(self.suite.tenant, self.suite.name)
            # Asked of the store's functions once per row, in the store's
            # order: the page draws the answer and decides nothing.
            refused = {
                key: type(refusal).__name__
                for key, run in listed.runs
                if (
                    refusal := promotion_refusal(
                        run, baseline, config_hash, declared=declared
                    )
                )
                is not None
            }
            document = pages.runs_page(
                listed.runs,
                against=self._against(listed, reference, locale),
                baseline_key=listed.baseline_key,
                config_hash=config_hash,
                locale=locale,
                suite=self.suite.name,
                allow_promote=self.allow_promote,
                refused=refused,
                partial=listed.partial,
                launch=self._launch_form(),
                ignored=left_out_parts(listed, locale=locale),
                excluded=(() if reference is None else reference.excluded_at_promotion),
                state=pages.state_address(self.suite.tenant, self.suite.name),
            )
        except Exception as exc:  # noqa: BLE001 — the baseline must arrive whatever the list does
            self._plain(
                200,
                self._baseline_said(locale),
                pages.phrase(locale, "view.list.unavailable", why=str(exc)),
            )
            return
        self._page(document, here="runs", locale=locale)

    def _against(
        self, listed: SuiteRuns, reference: Run | None, locale: Locale
    ) -> Mapping[str, pages.Against] | None:
        """Each run of the list held against the reference, by
        `digline.host.compared`, the reading `digline compare`, `where` and
        the comparison page make: computed at each opening and written
        nowhere. Not the baseline's own run, and not a partial measurement,
        which the reference is not held against (ADR 0076 §3). A re-judge is
        compared like any run, as `compare` compares it.

        **A refused comparison stops at its row.** Its cell says the run is not
        comparable, with the refusal's sentence: one run the reference cannot
        be held against must not take the list with it, which is the reason
        the list is optional and the baseline is not. `None` where there is no
        reference, and then there is no column. (ADR 0066 §1, as noted
        2026-12-12)"""
        if reference is None:
            return None
        read: dict[str, pages.Against] = {}
        for key, run in listed.runs:
            if key == listed.baseline_key or key in listed.partial:
                continue
            try:
                reading = compared(run, reference, self.suite, locale=locale)
            except REFUSALS as exc:
                read[key] = pages.Against(None, said=str(exc))
                continue
            read[key] = pages.Against(
                reading.exit_code,
                reading.regressed,
                reading.sentence,
                reading.causes,
            )
        return read

    def _baseline_said(self, locale: Locale) -> str:
        """The suite's baseline in one sentence, read from the store on its
        own, without the list: a baseline that cannot be read says so too."""
        try:
            baseline = self.store.read_baseline(self.suite.tenant, self.suite.name)
        except Exception as exc:  # noqa: BLE001 — said, as the list's failure is
            return pages.phrase(locale, "view.baseline.unreadable", why=str(exc))
        if baseline is None:
            return pages.phrase(locale, "view.baseline.none")
        key = key_of(baseline.created_at, baseline.config_hash)
        if not baseline.promoted_at:
            said = pages.phrase(locale, "view.baseline.is", run_key=key)
        else:
            said = pages.phrase(
                locale,
                "view.baseline.promoted",
                run_key=key,
                promoted_at=baseline.promoted_at,
            )
        # And the cases a person left out of it by name, in the sentence a
        # comparison against it says: shown where the baseline is shown.
        # (ADR 0065 §1)
        excluded = excluded_fact(baseline.excluded_at_promotion, locale)
        # And the contradictions a person accepted at its promotion, in the
        # sentence a comparison says. (ADR 0067 §6)
        accepted = accepted_fact(baseline.accepted_contradictions, locale)
        return " ".join(part for part in (said, excluded, accepted) if part)

    def _screen_compare(
        self, locale: Locale, query: Mapping[str, Sequence[str]]
    ) -> None:
        """One route, two questions, and the reference is what tells them apart.

        Against the **baseline** — including when `against` is omitted, which is
        the default — this is a run held against an approved reference, which is
        `compare()`'s question, and the verdict document is the right answer.
        The baseline's own run held against it is the run compared with
        itself, and is refused like any other. (#489, #498)

        With **no baseline yet** there is no reference to hold it against, so
        the page is the run on its own — `digline report`'s answer to the same
        state.

        Against **any other run** neither side was approved by anybody, so the
        page is the diff report. Until ADR 0008 this route rendered the verdict
        for every pair, which put two candidates under a heading asking "Did it
        get worse?" beside a column called "Reference" — the diff's need served
        with the verdict's semantics. (ADR 0008 §6)
        """
        key = (query.get("run") or [""])[0]
        if not key:
            self._error(400, "compare needs a run")
            return
        run = self.store.read_run(
            RunRef(tenant=self.suite.tenant, suite=self.suite.name, key=key)
        )

        baseline = self.store.read_baseline(self.suite.tenant, self.suite.name)
        baseline_key = (
            None
            if baseline is None
            else key_of(baseline.created_at, baseline.config_hash)
        )

        other = (query.get("against") or [""])[0]
        # Before the baseline is told apart, not inside the branch that leaves
        # it out: the baseline's own run against itself is still one run against
        # itself, and it was served as a verdict with 200 where every other run
        # was refused. The runs page reaches it by default — both menus open on
        # the newest run, which is the baseline right after a promotion. (#489)
        # An omitted `against` means the baseline, so the baseline's own run
        # with no `against` is the same pair, named by leaving it out. (#498)
        if other == key or (not other and key == baseline_key):
            self._error(400, pages.phrase(locale, "view.compare.same"))
            return
        if other and other != baseline_key:
            against = self.store.read_run(
                RunRef(tenant=self.suite.tenant, suite=self.suite.name, key=other)
            )
            # A refusal from ADR 0008 §3 is in `REFUSALS`, which `do_GET`
            # already turns into a 400 carrying `str(exc)` — so the screen shows
            # **the same sentence the CLI prints**, naming the same remedy. The
            # page around it is plain and may stay plain; the sentence is the
            # product, and a refusal worded twice would be two refusals.
            self._page(
                pages.diff_page(
                    run,
                    against,
                    locale=locale,
                    suite=self.suite.name,
                    keys=(key, other),
                ),
                locale=locale,
            )
            return

        unpaired = None if baseline is None else unpairable(run, baseline)
        if baseline is None or run.partial is not None or unpaired is not None:
            # A partial measurement is read alone, as `digline report` reads
            # it: the reference is a measurement of the suite. (ADR 0076 §3)
            #
            # The run on its own, which is what `digline report` writes in the
            # same state — not a 404. The first baseline is promoted from this
            # server, and a refusal here left the aggregates as the only thing
            # to promote from.
            self._page(
                pages.run_page(
                    run, locale=locale, suite=self.suite.name, unpaired=unpaired
                ),
                locale=locale,
            )
            return
        self._page(
            pages.compare_page(
                run,
                baseline,
                locale=locale,
                suite=self.suite.name,
                declared=self.suite.declared(),
                # The code `digline compare` returns, by its own reading, said
                # under the answer as `digline report` says it.
                exit_code=compared(run, baseline, self.suite, locale=locale).exit_code,
                # The command up to `--disposition`, naming the store this
                # server reads. (ADR 0082 §1)
                register=[
                    "digline",
                    "register",
                    "--suite",
                    self.suite_arg,
                    "--run",
                    key,
                    *self._root_flags(),
                ],
            ),
            locale=locale,
        )

    def _screen_case(self, locale: Locale, case_id: str) -> None:
        listed = self._runs()
        history = case_history(listed.runs, case_id)
        self._page(
            pages.case_page(
                history,
                baseline_key=listed.baseline_key,
                locale=locale,
                suite=self.suite.name,
                ignored=left_out_parts(listed, locale=locale),
            ),
            locale=locale,
        )

    def _screen_suspend(
        self, locale: Locale, case_id: str, query: Mapping[str, Sequence[str]]
    ) -> None:
        reason = (query.get("reason") or [""])[0]
        self._page(
            pages.suspend_page(
                case_id, reason=reason, locale=locale, suite=self.suite.name
            ),
            locale=locale,
        )

    # -- the recorder's views (ADR 0061 §1) ---------------------------------- #

    def _segments(self, path: str, prefix: str, count: int) -> list[str] | None:
        """The segments after `prefix`, decoded, when there are `count` of
        them and the path ends where its address does; `None` otherwise, which
        is the 404 any unknown path gets."""
        parts = path[len(prefix) :].split("/")
        if len(parts) != count + 1 or not all(parts[:count]):
            return None
        return [urllib.parse.unquote(part) for part in parts[: count + 1]]

    def _tenant(self, locale: Locale, name: str, *, write: bool = False) -> str | None:
        """The tenant an address names, where it is a name, or `None` once
        refused with a 400 that says the field and the value: checked where
        it arrives, before any page or write reads the store with it
        (`checked_name`, GHSA-j878-2v6m-m4vx)."""
        try:
            return checked_name(name, "tenant")
        except PathRefusedError as exc:
            if write:
                self._refused(locale, str(exc))
            else:
                self._error(400, str(exc))
            return None

    def _this_suite(self, suite: str) -> bool:
        """Whether the address names the suite this server was started for. A
        server reads one suite: another's file is not one it loaded."""
        if suite == self.suite.name:
            return True
        self._error(
            404,
            f"no such page: this server serves suite {self.suite.name!r}, not "
            f"{suite!r}",
        )
        return False

    def _screen_recordings(self, locale: Locale, path: str) -> None:
        """`/recordings/<tenant>/<suite>/`, and one answer whole at
        `/recordings/<tenant>/<suite>/<answer>`: what `digline record import`
        lists, from `import_listing`, which writes nothing."""
        parts = self._segments(path, "/recordings/", 2)
        if parts is None:
            self._error(404, f"no such page: {path}")
            return
        named, suite, answer = parts
        tenant = self._tenant(locale, named)
        if tenant is None or not self._this_suite(suite):
            return
        if self.suite.capture is None:
            self._page(
                recorder_pages.no_capture_page(
                    self.suite.name, here="recordings", locale=locale
                ),
                here="recordings",
                locale=locale,
            )
            return
        found = import_listing(Path(self.root), self.suite, self.module, tenant)
        if not answer:
            self._page(
                recorder_pages.recordings_page(
                    found, locale=locale, writes=self._import_flags(tenant)
                ),
                here="recordings",
                locale=locale,
            )
            return
        named = next((item for item in found.answers if item.id == answer), None)
        if named is None:
            self._error(
                404,
                pages.phrase(
                    locale, "view.answer.missing", answer=answer, suite=self.suite.name
                ),
            )
            return
        self._page(
            recorder_pages.answer_page(found, named, locale=locale),
            here="recordings",
            locale=locale,
        )

    def _screen_setups(
        self, locale: Locale, path: str, query: Mapping[str, Sequence[str]]
    ) -> None:
        """`/setups/<tenant>/<suite>/`: what `digline record compare` shows,
        from `record_compare`. `case` keeps one case; two `setup` values put
        those two side by side, with the keys they differ on, as `--setup A B
        --show-setup` does. Every refusal is the command's."""
        parts = self._segments(path, "/setups/", 2)
        if parts is None or parts[2]:
            self._error(404, f"no such page: {path}")
            return
        named, suite, _ = parts
        tenant = self._tenant(locale, named)
        if tenant is None or not self._this_suite(suite):
            return
        case = (query.get("case") or [""])[0] or None
        setups = [value for value in query.get("setup", []) if value]
        found = record_compare(
            Path(self.root),
            self.suite,
            tenant,
            case=case,
            setups=setups or None,
            show_setup=bool(setups),
        )
        self._page(
            recorder_pages.setups_page(found, locale=locale),
            here="setups",
            locale=locale,
        )

    def _screen_recorder(self, locale: Locale, path: str) -> None:
        """`/recorder/<tenant>/`: what `digline record status` says, from
        `recorder_status`. What is still to import is read for this server's
        suite, in its own tenant, when the suite declares where captured cases
        go, as `digline record status --suite` reads it; every other suite
        says *not read*."""
        parts = self._segments(path, "/recorder/", 1)
        if parts is None or parts[1]:
            self._error(404, f"no such page: {path}")
            return
        tenant = self._tenant(locale, parts[0])
        if tenant is None:
            return
        if tenant != self.tenant:
            # Another tenant's switch is another perimeter: this page reads
            # and switches the server's own, and names no other (decision 8).
            self._error(404, f"no such page: this server serves tenant {self.tenant!r}")
            return
        root = Path(self.root)
        imports: dict[str, tuple[int | None, int]] = {}
        unread: dict[str, str] = {}
        suite = self._suite
        if suite is not None and tenant == suite.tenant:
            # Not read without a capture source, and said why. (P-1918)
            if suite.capture is None:
                unread[suite.name] = "no_capture"
            else:
                imports[suite.name] = imported_since(root, suite, self.module, tenant)
        [status] = recorder_status(root, tenant, imports, unread)
        self._page(
            recorder_pages.recorder_page(
                status,
                suite=suite.name if suite is not None else "",
                locale=locale,
                writes=self._switch_flags(tenant),
            ),
            here="recorder",
            locale=locale,
        )

    def _tenant_screens(self, locale: Locale, path: str) -> None:
        """A server started without `--suite`: the tenant's pages alone.
        `/` is *Where you are*, read for the tenant, which needs no suite to
        say the first three states and lists the suites the store holds from
        the fourth; the recorder's page; and the static files. Every other
        path is no page here, and says why."""
        tenant_where = pages.tenant_where_address(self.tenant)
        try:
            if path in ("/", tenant_where):
                self._screen_tenant_where(locale)
            elif path.startswith("/recorder/"):
                self._screen_recorder(locale, path)
            elif path.startswith("/proposal/"):
                self._screen_proposal(locale, path)
            elif path in STATIC:
                self._static(path)
            else:
                self._error(
                    404,
                    f"no such page: {path}. digline view was started without "
                    "--suite, so it serves the tenant's pages alone: start it "
                    "with --suite and a suite's file for the rest",
                )
        except FileNotFoundError as exc:
            self._error(404, str(exc))
        except REFUSALS as exc:
            self._error(400, str(exc))

    def _screen_tenant_where(self, locale: Locale) -> None:
        """Where the tenant is, from `digline.host.where` with no suite, and
        the suites the store holds, to start a server for one of them."""
        found = where(Path(self.root), self.tenant, suite=None, module=None)
        self._page(
            recorder_pages.where_page(
                found,
                suite=None,
                suite_arg=None,
                root=self._root_flags(),
                locale=locale,
                writes=self._switch_flags(self.tenant),
                suites=suites_of(Path(self.root), self.tenant),
            ),
            here="where",
            locale=locale,
        )

    def _screen_review(
        self, locale: Locale, path: str, query: Mapping[str, Sequence[str]]
    ) -> None:
        """`/review/<tenant>/<suite>/`, the first answer not yet reviewed, and
        `/review/<tenant>/<suite>/<answer>`, one answer: whole, with a yes and
        a no under `--allow-record`, from `import_listing`, which writes
        nothing. `after` names the answer a press wrote, read back from the
        draft and never from the request. (ADR 0066 §2)"""
        parts = self._segments(path, "/review/", 2)
        if parts is None:
            self._error(404, f"no such page: {path}")
            return
        named, suite, wanted = parts
        tenant = self._tenant(locale, named)
        if tenant is None or not self._this_suite(suite):
            return
        if self.suite.capture is None:
            self._page(
                recorder_pages.no_capture_page(
                    self.suite.name, here="review", locale=locale
                ),
                here="review",
                locale=locale,
            )
            return
        found = import_listing(Path(self.root), self.suite, self.module, tenant)
        answers = {item.id: item for item in found.answers}
        if wanted:
            answer = answers.get(wanted)
            if answer is None:
                self._error(
                    404,
                    pages.phrase(
                        locale,
                        "view.answer.missing",
                        answer=wanted,
                        suite=self.suite.name,
                    ),
                )
                return
        else:
            answer = recorder_pages.next_to_review(found)
        after = (query.get("after") or [""])[0]
        self._page(
            recorder_pages.review_page(
                found,
                answer,
                locale=locale,
                writes=self._import_flags(tenant),
                by=self.launch.reviewer if self.launch is not None else "",
                written=(after, answers.get(after)) if after else None,
                rule=self.suite.review_rule,
                judged=judged_names(self.suite),
            ),
            here="review",
            locale=locale,
        )

    def _screen_state(self, locale: Locale, path: str) -> None:
        """`/suite/<tenant>/<suite>/`: the state of the suite, whole, from
        `digline.host.state`, which puts side by side what each command
        reads and writes nothing. GET alone: no route of it writes, and a
        POST is the 404 of any unknown path. (ADR 0066 §1)"""
        parts = self._segments(path, "/suite/", 2)
        if parts is None or parts[2]:
            self._error(404, f"no such page: {path}")
            return
        named, suite, _ = parts
        tenant = self._tenant(locale, named)
        if tenant is None or not self._this_suite(suite):
            return
        if tenant != self.suite.tenant:
            # Another tenant's store is another perimeter, as at `/where/`
            # (decision 8).
            self._error(
                404,
                f"no such page: suite {self.suite.name!r} is tenant "
                f"{self.suite.tenant!r}'s, not {tenant!r}'s",
            )
            return
        found = suite_state(
            Path(self.root),
            self.suite,
            self.module,
            suite_file=suite_file_of(self.suite_arg, self.module),
        )
        # The answers a person can still name, as the review counts them, for
        # a suite that declares where captured cases go. (ADR 0066 §2)
        to_review = (
            None
            if self.suite.capture is None
            else sum(
                1
                for item in import_listing(
                    Path(self.root), self.suite, self.module, tenant
                ).answers
                if item.electable
            )
        )
        self._page(
            recorder_pages.state_page(
                found,
                suite=self.suite.name,
                suite_arg=self.suite_arg,
                root=self._root_flags(),
                locale=locale,
                to_review=to_review,
            ),
            here="state",
            locale=locale,
        )

    def _screen_where(self, locale: Locale, path: str) -> None:
        """`/where/<tenant>/<suite>/`: where the project is and the next step,
        from `digline.host.where`, which reads the store and writes nothing.
        The command it names is shown, never run; the switch is a button only
        where the recorder's are, under `--allow-record`."""
        parts = self._segments(path, "/where/", 2)
        if parts is None or parts[2]:
            self._error(404, f"no such page: {path}")
            return
        named, suite, _ = parts
        tenant = self._tenant(locale, named)
        if tenant is None or not self._this_suite(suite):
            return
        if tenant != self.suite.tenant:
            # Another tenant's store is another perimeter: this page reads
            # the suite's own, and names no other (decision 8).
            self._error(
                404,
                f"no such page: suite {self.suite.name!r} is tenant "
                f"{self.suite.tenant!r}'s, not {tenant!r}'s",
            )
            return
        found = where(
            Path(self.root),
            tenant,
            suite=self.suite,
            module=self.module,
            suite_file=suite_file_of(self.suite_arg, self.module),
        )
        self._page(
            recorder_pages.where_page(
                found,
                suite=self.suite.name,
                suite_arg=self.suite_arg,
                root=self._root_flags(),
                locale=locale,
                writes=self._switch_flags(tenant),
            ),
            here="where",
            locale=locale,
        )

    def _screen_proposal(self, locale: Locale, path: str) -> None:
        """`/proposal/<tenant>/<suite>/`: the proposal `digline suggest` wrote
        for the suite, read only, from `digline.host.proposal`, where suggest
        writes it: beside the suite's file on a server started with one, in
        the store's root and the server's directory on one started without.
        No button asks a model. (ADR 0063, the read-only view ruled
        2026-11-09) Under `--allow-run` the page also carries a form for each
        check's numbers and one that plans a measurement of its checks: the
        writes are `_post_proposal`'s and `_post_run`'s. (ADR 0081 §8, §9)"""
        parts = self._segments(path, "/proposal/", 2)
        if parts is None or parts[2]:
            self._error(404, f"no such page: {path}")
            return
        named, name, _ = parts
        tenant = self._tenant(locale, named)
        if tenant is None:
            return
        if tenant != self.tenant:
            # Another tenant's proposal is another perimeter's file (decision 8).
            self._error(404, f"no such page: this server serves tenant {self.tenant!r}")
            return
        if self._suite is not None:
            if not self._this_suite(name):
                return
            suite_arg: str | None = self.suite_arg
            suite_file: Path | None = suite_file_of(self.suite_arg, self.module)
        else:
            try:
                checked_name(name, "suite")
            except PathRefusedError as exc:
                self._error(400, str(exc))
                return
            suite_arg, suite_file = None, None
        root = Path(self.root or ".")
        places = proposal_places(suite_file, root, Path.cwd())
        at = found_proposal(places, name)
        found: ProposalFile | None = None
        invalid: str | None = None
        if at is not None:
            try:
                found = read_proposal(at)
            except UsageError as exc:
                invalid = str(exc)
        self._page(
            recorder_pages.proposal_page(
                found,
                suite=name,
                places=[str(place) for place in places],
                lines=suggest_lines(
                    found,
                    suite_arg=suite_arg,
                    suite=name,
                    tenant=tenant,
                    root=self._root_flags(),
                ),
                shown_path=None if at is None else str(at),
                invalid=invalid,
                locale=locale,
                bench=self._bench(locale, found),
            ),
            here="proposal",
            locale=locale,
        )

    def _bench(
        self, locale: Locale, found: ProposalFile | None
    ) -> recorder_pages.Bench | None:
        """What lets the proposal's page change a number and measure its
        checks, on a server that launches runs, or `None` on any other."""
        launch = self._launch_form()
        if launch is None or found is None or not found.checks:
            return None
        rejected: Mapping[int, str] = {}
        unread = ""
        try:
            rejected = rejected_of(found)
        except REFUSALS as exc:
            unread = str(exc)
        return recorder_pages.Bench(
            address=pages.proposal_address(self.tenant, self.suite.name),
            launch=launch,
            rejected=rejected,
            memo_unread=unread,
        )

    def _root_flags(self) -> list[str]:
        """`--root` as the server was started with it, where it is not the
        default: the command under a button names the same store."""
        return [] if self.root in ("", ".") else ["--root", self.root]

    def _switch_flags(self, tenant: str) -> list[str] | None:
        """What every `digline record on|off` under a button carries, or `None`
        on a server that does not write."""
        if not self.allow_record:
            return None
        return ["--tenant", tenant, *self._root_flags()]

    def _import_flags(self, tenant: str) -> list[str] | None:
        """What `digline record import` under the button carries, or `None` on
        a server that does not write."""
        if not self.allow_record:
            return None
        return ["--tenant", tenant, "--suite", self.suite_arg, *self._root_flags()]

    def _static(self, path: str) -> None:
        """One of the server's own files: the sheet, uPlot, or digline's script.

        A table of three, read by the dispatch, and never a path off the disk:
        what is not in `STATIC` is the 404 any unknown path gets.
        """
        content_type, body = STATIC[path]()
        self._send(200, body, content_type=content_type)

    def _screen_extension(
        self, locale: Locale, path: str, query: Mapping[str, Sequence[str]]
    ) -> None:
        """A view another package declared, at `/x/<name>/` (ADR 0061 §5).

        Loaded here, on the first request for it, and not when the server
        started: the menu needs only the names. A view that does not load or
        does not render gives a page that names the entry point and its
        package, with a 500; the exception's message reaches the standard
        error of the person who started the server, and no page (ADR 0043).
        The rest of the server keeps answering.
        """
        name = path[len(EXTENSION_PREFIX) :].removesuffix("/")
        extension = self.extensions.get(name)
        if extension is None or path != address(name):
            self._error(404, f"no such page: {path}")
            return
        context = ViewContext(root=self.root, locale=locale, query=query)
        try:
            view = extension.load()
            if not isinstance(view, View):
                raise TypeError(f"{type(view).__name__} has no render(context)")
            body = view.render(context)
            if not isinstance(body, str):  # pyright: ignore[reportUnnecessaryIsInstance] — the view is a package's code
                raise TypeError(f"render returned {type(body).__name__}, not str")
        except Exception as exc:  # noqa: BLE001 — a package's code; the server stays up
            say(
                f"digline view: the view {name!r} from {extension.package} failed: "
                f"{type(exc).__name__}: {exc}",
                err=True,
            )
            self._plain(
                500,
                f"The view {name!r}, declared by the package {extension.package} "
                f"in the entry point group {GROUP}, could not be shown. What it "
                "raised is on the standard error of the terminal that started "
                "digline view.",
            )
            return
        self._send(
            200,
            pages.with_menu(
                self._screens(
                    pages.extension_page(
                        name, body, locale=locale, suite=self.suite.name
                    ),
                    "",
                    locale,
                ),
                self._menu(),
                here=name,
            ),
        )

    # -- the route that writes, where there is one --------------------------- #

    def do_POST(self) -> None:  # noqa: N802 — the name http.server dispatches on
        """`/promote`, only on a server started with `--allow-promote`, and only
        from the browser that opened the address it printed.

        **Without the flag the refusal is a 404 and deliberately not a 403.** A
        403 says *you may not*, which implies a someone who may, which is a
        policy — and a policy is the kind of thing a future release relaxes
        "just for CI". ADR 0011 refused to create one when it declined to ship
        a `promote` tool that raises *not permitted*; the same argument governs
        the same act reached through a different word. On this server there is
        no promote, so the answer is the one every unknown path gets, in the
        same sentence. (ADR 0032 §2)

        **With the flag, a request without the launch key is a 403**, and that
        is the same reasoning giving the other answer. On this server somebody
        may promote — the person who started it — so a caller without the key
        is refused, not told there is nothing here. Same fact, two servers, two
        truthful answers. (ADR 0033 §3)
        """
        if not self._addressed_to_us():
            return
        if not self._refresh():
            return
        path, _query = self._query()
        route = self._write_route(path)
        if route is None:
            self._error(404, f"no such action: {path}")
            return
        origin = self.headers.get("Origin", "")
        if origin == "null":
            # Refused like any other origin, and said apart: `null` is what a
            # page opened from a file, a sandboxed frame or an extension sends,
            # none of which is this server's page. A browser on this server's
            # own page sends its origin, under the policy every page carries.
            self._error(
                403,
                "refused: this request's Origin is null, which is what a page "
                "opened from a file, a sandboxed frame or an extension sends. "
                "Write from a page this server served, at the address it printed.",
            )
            return
        if not _allowed_origin(origin, self.known):
            # 403 and not a redirect: a refusal that looked like a page would be
            # indistinguishable from a promotion that happened.
            self._error(403, "refused: this request came from another origin")
            return
        act = {
            "promote": "promotes",
            "run": "launches a partial measurement",
            "proposal": "changes a proposal's numbers",
        }.get(route[0], "writes the recorder's switch and a suite's cases")
        refused = self._without_the_session(act)
        if refused:
            # After the origin check, so a cross-origin POST is still refused
            # in the words that say so; and before the form is read, so
            # nothing a refused caller sent is parsed at all.
            self._error(403, refused)
            return

        body = self._form_body()
        if body is None:
            return
        form = urllib.parse.parse_qs(body)
        locale: Locale = pages.locale_of(form)
        if route[0] == "run":
            assert self.runner is not None
            self._post_run(locale, self.runner, form)
            return
        if route[0] == "proposal":
            self._post_proposal(locale, form)
            return
        if route[0] == "review":
            tenant = self._tenant(locale, route[1], write=True)
            if tenant is None:
                return
            parts = self._segments(path, "/review/", 2)
            assert parts is not None
            self._post_review(locale, tenant, parts[2], form)
            return
        if route[0] in ("switch", "import"):
            tenant = self._tenant(locale, route[1], write=True)
            if tenant is None:
                return
            if route[0] == "switch":
                if tenant != self.tenant:
                    # The server's own switch alone: another tenant's is
                    # another perimeter, and its page is no page (decision 8).
                    self._error(
                        404,
                        f"no such page: this server serves tenant {self.tenant!r}",
                    )
                    return
                self._post_switch(locale, tenant, form)
            else:
                self._post_import(locale, tenant, form)
            return
        key = (form.get("run") or [""])[0]
        if not key:
            self._error(400, "promote needs a run")
            return
        # The reference the page was drawn against. Absent is refused rather
        # than read as `none`: a form that lost the field is not a form that
        # said there was no baseline. (ADR 0031 §2)
        expected = (form.get("replacing") or [""])[0]
        if not expected:
            self._error(400, "promote needs the baseline it replaces")
            return

        try:
            # The pricing was computed once, at launch, by the function
            # `digline.host.promote` uses: resolving the target on every
            # request would import the user's target module per promotion.
            promote_priced(
                self.store,
                self.suite,
                self.pricing,
                key,
                # What the page was drawn against. (ADR 0031 §1)
                replacing=expected,
                promoted_at=utc_now_iso(),
            )
        except REFUSALS as exc:
            # Every refusal the call can raise, because the tuple is the
            # classification's rather than this file's: it used to be six
            # names written here, and 0.19.2 added two refusals this list never
            # learned, which reached the browser as a closed connection.
            # (friction 59) Nothing was written, so a 400 and never the 303.
            self._error(400, pages.phrase(locale, "view.promote.refused", why=str(exc)))
            return
        # The runs page reads the baseline back from the store, and says it
        # even when the list cannot be drawn. (ADR 0061 §4.2, friction 59)
        self._see_other("/", locale)

    def _write_route(self, path: str) -> tuple[str, str] | None:
        """The write `path` names on this server, and its tenant, or `None`.

        `/promote` exists under `--allow-promote`; the recorder's page and the
        recordings of this server's suite take a POST under `--allow-record`.
        Without the flag the route is absent, and the POST gets the 404 every
        unknown path gets (ADR 0032 §2, ADR 0061 §4).
        """
        if path == "/promote":
            return ("promote", "") if self.allow_promote else None
        if path == "/run":
            # Under `--allow-run` alone: without it `/run` is the 404 every
            # unknown path gets. (ADR 0081 §2)
            return ("run", "") if self.runner is not None else None
        if path.startswith("/proposal/"):
            # Under the same flag, and for this server's suite alone: a proposal
            # with no suite is never run, so its numbers are not the page's to
            # change. (ADR 0081 §8, §9)
            parts = self._segments(path, "/proposal/", 2)
            if (
                parts is not None
                and not parts[2]
                and self.runner is not None
                and self._suite is not None
                and (parts[0], parts[1]) == (self.tenant, self._suite.name)
            ):
                return ("proposal", parts[0])
            return None
        if not self.allow_record:
            return None
        if path.startswith("/recorder/"):
            parts = self._segments(path, "/recorder/", 1)
            if parts is not None and not parts[1]:
                return ("switch", parts[0])
        if path.startswith("/review/"):
            parts = self._segments(path, "/review/", 2)
            if (
                parts is not None
                and parts[2]
                and self._suite is not None
                and parts[1] == self._suite.name
            ):
                return ("review", parts[0])
        if path.startswith("/recordings/"):
            parts = self._segments(path, "/recordings/", 2)
            if (
                parts is not None
                and not parts[2]
                and self._suite is not None
                and parts[1] == self._suite.name
            ):
                return ("import", parts[0])
        return None

    def _post_switch(
        self, locale: Locale, tenant: str, form: Mapping[str, Sequence[str]]
    ) -> None:
        """`digline record on` or `off`, with the values the form carries, through
        `switch_on` and `switch_off`; a 303 to the recorder's page, which reads
        the file back. An empty field is a flag not given."""
        action = (form.get("action") or [""])[0]
        root = Path(self.root)
        try:
            if action == "off":
                switch_off(root, tenant)
            elif action == "on":
                switch_on(
                    root,
                    tenant,
                    production=bool((form.get("production") or [""])[0]),
                    sample=_number(form, "sample", float),
                    redact=(form.get("redact") or [""])[0] or None,
                    ceiling=_number(form, "ceiling", int),
                    interval=_number(form, "interval", float),
                )
            else:
                self._error(400, "refused: the form names no action, on or off")
                return
        except REFUSALS as exc:
            self._refused(locale, str(exc))
            return
        self._see_other(pages.recorder_address(tenant), locale)

    def _post_import(
        self, locale: Locale, tenant: str, form: Mapping[str, Sequence[str]]
    ) -> None:
        """`digline record import --good ID --bad ID --by NAME`, through
        `import_listing` and `import_elect` with what the form named, in the
        form's order; a 303 to the recordings, which read the file back. The
        mark is the one typed in the form and read from nowhere else (ADR 0061
        §2)."""
        good: list[str] = []
        bad: list[str] = []
        for name, values in form.items():
            if not name.startswith("answer:"):
                continue
            for value in values:
                {"good": good, "bad": bad}.get(value, []).append(name[len("answer:") :])
        by = (form.get("by") or [None])[0]
        try:
            found = import_listing(Path(self.root), self.suite, self.module, tenant)
            import_elect(found, good=good, bad=bad, by=by)
        except REFUSALS as exc:
            self._refused(locale, str(exc))
            return
        self._see_other(pages.recordings_address(tenant, self.suite.name), locale)

    def _post_review(
        self,
        locale: Locale,
        tenant: str,
        answer: str,
        form: Mapping[str, Sequence[str]],
    ) -> None:
        """One press: `digline record import --good ID --by NAME`, or `--bad`,
        for the one answer the address names, through `import_listing` and
        `import_elect`, the path the import takes (ADR 0061 §2, #904). The
        name is the one the form carries, which the server then keeps for the
        session (ADR 0066 §3). A 303 to the next answer not yet reviewed,
        which reads back from the draft what this wrote.

        On an answer awaiting a verdict the press fills it, and a no about the
        whole answer carries the boxes ticked, `--failing` (ADR 0067 §1 (b),
        §4). The second press, `revise`, is `digline record revise --case ID
        --good|--bad --by NAME`, through the same host function, and leads
        back to the same answer (ADR 0067 §2)."""
        verdict = (form.get("verdict") or [""])[0]
        revision = (form.get("revise") or [""])[0]
        if (verdict in ("good", "bad")) == (revision in ("good", "bad")):
            self._error(
                400, "refused: the form names no verdict, good or bad, or names two"
            )
            return
        by = (form.get("by") or [None])[0]
        failing = [name for name in form.get("failing", []) if name]
        root = Path(self.root)
        try:
            found = import_listing(root, self.suite, self.module, tenant)
            if revision:
                revise(
                    revise_file(root, self.suite, self.module, tenant),
                    answer,
                    good=revision == "good",
                    failing=tuple(failing) if revision == "bad" else (),
                    by=by,
                    at=utc_now_iso(),
                    suite=self.suite,
                )
            else:
                import_elect(
                    found,
                    good=[answer] if verdict == "good" else [],
                    bad=[answer] if verdict == "bad" else [],
                    by=by,
                    failing=failing if verdict == "bad" else (),
                )
        except REFUSALS as exc:
            self._refused(locale, str(exc))
            return
        if revision:
            assert self.launch is not None and by is not None
            self.launch.remember(by)
            address = pages.review_address(tenant, self.suite.name, answer)
            self._see_other(
                f"{address}?{urllib.parse.urlencode({'after': answer})}", locale
            )
            return
        assert self.launch is not None and by is not None
        self.launch.remember(by)
        after = recorder_pages.next_to_review(
            import_listing(root, self.suite, self.module, tenant), answer
        )
        address = pages.review_address(
            tenant, self.suite.name, "" if after is None else after.id
        )
        self._see_other(
            f"{address}?{urllib.parse.urlencode({'after': answer})}", locale
        )

    def _launch_form(self) -> pages.LaunchForm | None:
        """The form under the runs, on a server that launches them: the cases
        the suite declares and does not hold suspended, in its order."""
        if self.runner is None:
            return None
        return pages.LaunchForm(
            cases=tuple(c.id for c in self.suite.cases if c.suspended is None),
            samples=self.suite.samples,
            max_cost=self.runner.max_cost,
            base=self.runner.base,
        )

    def _post_proposal(self, locale: Locale, form: Mapping[str, Sequence[str]]) -> None:
        """The numbers of one check of the proposal, as the form carries them,
        through `change_numbers`; a 303 to the page, which reads the file back.
        An empty field is refused: the file's numbers are in the form as it is
        served. (ADR 0081 §8)"""
        at = found_proposal(
            proposal_places(
                suite_file_of(self.suite_arg, self.module),
                Path(self.root or "."),
                Path.cwd(),
            ),
            self.suite.name,
        )
        check = (form.get("check") or [""])[0]
        if at is None or not (check.isascii() and check.isdigit()):
            self._error(400, pages.phrase(locale, "view.bench.no_check"))
            return
        try:
            change_numbers(
                at,
                check=int(check),
                values={
                    name.removeprefix("number:"): values[0]
                    for name, values in form.items()
                    if name.startswith("number:")
                },
                drawn=(form.get("drawn") or [""])[0],
            )
        except REFUSALS as exc:
            self._refused(locale, str(exc))
            return
        self._see_other(pages.proposal_address(self.tenant, self.suite.name), locale)

    def _post_run(
        self, locale: Locale, runner: Runner, form: Mapping[str, Sequence[str]]
    ) -> None:
        """`digline run --case ID… --samples N`, from the page, in two steps.

        **The first POST is the probe**: it plans the run, calls nothing, and
        answers the page that says the plan of calls and the estimate, with a
        form that asks for the count of calls to the target. **The second
        carries the count back**, and the run starts only where it is the
        plan's, asked by `count_refusal`, the MCP server's own check (ADR 0081
        §4, ADR 0011 §2). The plan is made again for the second, as `run`
        makes it when it starts, so the count is held against the suite as it
        stands then.

        Refused, by name and before anything is called: a form that names a
        ceiling (the ceiling is the server's, §5); no case chosen, or every
        case at the suite's samples, which is a run of the suite (§3); a
        second run while one is in flight (§6); and whatever `Suite.partial`
        refuses (ADR 0076 §1).

        **`proposal` in the form is the file's digest**, and then the checks
        asked are the proposal's, chosen by number in `check`. Every case at the
        suite's samples is then no run of the suite, so it is not refused as
        one. (ADR 0081 §9)
        """
        for name in ("max_cost", "max-cost", "ceiling"):
            if name in form:
                usd = pages.phrase(
                    locale, "view.run.ceiling_field", usd=f"{runner.max_cost:g}"
                )
                self._error(400, usd)
                return
        cases = [case for case in form.get("case", []) if case]
        if not cases:
            self._error(400, pages.phrase(locale, "view.run.no_cases"))
            return
        samples_said = (form.get("samples") or [""])[0].strip()
        samples: int | None = None
        if samples_said:
            if not (samples_said.isascii() and samples_said.isdigit()):
                self._error(
                    400, pages.phrase(locale, "view.run.samples", value=samples_said)
                )
                return
            samples = int(samples_said)
        floor = (form.get("min_agreement") or [""])[0].strip()
        proposal: ProposalChoice | None = None
        if "proposal" in form:
            numbers = form.get("check", [])
            if not numbers or not all(n.isascii() and n.isdigit() for n in numbers):
                self._error(400, pages.phrase(locale, "view.bench.no_check"))
                return
            proposal = ProposalChoice(
                drawn=form["proposal"][0], checks=tuple(int(n) for n in numbers)
            )
        offered = {c.id for c in self.suite.cases if c.suspended is None}
        if (
            proposal is None
            and set(cases) == offered
            and samples in (None, self.suite.samples)
            and not floor
        ):
            self._error(400, pages.phrase(locale, "view.run.whole"))
            return
        calls_said = form.get("calls")
        try:
            launchable = runner.plan(cases, samples, floor or None, proposal)
        except Exception as exc:  # noqa: BLE001 — the suite's code is the user's
            # A refusal of the selection, or a suite that no longer loads: a
            # 400 with its sentence, never a connection closed. (ADR 0081,
            # Consequences)
            self._refused(locale, str(exc))
            return
        plan = launchable.planned.plan
        words = pages.launch_words(runner.base, cases, samples_said, floor)
        if calls_said is None:
            header = launchable.planned.prepared.header
            self._page(
                pages.probe_page(
                    suite=self.suite.name,
                    locale=locale,
                    plan=plan.sentence(),
                    partial=""
                    if header.partial is None
                    else partial_line(header.partial, launchable.declared, locale),
                    estimate=launchable.planned.estimate.sentence(),
                    max_cost=runner.max_cost,
                    base=runner.base,
                    cases=cases,
                    samples=samples_said,
                    min_agreement=floor,
                    proposal=None
                    if proposal is None
                    else (proposal.drawn, proposal.checks),
                ),
                locale=locale,
            )
            return
        typed = calls_said[0].strip()
        if not (typed.isascii() and typed.isdigit()):
            self._error(400, pages.phrase(locale, "view.run.calls", value=typed))
            return
        refused = count_refusal(plan, int(typed), field="calls")
        if refused is not None:
            self._refused(locale, refused)
            return
        if not runner.start(launchable, command=shlex.join(words)):
            self._error(409, pages.phrase(locale, "view.run.busy"))
            return
        self._see_other("/run", locale)

    def _refused(self, locale: Locale, why: str) -> None:
        """A write the host refused, in the sentence the command prints, and
        nothing written: a 400, never the 303 of a write that happened."""
        self._error(400, pages.phrase(locale, "view.write.refused", why=why))

    def _see_other(self, address: str, locale: Locale) -> None:
        """A write that happened: a 303 to the page that reads what it wrote,
        so a reload reads and never writes again (ADR 0061 §4.2)."""
        self.send_response(303)
        # The locale written here is one of ours, looked up, never the value
        # the request carried: `locale_of` already held it to the closed list,
        # and the header is built from nothing a request wrote. The address
        # is built from names `checked_name` let through, each quoted, and
        # after a review from the id of an answer the import just wrote,
        # which the listing holds, urlencoded. That id, `after`, arrived in
        # the request's path, and reaches here only as one the listing holds:
        # `import_elect` has refused any id outside it before this runs,
        # `_segment` quotes the path and `urlencode` escapes CR and LF in the
        # query, so no request writes a header line here. (ADR 0066 §2)
        joint = "&" if "?" in address else "?"
        self.send_header(
            "Location", f"{address}{joint}locale={_LOCALE_PARAMETER[locale]}"
        )
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self._policy()
        self.end_headers()

    def _form_body(self) -> str | None:
        """The body `Content-Length` declares, as text, or `None` once refused.

        **The length is judged before anything is read**, because reading is
        what an oversized or lying length makes expensive. A length that is
        not a non-negative integer is a 400 rather than the `ValueError` it used
        to raise, which reached the browser as a closed connection; a negative
        one would have read until the caller hung up. A body that stops arriving
        is a 408 with a sentence, so a caller learns the server gave up rather
        than meeting a connection that ended. A body that is not UTF-8 is a
        400, where it used to raise `UnicodeDecodeError` and close the
        connection with no answer: this server's pages send UTF-8, so such a
        body is not a form one of them sent.
        """
        declared = self.headers.get("Content-Length") or "0"
        # ASCII first: `"²".isdigit()` is true, and `int("²")` raises.
        if not (declared.isascii() and declared.isdigit()):
            self._error(400, "refused: the request declared no usable length")
            return None
        length = int(declared)
        if length > MAX_FORM_BYTES:
            self._error(
                413,
                f"refused: a form is at most {MAX_FORM_BYTES} bytes, "
                f"and this request declared {length}",
            )
            return None
        try:
            body = self.rfile.read(length)
        except TimeoutError:
            self._error(
                408,
                "refused: the request did not arrive in time, so none of it was read",
            )
            return None
        if len(body) < length:
            # The caller closed before sending what it declared: a form cut
            # short is not a form, and parsing half of it could read a run key
            # that is a prefix of the one intended.
            self._error(400, "refused: the request ended before its declared length")
            return None
        try:
            return body.decode("utf-8")
        except UnicodeDecodeError:
            self._error(400, "refused: the form is not UTF-8")
            return None


def _number[T: (int, float)](
    form: Mapping[str, Sequence[str]], key: str, kind: Callable[[str], T]
) -> T | None:
    """A number the recorder's form carries, `None` where the field is empty,
    as an absent flag is. One that is not a number is refused in the words
    the command's parser uses for `--key`."""
    value = (form.get(key) or [""])[0].strip()
    if not value:
        return None
    try:
        return kind(value)
    except ValueError:
        name = "int" if kind is int else "float"
        raise RefusedError(
            f"argument --{key}: invalid {name} value: {value!r}"
        ) from None


def serve(
    suite: Suite | None,
    store: ResultStore,
    *,
    port: int = VIEW_PORT,
    pricing: str = "",
    allow_promote: bool = False,
    allow_record: bool = False,
    root: str = ".",
    module: ModuleType | None = None,
    suite_arg: str = "",
    live: LiveSuite | None = None,
    tenant: str = "",
    runner: Runner | None = None,
) -> None:
    """Serve until interrupted, on loopback and nowhere else: this server has
    no authentication because it has no user, only a developer at the same
    machine, and there is no parameter to bind it anywhere else (ADR 0061
    §4.1).

    `allow_promote` defaults to refusing, and the startup line says which server
    this is either way. The refusing one names the flag there as well as in the
    header, so the discovery path does not run through the documentation.

    **The launch key is minted here, and there is no parameter to pass one in.**
    A key that could be supplied would have to come from somewhere — a file, a
    variable, an option — and every such place is readable by any process of
    the same user, which is the caller the key exists to refuse. Minted per
    start and held in memory, it has no home to read. (ADR 0033 §1)
    """
    # Filled after the bind and shared with every handler by reference, because
    # the port may not be known until then: `--port 0` means the operating
    # system chooses, and the allowlist has to name the port actually taken.
    # Binding twice to learn it would race another process for the number.
    known: set[str] = set()
    # One key for whichever writes the flags enable: the person who started
    # the server opens one browser, and that browser is the one that writes.
    # `--allow-run` mints it too: a run spends money, and the browser that
    # launches one is the one the person opened. (ADR 0081 §1)
    launch = (
        Launch.minted() if allow_promote or allow_record or runner is not None else None
    )
    # Read before the bind, so a package that declares a view digline cannot
    # serve stops the start with its name rather than a page later.
    extensions = installed_extensions()
    handler = partial(
        ViewHandler,
        suite=suite,
        store=store,
        pricing=pricing,
        known=known,
        launch=launch,
        promote=allow_promote,
        allow_record=allow_record,
        extensions=extensions,
        root=root,
        module=module,
        suite_arg=suite_arg,
        live=live,
        tenant=tenant,
        runner=runner,
    )
    with ThreadingHTTPServer((HOST, port), handler) as httpd:  # pyright: ignore[reportArgumentType]
        known.update(self_netlocs(HOST, int(httpd.server_address[1])))
        shown = f"http://{HOST}:{httpd.server_address[1]}/"
        if launch is not None:
            # The one place the key is ever shown: the output of the process,
            # which goes wherever whoever started it pointed it — a person's
            # terminal, or an agent's pipe after the plugin's hook has asked.
            shown += f"?{LAUNCH}={launch.key}"
        # Flushed, and the *bound* port rather than the requested one: with
        # `--port 0` the operating system chooses, and a caller that cannot read
        # which one would have to guess. Through `say()` like every other line
        # the CLI prints, so no door to a terminal is left unguarded
        # (0.13.0 delta-pass).
        # The URL stays the fourth word whichever server this is: a caller
        # reading the line for the bound port should not have to parse a mood.
        # The two lines that existed before `--allow-record` are kept word for
        # word: the README quotes the first.
        if allow_promote and allow_record:
            mode = (
                "promotion and the recorder's writes enabled, for the first "
                "browser that opens this address"
            )
        elif allow_record:
            mode = (
                "the recorder's writes enabled, for the first browser that opens "
                "this address; --allow-promote to promote"
            )
        elif allow_promote:
            mode = "promotion enabled, for the first browser that opens this address"
        else:
            mode = "read-only; --allow-promote to promote"
        if suite is None:
            # A tenant's pages: there is no run to promote, so the flag that
            # promotes is not offered, and the line says whose pages these are.
            mode = f"tenant {tenant!r}, no suite: where you are, and the recorder" + (
                "; the recorder's writes enabled, for the first browser that opens "
                "this address"
                if allow_record
                else ""
            )
        if runner is not None and suite is not None:
            # The flag named in the line, and the ceiling beside it: the line
            # a person reads before opening the address says the page spends
            # money, and how much at most per run. (ADR 0081 §1, §5)
            runs = (
                "partial measurements launched from the page under --allow-run, "
                f"each stopped above {runner.max_cost:g} USD"
            )
            if allow_promote or allow_record:
                mode = f"{mode}; and {runs}"
            else:
                mode = (
                    f"{runs}, for the first browser that opens this address; "
                    "--allow-promote to promote"
                )
        say(f"digline view on {shown} — {mode} — ctrl-c to stop")
        flush()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            say()


def project_root(root: str | Path) -> Path:
    return Path(root).resolve()
