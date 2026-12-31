"""The digest that says *these are the same cases*. (ADR 0017 §6.1, #1281)

It went through `canonical()`, which rounds a float to six decimals and writes
a type it does not know as the type's name. A run killed after a case, that
case's number edited below the sixth decimal, was resumed and kept a pass a new
run does not give.

Three halves are held here: what the digest now tells apart, what kept its
bytes, and the resume, through the command line, outside git and inside it.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import Decimal
from enum import Enum, Flag, IntEnum, StrEnum
from fractions import Fraction
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Interface
from pathlib import Path, PurePosixPath, PureWindowsPath
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from tests._helpers import cli, git
from tests.test_journal import (
    SUITE,
    TENANT,
    Counting,
    killed,
    launch,
)

from digline.core import (
    AssertionBase,
    Contains,
    EvaluatorInputs,
    JudgeReply,
    LlmRubric,
    Verdict,
    canonical,
)
from digline.host import measure
from digline.run import Calibration, Case, ReviewedAnswer, Suite
from digline.run.casedigest import cases_digest, untellable
from digline.store import JournalRefusedError


def digest(*cases: Case) -> str:
    return Suite(
        tenant="acme",
        environment="dev",
        name="s",
        assertions=[Contains(needle="yes")],
        cases=cases,
    ).cases_digest()


def of(value: object) -> str:
    return digest(Case(id="c", vars={"v": value}))


# --- what it tells apart ------------------------------------------------------


@dataclass(frozen=True)
class Boots:
    size: float


@dataclass(frozen=True)
class Gloves:
    size: float


class Colour(Enum):
    RED = 1
    GREEN = 2


class Shade(Enum):
    RED = 1


class Tone(StrEnum):
    LOW = "low"


class Level(IntEnum):
    ONE = 1


class Rights(Flag):
    READ = 1
    WRITE = 2


ROME, OSLO = ZoneInfo("Europe/Rome"), ZoneInfo("Europe/Oslo")
NOON = datetime(2026, 1, 1, 12)

APART: list[tuple[object, object]] = [
    # The rows of the measurement: each pair had one digest.
    (0.5000001, 0.4999999),
    (Decimal("9"), Decimal("0.1")),
    (Decimal("1.0"), Decimal("1.00")),
    (date(2026, 1, 1), date(2026, 1, 2)),
    (float("nan"), "nan"),
    (float("inf"), "inf"),
    (b"\x01", "01"),
    (b"\x01", bytearray(b"\x01")),
    ({1: "a"}, {"1": "a"}),
    (frozenset({1}), frozenset({"1"})),
    # The rest of what JSON has no word for.
    (NOON, NOON.replace(microsecond=1)),
    (NOON.replace(tzinfo=ROME), NOON.replace(tzinfo=OSLO)),
    (NOON, NOON.replace(fold=1)),
    (time(12), time(13)),
    (date(2026, 1, 1), "2026-01-01"),
    (Decimal("1"), "1"),
    (Decimal("1"), 1),
    (float("inf"), float("-inf")),
    (frozenset({1}), {1}),
    ({1: 0.5000001}, {1: 0.4999999}),
    ({date(2026, 1, 1): "a"}, {date(2026, 1, 2): "a"}),
    ([{"deep": Decimal("1")}], [{"deep": Decimal("2")}]),
    (Boots(0.5000001), Boots(0.4999999)),
    (Boots(1.0), Gloves(1.0)),
    # A type whose text, or whose parts, are its exact value in every process.
    (Path("a"), Path("b")),
    (Path("a"), "a"),
    (PurePosixPath("a"), PureWindowsPath("a")),
    (UUID(int=1), UUID(int=2)),
    (UUID(int=1), str(UUID(int=1))),
    (timedelta(1), timedelta(1, microseconds=1)),
    (Fraction(1, 3), Fraction(33333333, 100000000)),
    (complex(1, 0.5000001), complex(1, 0.4999999)),
    (IPv4Address("10.0.0.1"), IPv4Address("10.0.0.2")),
    (IPv4Address("0.0.0.1"), IPv6Address("::1")),
    (IPv6Interface("::1/64"), IPv6Interface("::1/65")),
    (IPv4Network("10.0.0.0/8"), IPv4Network("10.0.0.0/9")),
    (re.compile("a"), re.compile("b")),
    (re.compile("a"), re.compile("a", re.IGNORECASE)),
    (re.compile("a"), re.compile(b"a")),
    (UTC, timezone(timedelta(hours=1))),
    (ROME, OSLO),
    # A member of an enum: its class, its name, and what it stands for. The last
    # two are text and a number to JSON.
    (Colour.RED, Colour.GREEN),
    (Colour.RED, Shade.RED),
    (Colour.RED, 1),
    (Tone.LOW, "low"),
    (Level.ONE, 1),
    (Rights.READ, Rights.READ | Rights.WRITE),
    ({Colour.RED: "a"}, {Colour.GREEN: "a"}),
    # These were told apart already.
    (0.5, 0.500001),
    (1, 1.0),
    (True, 1),
]


@pytest.mark.parametrize(("one", "other"), APART, ids=lambda v: repr(v)[:40])
def test_two_values_a_check_can_grade_differently_have_two_digests(
    one: object, other: object
) -> None:
    assert of(one) == of(one)
    assert of(one) != of(other)
    assert untellable([Case(id="c", vars={"v": one})]) is None


def _vars(v: float) -> Case:
    return Case(id="c", vars={"v": v})


def _expected(v: float) -> Case:
    return Case(id="c", expected={"v": v})


def _metadata(v: float) -> Case:
    return Case(id="c", metadata={"v": v})


def _fixed(v: float) -> Case:
    return Case(
        id="c",
        reviewed_answer=ReviewedAnswer(
            output={"v": v}, check="j", good=True, input="q"
        ),
    )


def _band(v: float) -> Case:
    return Case(
        id="c",
        calibration=Calibration(
            output={"v": v}, check="j", low=0.1, high=0.9, input="q"
        ),
    )


@pytest.mark.parametrize(
    "case",
    [
        _vars,
        _expected,
        _metadata,
        _fixed,
        _band,
    ],
    ids=["vars", "expected", "metadata", "a reviewed answer", "a calibration"],
)
def test_the_number_is_exact_wherever_a_case_holds_one(
    case: Callable[[float], Case],
) -> None:
    # Without a suite, whose own rules on a fixed answer are not the subject.
    assert cases_digest([case(0.5000001)]) != cases_digest([case(0.4999999)])


def test_a_value_cannot_be_written_as_text_that_reads_as_another() -> None:
    """What JSON cannot say is kept beside the text and never in it, so no text
    a suite declares reads as the tag of something else."""
    tagged = Case(id="c", vars={"v": Decimal("1")})
    forged = Case(id="c", vars={"v": None, "w": '["vars[\\"v\\"]","Decimal","1"]'})
    assert digest(tagged) != digest(Case(id="c", vars={"v": None}))
    assert digest(tagged) != digest(forged)


def test_what_a_member_of_an_enum_stands_for_is_part_of_it() -> None:
    """The name kept and its value edited is another case."""

    def declared(value: object) -> object:
        return Enum("Kind", {"ONE": value}, qualname="Kind")["ONE"]  # pyright: ignore

    assert of(declared(0.5)) == of(declared(0.5))
    assert of(declared(0.5000001)) != of(declared(0.4999999))
    renamed = Enum("Kind", {"UNO": 0.5}, qualname="Kind")["UNO"]  # pyright: ignore
    assert of(renamed) != of(declared(0.5))
    lost = untellable([Case(id="c", vars={"v": declared(Handle())})])
    assert lost is not None
    assert (lost.at, lost.type_name) == ('vars["v"].value', "Handle")


def test_a_subclass_of_a_path_is_not_written_as_its_base() -> None:
    """It may hold more than its text says."""

    class Tagged(PurePosixPath):
        pass

    lost = untellable([Case(id="c", vars={"v": Tagged("a")})])
    assert lost is not None and lost.type_name == "Tagged"


def test_a_path_is_its_text_and_not_what_the_file_holds(tmp_path: Path) -> None:
    """`docs/api.md` says it: a file a case names by a path is not read here."""
    held = tmp_path / "question.txt"
    held.write_text("one", encoding="utf-8")
    first = of(held)
    held.write_text("two", encoding="utf-8")
    assert of(held) == first


def test_the_order_of_a_set_and_of_a_mapping_is_not_part_of_it() -> None:
    assert of({"a", "b", "c"}) == of({"c", "b", "a"})
    # 0 and 8 fall in one slot, so the two sets iterate in two orders.
    one, other = set([0, 8]), set([8, 0])  # noqa: C405
    assert list(one) != list(other) and of(one) == of(other)
    assert of({1: "a", 2: "b"}) == of({2: "b", 1: "a"})
    assert of({"a": 1, "b": 2}) == of({"b": 2, "a": 1})


def test_what_sits_beside_the_contents_is_not_in_it_declared_and_not_closed() -> None:
    """An attribute that is no field, and one on a list of the suite's own. A
    refusal would take the first class below with it, which computes its pattern
    from its field and resumes well. (ADR 0017 §6.1)"""

    @dataclass
    class Compiled:
        pattern: str

        def __post_init__(self) -> None:
            self.compiled = re.compile(self.pattern)

    class Items(list[int]):
        unit = "g"

    grams, pounds = Items([1, 2]), Items([1, 2])
    pounds.unit = "lb"
    assert of(grams) == of(pounds)
    moved = Compiled("a+")
    moved.compiled = re.compile("b+")
    assert of(Compiled("a+")) == of(moved)
    for value in (grams, moved):
        assert untellable([Case(id="c", vars={"v": value})]) is None
    # The way out the page names: a field is compared.
    assert of(Compiled("a+")) != of(Compiled("b+"))


def test_where_a_value_sits_is_part_of_it() -> None:
    """JSON says the same of both, `null` where the value is not text."""
    one, none = Decimal("1"), None
    assert of({"a": one, "b": none}) != of({"a": none, "b": one})

    def two(first: object, second: object) -> str:
        return digest(Case(id="a", vars={"v": first}), Case(id="b", vars={"v": second}))

    assert two(one, none) != two(none, one)


# --- what kept its bytes ------------------------------------------------------


def before(*cases: Case) -> str:
    """The digest as it was taken until 1.11.0."""
    payload = json.dumps(canonical(list(cases)), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def test_json_values_at_six_decimals_keep_the_digest_they_had() -> None:
    cases = [
        Case(id="a", vars={"n": 0.123456, "k": [1, None, True, "è"], "t": (1, 2)}),
        Case(id="b", expected={"x": {"y": -0.0, "z": 1e22}}, context=("one", "two")),
        Case(id="c", expect={"must": "x"}, group="h"),
        Case(id="d", suspended="why", group="g"),
    ]
    assert digest(*cases) == before(*cases)
    # The control: the same case past the sixth decimal does not.
    moved = Case(id="a", vars={"n": 0.1234561})
    assert digest(moved) != before(moved)


@dataclass(frozen=True)
class Over(AssertionBase):
    """A check whose own number is its rule."""

    limit: float = 0.5
    threshold: float = 1.0
    tolerance: float = 0.0
    name: str = "over"

    def __call__(self, inputs: EvaluatorInputs) -> Verdict:
        return self._graded(1.0, "ok")


def test_a_check_s_own_number_is_still_rounded_declared_and_not_closed() -> None:
    """ADR 0017 §6.1, *What stays*: the identity goes through `canonical`, and
    writing it exactly would give every check with a 2/3 in it a new one."""
    assert Over(limit=0.4999999).identity == Over(limit=0.5000001).identity
    assert Over(limit=0.4).identity != Over(limit=0.6).identity


def test_a_threshold_is_still_rounded_and_that_is_harmless() -> None:
    """digline compares at six decimals, so the two give one verdict."""

    def rubric(threshold: float) -> LlmRubric:
        return LlmRubric(
            rubric="r",
            judge=lambda prompt: JudgeReply(score=0.7, reason="r"),
            threshold=threshold,
            tolerance=0.0,
        )

    def hashed(threshold: float) -> str:
        return Suite(
            tenant="a",
            environment="dev",
            name="s",
            assertions=[rubric(threshold)],
            cases=[Case(id="c")],
        ).config_hash()

    low, high = rubric(0.6999999), rubric(0.7000004)
    asked = EvaluatorInputs(output="x")
    assert hashed(0.6999999) == hashed(0.7000004)
    assert low(asked).status == high(asked).status == "pass"


# --- what nothing can tell apart ----------------------------------------------


class Handle:
    """An object digline knows nothing about."""


NAMELESS = timezone(timedelta(hours=1), "x")


@pytest.mark.parametrize(
    ("case", "at", "type_name"),
    [
        (Case(id="c", vars={"v": Handle()}), 'vars["v"]', "Handle"),
        (Case(id="c", vars={"v": [1, Handle()]}), 'vars["v"][1]', "Handle"),
        (Case(id="c", metadata={"m": {"k": Handle()}}), 'metadata["m"]["k"]', "Handle"),
        (
            Case(id="c", vars={"v": {Handle()}}),
            'vars["v"], an element of a set,',
            "Handle",
        ),
        (Case(id="c", vars={"v": {1: Handle()}}), 'vars["v"][1]', "Handle"),
        (Case(id="c", vars={"v": len}), 'vars["v"]', "builtin_function_or_method"),
        (Case(id="c", vars={"v": Handle}), 'vars["v"]', "type"),
        (Case(id="c", expected={"v": Handle()}), 'expected["v"]', "Handle"),
    ],
)
def test_a_value_nothing_can_tell_apart_is_named(
    case: Case, at: str, type_name: str
) -> None:
    found = untellable([Case(id="before"), case])
    assert found is not None
    assert (found.case_id, found.at, found.type_name) == ("c", at, type_name)
    said = found.sentence()
    assert "case 'c'" in said and type_name in said and at in said
    assert "Put in its place what the checks read of it: text, a number" in said


def test_a_subclass_of_a_known_type_and_a_nameless_zone_are_not_guessed_at() -> None:
    class Nanoseconds(datetime):
        pass

    class Zone(type(ROME)):
        pass

    assert untellable([Case(id="c", vars={"v": Nanoseconds(2026, 1, 1)})]) is not None
    zoned = datetime(2026, 1, 1, tzinfo=Zone.no_cache("Europe/Rome"))
    lost = untellable([Case(id="c", vars={"v": zoned})])
    assert lost is not None
    assert (lost.at, lost.type_name) == ('vars["v"], its time zone,', "Zone")
    # The control: a fixed offset has a name of its own.
    named = datetime(2026, 1, 1, tzinfo=NAMELESS)
    assert untellable([Case(id="c", vars={"v": named})]) is None


def test_a_suite_that_holds_one_runs_and_its_resume_is_refused(tmp_path: Path) -> None:
    def suite(limit: object) -> Suite:
        return Suite(
            tenant=TENANT,
            environment="staging",
            name=SUITE,
            assertions=[Contains(needle="yes", threshold=1.0)],
            cases=[Case(id="c1", vars={"v": limit}), Case(id="c2"), Case(id="c3")],
        )

    key = killed(tmp_path, suite(Handle()), Counting(die_at=2))
    target = Counting()
    with pytest.raises(JournalRefusedError) as caught:
        launch(tmp_path, suite(Handle()), target, resume_key=key)
    said = str(caught.value)
    assert "case 'c1' holds a value of type" in said and 'vars["v"]' in said
    assert "Start a new run" in said
    assert target.calls == []
    # The control: with a value it can write down, the same steps resume.
    other = tmp_path / "other"
    other.mkdir()
    key = killed(other, suite(Path("a")), Counting(die_at=2))
    _, prepared = launch(other, suite(Path("a")), Counting(), resume_key=key)
    assert set(prepared.done) == {"c1"}


def test_a_fresh_run_of_such_a_suite_is_unchanged(tmp_path: Path) -> None:
    held = Suite(
        tenant=TENANT,
        environment="staging",
        name=SUITE,
        assertions=[Contains(needle="yes")],
        cases=[Case(id="c", vars={"v": Handle()})],
    )
    target = Counting()
    store, prepared = launch(tmp_path, held, target)
    measured = measure(held, target, store=store, prepared=prepared, marker_root=None)
    assert target.calls == ["c"]
    assert [v.status for c in measured.run.results for v in c.verdicts] == ["pass"]


# --- through the command line -------------------------------------------------

DECLARED = """
import os
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from digline.core import AssertionBase, FromAutoevals
from digline.run import Case, Response, ReviewedAnswer, Suite

