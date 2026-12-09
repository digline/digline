"""What the person rejected from a proposal: `suite.rejected.toml`, beside the
suite, written by the person and read by `digline suggest`. (ADR 0079)

What is held here, one test or more for each line of the record's test plan:

- every check of a proposal carries its digest, the same on every run over
  the same recordings, and another where a parameter moves;
- a check the memo names whole is not proposed, and standard error counts it;
- a check the memo names by type and name, with other parameters, is
  proposed and marked in the file; two checks of one type and name are two
  rejections;
- an entry that matches nothing is counted, and the memo is never written;
- a malformed memo, an empty reason among it, is refused by name, and no
  proposal is written;
- the reason reaches neither stream nor the proposal, under `"public"` too;
- the page's reading of the proposal does not take the digest for a reason;
- what the MCP server is given, without writing, reads the same memo.

No model is called: the memo works without `--assist`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from tests.test_suggest import (
    EPISODES,
    SECRET_ANSWER,
    checks,
    existing,
    main,
    types,
    write,
)

from digline.core.suggest import (
    DIGEST_CHARS,
    Proposed,
    Rejection,
    params_digest,
    sieved,
)
from digline.host import PROPOSAL, load_suite
from digline.host.proposal import read_proposal
from digline.host.suggest import suggest_for
from digline.host.toml_suite import REJECTED

DIGEST = re.compile(r'^# params_digest = "([0-9a-f]{16})"$')

#: Words only a person's reason holds: none of them may leave the memo.
SECRET_REASON = "SECRET-REASON-the-customer-said-so"


@pytest.fixture
def here(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


def digests(root: Path) -> list[tuple[str, str]]:
    """Each check's type, as the file writes it, and the digest beside it."""
    found: list[tuple[str, str]] = []
    digest: str | None = None
    for line in (root / PROPOSAL).read_text(encoding="utf-8").splitlines():
        if (marked := DIGEST.match(line)) is not None:
            digest = marked.group(1)
        elif line.startswith("type = ") and digest is not None:
            found.append((line.removeprefix("type = ").strip('"'), digest))
            digest = None
    return found


def memo(root: Path, *entries: dict[str, str], suite: str = "triage") -> bytes:
    lines = [f'suite = "{suite}"']
    for entry in entries:
        lines += ["", "[[rejected]]", *(f'{k} = "{v}"' for k, v in entry.items())]
    text = ("\n".join(lines) + "\n").encode("utf-8")
    (root / REJECTED).write_bytes(text)
    return text


def entry(type_: str, name: str, digest: str, **more: str) -> dict[str, str]:
    return {
        "type": type_,
        "name": name,
        "params_digest": digest,
        "reason": SECRET_REASON,
        "by": "Ada",
        **more,
    }


def first_proposal(root: Path) -> list[tuple[str, str]]:
    """The proposal without a memo, its digests read, and the file moved
    away so the command can write the next one."""
    assert main("suggest", "--suite", "suite.toml") == 0
    found = digests(root)
    (root / PROPOSAL).unlink()
    return found


# The digest.


def test_every_check_carries_a_digest_the_same_on_every_run(
    here: Path, fake_provider: None
) -> None:
    existing(here)
    once = first_proposal(here)
    again = first_proposal(here)
    assert once == again
    assert len(once) == 5
    assert [t for t, _ in once] == ["length", "before", "before", "never", "max_steps"]
    assert all(len(d) == DIGEST_CHARS for _, d in once)
    assert len({d for _, d in once}) == len(once)


def test_a_parameter_that_moves_moves_the_digest() -> None:
    check = Proposed(type="max_steps", params={"limit": 1, "count": "model"}, why="")
    moved = Proposed(type="max_steps", params={"limit": 2, "count": "model"}, why="")
    assert params_digest(check) == params_digest(
        Proposed(type="max_steps", params={"count": "model", "limit": 1}, why="other")
    )
    assert params_digest(check) != params_digest(moved)


# The sieve.


def _before(first: str, then: str) -> Proposed:
    return Proposed(type="before", params={"first": first, "then": then}, why="")


