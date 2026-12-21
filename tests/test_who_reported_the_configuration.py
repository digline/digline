"""Who reported a configuration, and whether anybody had reviewed it.

`{}` was three facts under one spelling: an instrument that declared nothing,
one with nothing to declare, and a document that could not record either. And a
model an application reported read exactly as one a reviewed file declared. From
schema 27 a run says which it is, and a document from before says neither.
(ADR 0084 §3, §4)
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import replace
from html import escape
from pathlib import Path
from typing import Any, cast

import pytest
from tests._helpers import cli
from tests._reporting_endpoint import SET_UP, reporting_endpoint
from tests.test_projection import Table, promoted

from digline.core import (
    ConfigSource,
    ConfigValue,
    Contains,
    Disclosure,
    JudgeReply,
    LlmRubric,
    PassRate,
    Run,
    SystemConfig,
    compare,
    diff,
    project,
    redact,
)
from digline.core.run import run_from_json, run_to_dict, run_to_json
from digline.report import (
    Locale,
    identity_log,
    log_text,
    render_html,
    render_run_html,
)
from digline.report.log import sighting
from digline.run import (
    Case,
    Response,
    Suite,
    TargetShapeError,
    execute,
    judge_config,
    target_config,
)
from digline.targets import HttpTarget
from digline.wire import log_json, run_document

T1 = "2026-12-01T10:00:00.000000+00:00"
T2 = "2026-12-02T10:00:00.000000+00:00"
T3 = "2026-12-03T10:00:00.000000+00:00"
UNREVIEWED = {
    "en": "reported by the application, not reviewed",
    "it": "riportata dall'applicazione, non rivista",
}
REVIEWED = {
    "en": "reported by the application; reviewed: model, provider",
    "it": "riportata dall'applicazione; riviste: model, provider",
}


@pytest.fixture
def endpoint() -> Iterator[str]:
    with reporting_endpoint() as url:
        yield url


class Declares:
    """A target with a `config` of its own."""

    def __init__(self, config: Mapping[str, ConfigValue]) -> None:
        self.config = config

    def __call__(self, case: Case) -> Response:
        return Response(output="ok")


def plain(case: Case) -> Response:
    return Response(output="ok")


class Judge:
    """A judge with a `config`, which may name no instrument."""

    def __init__(self, config: Mapping[str, ConfigValue]) -> None:
        self.config = config

    def __call__(self, prompt: str) -> JudgeReply:
        return JudgeReply(score=1.0, reason="fine")


def plain_judge(prompt: str) -> JudgeReply:
    return JudgeReply(score=1.0, reason="fine")


def suite(*extra: Any) -> Suite:
    return Suite(
        tenant="acme",
        environment="dev",
        name="qa",
        assertions=[Contains(needle="ok"), *extra],
        run_assertions=[PassRate(over="contains", threshold=0.5, tolerance=0.0)],
        cases=[Case(id="one")],
    )


def rubric(judge: Any) -> LlmRubric:
    return LlmRubric(rubric="is it fine?", judge=judge, threshold=0.5, tolerance=0.0)


def ran(target: Any, *extra: Any, at: str = T1) -> Run:
    run = execute(suite(*extra), target, created_at=at)
    return replace(run, digline_version="1.11.0")


def over_http(url: str, expect: Mapping[str, ConfigValue] | None = None) -> HttpTarget:
    return HttpTarget(
        url,
        request=lambda case: {"id": case.id},
        output_path="data",
        config_path="config",
        expect_config=expect,
    )


DECLARED = {"provider": "openai", "model": "gpt-4o-mini"}


# --------------------------------------------------------------------------- #
# What a run records
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("target", "source"),
    [
        (Declares(SET_UP), "declared"),
        (Declares({}), "declared"),
        (plain, "nothing"),
    ],
)
def test_a_run_says_who_reported_the_targets_configuration(
    target: Any, source: ConfigSource
) -> None:
    run = ran(target)
    assert run.target_config.reported == source
    assert run.target_config.reviewed is None
    assert "reviewed" not in cast("Any", run_to_dict(run))["target_config"]


@pytest.mark.parametrize(
    ("checks", "source"),
    [
        ((rubric(Judge(SET_UP)),), "declared"),
        ((rubric(Judge({})),), "declared"),
        ((rubric(Judge(SET_UP)), rubric(Judge({**SET_UP, "model": "o"}))), "declared"),
        ((rubric(plain_judge),), "nothing"),
        ((), "no_instrument"),
    ],
)
def test_a_run_says_who_reported_the_judges(
    checks: tuple[Any, ...], source: ConfigSource
) -> None:
    assert judge_config(suite(*checks)).reported == source
    assert ran(plain, *checks).judge_config.reported == source


@pytest.mark.parametrize(
    ("expect", "reviewed"), [(None, ()), (DECLARED, ("model", "provider"))]
)
def test_an_applications_configuration_says_whether_it_was_reviewed(
    endpoint: str,
    expect: Mapping[str, ConfigValue] | None,
    reviewed: tuple[str, ...],
) -> None:
    """Empty is a fact, *nobody reviewed it*, and it is written as one."""
    run = ran(over_http(endpoint, expect))
    assert run.target_config.values == SET_UP
    assert run.target_config.reported == "answer"
    assert run.target_config.reviewed == reviewed
    written = cast("Any", run_to_dict(run))["target_config"]
    assert (written["reported"], written["reviewed"]) == ("answer", list(reviewed))
    assert run_from_json(run_to_json(run)) == run


def test_where_no_configuration_came_nothing_is_said_of_its_review() -> None:
    """Before the first answer, and where none brought one: no key agreed with
    anything, and nobody's unreviewed value is in the run either."""
    asked = target_config(over_http("http://127.0.0.1:9/", DECLARED))
    assert asked == SystemConfig(reported="answer", named=frozenset())
    assert target_config(over_http("http://127.0.0.1:9/")).reviewed is None


