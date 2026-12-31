"""The weekly comparison of the published advisories with `SECURITY.md`,
driven locally and never against the API.

`.github/published_advisories.py` runs in `.github/workflows/advisory-audit.yml`
on the listing of this repository's published advisories. What is pinned here:

- **what it finds**: one published and not named, and one linked as ours that
  is not published;
- **what it leaves alone**: an advisory against a dependency, a draft;
- **what it does not judge**: a listing that is empty or cannot be read;
- **what it does with the one issue**: rewrites it while it is open, closes it
  once nothing is left, and never opens a second.

**What no test here proves**: that `SECURITY.md` names every advisory published
today. The tree does not hold what is published, and that is why the comparison
is a scheduled run and not a test.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "published_advisories.py"
WORKFLOW = ROOT / ".github" / "workflows" / "advisory-audit.yml"

sys.path.insert(0, str(ROOT / ".github"))
from published_advisories import (  # noqa: E402
    OURS,
    SCOPE,
    Published,
    decide,
    read_listing,
    report,
)

FIRST = "GHSA-g25g-q7j3-jcgp"
SECOND = "GHSA-cf5q-xj23-cr2q"
DEPENDENCY = "GHSA-8mgp-746c-j5xp"
COMMIT = "6a681b01ce5ddf2ed53fead2836f9cc10bfbbd70"


def _row(ghsa: str, day: str = "2026-09-13", state: str = "published") -> str:
    return json.dumps(
        {
            "ghsa_id": ghsa,
            "state": state,
            "severity": "low",
            "summary": f"what {ghsa} is about",
            "published_at": f"{day}T14:56:51Z",
        }
    )


def _published(*ghsas: str) -> tuple[Published, ...]:
    return read_listing("\n".join(_row(g) for g in ghsas) + "\n")


def _named(*ghsas: str) -> str:
    return "\n".join(f"[{g}]({OURS}{g})" for g in ghsas)


def test_a_file_that_names_every_one_passes() -> None:
    done = report(_published(FIRST, SECOND), _named(SECOND, FIRST), commit=COMMIT)
    assert (done["ok"], done["undecided"]) == (True, False)
    assert COMMIT in done["body"]


def test_one_published_and_not_named_is_found_with_what_it_is() -> None:
    done = report(_published(FIRST, SECOND), _named(FIRST), commit=COMMIT)
    assert (done["ok"], done["undecided"]) == (False, False)
    assert done["title"].startswith(SCOPE)
    (line,) = [x for x in done["body"].splitlines() if x.startswith("- ")]
    assert f"[{SECOND}]({OURS}{SECOND}), low, published 2026-09-13" in line
    assert f"what {SECOND} is about" in line


def test_the_missing_are_listed_oldest_first() -> None:
    listed = read_listing(
        _row(FIRST, "2026-12-21") + "\n" + _row(SECOND, "2026-09-27") + "\n"
    )
    body = report(listed, "", commit=COMMIT)["body"]
    assert body.index(SECOND) < body.index(FIRST)


def test_one_linked_as_ours_and_not_published_is_found() -> None:
    done = report(_published(FIRST), _named(FIRST, SECOND), commit=COMMIT)
    assert done["ok"] is False
    assert "and not published" in done["body"]
    assert SECOND in done["body"]
    assert FIRST not in done["body"]


def test_an_advisory_against_a_dependency_is_not_ours() -> None:
    text = _named(FIRST) + f" nltk, [{DEPENDENCY}](https://osv.dev/{DEPENDENCY})"
    assert report(_published(FIRST), text, commit=COMMIT)["ok"] is True


def test_a_draft_is_not_owed_a_line() -> None:
    listed = read_listing(_row(FIRST) + "\n" + _row(SECOND, state="draft"))
    assert [p.ghsa for p in listed] == [FIRST]


def test_an_empty_listing_is_not_judged() -> None:
    """Read as *nothing is published*, it would call every link wrong."""
    done = report((), _named(FIRST), commit=COMMIT)
    assert (done["ok"], done["undecided"]) == (False, True)
    assert decide([], done) == "leave"


# --- the command line ---------------------------------------------------------


def _run(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def _report(cwd: Path, listed: str | None) -> dict[str, Any]:
    (cwd / "SECURITY.md").write_text(_named(FIRST), encoding="utf-8")
    if listed is not None:
        (cwd / "listed.jsonl").write_text(listed, encoding="utf-8")
    done = _run(
        cwd,
        *("report", "--listed", "listed.jsonl", "--commit", COMMIT),
        *("--out", "report.json"),
    )
    assert done.returncode == 0, done.stderr
    return json.loads((cwd / "report.json").read_text(encoding="utf-8"))


def test_the_command_line_reads_the_listing_and_the_file(tmp_path: Path) -> None:
    assert _report(tmp_path, _row(FIRST))["ok"] is True
    found = _report(tmp_path, _row(FIRST) + "\n" + _row(SECOND))
    assert found["ok"] is False
    (tmp_path / "open.json").write_text("[]", encoding="utf-8")
    said = _run(tmp_path, "decide", "--issues", "open.json", "--report", "report.json")
    assert said.stdout.strip() == "create"


@pytest.mark.parametrize("listed", [None, "", "not json", '{"message": "Not Found"}'])
def test_a_listing_that_cannot_be_read_is_not_judged(
    tmp_path: Path, listed: str | None
) -> None:
    assert _report(tmp_path, listed)["undecided"] is True


# --- the one issue ------------------------------------------------------------


@pytest.mark.parametrize(
    ("ok", "titles", "action"),
    [
        (False, ("Dependency audit: 1 advisory", f"{SCOPE}: differ"), "edit 701"),
        (False, ("Dependency audit: 1 advisory",), "create"),
        (True, (f"{SCOPE}: differ",), "close 700"),
        (True, (), "nothing"),
    ],
)
def test_the_one_issue(ok: bool, titles: tuple[str, ...], action: str) -> None:
    issues = [{"number": 700 + i, "title": t} for i, t in enumerate(titles)]
    assert decide(issues, {"ok": ok, "undecided": False}) == action


# --- where it runs: advisory-audit.yml ----------------------------------------


def _workflow() -> Any:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _steps() -> list[dict[str, Any]]:
    (job,) = _workflow()["jobs"].values()
    return list(job["steps"])


def _index(text: str) -> int:
    (found,) = [i for i, s in enumerate(_steps()) if text in str(s.get("run", ""))]
    return found


def test_it_runs_every_monday_and_by_hand_and_on_no_pull_request() -> None:
    # PyYAML reads the key `on` as the boolean True.
    on = _workflow()[True]
    assert on["schedule"] == [{"cron": "40 8 * * 1"}]
    assert set(on) == {"schedule", "workflow_dispatch"}


def test_it_may_write_issues_and_nothing_else() -> None:
    workflow = _workflow()
    assert workflow["permissions"] == {"contents": "read"}
    (job,) = workflow["jobs"].values()
    assert job["permissions"] == {"contents": "read", "issues": "write"}


def test_the_listing_feeds_the_report_and_the_report_the_one_issue() -> None:
    listed = _index("security-advisories?state=published")
    made = _index("published_advisories.py report")
    decided = _index("published_advisories.py decide")
    assert listed < made < decided
    assert "--paginate" in _steps()[listed]["run"]
    run = _steps()[decided]["run"]
    for verb in ("gh issue edit", "gh issue create", "gh issue close"):
        assert verb in run
    assert "--label advisory-audit" in run


def test_the_red_comes_last_after_the_issue() -> None:
    steps = _steps()
    assert "exit 1" in str(steps[-1].get("run", ""))
    assert _index("published_advisories.py decide") == len(steps) - 2
