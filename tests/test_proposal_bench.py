"""A proposal's numbers changed from the page, and its checks measured beside the
suite in force. (ADR 0081, Part B)

The server is a real `digline view --allow-run` over the shared suite of
`tests/_helpers.py`, whose target and judge are functions: no provider is
called. What the page writes is read back from the file byte by byte.
"""

from __future__ import annotations

import html
import json
import os
import re
from dataclasses import replace
from pathlib import Path

import pytest
from tests._helpers import cli, run_key, write_suite
from tests.test_view_run import (
    CEILING,
    EXIT_USAGE,
    SUITE,
    TENANT,
    get,
    post,
    settled,
    stored,
    view,
)

from digline.core import (
    Contains,
    DocumentRefusedError,
    JudgeReply,
    LlmRubric,
    Partial,
    PassRate,
    ProposalMeasured,
    RefusedError,
    Run,
    run_from_json,
    run_to_json,
)
from digline.host import (
    UsageError,
    change_numbers,
    load_suite,
    proposed_suite,
    read_proposal,
    rejected_of,
)
from digline.report.partial import partial_line
from digline.run import Case, Suite
from digline.store import FileResultStore, RunRef

FIXTURE = Path(__file__).parent / "fixtures" / "suggest" / "existing.toml"
PAGE = f"/proposal/{TENANT}/{SUITE}/"