def test_an_endpoint_asked_for_no_configuration_declared_none() -> None:
    target = HttpTarget(
        "http://127.0.0.1:9/", request=lambda case: {}, output_path="data"
    )
    assert target.config_reviewed is None
    assert target_config(target).reported == "declared"


def test_a_target_of_the_suites_own_says_it_learned_its_configuration() -> None:
    class Learns(Declares):
        config_reviewed = ("model",)

    assert target_config(Learns(SET_UP)).reviewed == ("model",)

    class Wrong(Declares):
        config_reviewed = ("seed",)

    with pytest.raises(TargetShapeError, match="names a key the configuration"):
        target_config(Wrong(SET_UP))


# --------------------------------------------------------------------------- #
# What a document may not say
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("wrong", "said"),
    [
        ({"reported": "sombody"}, "not one of digline's words"),
        ({"reported": "nothing", "values": SET_UP}, "somebody did"),
        ({"reported": "no_instrument", "values": SET_UP}, "somebody did"),
        ({"reported": "declared", "values": SET_UP, "reviewed": []}, "did not report"),
        ({"values": SET_UP, "reviewed": []}, "did not report"),
        ({"reported": "answer", "values": SET_UP, "reviewed": "model"}, "a list"),
        ({"reported": "answer", "values": SET_UP, "reviewed": [1]}, "a list"),
        ({"reported": "answer", "values": SET_UP, "reviewed": ["seed"]}, "not hold"),
    ],
)
def test_a_document_that_contradicts_itself_is_refused(
    wrong: dict[str, object], said: str
) -> None:
    document = json.loads(run_to_json(ran(Declares(SET_UP))))
    document["target_config"] = wrong
    with pytest.raises(ValueError, match=said) as refused:
        run_from_json(json.dumps(document))
    # What the holder of the document wrote is not repeated.
    assert "sombody" not in str(refused.value)