def test_two_checks_of_one_name_are_two_rejections() -> None:
    refund, email = _before("a", "refund"), _before("a", "email")
    done = sieved(
        [refund, email], [Rejection("before", "before", params_digest(refund))]
    )
    assert [c.params for c in done.checks] == [email.params]
    assert not done.checks[0].rejected_before
    assert (done.rejected, done.marked, done.unmatched) == (1, 0, 0)


def test_a_rejection_by_name_alone_marks_and_one_of_nothing_is_counted() -> None:
    check = _before("a", "refund")
    done = sieved(
        [check],
        [
            Rejection("before", "before", "0" * DIGEST_CHARS),
            Rejection("never", "never", "1" * DIGEST_CHARS),
        ],
    )
    assert [c.rejected_before for c in done.checks] == [True]
    assert (done.rejected, done.marked, done.unmatched) == (0, 1, 1)


# The command.


def test_a_rejected_check_is_not_proposed_and_is_counted(
    here: Path, fake_provider: None, capsys: pytest.CaptureFixture[str]
) -> None:
    existing(here)
    found = dict(first_proposal(here))
    capsys.readouterr()
    memo(here, entry("max_steps", "max_steps", found["max_steps"]))
    assert main("suggest", "--suite", "suite.toml") == 0
    assert "max_steps" not in types(here)
    assert types(here) == ["length", "before", "before", "never"]
    err = capsys.readouterr().err
    assert (
        f"  each check: {REJECTED} holds 1 rejection: 1 check not proposed, "
        "rejected there with these parameters; 0 checks proposed again and "
        "marked in the file, rejected there with other parameters; 0 "
        "rejections matching no check proposed"
    ) in err.splitlines()


def test_the_same_check_with_a_changed_limit_is_proposed_and_marked(
    here: Path, fake_provider: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """The memo was written when the limit was another: the digest it holds is
    the one of that limit. Matching by name alone drops the check, and this
    test is the one that turns red."""
    existing(here)
    first_proposal(here)
    capsys.readouterr()
    then = params_digest(
        Proposed(type="max_steps", params={"limit": 5, "count": "model"}, why="")
    )
    memo(here, entry("max_steps", "max_steps", then))
    assert main("suggest", "--suite", "suite.toml") == 0
    assert "max_steps" in types(here)
    text = (here / PROPOSAL).read_text(encoding="utf-8")
    block = text.split("[[assertions]]")[-1]
    assert f"# rejected before in {REJECTED}, with other parameters" in block
    assert 'type = "max_steps"' in block
    assert text.count("# rejected before") == 1
    err = capsys.readouterr().err
    assert "0 checks not proposed" in err
    assert "1 check proposed again and marked in the file" in err


def test_an_entry_that_matches_nothing_is_counted_and_the_memo_kept(
    here: Path, fake_provider: None, capsys: pytest.CaptureFixture[str]
) -> None:
    existing(here)
    first_proposal(here)
    capsys.readouterr()
    written = memo(here, entry("contains", "contains", "a" * DIGEST_CHARS))
    assert main("suggest", "--suite", "suite.toml") == 0
    assert len(checks(here)) == 5
    assert "1 rejection matching no check proposed" in capsys.readouterr().err
    assert (here / REJECTED).read_bytes() == written


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (
            'suite = "triage"\n\n[[rejected]]\ntype = "length"\nname = "length"\n'
            'params_digest = "0123456789abcdef"\nreason = "  "\nby = "Ada"\n',
            "has an empty reason in entry 1 of rejected: a rejection with no "
            "reason is the memory the file exists to keep",
        ),
        (
            'suite = "triage"\n\n[[rejected]]\ntype = "length"\nname = "length"\n'
            'params_digest = "0123456789abcdef"\nby = "Ada"\n',
            "has no reason in entry 1 of rejected",
        ),
        (
            'suite = "triage"\n\n[[rejected]]\ntype = "length"\nname = "length"\n'
            'params_digest = "0123"\nreason = "r"\nby = "Ada"\n',
            "has a params_digest in entry 1 that is not the 16 hexadecimal",
        ),
        (
            'suite = "triage"\n\n[[rejected]]\ntype = "length"\nname = "length"\n'
            'params_digest = "0123456789abcdef"\nreason = "r"\nby = "Ada"\n'
            'why = "r"\n',
            "holds the key 'why' in entry 1 of rejected, which is not read",
        ),
        (
            'suite = "triage"\n\n[[rejected]]\ntype = "length"\nname = "length"\n'
            'params_digest = "0123456789abcdef"\nreason = "r"\nby = 3\n',
            "has a by that is not a string in entry 1",
        ),
        (
            'suite = "triage"\n' + '\n[[rejected]]\ntype = "length"\nname = "length"\n'
            'params_digest = "0123456789abcdef"\nreason = "r"\nby = "Ada"\n' * 2,
            "repeats entry 1 of rejected in entry 2",
        ),
        ('suite = "other"\n', "is for another suite, not 'triage'"),
        ("rejected = []\n", "names no suite"),
        ('suite = "triage"\nextra = 1\n', "holds the key 'extra', which is not read"),
    ],
    ids=[
        "empty-reason",
        "no-reason",
        "short-digest",
        "unknown-key",
        "not-a-string",
        "repeated",
        "other-suite",
        "no-suite",
        "top-key",
    ],
)
def test_a_malformed_memo_is_refused_by_name_and_nothing_is_written(
    here: Path,
    fake_provider: None,
    capsys: pytest.CaptureFixture[str],
    text: str,
    said: str,
) -> None:
    existing(here)
    (here / REJECTED).write_text(text, encoding="utf-8")
    assert main("suggest", "--suite", "suite.toml") != 0
    assert not (here / PROPOSAL).exists()
    err = capsys.readouterr().err
    assert REJECTED in err
    assert said in err
    assert "no proposal was written" in err