#: As suggest writes one: a deterministic limit, a judged check whose rubric a
#: person wrote, one whose rubric is still the placeholder, and an aggregate a
#: person added by hand.
PROPOSAL = """\
# suite.proposed.toml, written by `digline suggest` for suite "qa"
#
# A proposal, not a suite.

[[assertions]]
# every one of 3 recordings answers text
# params_digest = "0000000000000000"
type = "length"
maximum = 0  # placeholder: yours to write
unit = "characters"

[[assertions]]
# the judged check
# params_digest = "0000000000000000"
type = "repeated"
samples = 3
min_agreement = "2/3"

  [assertions.inner]
  type = "llm_rubric"
  name = "kind"
  rubric = "Is it kind?"
  judge = "provider/model"  # placeholder: yours to write, docs/declarative.md
  threshold = 1.0  # placeholder: yours to write
  tolerance = 0.0  # placeholder: yours to write

[[assertions]]
# params_digest = "0000000000000000"
type = "llm_rubric"
name = "unwritten"
rubric = "WRITE: one question a good answer says yes to"
judge = "provider/model"
threshold = 0.5
tolerance = 0.0

[[assertions]]
type = "precision"
over = "length"
threshold = 0.5
tolerance = 0.0

# The calibration skeleton (ADR 0024): yours.
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    write_suite(tmp_path)
    (tmp_path / "suite.proposed.toml").write_text(PROPOSAL, encoding="utf-8")
    return tmp_path


def at(repo: Path) -> Path:
    return repo / "suite.proposed.toml"


def drawn(repo: Path) -> str:
    return read_proposal(at(repo)).digest


def served(repo: Path):  # noqa: ANN201 - the context manager `view` returns
    return view(repo, "--allow-run", "--max-cost", CEILING)


# -- the numbers -------------------------------------------------------------- #


def test_the_digest_of_a_check_is_the_one_suggest_writes() -> None:
    """The comment is written by the rules, and read back from the file as it
    stands: the two agree on a file nobody edited."""
    found = read_proposal(FIXTURE)
    said = re.findall(r'params_digest = "([0-9a-f]+)"', FIXTURE.read_text("utf-8"))
    assert [block.digest for block in found.checks] == said


def test_only_the_number_and_its_digest_line_change(repo: Path) -> None:
    """Every other byte stays, the comment beside the value among them."""
    before = at(repo).read_bytes().splitlines(keepends=True)
    assert change_numbers(
        at(repo), check=1, values={"maximum": "400"}, drawn=drawn(repo)
    ) == ("maximum",)
    after = at(repo).read_bytes().splitlines(keepends=True)
    moved = [(b, a) for b, a in zip(before, after, strict=True) if b != a]
    digest = read_proposal(at(repo)).checks[0].digest
    assert moved == [
        (
            b'# params_digest = "0000000000000000"\n',
            f'# params_digest = "{digest}"\n'.encode(),
        ),
        (
            b"maximum = 0  # placeholder: yours to write\n",
            b"maximum = 400  # placeholder: yours to write\n",
        ),
    ]


def test_an_inner_checks_numbers_are_written_where_they_are(repo: Path) -> None:
    change_numbers(
        at(repo),
        check=2,
        values={"inner.threshold": "0.75", "inner.tolerance": "0.0"},
        drawn=drawn(repo),
    )
    text = at(repo).read_text(encoding="utf-8")
    assert "  threshold = 0.75  # placeholder: yours to write\n" in text
    # The next check gives a threshold too, under the same key, and keeps it.
    assert "threshold = 0.5\ntolerance = 0.0\n" in text
    assert text.count("0000000000000000") == 2


def test_line_endings_and_the_files_mode_are_kept(repo: Path) -> None:
    at(repo).write_bytes(PROPOSAL.replace("\n", "\r\n").encode())
    at(repo).chmod(0o640)
    change_numbers(at(repo), check=1, values={"maximum": "9"}, drawn=drawn(repo))
    raw = at(repo).read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n")
    assert at(repo).stat().st_mode & 0o777 == 0o640
    assert [p.name for p in repo.iterdir() if p.name.startswith(".suite")] == []


@pytest.mark.parametrize(
    ("check", "values", "why"),
    [
        (1, {"maximum": "1.5"}, "counts, so it is a whole number"),
        (1, {"maximum": "many"}, "is not a number"),
        (1, {"maximum": "0"}, "nothing to write"),
        (1, {"maximum": "-3"}, "is below zero"),
        (2, {"inner.threshold": "0"}, "could not fail"),
        (1, {"minimum": "3"}, "gives no number 'minimum'"),
        (1, {"unit": "3"}, "gives no number 'unit'"),
        (2, {"inner.threshold": "1.5"}, "threshold"),
        (2, {"inner.threshold": "nan"}, "is not a number"),
        (2, {"inner.tolerance": "1e999"}, "is not a finite number"),
        (2, {"samples": "9"}, "gives no number 'samples'"),
        (2, {"inner.rubric": "x"}, "gives no number 'inner.rubric'"),
        (0, {"maximum": "3"}, "holds no check 0"),
        (9, {"maximum": "3"}, "holds no check 9"),
    ],
)
def test_what_is_not_a_number_of_the_check_is_refused_and_nothing_written(
    repo: Path, check: int, values: dict[str, str], why: str
) -> None:
    before = at(repo).read_bytes()
    with pytest.raises((RefusedError, UsageError), match=re.escape(why)):
        change_numbers(at(repo), check=check, values=values, drawn=drawn(repo))
    assert at(repo).read_bytes() == before


def test_a_file_edited_since_the_page_read_it_is_not_written_over(repo: Path) -> None:
    seen = drawn(repo)
    at(repo).write_text(PROPOSAL + "# mine\n", encoding="utf-8")
    with pytest.raises(RefusedError, match="changed since this page read it"):
        change_numbers(at(repo), check=1, values={"maximum": "4"}, drawn=seen)
    assert at(repo).read_text(encoding="utf-8").endswith("# mine\n")


@pytest.mark.parametrize(
    "by_hand",
    [
        PROPOSAL.replace(
            "\nmaximum = 0  #",
            '\n"maximum" = 0  #',
        ),
        PROPOSAL.replace("maximum = 0  #", "maximum = 0x0  #"),
        # A multi-line string that looks like the next check's header.
        PROPOSAL.replace('unit = "characters"', 'name = """\n[[assertions]]\n"""'),
        # And one that holds the very line this would change, so a number is
        # placed, in the wrong check: only the reading back sees it.
        PROPOSAL.replace(
            'unit = "characters"',
            'name = """\n[[assertions]]\n[assertions.inner]\nthreshold = 1.0\n"""',
        ),
    ],
)
def test_a_line_not_in_suggests_form_is_left_to_the_person(
    repo: Path, by_hand: str
) -> None:
    """The text is read back before it is written: it has to differ from the
    file in that number and in nothing else."""
    at(repo).write_text(by_hand, encoding="utf-8")
    number = 2 if '"""' in by_hand else 1
    values = {"inner.threshold": "0.5"} if number == 2 else {"maximum": "4"}
    with pytest.raises(RefusedError, match="edited by hand"):
        change_numbers(at(repo), check=number, values=values, drawn=drawn(repo))
    assert at(repo).read_text(encoding="utf-8") == by_hand


