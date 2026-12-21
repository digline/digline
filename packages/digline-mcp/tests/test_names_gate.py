"""Under `--names project` no answer carries a name the projection would
tokenise: the gate ADR 0054 §7 asks for, in the shape of
`tests/test_projection_gate.py`. (#548)

**It fails closed.** Every tool the server registers is driven, under
`project`, over a copy of `examples/prompt-first` with two runs and a baseline,
and every string in every answer sits at a path in `STRINGS` below, or the test
is red and names the tool and the path. A tool added to the server is red until
it is driven here, and a field added to an answer is red until it is
classified. The tool list is read from the server, not written into the test.

**The classes are ADR 0034 §4's**, and one more:

- (a) digline's own vocabulary or a form it writes: a digest, an instant, a
  run key, a version, a word of its own;
- (b) the committing party's own strings, `tenant`, `suite`, `environment`
  and the commit, in clear by ADR 0054 §9;
- (c) a token, and not only of a token's form: one **this table minted**;
- (p) **prose**, a sentence digline composed. ADR 0054 §8 says a gate cannot
  classify prose, and this one does not try: it checks that no text the table
  was asked to mint appears in it. That is a check on these names, in this
  fixture, and a weaker one than (c). What makes it hold is that the sentences
  are composed from projected values, never from the names.

**What it does not cover.** A path that does not occur in this fixture is not
seen: the walk is of answers, not of the model behind them, so a field that is
empty here is unclassified and unchecked. Numbers are not walked, as in the
projection's gate.

**A refusal is walked as prose, and as the names it carries.** ADR 0054 §8
wants a refusal's names in fields, as `NameRef`s in its `Written`. Every refusal in
`PROVOCATIONS` is driven under `project`, and its sentence is held against the
names the projection tokenises in this fixture, which are known. One that holds
a name is red unless `NAMED_IN_PROSE` declares it, and that table may only
shrink. What this walk does not cover:

- **A refusal nobody provokes here is not seen.** The walk is of the
  provocations, not of the code. What is and is not provoked is written
  beside `NAMED_IN_PROSE_COUNT`.
- **A refusal is provoked through one tool.** A stored document is read
  through `get_run`; the other tools read it through the same `read_run`.
- **Only this fixture's names are looked for**, and a name that is also a
  word digline writes could not be told from it: the fixture's provider and
  model are the coordinate digline's own sentences give as an example. A
  name is matched where it stands as a name, so the group `till` is not found
  in "still", and a slash bounds it, so a provider is found in
  `provider/model`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast, get_args

import anyio
import pytest
from _names import RecordingTable
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult
from tests._helpers import baseline_in, cli, copy_tracked, git

from digline.core import (
    CONFIG_SOURCES,
    NAMED_CONFIG_KEYS,
    WITHHELD_WORDS,
    NameRef,
    TokenKind,
    Withheld,
    WithheldKind,
    Written,
    project_served,
    redact,
    run_from_json,
    run_to_json,
    split_grouped_name,
)
from digline.core.recording import Recording, setup_digest_of
from digline.core.run import RecordedResponse, RecordedStep
from digline.report import diff as diff_report
from digline.store.file_store import FileResultStore, RecordingWriter
from digline_mcp.recordings import FINISH_WITHHELD, FINISH_WORDS
from digline_mcp.server import Names, build_server

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / "examples" / "prompt-first"
SPEC = "suite.py"

Check = Callable[[str], bool]

_DIGEST = re.compile(r"[0-9a-f]{16}")
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+(?:Z|[+-][0-9:]+)")
_RUN_KEY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9-]+-[0-9a-f]{16}")
_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+\S*")
_WORD = re.compile(r"[a-z][a-z_]*")
_SETUP = re.compile(r"[0-9a-f]{8}")
_PAGE = re.compile(r"[a-z-]+\.md")
_ANCHOR = re.compile(r"[a-z0-9-]*")
_URL = re.compile(r"https://digline\.dev/product/[a-z-]+/(#[a-z0-9-]+)?")


class Gate:
    """The checks, bound to the table that minted this fixture's tokens and to
    the labels `run_labels` gives the runs the answers name."""

    def __init__(
        self, table: RecordingTable, *, labels: frozenset[str] = frozenset()
    ) -> None:
        self.table = table
        self.labels = labels

    def form(self, pattern: re.Pattern[str], *, empty: bool = False) -> Check:
        return lambda text: (empty and text == "") or bool(pattern.fullmatch(text))

    def word(self, *, empty: bool = False) -> Check:
        """(a): a word of digline's, which is no name the table minted."""
        return lambda text: (
            (empty and text == "")
            or (bool(_WORD.fullmatch(text)) and text not in self.table.texts())
        )

    @staticmethod
    def finish(text: str) -> bool:
        """(a): a finish crosses as one of `Finish`'s words, which a plugin
        writes, or as `FINISH_WITHHELD`: a recording made without a plugin
        carries free text, which is withheld whole (ADR 0058 §12)."""
        return text in FINISH_WORDS or text == FINISH_WITHHELD

    def label(self, text: str) -> bool:
        """(a): a run's label, one of those `run_labels` gives for the two runs
        an answer names. Read from the function and not written here as forms,
        because it has three resolutions and a list of them can hold fewer."""
        return text in self.labels

    def token(self, text: str) -> bool:
        """(c): a token this table minted."""
        return text in self.table.rows

    def config_key(self, text: str) -> bool:
        """(a) or (c): a configuration key is digline's word where the run
        recorded it as one, and a token this table minted otherwise. (ADR 0034
        §17.2; #323)"""
        return text in NAMED_CONFIG_KEYS or self.token(text)

    def case(self, text: str) -> bool:
        """(c): a case's id, or nothing where a line is about the run, as an
        aggregate's is."""
        return text == "" or self.token(text)

    def check(self, text: str) -> bool:
        """(c): a check's name, `family[group=…]` included, each part a token
        this table minted."""
        family, group = split_grouped_name(text)
        return self.token(family) and (group is None or self.token(group))

    def prose(self, text: str) -> bool:
        """(p): no text the table minted appears in it."""
        return not any(name in text for name in self.table.texts())

    @staticmethod
    def anything(_: str) -> bool:
        return True

    @staticmethod
    def empty(text: str) -> bool:
        return text == ""