def test_a_memo_that_is_not_toml_is_refused_by_name(
    here: Path, fake_provider: None, capsys: pytest.CaptureFixture[str]
) -> None:
    existing(here)
    (here / REJECTED).write_text("suite = \n", encoding="utf-8")
    assert main("suggest", "--suite", "suite.toml") != 0
    assert not (here / PROPOSAL).exists()
    assert f"{REJECTED} is not valid TOML" in capsys.readouterr().err


def test_under_public_the_reason_reaches_no_stream_and_no_proposal(
    here: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A reason may quote what the person read: an answer a `"public"`
    capture keeps out of the proposal. It stays in the memo."""
    write(here, EPISODES)
    args = ("suggest", "--suite", "triage", "--tenant", "acme")
    assert main(*args, "--repository", "public") == 0
    found = digests(here)
    (here / PROPOSAL).unlink()
    capsys.readouterr()
    reason = f"{SECRET_REASON} {SECRET_ANSWER}"
    (type_, digest), (other, moved) = found[0], found[-1]
    memo(
        here,
        entry(type_, type_, digest, reason=reason),
        entry(other, "llm_rubric", "f" * DIGEST_CHARS, reason=reason),
    )
    assert main(*args, "--repository", "public") == 0
    said = capsys.readouterr()
    text = (here / PROPOSAL).read_text(encoding="utf-8")
    assert other == "repeated" and moved != "f" * DIGEST_CHARS
    assert "# rejected before" in text
    for secret in (SECRET_REASON, SECRET_ANSWER):
        assert secret not in said.out + said.err
        assert secret not in text


def test_the_page_does_not_read_the_digest_as_a_reason(
    here: Path, fake_provider: None
) -> None:
    existing(here)
    assert main("suggest", "--suite", "suite.toml") == 0
    read = read_proposal(here / PROPOSAL)
    assert len(read.checks) == 5
    for check in read.checks:
        assert check.why
        assert not any("params_digest" in line for line in check.why)
        assert not any("params_digest" in line for line in check.said)


def test_without_writing_the_same_memo_is_read(here: Path, fake_provider: None) -> None:
    """What the MCP server is given: no file written, the memo read."""
    suite_file = existing(here)
    found = dict(first_proposal(here))
    memo(here, entry("never", "never", found["never"]))
    suite, loaded = load_suite(str(suite_file))
    done = suggest_for(
        here,
        suite,
        suite_file=suite_file,
        module=loaded.module,
        repository=None,
        write=False,
    )
    assert done.path is None
    assert not (here / PROPOSAL).exists()
    assert done.facts is not None
    assert [c.type for c in done.facts.checks] == [
        "length",
        "before",
        "before",
        "max_steps",
    ]
    assert (done.facts.memo_entries, done.facts.memo_rejected) == (1, 1)