def test_a_link_is_not_followed(repo: Path) -> None:
    real = repo / "elsewhere.toml"
    os.replace(at(repo), real)
    at(repo).symlink_to(real)
    with pytest.raises(RefusedError, match="is a link"):
        change_numbers(at(repo), check=1, values={"maximum": "4"}, drawn=drawn(repo))
    assert real.read_text(encoding="utf-8") == PROPOSAL


# -- what is measured --------------------------------------------------------- #


def loaded(repo: Path) -> Suite:
    return load_suite(str(repo / "suite_qa.py"), root=repo)[0]


def test_the_checks_are_the_proposals_and_everything_else_the_suites(
    repo: Path,
) -> None:
    suite = loaded(repo)
    chosen = suite.partial(cases=["capital-it"])
    derived = proposed_suite(chosen, at(repo), drawn=drawn(repo), checks=[2, 1])
    assert [check.name for check in derived.assertions] == ["length", "kind"]
    assert derived.run_assertions == ()
    assert derived.cases == chosen.cases
    judged = suite.assertions[2]
    assert isinstance(judged, LlmRubric)
    inner = getattr(derived.assertions[1], "inner")  # noqa: B009 - not on the protocol
    assert inner.judge is judged.judge
    assert derived.partial_of is not None and derived.partial_of.whole is suite
    found = read_proposal(at(repo))
    assert derived.partial_of.proposal == ProposalMeasured(
        digest=found.digest,
        checks=(found.checks[0].digest, found.checks[1].digest),
    )
    # Other numbers are other rules, so `diff` does not pair the two.
    change_numbers(at(repo), check=1, values={"maximum": "40"}, drawn=drawn(repo))
    moved = proposed_suite(chosen, at(repo), drawn=drawn(repo), checks=[1, 2])
    assert moved.config_hash() != derived.config_hash()