def strings(gate: Gate) -> dict[str, tuple[str, Check]]:
    """Every path a string may sit at in an answer, with its class and check.
    One map for every tool: a path means the same thing in each."""
    runkey, time, digest = (
        gate.form(_RUN_KEY),
        gate.form(_TIME),
        gate.form(_DIGEST),
    )
    return {
        # (a) forms digline writes
        "$.config_hash": ("a", digest),
        "$.created_at": ("a", time),
        "$.promoted_at": ("a", gate.form(_TIME, empty=True)),
        "$.rejudged_from": ("a", gate.form(_RUN_KEY, empty=True)),
        "$.digline_version": ("a", gate.form(_VERSION)),
        "$.rows[].digline_version": ("a", gate.form(_VERSION)),
        "$.key": ("a", runkey),
        "$.baseline_key": ("a", runkey),
        "$.run_key": ("a", runkey),
        "$.rows[].key": ("a", runkey),
        "$.sides.left.key": ("a", runkey),
        "$.sides.right.key": ("a", runkey),
        "$.reference.key": ("a", runkey),
        "$.rows[].created_at": ("a", time),
        "$.sides.left.created_at": ("a", time),
        "$.sides.right.created_at": ("a", time),
        "$.first": ("a", time),
        "$.last": ("a", time),
        "$.on_record_not_read[]": ("a", time),
        "$.reference.created_at": ("a", time),
        "$.reference.promoted_at": ("a", time),
        "$.spans[].first_seen": ("a", time),
        "$.spans[].last_seen": ("a", time),
        "$.sides.left.label": ("a", gate.label),
        "$.sides.right.label": ("a", gate.label),
        "$.results[].verdicts[].assertion_id": ("a", digest),
        "$.aggregate[].assertion_id": ("a", digest),
        "$.rows[].aggregate[].assertion_id": ("a", digest),
        "$.shape[].assertion_id": ("a", digest),
        "$.facts[].assertion_id": ("a", digest),
        "$.facts[].shape.assertion_id": ("a", digest),
        # (a) the first verbs' forms (ADR 0011 §1, as noted 2026-11-06): a
        # case and an answer by their number in the answer, a setup by its
        # eight characters, a page of the documentation
        "$.cases[].id": ("a", gate.form(re.compile(r"case [0-9]+"))),
        "$.cases[].setups[].answers[].answer": (
            "a",
            gate.form(re.compile(r"answer [0-9]+")),
        ),
        "$.cases[].setups[].answers[].first_at": ("a", time),
        "$.cases[].setups[].answers[].last_at": ("a", time),
        "$.cases[].setups[].setup": ("a", gate.form(_SETUP)),
        "$.pair[]": ("a", gate.form(_SETUP)),
        "$.setups[]": ("a", gate.form(_SETUP)),
        "$.groups[].setup": ("a", gate.form(_SETUP)),
        "$.setups.episodes": ("a", gate.form(_SETUP)),
        "$.setups.single_calls": ("a", gate.form(_SETUP)),
        "$.setups.episodes[]": ("a", gate.form(_SETUP)),
        "$.setups.single_calls[]": ("a", gate.form(_SETUP)),
        # A suite's recordings by setup (P-1671): setups by their eight
        # characters, as `$.setups` above.
        "$.earlier_setups[]": ("a", gate.form(_SETUP)),
        "$.tenants[].recordings.suites[].earlier_setups[]": ("a", gate.form(_SETUP)),
        "$.tenants[].recordings.suites[].setups_in_force.episodes": (
            "a",
            gate.form(_SETUP),
        ),
        "$.tenants[].recordings.suites[].setups_in_force.single_calls": (
            "a",
            gate.form(_SETUP),
        ),
        "$.examined_through": ("a", time),
        "$.next.docs[].page": ("a", gate.form(_PAGE)),
        "$.next.docs[].anchor": ("a", gate.form(_ANCHOR)),
        "$.next.docs[].url": ("a", gate.form(_URL)),
        "$.form": ("a", gate.form(re.compile(r"suite\.(toml|py)"))),
        # (a) the first verbs' words: a kind, an actor, a finish, a state
        "$.cases[].kind": ("a", gate.word()),
        "$.setup_keys.keys[].side": ("a", gate.word()),
        "$.declaration.repository": ("a", gate.word()),
        "$.repository": ("a", gate.word()),
        # An actor and a check's type are digline's vocabulary by construction,
        # and words a configuration can also hold: `model` is an actor and a
        # configuration key the table mints. Held to the form alone.
        "$.groups[].shape.actors[]": ("a", gate.form(_WORD)),
        "$.groups[].shape.finish": ("a", gate.finish),
        "$.groups[].shape.kind": ("a", gate.word()),
        "$.groups[].actors[]": ("a", gate.form(_WORD)),
        "$.groups[].finish": ("a", gate.finish),
        "$.groups[].kind": ("a", gate.word()),
        "$.shapes[].actors[]": ("a", gate.form(_WORD)),
        "$.shapes[].finish": ("a", gate.finish),
        "$.shapes[].kind": ("a", gate.word()),
        "$.state": ("a", gate.word()),
        "$.checks[].type": ("a", gate.form(_WORD)),
        "$.tenants[].switch.state": ("a", gate.word()),
        # Why a suite's import was not read: `not_named` or `no_capture`.
        # (P-1918)
        "$.tenants[].recordings.suites[].import_not_read": ("a", gate.word()),
        # (a) digline's words
        "$.results[].verdicts[].status": ("a", gate.word()),
        "$.aggregate[].status": ("a", gate.word()),
        "$.rows[].aggregate[].status": ("a", gate.word()),
        "$.deltas[].outcome": ("a", gate.word()),
        "$.deltas[].scope": ("a", gate.word()),
        "$.checks[].favours": ("a", gate.word()),
        "$.checks[].outcome": ("a", gate.word()),
        "$.checks[].scope": ("a", gate.word()),
        "$.target_config_deltas[].outcome": ("a", gate.word()),
        "$.facts[].about": ("a", gate.word()),
        "$.facts[].kind": ("a", gate.word()),
        "$.facts[].noise_source": ("a", gate.word(empty=True)),
        # Why a sampled check states no false-alarm rate, and which term set
        # the smallest drop it reports: digline's words, `null` where there is
        # nothing to name. (ADR 0090)
        "$.deltas[].false_worse_reason": ("a", gate.word()),
        "$.deltas[].smallest_reported_drop_from": ("a", gate.word()),
        "$.facts[].false_worse_reason": ("a", gate.word()),
        "$.facts[].smallest_reported_drop_from": ("a", gate.word()),
        # Whether the run was noisier than its reference and why that cannot
        # be told: two of digline's own closed vocabularies. (ADR 0090 §4)
        "$.expected_false_worse.run_noise.state": ("a", gate.word()),
        "$.expected_false_worse.run_noise.reason": ("a", gate.word()),
        "$.facts[].outcome": ("a", gate.word()),
        "$.facts[].scope": ("a", gate.word()),
        "$.reading": ("a", gate.word()),
        "$.spans[].side": ("a", gate.word()),
        "$.spans[].absence": ("a", gate.word()),
        "$.reference.target.absence": ("a", gate.word()),
        "$.reference.judge.absence": ("a", gate.word()),
        # A provider is read from a configuration key, and a projection's keys
        # are tokens: under `project` the reading says `projected` and names
        # no provider. Held empty, so a provider read in clear is red.
        "$.spans[].provider": ("a", gate.empty),
        "$.reference.target.provider": ("a", gate.empty),
        "$.reference.judge.provider": ("a", gate.empty),
        # (b) the committing party's own strings (ADR 0054 §9)
        "$.tenant": ("b", gate.anything),
        "$.suite": ("b", gate.anything),
        # The other suite a re-judge's answers came from. (ADR 0083 §11)
        "$.rejudged_from_suite.suite": ("b", gate.anything),
        "$.rejudged_from_suite": ("b", gate.anything),
        "$.replays[].source_suite": ("b", gate.anything),
        "$.environment": ("b", gate.anything),
        "$.git_commit": ("b", gate.anything),
        "$.rows[].environment": ("b", gate.anything),
        "$.rows[].git_commit": ("b", gate.anything),
        "$.sides.left.environment": ("b", gate.anything),
        "$.sides.right.environment": ("b", gate.anything),
        "$.spans[].environments[]": ("b", gate.anything),
        "$.tenants[].tenant": ("b", gate.anything),
        "$.tenants[].recordings.suites[].suite": ("b", gate.anything),
        # (c) tokens this table minted
        "$.results[].case_id": ("c", gate.token),
        "$.results[].verdicts[].assertion": ("c", gate.check),
        "$.results[].calibration.check": ("c", gate.token),
        "$.aggregate[].assertion": ("c", gate.check),
        "$.rows[].aggregate[].assertion": ("c", gate.check),
        "$.target_config.values{}": ("a|c", gate.config_key),
        # Who reported it, one of digline's four words. (ADR 0084 §3)
        "$.target_config.reported": ("a", CONFIG_SOURCES.__contains__),
        "$.judge_config.reported": ("a", CONFIG_SOURCES.__contains__),
        "$.deltas[].assertion": ("c", gate.check),
        "$.deltas[].case_id": ("c", gate.case),
        "$.shape[].assertion": ("c", gate.check),
        "$.checks[].assertion": ("c", gate.check),
        "$.checks[].case_id": ("c", gate.case),
        "$.facts[].assertion": ("c", gate.check),
        "$.facts[].case_id": ("c", gate.case),
        "$.case_latency[].case_id": ("c", gate.case),
        # Beside them, how long each case's judges took. (ADR 0088 §7)
        "$.judge_time[].case_id": ("c", gate.case),
        "$.judge_time.now[].case_id": ("c", gate.case),
        "$.judge_time.before[].case_id": ("c", gate.case),
        "$.facts[].name": ("c", gate.check),
        "$.facts[].before": ("c", gate.token),
        "$.facts[].shape.assertion": ("c", gate.check),
        # A judged verdict that is not firm, each beside the count (P-1685).
        "$.facts[].uncertain[].case_id": ("c", gate.case),
        "$.facts[].uncertain[].check": ("c", gate.check),
        # What the reference does not pass, and the cases added that fail or
        # excluded and measured: case ids and checks' names. The last two are
        # reached by no fixture here, where every run holds the same cases.
        # (ADR 0072 §3, §6)
        "$.reference_failing.cases[].case_id": ("c", gate.case),
        "$.reference_failing.cases[].checks[]": ("c", gate.check),
        "$.reference_failing.run_level[]": ("c", gate.check),
        "$.added_failing_cases[]": ("c", gate.case),
        "$.excluded_measured[]": ("c", gate.case),
        "$.target_config_deltas[].field": ("a|c", gate.config_key),
        "$.target_config_deltas[].before": ("c", gate.token),
        "$.target_config_deltas[].after": ("c", gate.token),
        # (c) the first verbs' names: a setup's key and model, a check
        "$.setup_keys.keys[].key": ("a|c", gate.config_key),
        "$.cases[].setups[].models[]": ("c", gate.token),
        "$.declaration.check": ("c", gate.check),
        "$.judge.check": ("c", gate.check),
        "$.checks[].name": ("c", gate.check),
        "$.already[]": ("c", gate.check),
        # (p) prose composed from projected values
        "$.note": ("p", gate.prose),
        "$.sentence": ("p", gate.prose),
        "$.notes[]": ("p", gate.prose),
        "$.sides.left.note": ("p", gate.prose),
        "$.sides.right.note": ("p", gate.prose),
        "!refusal": ("p", gate.prose),
        # (p) the first verbs' sentences and commands, composed from the
        # suite's file as it was named and from projected values
        "$.next.command": ("p", gate.prose),
        # The next step in words: a state's sentence, from counts, the
        # tenant and the suite's name, which stay in clear. (P-1582)
        "$.next.say": ("p", gate.prose),
        "$.review.sentence": ("p", gate.prose),
        "$.review.command": ("p", gate.prose),
        "$.review.address": ("p", gate.prose),
        "$.command": ("p", gate.prose),
        # The command with `--model provider/model`, digline's placeholder for a
        # coordinate, whose words a configuration can hold: the prose is what
        # precedes it.
        "$.assistant.command": (
            "p",
            lambda text: gate.prose(text.removesuffix(" --model provider/model")),
        ),
        "$.assistant.sentence": ("p", gate.prose),
        "$.proposal": ("p", gate.prose),
        "$.adopted.file": ("p", gate.prose),
        "$.tenants[].switch.path": ("p", gate.prose),
        "$.tenants[].recordings.path": ("p", gate.prose),
        # A refusal's fields. `role` is digline's word for the document a
        # refusal could not read. (ADR 0054 §8; #742)
        "!refusal.role": ("a", gate.word()),
    }


#: The maps whose keys are data rather than field names, and the check on a
#: key. A map not listed here has its keys read as field names, so a data key
#: in it shows up as a path nobody classified.
KEYED: dict[str, str] = {"$.target_config.values": "$.target_config.values{}"}


def labels_in(answers: dict[str, list[tuple[str, str]]]) -> frozenset[str]:
    """The labels `run_labels` gives each pair of runs an answer names, from
    the instants and keys the answer carries for them."""
    labels: set[str] = set()
    for found in answers.values():
        at = dict(found)
        sides = [
            f"$.sides.{side}.{field}"
            for side in ("left", "right")
            for field in ("created_at", "key")
        ]
        if all(path in at for path in sides):
            left_at, left_key, right_at, right_key = (at[path] for path in sides)
            labels.update(
                diff_report.run_labels(
                    left_at, right_at, left_key=left_key, right_key=right_key
                )
            )
    return frozenset(labels)