@pytest.mark.parametrize(
    ("side", "word"), [("target_config", "no_instrument"), ("judge_config", "answer")]
)
def test_a_word_of_the_other_side_is_refused(side: str, word: ConfigSource) -> None:
    with pytest.raises(ValueError, match="only the other side's"):
        replace(ran(plain), **{side: SystemConfig(reported=word)})


# --------------------------------------------------------------------------- #
# What leaves the perimeter
# --------------------------------------------------------------------------- #


def test_redaction_keeps_both_and_a_withheld_key_may_be_reviewed() -> None:
    config = SystemConfig(
        values={**SET_UP, "base_url": "gateway.acme.test"},
        reported="answer",
        reviewed=("base_url", "model"),
    )
    kept = config.redacted()
    assert kept.withheld == {"base_url"}
    assert (kept.reported, kept.reviewed) == ("answer", ("base_url", "model"))
    run = redact(replace(ran(plain), target_config=config), Disclosure())
    assert run_from_json(run_to_json(run)) == run


def test_a_projection_lets_diglines_word_cross_and_makes_a_foreign_key_a_token() -> (
    None
):
    run = promoted()
    values = {**SET_UP, "rossi_flag": 1}
    projected = project(
        replace(
            run,
            target_config=SystemConfig(
                values=values,
                named=frozenset(SET_UP),
                reported="answer",
                reviewed=("model", "rossi_flag"),
            ),
        ),
        Table(),
    )
    config = projected.target_config
    assert config.reported == "answer"
    assert config.reviewed is not None
    (token,) = set(config.reviewed) - {"model"}
    assert token in config.values and "rossi" not in token
    # A key in clear beside the tokens is one the configuration does not hold.
    with pytest.raises(ValueError, match="names a key the configuration"):
        replace(config, reviewed=("rossi_flag",))


# --------------------------------------------------------------------------- #
# What a reader is told
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    ("config", "writer", "absence"),
    [
        (SystemConfig(reported="nothing"), "1.11.0", "declared_nothing"),
        (SystemConfig(reported="declared"), "1.11.0", "declared_nothing"),
        (SystemConfig(reported="no_instrument"), "1.11.0", "no_instrument"),
        (SystemConfig(reported="answer"), "1.11.0", "not_reported"),
        # The document says it, so the writer is not asked.
        (SystemConfig(reported="declared"), "", "declared_nothing"),
        # Not recorded: the writer, as before.
        (SystemConfig(), "1.10.1", "declared_nothing"),
        (SystemConfig(), "", "not_recorded"),
    ],
)
def test_an_empty_side_is_read_by_who_reported_it(
    config: SystemConfig, writer: str, absence: str
) -> None:
    found = sighting(config, writer=writer)
    assert (found.absence, found.reviewed) == (absence, None)


def reading(*runs: Run) -> Any:
    return identity_log(
        [(f"key-{run.created_at[:10]}", run) for run in runs], tenant="acme", suite="qa"
    )


def answered(reviewed: tuple[str, ...] | None, at: str, *, model: str = "m") -> Run:
    return replace(
        ran(plain, at=at),
        target_config=SystemConfig(
            values={
                "provider": "openai",
                "model": model,
                "resolved_model": f"{model}-1",
            },
            reported=None if reviewed is None else "answer",
            reviewed=reviewed,
        ),
    )


@pytest.mark.parametrize("locale", ["en", "it"])
@pytest.mark.parametrize("reviewed", [(), ("provider", "model")])
def test_log_and_both_reports_say_who_reported_it(
    locale: Locale, reviewed: tuple[str, ...]
) -> None:
    run = answered(reviewed, T2)
    said = (REVIEWED if reviewed else UNREVIEWED)[locale]
    other = (UNREVIEWED if reviewed else REVIEWED)[locale]
    sentence = f"{said[:1].upper()}{said[1:]}."
    log = "\n".join(log_text(reading(run), locale=locale))
    verb = "reported as" if locale == "en" else "ha riportato"
    assert f"openai m, {verb} m-1 ({said}) — " in log
    reference = replace(answered(None, T1), promoted_at=T1)
    compared = render_html(
        compare(run, reference), run, reference, locale=locale, declared=None
    )
    for page in (render_run_html(run, locale=locale), compared):
        assert escape(sentence) in page
        assert escape(other) not in page
    # And a document that did not record it says nothing of it.
    silent = "\n".join(log_text(reading(reference), locale=locale))
    assert said.split(",")[0].split(";")[0] not in silent
    assert escape(said) not in render_run_html(reference, locale=locale)