@dataclass(frozen=True)
class Over(AssertionBase):
    limit: float = 0.5
    threshold: float = 1.0
    tolerance: float = 0.0
    name: str = "over"
    accepts = frozenset({"text", "structured"})
    def __call__(self, inputs):
        v = inputs.output["v"]
        return self._graded(1.0 if v > self.limit else 0.0, f"{v!r}")

@dataclass(frozen=True)
class S:
    name: str
    score: float
    metadata: dict

@dataclass(frozen=True)
class Scorer:
    def __call__(self, output, expected=None, **kw):
        return S("s", 1.0 if output["v"] > 0.5 else 0.0, {})

JUDGED = FromAutoevals(scorer=Scorer(), threshold=0.5, tolerance=0.0, name="over",
                       judged=True, accepts=frozenset({"structured"}))

def target(case):
    if case.id == "last":
        if os.environ.get("DIE"):
            os._exit(9)
        return Response(output={"v": 1.0}, input="q")
    return Response(output={"v": float(case.vars["v"])}, input="q")

suite = Suite(tenant="t", environment="dev", name="s", samples=2,
              min_agreement="2/2", assertions=[@CHECK@],
              cases=[@CASE@, Case(id="last", vars={"v": 1.0})])
"""
ASKED = 'Case(id="c", vars={"v": @V@})'
FIXED = (
    'Case(id="c", reviewed_answer=ReviewedAnswer(output={"v": @V@}, '
    'check="over", good=True, input="q"))'
)
HIGH, LOW = "0.5000001", "0.4999999"
REFUSED = 64


def _written(root: Path, value: str, case: str, check: str) -> None:
    (root / "suite.py").write_text(
        DECLARED.replace("@CASE@", case.replace("@V@", value)).replace(
            "@CHECK@", check
        ),
        encoding="utf-8",
    )


def _killed_then_edited(
    root: Path,
    *,
    values: tuple[str, str],
    case: str = ASKED,
    checks: tuple[str, str] = ("Over()", "Over()"),
    vcs: str = "none",
) -> subprocess.CompletedProcess[str]:
    """A run killed inside its last case, one edit, and `run --resume`."""
    _written(root, values[0], case, checks[0])
    if vcs != "none":
        git(root, "init", "-q")
        git(root, "config", "user.name", "t")
        git(root, "config", "user.email", "t@example.invalid")
        git(root, "config", "commit.gpgsign", "false")
        (root / ".gitignore").write_text(".digline/\n__pycache__/\n", encoding="utf-8")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "x")
    if vcs == "dirty":
        (root / "notes.txt").write_text("unrelated\n", encoding="utf-8")
    first = subprocess.run(
        [sys.executable, "-m", "digline.cli", "run", "--suite", "suite.py"],
        cwd=root,
        env={**os.environ, "DIE": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert first.returncode == 9, first.stderr
    _written(root, values[1], case, checks[1])
    return cli(root, "run", "--suite", "suite.py", "--resume")


def _status(root: Path) -> str:
    (path,) = (root / ".digline/t/runs/s").glob("*.json")
    document = json.loads(path.read_text(encoding="utf-8"))
    (case,) = [c for c in document["results"] if c["case_id"] == "c"]
    return case["verdicts"][0]["status"]


@pytest.mark.parametrize(
    ("values", "case", "check"),
    [
        ((HIGH, LOW), ASKED, "Over()"),
        ((HIGH, LOW), FIXED, "JUDGED"),
        (('Decimal("9")', 'Decimal("0.1")'), ASKED, "Over()"),
    ],
    ids=["a case that calls the target", "a fixed answer", "a Decimal"],
)
@pytest.mark.parametrize("vcs", ["none", "dirty"])
def test_a_resume_over_an_edited_case_is_refused(
    tmp_path: Path, values: tuple[str, str], case: str, check: str, vcs: str
) -> None:
    """The stale pass of #1281. Outside git, and in a tree that already had a
    change, nothing else refuses it."""
    done = _killed_then_edited(
        tmp_path, values=values, case=case, checks=(check, check), vcs=vcs
    )
    assert done.returncode == REFUSED, done.stdout + done.stderr
    assert "cases_digest changed since it started" in done.stderr
    assert not list((tmp_path / ".digline/t/runs/s").glob("*.json"))


def test_in_a_clean_repository_the_digest_refuses_beside_the_commit(
    tmp_path: Path,
) -> None:
    done = _killed_then_edited(tmp_path, values=(HIGH, LOW), vcs="clean")
    assert done.returncode == REFUSED, done.stdout + done.stderr
    assert "cases_digest, git_commit changed" in done.stderr


@pytest.mark.parametrize("value", [HIGH, 'Decimal("9")'])
def test_the_control_an_unedited_case_is_resumed(tmp_path: Path, value: str) -> None:
    """Across two processes, so the digest does not depend on one of them."""
    done = _killed_then_edited(tmp_path, values=(value, value))
    assert done.returncode == 0, done.stdout + done.stderr
    assert _status(tmp_path) == "pass"


def test_a_check_s_own_number_below_the_rounding_is_still_resumed(
    tmp_path: Path,
) -> None:
    """The gap ADR 0017 §6.1 declares. Red here means it was closed: the ADR,
    `docs/api.md` and the row in `RELEASING.md` say otherwise."""
    done = _killed_then_edited(
        tmp_path,
        values=("0.5", "0.5"),
        checks=("Over(limit=0.4999999)", "Over(limit=0.5000001)"),
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert _status(tmp_path) == "pass"