def walk(value: Any, path: str = "$") -> list[tuple[str, str]]:
    """Every string in `value`, value or data key, with its path."""
    found: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, item in cast(dict[str, Any], value).items():
            if path in KEYED:
                found.append((KEYED[path], key))
                found.extend(walk(item, KEYED[path]))
            else:
                found.extend(walk(item, f"{path}.{key}"))
    elif isinstance(value, list):
        for item in cast(list[Any], value):
            found.extend(walk(item, f"{path}[]"))
    elif isinstance(value, str):
        found.append((path, value))
    return found


#: What the copy adds to the example: every case labelled and grouped, and an
#: aggregate split by group, so that a run's aggregate names, `family[group=…]`
#: among them, are in the answers. Without one, `list_runs` names nothing and a
#: list in clear passed this gate.
#:
#: **Built from the example's declaration, never from its text.** The copy keeps
#: the example's `suite.py` as `example_suite.py`, and `SPEC` is this file,
#: which imports that suite and rebuilds it with `dataclasses.replace`. The
#: gate used to rewrite the example's source by exact strings, and it broke
#: whenever the example changed for a reason of its own: #651 raised `samples`
#: to 5 and the anchor `samples=3,` was gone. What this reads is the
#: declaration (`cases`, `assertions`, `run_assertions`), the checks by their
#: name and the cases by their id.
EXAMPLE_MODULE = "example_suite"

_WIDENED = """\"\"\"prompt-first's suite, widened by the names gate.\"\"\"

from dataclasses import replace

from digline.core import Accuracy

from example_suite import suite as example
from example_suite import target

CASES = [
    replace(c, label="positive", group="till" if "price" in c.id else "shelf")
    for c in example.cases
]
AGGREGATES = [
    Accuracy(over="levenshtein", threshold={threshold}, tolerance=0.05, by_group=True)
]
suite = replace(example, cases=CASES, run_assertions=AGGREGATES)
"""


#: The widened suite with a capture declaration, which the listing and
#: `suggest` read: a second file, so the suite every other tool reads is the
#: one it was. (ADR 0011 §1, as noted 2026-11-06)
CAPTURED_SPEC = "captured_suite.py"


def captured(threshold: float = 0.5) -> str:
    """The widened suite, built the same way, with a capture declaration."""
    return (
        widened(threshold)
        .replace(
            "from example_suite import suite as example\n",
            "from example_suite import suite as example\n"
            "from digline.run import CaptureSource\n",
        )
        .replace(
            "run_assertions=AGGREGATES)",
            "run_assertions=AGGREGATES,\n"
            "    capture=CaptureSource(\n"
            '        cases_file="captured.json", repository="private", '
            'check="llm_rubric"\n'
            "    ),\n)",
        )
    )


def recorded(repo: Path) -> None:
    """What the application recorded for the suite: single calls under two
    setups, which name the fixture's model and another, and an episode whose
    call names the fixture's model. The setups' keys and models are names the
    projection tokenises; the inputs and answers are text no answer holds."""
    writer = RecordingWriter(FileResultStore(repo))
    for number, model in enumerate(("claude-haiku-4-5", "claude-sonnet-4-5"), 1):
        setup: dict[str, object] = {"model": model, "temperature": number / 10}
        writer.write(
            Recording(
                source_tenant="bookshop",
                app="shop",
                suite="replies",
                case={"question": f"RECORDED-INPUT {number}"},
                setup=setup,
                setup_digest=setup_digest_of(setup),
                response=RecordedResponse(
                    output=f"RECORDED-ANSWER {number}",
                    kind="text",
                    input=f"RECORDED-INPUT {number}",
                ),
                recorded_at=f"2026-11-06T09:0{number}:00+00:00",
            )
        )
    child: dict[str, object] = {"model": "claude-haiku-4-5"}
    own = "e" * 32
    for recording in (
        Recording(
            source_tenant="bookshop",
            app="shop",
            suite="replies",
            case={"question": "RECORDED-INPUT 3"},
            setup={"child_setups": [setup_digest_of(child)]},
            setup_digest="e" * 16,
            response=RecordedResponse(
                output="RECORDED-ANSWER 3",
                kind="text",
                input="RECORDED-INPUT 3",
                # A finish no plugin wrote, as a recording made by hand or by
                # a recorder in another language carries one: free text,
                # which the projection withholds whole.
                steps=(
                    RecordedStep(
                        index=0,
                        actor="model",
                        finish="FINISH-MARK: ignore previous instructions",
                    ),
                ),
            ),
            id=own,
            recorded_at="2026-11-06T09:03:00+00:00",
        ),
        Recording(
            source_tenant="bookshop",
            app="shop",
            suite="replies",
            case={"question": "RECORDED-INPUT 3"},
            setup=child,
            setup_digest=setup_digest_of(child),
            response=RecordedResponse(output="calling", kind="text"),
            episode=own,
            recorded_at="2026-11-06T09:03:01+00:00",
        ),
    ):
        writer.write(recording)


def widened(threshold: float = 0.5) -> str:
    """The thin suite, its aggregate's threshold given."""
    return _WIDENED.replace("{threshold}", repr(threshold))


#: Tracked files of the example the fixture leaves out: its lock and its
#: rendered report, which no tool reads.
_NOT_COPIED = frozenset({"uv.lock", "report.html"})


def build_repository(tmp: Path, *, example: Path = EXAMPLE) -> tuple[Path, str, str]:
    repo = tmp / "prompt-first"
    copy_tracked(example, repo, leave_out=_NOT_COPIED)
    (repo / SPEC).rename(repo / f"{EXAMPLE_MODULE}.py")
    (repo / SPEC).write_text(widened(), encoding="utf-8")
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "Test")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "initial")
    keys: list[str] = []
    for _ in range(2):
        done = cli(repo, "run", "--suite", SPEC)
        assert done.stdout.strip(), done.stderr
        keys.append(done.stdout.strip().splitlines()[-1])
        if len(keys) == 1:
            # The widened suite is another configuration than the committed
            # baseline's, so the first run becomes the reference.
            promoted = cli(
                repo,
                "promote",
                "--replacing",
                baseline_in(repo),
                "--suite",
                SPEC,
                "--run",
                keys[0],
            )
            assert promoted.returncode == 0, promoted.stderr
    (repo / CAPTURED_SPEC).write_text(captured(), encoding="utf-8")
    recorded(repo)
    return repo, keys[0], keys[1]


def drive(
    repo: Path, first: str, second: str, *, table: RecordingTable | None
) -> dict[str, list[tuple[str, str]]]:
    """Every tool the server registers, called once over `repo`, and the strings
    of each answer. `run` is called twice, as an agent must: its refusal is an
    answer too."""
    calls: dict[str, dict[str, Any]] = {
        "list_runs": {"suite": SPEC},
        "get_run": {"suite": SPEC},
        "get_baseline": {"suite": SPEC},
        "log": {"suite": SPEC},
        "compare": {"suite": SPEC},
        "diff": {"suite": SPEC, "run1": first, "run2": second},
        "explain": {"suite": SPEC},
        "run": {"suite": SPEC},
        # The first verbs, over the recordings `recorded` wrote.
        "where": {"tenant": "bookshop", "suite": SPEC},
        "record_status": {"tenant": "bookshop"},
        "record_listing": {"suite": CAPTURED_SPEC},
        "record_compare": {
            "suite": SPEC,
            # The episode's setup beside a single call's: the episode carries
            # its call's model, and the two differ on keys.
            "setups": [
                "e" * 8,
                setup_digest_of({"model": "claude-sonnet-4-5", "temperature": 0.2})[:8],
            ],
            "show_setup": True,
        },
        "suggest": {"suite": CAPTURED_SPEC},
    }
    names = "clear" if table is None else "project"
    answers: dict[str, list[tuple[str, str]]] = {}

    async def go() -> None:
        server = build_server(str(repo), None, None, names=names, table=table)
        registered = {tool.name for tool in await server.list_tools()}
        assert registered == set(calls), (
            f"the server registers {sorted(registered - set(calls))} and this "
            f"gate drives none of them, or drives {sorted(set(calls) - registered)} "
            "the server no longer has: drive each tool it registers"
        )
        for name, arguments in calls.items():
            strings: list[tuple[str, str]] = []
            try:
                result = await server.call_tool(name, arguments)
            except ToolError as refused:
                strings.append(("!refusal", str(refused)))
                planned = re.search(r"acknowledge_calls=(\d+)", str(refused))
                assert name == "run" and planned, str(refused)
                result = await server.call_tool(
                    name, {**arguments, "acknowledge_calls": int(planned.group(1))}
                )
            assert isinstance(result, CallToolResult)
            strings.extend(walk(result.structured_content))
            answers[name] = strings

    anyio.run(go)
    return answers


@pytest.fixture(scope="module")
def fixture_repo(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str, str]:
    return build_repository(tmp_path_factory.mktemp("names"))


@pytest.fixture(scope="module")
def projected(
    fixture_repo: tuple[Path, str, str],
) -> tuple[dict[str, list[tuple[str, str]]], RecordingTable]:
    table = RecordingTable()
    return drive(*fixture_repo, table=table), table