@pytest.mark.parametrize(
    ("locale", "said"), [("en", "no judge"), ("it", "nessun giudice")]
)
def test_a_suite_with_no_judge_says_so(locale: Locale, said: str) -> None:
    assert f"\n  {said} — " in "\n".join(log_text(reading(ran(plain)), locale=locale))


def test_a_review_parts_two_spans_and_never_the_spread() -> None:
    """A review is not a parameter: the three runs measured one system, so the
    latest is read beside both others, and one of them recorded neither key."""
    log = reading(answered(None, T1), answered((), T2), answered(("model",), T3))
    assert [s.reviewed for s in log.spans if s.side == "target"] == [
        None,
        (),
        ("model",),
    ]
    assert log.rolls == ()
    (spread,) = log.spread
    assert (spread.runs, dict(spread.excluded)) == (2, {})


def test_a_span_of_two_runs_keeps_what_both_say_of_the_review() -> None:
    log = reading(answered((), T1), answered((), T2))
    (span,) = [s for s in log.spans if s.side == "target"]
    assert (span.runs, span.reviewed) == (2, ())


def test_the_comparison_does_not_move() -> None:
    now, before = answered((), T2), answered(None, T1)
    assert compare(now, before).target_config_changed is False
    assert [d.outcome for d in compare(now, before).target_config_deltas] == [
        "same"
    ] * 3
    assert (
        diff(now, before).target_config_deltas
        == compare(before, now).target_config_deltas
    )


def test_two_empty_declarations_have_nothing_to_compare() -> None:
    now, before = ran(Declares({}), at=T2), ran(plain)
    assert compare(now, before).target_config_deltas == ()


def test_a_program_is_told_the_same() -> None:
    run = answered((), T1)
    shown = cast("Any", run_document(run, Disclosure()))
    assert (shown["target_config"]["reported"], shown["target_config"]["reviewed"]) == (
        "answer",
        [],
    )
    assert shown["judge_config"]["reported"] == "no_instrument"
    assert shown["judge_config"]["reviewed"] is None
    document = cast("Any", log_json(reading(run)))
    (target, judge) = document["spans"]
    assert target["reviewed"] == []
    assert (judge["absence"], judge["reviewed"]) == ("no_instrument", None)


# --------------------------------------------------------------------------- #
# The journal
# --------------------------------------------------------------------------- #

HTTP_SUITE = """\
import os
from digline.core import Contains
from digline.report.log import sighting
from digline.run import Case, Suite
from digline.targets import HttpTarget

REVIEWED = os.environ.get("REVIEWED")
http = HttpTarget(
    os.environ["ENDPOINT"],
    request=lambda case: {"id": case.id},
    output_path="data",
    config_path="config",
    expect_config={k: {"provider": "openai", "model": "gpt-4o-mini"}[k]
                   for k in REVIEWED.split(",")} if REVIEWED else None,
)
calls = 0

class Dies(HttpTarget):
    def __call__(self, case):
        global calls
        calls += 1
        if str(calls) == os.environ.get("DIE_AT"):
            os._exit(9)
        return super().__call__(case)

http.__class__ = Dies
target = http
suite = Suite(
    tenant="acme", environment="dev", name="qa",
    assertions=[Contains(needle="ok")],
    cases=[Case(id="one"), Case(id="two"), Case(id="three")],
)
"""