def test_a_file_replaced_while_it_is_measured_is_measured_as_it_was_read(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The file is read once, and the checks and the digests recorded come
    from those bytes: a writer that replaces it the moment after leaves the
    run measuring what its digest names, and not what the file holds next."""
    import digline.host.proposal as proposal

    at(repo).write_text(
        PROPOSAL.replace("maximum = 0", "maximum = 40"), encoding="utf-8"
    )
    first = read_proposal(at(repo))
    reading = proposal._bytes_of  # pyright: ignore[reportPrivateUsage]

    def then_replaced(path: Path) -> bytes:
        raw = reading(path)
        path.write_text(
            PROPOSAL.replace("maximum = 0", "maximum = 100000"), encoding="utf-8"
        )
        return raw

    monkeypatch.setattr(proposal, "_bytes_of", then_replaced)
    chosen = loaded(repo).partial(cases=["capital-it"])
    derived = proposed_suite(chosen, at(repo), drawn=first.digest, checks=[1])
    assert "maximum = 100000" in at(repo).read_text(encoding="utf-8")
    assert getattr(derived.assertions[0], "maximum") == 40  # noqa: B009
    assert derived.partial_of is not None
    assert derived.partial_of.proposal == ProposalMeasured(
        digest=first.digest, checks=(first.checks[0].digest,)
    )


@pytest.mark.parametrize(
    ("checks", "why"),
    [
        ([], "none was chosen"),
        ([3], "its rubric is still to be written"),
        ([4], "is an aggregate"),
        ([7], "holds no check 7"),
    ],
)
def test_a_check_that_cannot_be_measured_is_refused_by_name(
    repo: Path, checks: list[int], why: str
) -> None:
    chosen = loaded(repo).partial(cases=["capital-it"])
    with pytest.raises(RefusedError, match=why):
        proposed_suite(chosen, at(repo), drawn=drawn(repo), checks=checks)


def a_judge(prompt: str) -> JudgeReply:
    return JudgeReply(score=1.0, reason="")


def another_judge(prompt: str) -> JudgeReply:
    return JudgeReply(score=0.0, reason="")


@pytest.mark.parametrize(
    ("judges", "said"), [((), "none"), ((a_judge, another_judge), "2")]
)
def test_a_judged_check_needs_the_suites_one_judge(
    repo: Path, judges: tuple[object, ...], said: str
) -> None:
    suite = Suite(
        tenant=TENANT,
        environment="dev",
        name=SUITE,
        assertions=[
            Contains(needle="x"),
            *(
                LlmRubric(
                    rubric="?",
                    judge=judge,  # pyright: ignore[reportArgumentType]
                    threshold=0.5,
                    tolerance=0.0,
                    name=f"j{n}",
                )
                for n, judge in enumerate(judges)
            ),
        ],
        cases=[Case(id="one"), Case(id="two")],
    )
    chosen = suite.partial(cases=["one"])
    with pytest.raises(RefusedError, match=f"asks a judge, and the suite has {said}:"):
        proposed_suite(chosen, at(repo), drawn=drawn(repo), checks=[2])
    # An aggregate of the suite reads the suite's checks, so it is not asked.
    whole = replace(
        suite,
        run_assertions=(PassRate(over="contains", threshold=0.5, tolerance=0.0),),
    )
    asked = proposed_suite(
        whole.partial(cases=["one"]), at(repo), drawn=drawn(repo), checks=[1]
    )
    assert asked.run_assertions == ()
    # A check that asks no judge is measured all the same.
    assert proposed_suite(chosen, at(repo), drawn=drawn(repo), checks=[1])


def test_a_proposal_of_another_suite_and_a_changed_one_are_refused(repo: Path) -> None:
    chosen = loaded(repo).partial(cases=["capital-it"])
    seen = drawn(repo)
    at(repo).write_text(PROPOSAL.replace('suite "qa"', 'suite "other"'), "utf-8")
    with pytest.raises(RefusedError, match="changed since it was read"):
        proposed_suite(chosen, at(repo), drawn=seen, checks=[1])
    with pytest.raises(RefusedError, match="another suite"):
        proposed_suite(chosen, at(repo), drawn=drawn(repo), checks=[1])
    with pytest.raises(RefusedError, match="as a partial measurement"):
        proposed_suite(loaded(repo), at(repo), drawn=drawn(repo), checks=[1])


# -- the mark on the run ------------------------------------------------------ #


def test_the_mark_is_read_back_and_never_coerced(repo: Path) -> None:
    run_key(repo, "--case", "capital-it")
    [path] = (repo / ".digline" / TENANT / "runs" / SUITE).glob("*.json")
    run = run_from_json(path.read_text(encoding="utf-8"))
    assert run.partial is not None and run.partial.proposal is None
    document = json.loads(run_to_json(run))
    assert "proposal" not in document["partial"]
    good = {"digest": "a" * 16, "checks": ["b" * 16]}
    document["partial"]["proposal"] = good
    again = run_from_json(json.dumps(document))
    assert again.partial is not None
    assert again.partial.proposal == ProposalMeasured("a" * 16, ("b" * 16,))
    assert json.loads(run_to_json(again))["partial"]["proposal"] == good
    for wrong in (
        None,
        "a" * 16,
        {},
        {**good, "checks": []},
        {**good, "checks": "b"},
        {**good, "checks": [1]},
        {**good, "digest": "nope"},
        {**good, "digest": None},
        {**good, "checks": ["kind"]},
    ):
        document["partial"]["proposal"] = wrong
        with pytest.raises(DocumentRefusedError, match="partial.proposal"):
            run_from_json(json.dumps(document))


def test_the_line_says_whose_checks_they_were_in_both_languages() -> None:
    of_a_proposal = Partial(
        cases=("a",),
        samples=3,
        suite_samples=3,
        suite_config_hash="f" * 16,
        proposal=ProposalMeasured("a" * 16, ("b" * 16, "c" * 16)),
    )
    said = partial_line(of_a_proposal, 4, "en")
    assert said.startswith("A partial measurement of a proposal's checks: 2 of")
    assert "1 of 4 cases × 3 samples" in said and "a" * 16 in said
    assert "None of these checks is the suite's" in said
    assert "check di una proposta: 2 di" in partial_line(of_a_proposal, 4, "it")


# -- the page ----------------------------------------------------------------- #


def test_the_page_writes_nothing_without_the_flag(repo: Path) -> None:
    run_key(repo)
    fields = [("check", "1"), ("drawn", drawn(repo)), ("number:maximum", "5")]
    for flags in ((), ("--allow-promote",), ("--allow-record",)):
        with view(repo, *flags) as server:
            assert post(server, PAGE, fields)[0] == 404, flags
            shown = get(server, PAGE)[1]
            assert "<form" not in shown and "<input" not in shown
            assert "This page reads the file" in shown
    assert at(repo).read_text(encoding="utf-8") == PROPOSAL


def test_a_number_is_changed_from_the_page_and_read_back(repo: Path) -> None:
    run_key(repo)
    with served(repo) as server:
        shown = get(server, PAGE)[1]
        assert 'name="number:maximum" value="0"' in shown
        assert 'name="number:inner.threshold" value="1.0"' in shown
        assert "number:samples" not in shown and "number:inner.rubric" not in shown
        assert "No command does this" in shown
        fields = [("check", "1"), ("drawn", drawn(repo)), ("number:maximum", "400")]
        status, _page, where = post(server, PAGE, fields)
        assert (status, where) == (303, f"{PAGE}?locale=en")
        assert 'name="number:maximum" value="400"' in get(server, PAGE)[1]
        # The same press again was drawn against the file before it.
        status, page, _ = post(server, PAGE, fields)
        assert status == 400 and "changed since this page read it" in page
        # Said once, by the page, and not again by the reason it shows.
        assert page.lower().count("nothing was written") == 1, page
        for wrong in (fields[1:], [("check", "x"), *fields[1:]]):
            assert post(server, PAGE, wrong)[0] == 400
        assert post(server, f"/proposal/{TENANT}/other/", fields)[0] == 404
        assert post(server, f"/proposal/other/{SUITE}/", fields)[0] == 404
    assert "maximum = 400" in at(repo).read_text(encoding="utf-8")


def test_a_number_without_the_session_is_a_403(repo: Path) -> None:
    run_key(repo)
    fields = [("check", "1"), ("drawn", drawn(repo)), ("number:maximum", "400")]
    with view(repo, "--allow-run", "--max-cost", CEILING, opened=False) as server:
        status, page, _ = post(server, PAGE, fields, cookie=False)
    assert status == 403 and "changes a proposal" in page
    assert at(repo).read_text(encoding="utf-8") == PROPOSAL


def measured(repo: Path) -> Run:
    """The proposal's two checks, on one case, launched from the page."""
    change_numbers(at(repo), check=1, values={"maximum": "400"}, drawn=drawn(repo))
    asked = [
        ("proposal", drawn(repo)),
        ("check", "1"),
        ("check", "2"),
        ("case", "capital-it"),
    ]
    with served(repo) as server:
        assert 'action="/run"' in get(server, PAGE)[1]
        status, page, _ = post(server, "/run", asked)
        assert status == 200, page
        said = html.unescape(page)
        assert "1 case × 1 sample = 1 call to the target" in said
        assert "A partial measurement of a proposal's checks: 2 of" in said
        assert "No command measures a proposal." in said
        for name, value in asked:
            assert f'type="hidden" name="{name}" value="{value}"' in page
        assert stored(repo) == []
        status, page, _ = post(server, "/run", [*asked, ("calls", "2")])
        assert status == 400 and stored(repo) == []
        assert post(server, "/run", [*asked, ("calls", "1")])[0] == 303
        ended = html.unescape(settled(server))
    assert "Finished: run" in ended and "No command measures a proposal." in ended
    [key] = stored(repo)
    return FileResultStore(repo).read_run(RunRef(TENANT, SUITE, key))


def test_the_proposals_checks_are_measured_from_the_page(repo: Path) -> None:
    run = measured(repo)
    found = read_proposal(at(repo))
    assert run.partial is not None
    assert run.partial.proposal == ProposalMeasured(
        digest=found.digest, checks=tuple(b.digest for b in found.checks[:2])
    )
    [case] = run.results
    assert [(v.score.name, v.threshold) for v in case.verdicts] == [
        ("length", 1.0),
        ("kind", 1.0),
    ]
    [key] = stored(repo)
    at_ = ("--suite", "suite_qa.py")
    alone = cli(repo, "explain", *at_, "--run", key)
    assert "A partial measurement of a proposal's checks" in alone.stdout
    run_key(repo)
    promoted = cli(repo, "promote", *at_, "--run", "latest", "--replacing", "none")
    assert promoted.returncode == 0, promoted.stderr
    against = cli(repo, "compare", *at_, "--run", key)
    assert against.returncode == EXIT_USAGE
    assert "of a proposal's checks" in against.stderr
    refused = cli(repo, "promote", *at_, "--run", key, "--replacing", "latest")
    assert refused.returncode == EXIT_USAGE
    assert "samples, of a proposal's checks)" in refused.stderr
    beside = cli(repo, "diff", *at_, key, "latest")
    assert beside.returncode == EXIT_USAGE
    assert "--case" not in beside.stderr
    assert "measured a proposal's checks: diff reads it beside" in beside.stderr


def test_a_proposal_changed_between_the_two_presses_is_not_measured(
    repo: Path,
) -> None:
    asked = [("proposal", drawn(repo)), ("check", "1"), ("case", "capital-it")]
    with served(repo) as server:
        assert post(server, "/run", asked)[0] == 200
        change_numbers(at(repo), check=1, values={"maximum": "7"}, drawn=drawn(repo))
        status, page, _ = post(server, "/run", [*asked, ("calls", "1")])
        assert status == 400 and "changed since it was read" in page
        # No check chosen, and every case, which is no run of the suite here.
        assert post(server, "/run", [asked[0], asked[2]])[0] == 400
        status, page, _ = post(server, "/run", [asked[0], ("check", "x"), asked[2]])
        assert status == 400 and "names no check of the proposal" in page
        every = [
            ("proposal", drawn(repo)),
            ("check", "1"),
            ("case", "capital-it"),
            ("case", "capital-fr"),
        ]
        assert post(server, "/run", every)[0] == 200
    assert stored(repo) == []


def test_a_stopped_measurement_is_finished_on_the_same_numbers(repo: Path) -> None:
    """The journal names the file and its checks, so `--resume` asks the same
    ones, and refuses where the file moved. (ADR 0081 §5, ADR 0085 §3)"""
    asked = [
        ("proposal", drawn(repo)),
        ("check", "1"),
        ("case", "capital-it"),
        ("case", "capital-fr"),
    ]
    with view(repo, "--allow-run", "--max-cost", "0.005") as server:
        assert post(server, "/run", [*asked, ("calls", "2")])[0] == 303
        assert "--resume" in settled(server)
    [leg] = (repo / ".digline" / TENANT / "runs" / SUITE / ".pending").glob("*.jsonl")
    header = json.loads(leg.read_text(encoding="utf-8").splitlines()[0])
    assert header["partial"]["proposal"]["digest"] == drawn(repo)
    resume = ("run", "--suite", "suite_qa.py", "--resume")
    whole = at(repo).read_text(encoding="utf-8")
    at(repo).write_text(whole + "# moved\n", encoding="utf-8")
    moved = cli(repo, *resume)
    assert moved.returncode == EXIT_USAGE
    assert "changed since it was read" in moved.stderr
    at(repo).unlink()
    gone = cli(repo, *resume)
    assert gone.returncode == EXIT_USAGE and "which is not there" in gone.stderr
    at(repo).write_text(whole, encoding="utf-8")
    done = cli(repo, *resume)
    # Its one check is the placeholder, which fails wherever it has a verdict.
    assert done.returncode == 0, done.stderr
    [key] = stored(repo)
    run = FileResultStore(repo).read_run(RunRef(TENANT, SUITE, key))
    assert [len(case.verdicts) for case in run.results] == [1, 1]
    assert run.partial is not None and run.partial.proposal is not None


# -- what the person rejected ------------------------------------------------- #


def memo(repo: Path, digest: str) -> bytes:
    path = repo / "suite.rejected.toml"
    path.write_text(
        f'suite = "qa"\n\n[[rejected]]\ntype = "length"\nname = "length"\n'
        f'params_digest = "{digest}"\nreason = "a secret reason"\nby = "Ann"\n',
        encoding="utf-8",
    )
    return path.read_bytes()


def test_a_rejected_check_is_shown_as_one_and_the_memo_is_not_written(
    repo: Path,
) -> None:
    run_key(repo)
    kept = memo(repo, read_proposal(at(repo)).checks[0].digest)
    assert rejected_of(read_proposal(at(repo))) == {1: "as_it_stands"}
    with served(repo) as server:
        assert "You rejected this check as it stands" in get(server, PAGE)[1]
        fields = [("check", "1"), ("drawn", drawn(repo)), ("number:maximum", "400")]
        assert post(server, PAGE, fields)[0] == 303
        shown = get(server, PAGE)[1]
        assert "That rejection does not cover it as it stands" in shown
        assert "a secret reason" not in shown and "Ann" not in shown
        assert (repo / "suite.rejected.toml").read_bytes() == kept
        (repo / "suite.rejected.toml").write_text("not toml", encoding="utf-8")
        assert "could not be read" in get(server, PAGE)[1]
    assert rejected_of(read_proposal(FIXTURE)) == {}