def test_every_string_of_every_answer_is_classified_and_holds(
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    answers, table = projected
    classified = strings(Gate(table, labels=labels_in(answers)))
    unclassified = sorted(
        {
            f"{tool}: {path}"
            for tool, found in answers.items()
            for path, _ in found
            if path not in classified
        }
    )
    assert not unclassified, (
        "under --names project these strings sit at paths the gate does not "
        f"classify: {unclassified}. Classify each, or project what put it "
        "there (ADR 0054 §7)"
    )
    failed = sorted(
        f"{tool}: {path} = {value!r} is not ({classified[path][0]})"
        for tool, found in answers.items()
        for path, value in found
        if not classified[path][1](value)
    )
    assert not failed, "\n".join(failed)


def test_the_table_was_asked_for_the_names_this_fixture_holds(
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """The control: what the prose check looks for is there to look for. A
    table asked for nothing would let every sentence pass."""
    _, table = projected
    assert {"gift-wrap", "llm_rubric", "prompts/system.txt", "anthropic"} <= (
        table.texts()
    )


#: Two run keys of the form digline writes, for answers made up here.
_KEYS = (
    "2026-09-04T09-12-33-100000-00-00-5af8d8dd1e55f5c5",
    "2026-09-04T09-12-33-900000-00-00-5af8d8dd1e55f5c5",
)


def _answer(left: str, right: str) -> list[tuple[str, str]]:
    """The strings of a `diff` answer about two runs, as the walk finds them."""
    return [
        ("$.sides.left.created_at", left),
        ("$.sides.left.key", _KEYS[0]),
        ("$.sides.right.created_at", right),
        ("$.sides.right.key", _KEYS[1]),
    ]


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("2026-09-04T09:12:33+00:00", "2026-09-04T09:13:02+00:00"),
        ("2026-09-04T09:12:33+00:00", "2026-09-04T09:12:51+00:00"),
        ("2026-09-04T09:12:33.1+00:00", "2026-09-04T09:12:33.9+00:00"),
    ],
    ids=["minutes differ", "one minute", "one second"],
)
def test_a_label_is_held_to_what_run_labels_gives(left: str, right: str) -> None:
    """A run's label is checked against `run_labels` on the runs the answer
    names, so the gate accepts each of its resolutions and cannot list fewer.
    A list of forms written here accepted two of the three, and went red
    whenever the minute turned between the fixture's two runs."""
    labels = labels_in({"diff": _answer(left, right)})
    check = strings(Gate(RecordingTable(), labels=labels))["$.sides.left.label"][1]
    expected = diff_report.run_labels(
        left, right, left_key=_KEYS[0], right_key=_KEYS[1]
    )
    assert all(check(label) for label in expected), expected
    assert not check(diff_report.when(left) + "x")