def test_a_third_leg_is_held_to_the_first(
    endpoint: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both earlier legs are read from the journal, and the last of them alone
    would say the model was reviewed in an answer it was not."""
    (tmp_path / "suite.py").write_text(HTTP_SUITE, encoding="utf-8")
    monkeypatch.setenv("ENDPOINT", endpoint)
    monkeypatch.setenv("DIE_AT", "2")
    again: list[str] = []
    for reviewed in ("provider", "model,provider"):
        monkeypatch.setenv("REVIEWED", reviewed)
        assert cli(tmp_path, "run", "--suite", "suite.py", *again).returncode == 9
        again = ["--resume"]
    monkeypatch.delenv("DIE_AT")
    resumed = cli(tmp_path, "run", "--suite", "suite.py", "--resume")
    assert resumed.returncode == 0, resumed.stderr
    (written,) = (tmp_path / ".digline/acme/runs/qa").glob("*.json")
    assert json.loads(written.read_text())["target_config"]["reviewed"] == ["provider"]


def test_a_resume_with_no_call_left_keeps_what_the_application_reported(
    endpoint: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Killed after the last answer and before the run was written. The resume
    asks nothing, so it hears no configuration, and *no answering model was
    reported* would be false of answers that each brought one."""
    dies = (
        "\nif os.environ.get('DIE_AT'):\n"
        "    from digline.store import FileResultStore\n"
        "    FileResultStore.write_run = lambda *a, **k: os._exit(9)\n"
    )
    (tmp_path / "suite.py").write_text(HTTP_SUITE + dies, encoding="utf-8")
    monkeypatch.setenv("ENDPOINT", endpoint)
    monkeypatch.setenv("REVIEWED", "model")
    monkeypatch.setenv("DIE_AT", "9")
    assert cli(tmp_path, "run", "--suite", "suite.py").returncode == 9
    monkeypatch.delenv("DIE_AT")
    resumed = cli(tmp_path, "run", "--suite", "suite.py", "--resume")
    assert resumed.returncode == 0, resumed.stderr
    (written,) = (tmp_path / ".digline/acme/runs/qa").glob("*.json")
    config = json.loads(written.read_text())["target_config"]
    assert config["values"] == SET_UP
    assert (config["reported"], config["reviewed"]) == ("answer", ["model"])


@pytest.mark.parametrize(
    ("first", "then", "said"),
    [
        ("model", "model", ["model"]),
        ("", "model", []),
        ("model,provider", "model", ["model"]),
    ],
)
def test_a_resumed_run_reviewed_what_every_leg_reviewed(
    endpoint: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    first: str,
    then: str,
    said: list[str],
) -> None:
    """The first leg's answers are in the run too, and `expect_config` is
    outside `config_hash`, so it may be written between two legs."""
    (tmp_path / "suite.py").write_text(HTTP_SUITE, encoding="utf-8")
    monkeypatch.setenv("ENDPOINT", endpoint)
    monkeypatch.setenv("REVIEWED", first)
    monkeypatch.setenv("DIE_AT", "3")
    killed = cli(tmp_path, "run", "--suite", "suite.py")
    assert killed.returncode == 9, killed.stderr
    (journal,) = (tmp_path / ".digline").rglob("*.jsonl")
    records = [json.loads(line) for line in journal.read_text().splitlines()]
    assert records[0]["target_config"] == {"named": [], "reported": "answer"}
    (observed,) = [r for r in records if r["kind"] == "observed"]
    assert observed["target_config"]["reviewed"] == [k for k in first.split(",") if k]
    monkeypatch.setenv("REVIEWED", then)
    monkeypatch.delenv("DIE_AT")
    resumed = cli(tmp_path, "run", "--suite", "suite.py", "--resume")
    assert resumed.returncode == 0, resumed.stderr
    (written,) = (tmp_path / ".digline/acme/runs/qa").glob("*.json")
    config = json.loads(written.read_text())["target_config"]
    assert (config["reported"], config["reviewed"]) == ("answer", said)