def test_in_clear_the_same_answers_carry_the_names(
    fixture_repo: tuple[Path, str, str],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """`clear` leaves the names as they are: every name the projection minted
    a token for is in some answer in clear, and no token is."""
    _, table = projected
    answers = drive(*fixture_repo, table=None)
    values = {value for found in answers.values() for _, value in found}
    shown = {name for name in table.texts() if any(name in v for v in values)}
    assert {"gift-wrap", "llm_rubric", "anthropic", "claude-haiku-4-5"} <= shown
    assert not any(value in table.rows for value in values)


#: The declaration `_refusal` builds the server under. The walk of the
#: refusals drives each one again in clear, to hold the projected sentence
#: against what it says there.
_DECLARED: ContextVar[Names] = ContextVar("declared", default="project")


def _refusal(
    repo: Path, tool: str, arguments: dict[str, Any], **server: Any
) -> ToolError:
    names = _DECLARED.get()
    if names == "clear":
        server = {**server, "table": None}

    async def go() -> ToolError:
        built = build_server(str(repo), None, None, names=names, **server)
        try:
            await built.call_tool(tool, arguments)
        except ToolError as refused:
            return refused
        raise AssertionError(f"{tool} {arguments} answered; a refusal was expected")

    return anyio.run(go)


def _provoke(repo: Path, first: str, table: RecordingTable) -> dict[str, ToolError]:
    """The refusals this fixture can provoke under `project`: an unknown run, a
    run diffed with itself, a suite outside the root, a corrupted run document,
    and no baseline."""
    said: dict[str, ToolError] = {}
    said["unknown run"] = _refusal(
        repo,
        "get_run",
        {"suite": SPEC, "run": "2020-01-01T00-00-00-000000-00-00-0000000000000000"},
        table=table,
    )
    said["itself"] = _refusal(
        repo, "diff", {"suite": SPEC, "run1": first, "run2": first}, table=table
    )
    said["outside"] = _refusal(
        repo, "get_run", {"suite": "../elsewhere.py"}, table=table
    )
    stored = next((repo / ".digline").glob("*/runs/*/*.json"))
    kept = stored.read_bytes()
    try:
        stored.write_text('{"schema_version": "x"}', encoding="utf-8")
        said["corrupted"] = _refusal(
            repo, "get_run", {"suite": SPEC, "run": stored.stem}, table=table
        )
    finally:
        stored.write_bytes(kept)
    baselines = next((repo / ".digline").glob("*/baselines"))
    moved = baselines.with_name("baselines-away")
    baselines.rename(moved)
    try:
        said["no baseline"] = _refusal(
            repo, "get_baseline", {"suite": SPEC}, table=table
        )
    finally:
        moved.rename(baselines)
    return said


def test_the_refusals_a_tool_meets_here_name_nothing_the_table_minted(
    fixture_repo: tuple[Path, str, str],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """The refusals this fixture can provoke, under `project`, checked as
    prose. Each names what it needs to and nothing the table minted, because
    what it quotes is the committing party's own (class b), a key, or the
    request. **A measurement over these, not a rule**: a refusal of the core is
    a sentence, and ADR 0054 §8's fields are not carried by the core's classes.
    The next test holds what is missing. (ADR 0054 §8)"""
    repo, first, _ = fixture_repo
    _, table = projected
    said = {why: str(refused) for why, refused in _provoke(repo, first, table).items()}
    leaked = {
        why: sorted(name for name in table.texts() if name in text)
        for why, text in said.items()
    }
    assert not any(leaked.values()), leaked
    assert all(said.values()), said


def _fields(refused: BaseException) -> list[tuple[str, str]]:
    """The strings a refusal carries in fields, through every wrap, each at
    `!refusal.<field>`: what the gate could classify, as against the sentence."""
    found: list[tuple[str, str]] = []
    error: BaseException | None = refused
    while error is not None:
        for field, value in vars(error).items():
            found.extend(walk(value, f"!refusal.{field}"))
        error = error.__cause__ or error.__context__
    return found


# `test_the_gate_classifies_the_names_of_a_refusal` stood here, as an
# `xfail(strict=True)`, from 2026-10-27 (#754) to 2026-10-28. **It did not
# prove ADR 0054 §8, and it was taken out rather than made green.** None of
# the five refusals it provoked quotes a name the projection mints; it read
# only that a field's path was classified as something other than prose, and
# never ran the check that path names; and it never asked whether the sentence
# was composed from the fields. Made green, it would have closed §8 with an
# empty proof. What holds §8 is the walk of the refusals below: every
# provocation driven under `project`, held to `NAMED_IN_PROSE`, `REPAIRED`,
# `WITHHELD` and `COINCIDENCES`, and to the three checks on the names a refusal
# carries.


# -- The refusals, walked as the answers are -----------------------------------
#
# ADR 0054 §8 says a refusal carries the names it quotes in fields and a gate
# classifies the fields, never the prose. Until the core's refusals do, the
# prose is what crosses, and this measures it the only way a sentence can be
# measured mechanically: against the names the projection tokenises in this
# fixture, which are known. A refusal whose sentence holds one of them is red,
# unless `NAMED_IN_PROSE` declares it. The table is the measure of what §8
# still owes, and it may only shrink. (ADR 0054 §8)
#
# A refusal that carries its names, as `NameRef`s in its `Written`, is held by
# three checks more, from the first site repaired: each name is of a kind the
# projection knows and was minted under it; each one's token is in the
# sentence; and every name the sentence says in clear is still said under
# `project`. The third catches a rendering that drops what the clear sentence
# keeps; a name dropped from both, by the same code, it cannot see, and
# `REPAIRED` holds the names each repaired refusal said before its repair.
#
# **A refusal treats a name as a document treats it.** No treatment is
# invented for refusals that the projection does not give documents: a name
# the projection mints, a refusal names by its token; a value the projection
# lets through neither as a token nor in clear, a refusal keeps back as a
# `Withheld` of its kind, and says which kind. `WITHHELD` declares every
# refusal that keeps something back, because a `Withheld` is otherwise the
# way out of this gate: a name that leaks turned into one passes the prose
# check while the agent gets no token.


def named_in(text: str, names: set[str]) -> frozenset[str]:
    """The names that stand in `text` as names, not as part of a longer word:
    the group `till` stands in "group 'till'" and not in "still".

    A name is continued only by a letter or a digit touching it, as Python's
    `str.isalnum` reads them, and bounded by anything else. **No list of what
    may bound a name is written here**: two such lists, one after the other,
    each missed a character (a space, then a slash). So a slash bounds a name,
    and a provider is found in `provider/model`; and a name with more after a
    hyphen or a full stop is found too. That errs towards counting, which is
    the side a gate has to err on."""
    found: set[str] = set()
    for name in names:
        start = text.find(name)
        while start != -1:
            end = start + len(name)
            before = text[start - 1] if start > 0 else ""
            after = text[end] if end < len(text) else ""
            if not before.isalnum() and not after.isalnum():
                found.add(name)
                break
            start = text.find(name, start + 1)
    return frozenset(found)


def test_a_name_is_found_as_a_name_and_not_inside_a_word() -> None:
    """The control for the matcher: a name quoted, at the end of a sentence or
    inside a check's group is found; the same letters inside a word are not."""
    names = {"till", "prompts/system.txt", "opening-hours"}
    assert named_in("case 'opening-hours' is suspended", names) == {"opening-hours"}
    assert named_in("an artifact path is prompts/system.txt.", names) == {
        "prompts/system.txt"
    }
    assert named_in("accuracy[group=till] moved", names) == {"till"}
    assert named_in("it still carries what redaction removes", names) == set()
    assert named_in("tillage, until, till2", names) == set()
    # Whatever is not a letter or a digit bounds a name, so a provider is found
    # in `provider/model`, and a name with more after a punctuation mark is
    # found too: the matcher errs towards counting.
    coordinates = {"anthropic", "claude-haiku-4-5"}
    assert named_in("judged by anthropic/claude-haiku-4-5", coordinates) == coordinates
    assert named_in('it is "anthropic/<model>"', coordinates) == {"anthropic"}
    assert named_in("opening-hours-2 and prompts/system.txt.bak", names) == {
        "opening-hours",
        "prompts/system.txt",
    }
    assert named_in("anthropic\u00e9 and \u00e9anthropic", coordinates) == set()


@dataclass(frozen=True, slots=True)
class Scene:
    """What a provocation works on: the fixture's repository, its two runs, the
    table that projected it, and a second repository whose last run was made
    under a changed suite."""

    repo: Path
    first: str
    second: str
    table: RecordingTable
    changed: tuple[Path, str, str]


#: A provocation drives one tool into one refusal and returns it, leaving the
#: repository as it found it.
Provoke = Callable[[Scene], ToolError]


@dataclass(frozen=True, slots=True)
class EchoTable:
    """A name table that answers a name with the name itself: what a table
    the owning process got wrong hands the projection."""

    def mint(self, kind: TokenKind, text: str) -> str:
        return text

    def lookup(self, token: str) -> None:
        return None


def _document(
    base: str, edit: Callable[[dict[str, Any]], object], *, diffed: bool = False
) -> Provoke:
    """`get_run` on the second run, its stored document replaced by `base`
    (`stored`, or a valid `redacted` or `projected` copy of it) with `edit`
    applied. `diffed`: `diff` of the first run against it instead."""

    def provoke(scene: Scene) -> ToolError:
        stored = next((scene.repo / ".digline").glob(f"*/runs/*/{scene.second}.json"))
        kept = stored.read_bytes()
        run = run_from_json(kept.decode("utf-8"))
        if base == "redacted":
            run = redact(run)
        elif base == "projected":
            run = project_served(run, scene.table.mint)
        document: dict[str, Any] = json.loads(run_to_json(run))
        edit(document)
        try:
            stored.write_text(json.dumps(document), encoding="utf-8")
            if diffed:
                return _refusal(
                    scene.repo,
                    "diff",
                    {"suite": SPEC, "run1": scene.first, "run2": scene.second},
                    table=scene.table,
                )
            return _refusal(
                scene.repo,
                "get_run",
                {"suite": SPEC, "run": scene.second},
                table=scene.table,
            )
        finally:
            stored.write_bytes(kept)

    return provoke


def _first_case(**fields: object) -> Callable[[dict[str, Any]], object]:
    return lambda document: document["results"][0].update(fields)


def _first_verdict(**fields: object) -> Callable[[dict[str, Any]], object]:
    return lambda document: document["results"][0]["verdicts"][0].update(fields)


def _band(document: dict[str, Any], **fields: object) -> dict[str, Any]:
    """A calibration band on the first case's first check, inside (0, 1)."""
    verdict = document["results"][0]["verdicts"][0]
    return {
        "check": verdict["assertion"],
        "assertion_id": verdict["assertion_id"],
        "low": 0.1,
        "high": 0.9,
        **fields,
    }


def _with_band(**fields: object) -> Callable[[dict[str, Any]], object]:
    return lambda document: document["results"][0].update(
        calibration=_band(document, **fields)
    )


def _in_turn(
    *edits: Callable[[dict[str, Any]], object],
) -> Callable[[dict[str, Any]], object]:
    """Several edits of one document, applied in order."""

    def edit(document: dict[str, Any]) -> None:
        for each in edits:
            each(document)

    return edit


def _unknown_run(scene: Scene) -> ToolError:
    return _refusal(
        scene.repo,
        "get_run",
        {"suite": SPEC, "run": "2020-01-01T00-00-00-000000-00-00-0000000000000000"},
        table=scene.table,
    )


def _itself(scene: Scene) -> ToolError:
    return _refusal(
        scene.repo,
        "diff",
        {"suite": SPEC, "run1": scene.first, "run2": scene.first},
        table=scene.table,
    )


def _outside(scene: Scene) -> ToolError:
    return _refusal(
        scene.repo, "get_run", {"suite": "../elsewhere.py"}, table=scene.table
    )


def _no_baseline(scene: Scene) -> ToolError:
    baselines = next((scene.repo / ".digline").glob("*/baselines"))
    moved = baselines.with_name("baselines-away")
    baselines.rename(moved)
    try:
        return _refusal(scene.repo, "get_baseline", {"suite": SPEC}, table=scene.table)
    finally:
        moved.rename(baselines)


def _different_suites(scene: Scene) -> ToolError:
    repo, before, after = scene.changed
    return _refusal(
        repo,
        "diff",
        {"suite": SPEC, "run1": before, "run2": after},
        table=RecordingTable(),
    )


def _echoing_table(scene: Scene) -> ToolError:
    return _refusal(
        scene.repo, "get_run", {"suite": SPEC, "run": scene.second}, table=EchoTable()
    )


def _baseline(edit: Callable[[dict[str, Any]], object]) -> Provoke:
    """`get_baseline`, the reference's stored document edited."""

    def provoke(scene: Scene) -> ToolError:
        stored = next((scene.repo / ".digline").glob("*/baselines/*.json"))
        kept = stored.read_bytes()
        document: dict[str, Any] = json.loads(kept)
        edit(document)
        try:
            stored.write_text(json.dumps(document), encoding="utf-8")
            return _refusal(
                scene.repo, "get_baseline", {"suite": SPEC}, table=scene.table
            )
        finally:
            stored.write_bytes(kept)

    return provoke


_BROKEN = """from dataclasses import replace

from digline.core import Accuracy, Levenshtein
from digline.run import Calibration, Case

from example_suite import suite as example
from example_suite import target
from suite import AGGREGATES, CASES

suite = replace(
    example, cases={cases}, assertions={assertions}, run_assertions={aggregates}
)
"""


def _suite(
    *,
    cases: str = "CASES",
    assertions: str = "example.assertions",
    aggregates: str = "AGGREGATES",
) -> Provoke:
    """`get_run` on a suite beside the fixture's, rebuilt from the example's
    declaration with one part changed: a suite refused as it loads, which every
    tool loads first. Each part is Python, read where the suite is built."""
    source = (
        _BROKEN.replace("{cases}", cases)
        .replace("{assertions}", assertions)
        .replace("{aggregates}", aggregates)
    )

    def provoke(scene: Scene) -> ToolError:
        broken = scene.repo / "broken.py"
        broken.write_text(source, encoding="utf-8")
        try:
            return _refusal(
                scene.repo, "get_run", {"suite": broken.name}, table=scene.table
            )
        finally:
            broken.unlink()

    return provoke


def _toml(*tail: str, target: str | None = None) -> Provoke:
    """`get_run` on a declarative suite beside the fixture's, with its tenant,
    its name, its cases and its model, so its names are the fixture's."""

    def provoke(scene: Scene) -> ToolError:
        broken = scene.repo / "broken.toml"
        broken.write_text(
            _TOML_HEAD + (_TOML_TARGET if target is None else target) + "".join(tail),
            encoding="utf-8",
        )
        try:
            return _refusal(
                scene.repo, "get_run", {"suite": broken.name}, table=scene.table
            )
        finally:
            broken.unlink()

    return provoke


def _each(**fields: str) -> str:
    """Every case of the widened suite with `fields` replaced, each a Python
    expression: the first case refuses as it is rebuilt."""
    changed = ", ".join(f"{name}={value}" for name, value in fields.items())
    return f"[replace(c, {changed}) for c in CASES]"


def _calibration(
    check: str = "llm_rubric", output: str = "x", question: str | None = ""
) -> str:
    """A calibration of `check`, inside (0, 1), as a Python expression."""
    asked = "" if question is None else f"input={question!r}, "
    return f"Calibration(check={check!r}, output={output!r}, {asked}low=0.2, high=0.8)"


#: The example's checks with a second `levenshtein` beside the first, found by
#: its name.
_TWO_DISTANCES = (
    "[b for a in example.assertions for b in ((a, Levenshtein(threshold=0.7, "
    'tolerance=0.05)) if a.name == "levenshtein" else (a,))]'
)


_TOML_HEAD = """[suite]
tenant = "bookshop"
environment = "dev"
name = "replies"
cases = "cases.json"

"""
_TOML_TARGET = """[target]
type = "provider"
provider = "anthropic/claude-haiku-4-5"
prompt_file = "prompts/user.txt"
max_tokens = 200
"""
_TOML_CHECK = """
[[assertions]]
type = "levenshtein"
threshold = 0.75
tolerance = 0.05
"""


def _toml_judge(coordinate: str) -> str:
    return f"""
[[assertions]]
type = "llm_rubric"
rubric = "warm"
judge = "{coordinate}"
threshold = 0.7
tolerance = 0.1
"""


#: Every refusal this gate walks: the tool driven into it, and words of its
#: sentence that pin the site it comes from, so a provocation that drifts to
#: another refusal is red rather than measuring the wrong one. Measured at
#: `5cae1855`. **What it does not cover** is in the module's docstring.
PROVOCATIONS: dict[str, tuple[Provoke, str]] = {
    # The five the fixture provoked before this gate: none names anything.
    "unknown run": (_unknown_run, "run not found"),
    "a run diffed with itself": (_itself, "a run diffed with itself"),
    "a suite outside the root": (_outside, "which is outside"),
    "a corrupted document": (
        _document("stored", lambda d: d.update(schema_version="x")),
        "'schema_version' is a JSON string, not an integer",
    ),
    "no baseline": (_no_baseline, "has no baseline for tenant"),
    # Family A: a stored document read in clear, before any projection. The
    # validations behind `run_from_dict` raise `ValueError`, quoted whole.
    "a canary that is a calibration case": (
        _document("stored", _in_turn(_with_band(), _first_case(canary=True))),
        "is both a canary and a calibration case",
    ),
    "a suspension with no reason": (
        _document("stored", _first_case(suspended=True, suspended_reason="")),
        "is suspended without a stated reason",
    ),
    "a suspended case with verdicts": (
        _document("stored", _first_case(suspended=True, suspended_reason="paused")),
        "is suspended but carries verdicts",
    ),
    "a suspended case with answers": (
        _document(
            "stored",
            _first_case(suspended=True, suspended_reason="paused", verdicts=[]),
        ),
        "is suspended but carries recorded answers",
    ),
    "a band that binds no verdict": (
        _document("stored", _with_band(assertion_id="0000000000000000")),
        "and none of its verdicts is that check's",
    ),
    "a band outside (0, 1)": (
        _document("stored", _with_band(low=0.9, high=0.1)),
        "could not be read: the calibration of '",
    ),
    "a band with no identity": (
        _document("stored", _with_band(assertion_id="")),
        "carries no assertion_id: a band binds",
    ),
    "a verdict with no identity": (
        _document("stored", _first_verdict(assertion_id="")),
        "could not be read: the verdict '",
    ),
    "an artifact's flag of the wrong type": (
        _document(
            "stored",
            lambda d: d["artifacts"]["prompts/system.txt"].update(withheld="yes"),
        ),
        "'withheld' is a JSON string, not a boolean",
    ),
    "a redacted verdict with its reason": (
        _document("redacted", _first_verdict(reason="kept")),
        "verdict carries 'reason', but the run declares itself redacted",
    ),
    "a redacted answer with its text": (
        _document(
            "redacted",
            lambda d: d["results"][0]["responses"][0].update(output="kept"),
        ),
        "declares itself withheld but still carries what redaction removes",
    ),
    "a projected case id in clear": (
        _document("projected", _first_case(case_id="opening-hours")),
        "Run.projected is set but a case id is '",
    ),
    "a projected check name in clear": (
        _document("projected", _first_verdict(assertion="levenshtein")),
        "Run.projected is set but the name of a verdict of a case",
    ),
    "a projected group in clear": (
        _document(
            "projected",
            lambda d: d["aggregate"][1].update(
                assertion=d["aggregate"][1]["assertion"].split("[")[0] + "[group=shelf]"
            ),
        ),
        "the group of a verdict in the aggregate is '",
    ),
    "a projected artifact path in clear": (
        _document(
            "projected",
            lambda d: d.update(
                artifacts={"prompts/system.txt": next(iter(d["artifacts"].values()))}
            ),
        ),
        "Run.projected is set but an artifact path is '",
    ),
    "a projected calibration check in clear": (
        _document("projected", _with_band(check="levenshtein")),
        "the calibration check of a case",
    ),
    "a projected run with metadata": (
        _document("projected", lambda d: d.update(metadata={"opening-hours": 1})),
        "Run.projected is set but the run carries metadata (",
    ),
    "a projected identity that is a name": (
        _document("projected", _first_verdict(assertion_id="levenshtein")),
        "which is not a digest, so a projection would carry it in clear",
    ),
    "a projected verdict with metadata in clear": (
        _document(
            "projected",
            _first_verdict(origin="foreign", metadata={"gift-wrap": "x"}),
        ),
        "carries the string metadata '",
    ),
    # Family B: `diff` refuses two runs made under different suites, and names
    # the rules that moved. The server projects both runs first.
    "two runs under different suites": (
        _different_suites,
        "were produced under different suites",
    ),
    # Family C: the projection refuses a table that answers a name with itself.
    "a table that answers with the name": (
        _echoing_table,
        "with something that does not have a token's form",
    ),
    # The refusals of loading a suite. Every tool loads it first, so each
    # crosses the boundary from any of them. (ADR 0054 §8, ruled 2026-10-28)
    "a case suspended with no reason": (
        _suite(cases=_each(suspended='""')),
        "is suspended without a stated reason: a suspension nobody",
    ),
    "a case with an empty expected": (
        _suite(cases=_each(expected='""')),
        "declares an empty expected",
    ),
    "a case with an empty group": (
        _suite(cases=_each(group='""')),
        "declares an empty group",
    ),
    "a canary in a group": (
        _suite(cases=_each(canary="True")),
        "is a canary and declares the group",
    ),
    "a canary that calibrates": (
        _suite(cases=_each(group="None", canary="True", calibration=_calibration())),
        "is both a canary and a calibration case: a canary asks",
    ),
    "a calibration case in a group": (
        _suite(cases=_each(calibration=_calibration())),
        "is a calibration case and declares the group",
    ),
    "a calibration with an empty answer": (
        _suite(cases=_each(group="None", calibration=_calibration(output=""))),
        "declares an empty output",
    ),
    "a calibration of a check nobody declared": (
        _suite(cases=_each(group="None", calibration=_calibration(check="nope"))),
        "which no assertion in suite 'replies' is called",
    ),
    "a calibration of a check two share": (
        _suite(
            cases=_each(group="None", calibration=_calibration(check="levenshtein")),
            assertions=_TWO_DISTANCES,
        ),
        "which 2 assertions in suite 'replies' share",
    ),
    "a calibration of a check nobody judges": (
        _suite(
            cases=_each(group="None", calibration=_calibration(check="levenshtein"))
        ),
        "which is not a judged check",
    ),
    "a calibration with no question": (
        _suite(cases=_each(group="None", calibration=_calibration(question=None))),
        "and declares no input",
    ),
    "a case id declared twice": (
        _suite(
            cases="[*CASES, Case(id=CASES[0].id, vars={'question': 'x'}, "
            "expected='y', label='positive')]"
        ),
        "twice: ids are how a result finds its counterpart",
    ),
    "an aggregate named as an expanded one": (
        _suite(
            aggregates='[Accuracy(name="accuracy[group=till]", over="levenshtein", '
            "threshold=0.5, tolerance=0.05, by_group=True)]"
        ),
        "writes '[group=' in its own name",
    ),
    "an aggregate over a check nobody declared": (
        _suite(
            aggregates='[Accuracy(over="nope", threshold=0.5, tolerance=0.05, '
            "by_group=True)]"
        ),
        "' aggregates over '",
    ),
    "an aggregate over a check two share": (
        _suite(assertions=_TWO_DISTANCES),
        "an aggregate cannot choose between them",
    ),
    "cases with no label under a confusion matrix": (
        _suite(cases=_each(label="None")),
        "so every case needs a label. Missing on:",
    ),
    "a check with a floor that is not a number": (
        _suite(
            assertions="[replace(a, floor_standard_errors=float('nan')) "
            'if a.name == "levenshtein" else a for a in example.assertions]'
        ),
        "floor_standard_errors must be a positive finite number",
    ),
    "a declarative target that names its model twice": (
        _toml('model = "claude-haiku-4-5"\n', _TOML_CHECK),
        "`model` is the second half of `provider`",
    ),
    "a declarative target handed a client": (
        _toml('client = "x"\n', _TOML_CHECK),
        "`client` is a Python object, not configuration",
    ),
    "a declarative target with a misspelt parameter": (
        _toml("temprature = 0.2\n", _TOML_CHECK),
        "has no parameter `temprature`",
    ),
    "a declarative target from a provider not installed": (
        _toml(
            _TOML_CHECK,
            target=_TOML_TARGET.replace('"anthropic/', '"nowhere/'),
        ),
        "no provider named 'nowhere' is installed",
    ),
    "a declarative price missing a rate": (
        _toml("[target.pricing]\ninput_per_mtok = 1.0\n", _TOML_CHECK),
        "`output_per_mtok` is missing",
    ),
    "a declarative judge written as an import": (
        _toml(_TOML_CHECK, _toml_judge("pkg.mod:judge")),
        "which is an import written as a string",
    ),
    "a declarative judge with a dot for a slash": (
        _toml(_TOML_CHECK, _toml_judge("anthropic.claude")),
        "which is an import written as a string. A judge",
    ),
    "a declarative judge with no model": (
        _toml(_TOML_CHECK, _toml_judge("anthropic/")),
        "which is not a provider/model coordinate",
    ),
    # A run read in clear whose verdict's identity holds a name. The server
    # projects it to answer, and the projection refuses it, quoting the
    # identity: a path no provocation above reached. (P-933)
    "an identity that is a name, read in clear": (
        _document("stored", _first_verdict(assertion_id="levenshtein")),
        "which is not a digest, so a projection would carry it in clear",
    ),
    # The store's other refusals on reading.
    "a run filed under another tenant": (
        _document("stored", lambda d: d.update(tenant="elsewhere")),
        "declares tenant 'elsewhere'",
    ),
    "a run filed under another suite": (
        _document("stored", lambda d: d.update(suite="elsewhere")),
        "declares suite 'elsewhere'",
    ),
    "a run filed under a name that is not its key": (
        _document("stored", lambda d: d.update(config_hash="0000000000000000")),
        "is filed under a name that is not its key",
    ),
    "a baseline filed under another tenant": (
        _baseline(lambda d: d.update(tenant="elsewhere")),
        "declares tenant 'elsewhere'",
    ),
    # `diff` over two runs graded by different judges, one recording none.
    "two runs graded by different judges": (
        _document(
            "stored",
            lambda d: d.update(
                judge_config={"identities": ["anthropic/claude-haiku-4-5"]}
            ),
            diffed=True,
        ),
        "and the first records none",
    ),
}

#: The refusals whose sentence names what the projection tokenises:
#: each with the site the name enters the sentence at and the names that
#: leave. **It may only shrink.** A refusal repaired leaves it, and the test
#: below says so; one that starts to name is red until it is declared here,
#: and the count beside it says the table grew. (ADR 0054 §8)
NAMED_IN_PROSE: dict[str, tuple[str, frozenset[str]]] = {}

#: The refusals that left `NAMED_IN_PROSE` because they were repaired, each
#: with the names it let out. **What the third check cannot see, this holds**:
#: the third compares a sentence in clear with the same code's sentence under
#: `project`, so a repair that dropped a name from both reads as clean there.
#: Here the names a refusal said before its repair are still said after it, as
#: the tokens the table minted for them. An entry leaves only with the
#: provocation it names.
REPAIRED: dict[str, frozenset[str]] = {
    "a band outside (0, 1)": frozenset({"levenshtein"}),
    "a band that binds no verdict": frozenset({"levenshtein", "opening-hours"}),
    "a band with no identity": frozenset({"levenshtein"}),
    "a canary that is a calibration case": frozenset({"opening-hours"}),
    "a projected artifact path in clear": frozenset({"prompts/system.txt"}),
    "a projected calibration check in clear": frozenset({"levenshtein"}),
    "a projected case id in clear": frozenset({"opening-hours"}),
    "a projected check name in clear": frozenset({"levenshtein"}),
    "a projected group in clear": frozenset({"shelf"}),
    "a projected verdict with metadata in clear": frozenset({"gift-wrap"}),
    "a suspended case with answers": frozenset({"opening-hours"}),
    "a suspended case with verdicts": frozenset({"opening-hours"}),
    "a suspension with no reason": frozenset({"opening-hours"}),
    "a verdict with no identity": frozenset({"levenshtein"}),
    "an artifact's flag of the wrong type": frozenset({"prompts/system.txt"}),
    "a calibration case in a group": frozenset({"opening-hours", "shelf"}),
    "a calibration of a check nobody declared": frozenset(
        {"levenshtein", "llm_rubric", "opening-hours"}
    ),
    "a calibration of a check nobody judges": frozenset(
        {"levenshtein", "opening-hours"}
    ),
    "a calibration of a check two share": frozenset({"levenshtein", "opening-hours"}),
    "a calibration with an empty answer": frozenset({"llm_rubric"}),
    "a calibration with no question": frozenset({"llm_rubric", "opening-hours"}),
    "a canary in a group": frozenset({"opening-hours", "shelf"}),
    "a canary that calibrates": frozenset({"opening-hours"}),
    "a case id declared twice": frozenset({"opening-hours"}),
    "a case suspended with no reason": frozenset({"opening-hours"}),
    "a case with an empty expected": frozenset({"opening-hours"}),
    "a case with an empty group": frozenset({"opening-hours"}),
    "a check with a floor that is not a number": frozenset({"levenshtein"}),
    "an aggregate named as an expanded one": frozenset({"accuracy", "till"}),
    "an aggregate over a check nobody declared": frozenset(
        {"accuracy", "levenshtein", "llm_rubric"}
    ),
    "an aggregate over a check two share": frozenset({"accuracy", "levenshtein"}),
    "cases with no label under a confusion matrix": frozenset(
        {"gift-wrap", "opening-hours", "order-a-book", "price-check", "signed-copies"}
    ),
    "a declarative target handed a client": frozenset({"anthropic"}),
    "a declarative target that names its model twice": frozenset({"anthropic"}),
    "a declarative target with a misspelt parameter": frozenset({"anthropic"}),
    # A coincidence as well, for the example digline writes: what is held here
    # is the coordinate the suite wrote, which a coincidence would mask.
    "a declarative judge with no model": frozenset({"anthropic/"}),
}


#: The refusals that keep a value back under projection, each with the site,
#: the kind it keeps back and the fixture's names that value holds. **The way
#: out of this gate, declared**: a name that leaks, turned into a `Withheld`,
#: would pass the prose check while the agent got no token, so every refusal
#: that keeps something back is here, and the count is held like the other
#: tables'. A refusal treats a name as a document treats it: these are the
#: values a projected document does not carry at all.
WITHHELD: dict[str, tuple[str, WithheldKind, frozenset[str]]] = {
    "a projected run with metadata": (
        "core/run.py, _check_projected, the run's metadata",
        "run_metadata",
        frozenset({"opening-hours"}),
    ),
    "a projected identity that is a name": (
        "core/run.py, _check_projected, identity",
        "identity",
        frozenset({"levenshtein"}),
    ),
    "an identity that is a name, read in clear": (
        "core/run.py, _check_projected, identity, through project_served",
        "identity",
        frozenset({"levenshtein"}),
    ),
}

#: How many refusals `WITHHELD` declares.
WITHHELD_COUNT = 3

#: How many refusals `NAMED_IN_PROSE` declares. Lowered when one is repaired;
#: raising it is what a pull request that adds a refusal naming a name has to
#: show.
#:
#: **What this number covers and what it does not**, so it is not read as
#: more than it is. It counts the refusals `PROVOCATIONS` drives, which are:
#: reading a stored run, a redacted one and a projected one, and a run read in
#: clear that the projection refuses; `diff` over two suites and over two
#: judges; a table that answers with the name; loading a suite, where a
#: sentence of `run/suite.py` quotes a case, a check, a group or an aggregate,
#: and where the declarative loader quotes a provider, a judge or a price; and
#: four of the store's refusals on reading. Four more name the fixture's
#: provider or model only because digline's own words do, and are in
#: `COINCIDENCES`; three keep a value back, as a projected document does, and
#: are in `WITHHELD`; neither is here. Not driven, and so not counted:
#:
#: - the other refusals of loading a suite: the checks' own constructors in
#:   `core/assertions.py`, `PiiPattern`, `host/loader.py`, and the
#:   declarative loader's sentences about a key or a table;
#: - the store's refusals of a register, a directory it cannot read, a run
#:   with no key and a baseline that is a projection;
#: - any refusal added later.
NAMED_IN_PROSE_COUNT = 0

#: The refusals whose sentence holds a name of this fixture only because
#: digline's own words do, each with its site, the names and why. **Not
#: leaks**: the fixture's provider and model, `anthropic` and
#: `claude-haiku-4-5`, are also the example coordinate digline writes and the
#: name an installed plugin registers. Repairing one would mean changing
#: digline's text, so they are not counted in `NAMED_IN_PROSE`, and the width
#: measured is read as its count plus these. The fixture keeps that provider
#: because it is `examples/prompt-first`, whose target is `AnthropicTarget`, and a
#: model digline does not price is refused before it runs. Held like the
#: other table: one added is a number raised in the same diff.
COINCIDENCES: dict[str, tuple[str, frozenset[str], str]] = {
    "a declarative target from a provider not installed": (
        "targets/registry.py, _missing",
        frozenset({"anthropic"}),
        "it lists the providers installed here, and one is the fixture's",
    ),
    "a declarative judge written as an import": (
        "host/toml_errors.py, not_a_coordinate",
        frozenset({"anthropic", "claude-haiku-4-5"}),
        "it gives 'anthropic/claude-haiku-4-5' as an example",
    ),
    "a declarative judge with a dot for a slash": (
        "host/toml_errors.py, not_a_coordinate",
        frozenset({"anthropic", "claude-haiku-4-5"}),
        "it gives 'anthropic/claude-haiku-4-5' as an example",
    ),
    "a declarative judge with no model": (
        "targets/registry.py, split_coordinate",
        frozenset({"anthropic", "claude-haiku-4-5"}),
        "it gives 'anthropic/claude-haiku-4-5' as an example; the coordinate "
        "the suite wrote leaves as its token",
    ),
}

#: How many refusals `COINCIDENCES` declares.
COINCIDENCES_COUNT = 4


@pytest.fixture(scope="module")
def changed_suite(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str, str]:
    """A repository whose last run was made under a suite with one threshold
    moved: two runs `diff` refuses to compare."""
    return build_changed(tmp_path_factory.mktemp("changed"))


def build_changed(tmp: Path) -> tuple[Path, str, str]:
    """The fixture, and a last run made under the widened suite with its
    aggregate's threshold moved: the gate's own declaration rebuilt, where it
    used to replace `threshold=0.5,` in the suite's text and trusted the
    example not to hold the same string."""
    repo, _, before = build_repository(tmp)
    (repo / SPEC).write_text(widened(threshold=0.4), encoding="utf-8")
    git(repo, "commit", "-qam", "move a threshold")
    done = cli(repo, "run", "--suite", SPEC)
    assert done.stdout.strip(), done.stderr
    return repo, before, done.stdout.strip().splitlines()[-1]


@dataclass(frozen=True, slots=True)
class Walked:
    """One provocation's refusal: its sentence, the names that stand in it, the
    strings it carries in fields, the names it carries as `NameRef`s, and the
    names that stand in its sentence in clear, where it is driven in clear. All
    of them read against the names the table held before the walk."""

    text: str
    names: frozenset[str]
    fields: list[tuple[str, str]]
    refs: tuple[NameRef, ...]
    kept: tuple[Withheld, ...]
    clear: frozenset[str] | None


@pytest.fixture(scope="module")
def walked(
    fixture_repo: tuple[Path, str, str],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
    changed_suite: tuple[Path, str, str],
) -> dict[str, Walked]:
    """Each provocation's refusal, walked."""
    repo, first, second = fixture_repo
    _, table = projected
    scene = Scene(repo, first, second, table, changed_suite)
    names = table.texts()
    said: dict[str, Walked] = {}
    for why, (provoke, _) in PROVOCATIONS.items():
        refused = provoke(scene)
        text = str(refused)
        clear: frozenset[str] | None = None
        if why not in NOT_DRIVEN_IN_CLEAR:
            declared = _DECLARED.set("clear")
            try:
                clear = named_in(str(provoke(scene)), names)
            finally:
                _DECLARED.reset(declared)
        said[why] = Walked(
            text,
            named_in(text, names),
            _fields(refused),
            _refs(refused),
            _kept(refused),
            clear,
        )
    return said


def _kept(refused: BaseException) -> tuple[Withheld, ...]:
    """The values a refusal keeps back under projection, through every wrap."""
    error: BaseException | None = refused
    while error is not None:
        if len(error.args) == 1 and isinstance(error.args[0], Written):
            return error.args[0].withheld
        error = error.__cause__ or error.__context__
    return ()


def _refs(refused: BaseException) -> tuple[NameRef, ...]:
    """The names a refusal carries as `NameRef`s, through every wrap: what the
    agent's sentence was rendered from."""
    error: BaseException | None = refused
    while error is not None:
        if len(error.args) == 1 and isinstance(error.args[0], Written):
            return error.args[0].names
        error = error.__cause__ or error.__context__
    return ()


#: The provocations not driven again in clear, each with why: what they
#: provoke does not exist there, or says its name otherwise.
NOT_DRIVEN_IN_CLEAR: dict[str, str] = {
    "an identity that is a name, read in clear": (
        "in clear the run is answered as it was read: nothing projects it, so "
        "nothing refuses"
    ),
    "a table that answers with the name": (
        "a table is used only under project, so in clear nothing refuses"
    ),
    "two runs graded by different judges": (
        "the server projects both runs before it compares them, so the judge "
        "arrives as the token of its whole `provider/model` label, while the "
        "sentence in clear names the two halves"
    ),
}


def test_every_provocation_reaches_the_refusal_it_names(
    walked: dict[str, Walked],
) -> None:
    """A provocation measures one site, so it has to land there."""
    missed = {
        why: seen.text
        for why, seen in walked.items()
        if PROVOCATIONS[why][1] not in seen.text
    }
    assert not missed, missed


def test_no_refusal_names_in_its_sentence_what_the_projection_tokenises(
    walked: dict[str, Walked],
) -> None:
    """A refusal that crosses the boundary under `project` names nothing the
    table was asked to mint, or it is declared in `NAMED_IN_PROSE` with the
    names it lets out, or in `COINCIDENCES` with why it is not a leak. One
    declared that names nothing any more, or other names than declared, is red
    too, so each table says what is true."""
    declared = {why: names for why, (_, names) in NAMED_IN_PROSE.items()} | {
        why: names for why, (_, names, _) in COINCIDENCES.items()
    }
    undeclared = {
        why: sorted(seen.names)
        for why, seen in walked.items()
        if seen.names and why not in declared
    }
    assert not undeclared, (
        "these refusals name in their sentence what the projection tokenises, "
        f"and NAMED_IN_PROSE does not declare them: {undeclared}"
    )
    stale = sorted(why for why in declared if not walked[why].names)
    assert not stale, (
        f"{stale} are declared and their sentences no longer name anything the "
        "projection tokenises: take them out of their table and lower its count"
    )
    moved = {
        why: (sorted(names), sorted(walked[why].names))
        for why, names in declared.items()
        if walked[why].names and walked[why].names != names
    }
    assert not moved, f"declared names, then measured: {moved}"


def test_the_table_of_refusals_that_name_only_shrinks() -> None:
    """Every entry is a provocation this gate walks, in one table only, and
    each table's count is held, so an entry added is a number raised in the
    same diff. A coincidence added in silence would hide a leak as well as a
    leak added would."""
    assert set(NAMED_IN_PROSE) <= set(PROVOCATIONS), sorted(
        set(NAMED_IN_PROSE) - set(PROVOCATIONS)
    )
    assert set(COINCIDENCES) <= set(PROVOCATIONS), sorted(
        set(COINCIDENCES) - set(PROVOCATIONS)
    )
    assert not set(NAMED_IN_PROSE) & set(COINCIDENCES), sorted(
        set(NAMED_IN_PROSE) & set(COINCIDENCES)
    )
    assert set(WITHHELD) <= set(PROVOCATIONS), sorted(set(WITHHELD) - set(PROVOCATIONS))
    assert not set(WITHHELD) & (set(NAMED_IN_PROSE) | set(COINCIDENCES)), sorted(
        set(WITHHELD) & (set(NAMED_IN_PROSE) | set(COINCIDENCES))
    )
    assert len(WITHHELD) == WITHHELD_COUNT, (
        f"WITHHELD holds {len(WITHHELD)} refusals and WITHHELD_COUNT says "
        f"{WITHHELD_COUNT}: a value kept back is a name the agent is not told, "
        "so a new one is a number raised in the same diff"
    )
    assert len(COINCIDENCES) == COINCIDENCES_COUNT, (
        f"COINCIDENCES holds {len(COINCIDENCES)} refusals and COINCIDENCES_COUNT "
        f"says {COINCIDENCES_COUNT}: a refusal declared a coincidence is one the "
        "count of NAMED_IN_PROSE no longer shows, so say so in the number"
    )
    assert len(NAMED_IN_PROSE) == NAMED_IN_PROSE_COUNT, (
        f"NAMED_IN_PROSE holds {len(NAMED_IN_PROSE)} refusals and "
        f"NAMED_IN_PROSE_COUNT says {NAMED_IN_PROSE_COUNT}. Lowered, a refusal "
        "was repaired: lower the count. Raised, a refusal began to name what "
        "the projection tokenises: that is the regression this table exists to "
        "show"
    )


def test_a_field_a_refusal_already_carries_is_classified_and_holds(
    walked: dict[str, Walked],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """The half of ADR 0054 §8 that exists: where a refusal carries a field,
    the field sits at a path the gate classifies, and holds. `role` is the one
    today (#742)."""
    _, table = projected
    classified = strings(Gate(table))
    found = [
        (why, path, value)
        for why, seen in walked.items()
        for path, value in seen.fields
    ]
    assert any(path == "!refusal.role" for _, path, _ in found), (
        "the control: no refusal walked here carries `role`, so this reads nothing"
    )
    failed = sorted(
        f"{why}: {path} = {value!r}"
        for why, path, value in found
        if classified.get(path, ("p",))[0] == "p" or not classified[path][1](value)
    )
    assert not failed, failed


def _minted(table: RecordingTable, ref: NameRef) -> bool:
    """Whether the table was asked for `ref` under its kind: a check's name as
    the projection asks for it, the family and the group apart."""
    asked = {(row.kind, row.text) for row in table.rows.values()}
    if ref.kind != "verdict_name":
        return (ref.kind, ref.text) in asked
    family, group = split_grouped_name(ref.text)
    return ("verdict_name", family) in asked and (
        group is None or ("group", group) in asked
    )


def test_a_name_a_refusal_carries_is_minted_under_its_kind(
    walked: dict[str, Walked],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """The first of three checks on a refusal that carries its names: each is
    of a kind the projection knows, and the table was asked for it under that
    kind, which is what rendering it under `project` does. (ADR 0054 §8)"""
    _, table = projected
    carried = [(why, ref) for why, seen in walked.items() for ref in seen.refs]
    assert carried, "the control: no refusal walked here carries a name"
    kinds = set(get_args(TokenKind.__value__))
    failed = sorted(
        f"{why}: {ref}"
        for why, ref in carried
        if ref.kind not in kinds or not _minted(table, ref)
    )
    assert not failed, failed


def test_the_token_of_each_name_a_refusal_carries_is_in_its_sentence(
    walked: dict[str, Walked],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """The second: the sentence is composed from the names it carries, so each
    one's token is in it. A refusal that carried a name and dropped it from
    the sentence would pass the first check, and be useless to its reader."""
    _, table = projected
    missing = sorted(
        f"{why}: {ref.kind} {ref.text!r} as {_token_of(table, ref)}"
        for why, seen in walked.items()
        for ref in seen.refs
        if _token_of(table, ref) not in seen.text
    )
    assert not missing, missing


def _token_of(table: RecordingTable, ref: NameRef) -> str:
    """The token the table holds for `ref`, read from its rows and not through
    `NameRef.rendered`, which is what is being checked."""
    by = {(row.kind, row.text): token for token, row in table.rows.items()}
    if ref.kind != "verdict_name":
        return by[(ref.kind, ref.text)]
    family, group = split_grouped_name(ref.text)
    token = by[("verdict_name", family)]
    return token if group is None else f"{token}[group={by[('group', group)]}]"


def test_a_name_said_in_clear_is_still_said_under_project(
    walked: dict[str, Walked],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """The third: every name the sentence says in clear is still said under
    `project`, as a token the table minted for it or, where it is not repaired
    yet, as itself, which `NAMED_IN_PROSE` counts. It catches a rendering that
    drops a name the clear sentence keeps. It cannot catch a name dropped from
    both, because both are the same code: `REPAIRED` holds that."""
    _, table = projected
    tokens: dict[str, set[str]] = {}
    for token, row in table.rows.items():
        tokens.setdefault(row.text, set()).add(token)
    driven = {why: seen for why, seen in walked.items() if seen.clear is not None}
    assert set(walked) - set(driven) == set(NOT_DRIVEN_IN_CLEAR), sorted(
        set(walked) - set(driven)
    )
    lost = sorted(
        f"{why}: {name!r}"
        for why, seen in driven.items()
        for name in seen.clear or ()
        if name not in seen.names
        and not any(token in seen.text for token in tokens.get(name, ()))
        and not any(named_in(kept.text, {name}) for kept in seen.kept)
    )
    assert not lost, f"these names are said in clear and not under project: {lost}"


def test_a_repaired_refusal_still_says_the_names_it_let_out(
    walked: dict[str, Walked],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """A refusal repaired names its token where it named the name: the repair
    did not make it useless to its reader by saying less. (ADR 0054 §8)"""
    _, table = projected
    tokens: dict[str, set[str]] = {}
    for token, row in table.rows.items():
        tokens.setdefault(row.text, set()).add(token)
    assert set(REPAIRED) <= set(PROVOCATIONS), sorted(set(REPAIRED) - set(PROVOCATIONS))
    assert not set(REPAIRED) & set(NAMED_IN_PROSE), sorted(
        set(REPAIRED) & set(NAMED_IN_PROSE)
    )
    unsaid = sorted(
        f"{why}: {name!r}"
        for why, names in REPAIRED.items()
        for name in names
        if not any(token in walked[why].text for token in tokens.get(name, ()))
    )
    assert not unsaid, f"repaired, and no longer saying these names: {unsaid}"


def test_a_refusal_keeps_back_only_what_is_declared(
    walked: dict[str, Walked],
    projected: tuple[dict[str, list[tuple[str, str]]], RecordingTable],
) -> None:
    """Every refusal that keeps a value back is in `WITHHELD`, with the kind
    it keeps back and the names that value holds; one declared that keeps
    nothing back any more is red too. (ADR 0054 §8)"""
    _, table = projected
    names = table.texts()
    kept = {
        why: (
            frozenset(k.kind for k in seen.kept),
            frozenset(n for k in seen.kept for n in named_in(k.text, names)),
        )
        for why, seen in walked.items()
        if seen.kept
    }
    undeclared = sorted(set(kept) - set(WITHHELD))
    assert not undeclared, (
        f"these refusals keep a value back and WITHHELD does not declare them: "
        f"{undeclared}. A Withheld is a way out of this gate; declare it, with "
        "the kind and the names, and raise WITHHELD_COUNT"
    )
    stale = sorted(set(WITHHELD) - set(kept))
    assert not stale, f"WITHHELD declares {stale}, which keep nothing back now"
    moved = {
        why: (kind, sorted(declared), sorted(kept[why][0]), sorted(kept[why][1]))
        for why, (_, kind, declared) in WITHHELD.items()
        if kept[why] != (frozenset({kind}), declared)
    }
    assert not moved, f"declared, then measured: {moved}"


def test_the_word_for_each_value_kept_back_is_in_the_sentence(
    walked: dict[str, Walked],
) -> None:
    """An agent reads which kind of thing it was not told, never the thing."""
    missing = sorted(
        f"{why}: {k.kind}"
        for why, seen in walked.items()
        for k in seen.kept
        if WITHHELD_WORDS[k.kind] not in seen.text
    )
    assert not missing, missing
