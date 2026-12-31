"""The weekly comparison of the advisories we published with `SECURITY.md`.

`SECURITY.md` names this repository's own advisories by hand. One published on
2026-09-27 was missing from it until 2026-12-28, and nothing said so: a test
reads the tree, and what is published is not in the tree. So
`.github/workflows/advisory-audit.yml` lists the published advisories every
Monday and hands the listing here.

**What it finds**, in both directions:

- an advisory published and named nowhere in `SECURITY.md`;
- an advisory `SECURITY.md` links to as ours that is not published: a draft, a
  withdrawn one, or an id written wrong. For a reader the link leads nowhere.

"Named" is the GHSA identifier, anywhere in the file. The severity and the
versions beside it are not read. An advisory against a dependency is linked to
osv.dev and is not ours, so neither half reads it.

**Where a finding goes.** Into one issue, labelled `advisory-audit`, on the
precedent of `dependency_audit.py`: a run that finds something rewrites it while
it is open and opens it when it is not, a run that finds nothing closes it, and
a run that could not read the listing leaves it as it is. The job is red as
well, last. It is not a required check: it reads the API, not the tree.

    python3 .github/published_advisories.py report --listed listed.jsonl \\
        --commit SHA --out report.json
    python3 .github/published_advisories.py decide --issues open.json \\
        --report report.json

`--listed` is one JSON object per line, as `gh api --jq` prints them. `report`
writes `{ok, undecided, title, body}`. `decide` prints one of `leave`,
`nothing`, `close N`, `edit N` or `create`. Standard library only: this runs
under the runner's bare `python3`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: The prefix of the one issue's title, which is how a run finds it.
SCOPE = "Published advisories"
SECURITY = "SECURITY.md"
OURS = "https://github.com/digline/digline/security/advisories/"

_ID = r"GHSA(?:-[23456789cfghjmpqrvwx]{4}){3}"
_NAMED = re.compile(_ID)
_LINKED = re.compile(re.escape(OURS) + f"({_ID})")


@dataclass(frozen=True)
class Published:
    """One advisory of this repository, as the API lists it."""

    ghsa: str
    severity: str
    summary: str
    #: The day it was published, `YYYY-MM-DD`.
    day: str


def read_listing(text: str) -> tuple[Published, ...]:
    """The published advisories of a listing. One in another state is left out:
    a token that sees drafts lists them too, and a draft is not to be named."""
    found: list[Published] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        row: Mapping[str, Any] = json.loads(line)
        if row["state"] == "published":
            found.append(
                Published(
                    ghsa=str(row["ghsa_id"]),
                    severity=str(row["severity"]),
                    summary=str(row["summary"]).strip(),
                    day=str(row["published_at"])[:10],
                )
            )
    return tuple(found)


def _link(ghsa: str) -> str:
    return f"[{ghsa}]({OURS}{ghsa})"


def report(
    published: Sequence[Published], security: str, *, commit: str
) -> dict[str, Any]:
    """What the run says: the advisories missing from the file, and the links
    in the file that lead to no published advisory."""
    if not published:
        # An empty answer is not a repository with nothing published: this one
        # has some, and reading it as none would call every link wrong.
        return not_judged(commit, "the listing holds no published advisory")
    named = set(_NAMED.findall(security))
    ids = {p.ghsa for p in published}
    missing = [
        p
        for p in sorted(published, key=lambda p: (p.day, p.ghsa))
        if p.ghsa not in named
    ]
    leading_nowhere = sorted(set(_LINKED.findall(security)) - ids)

    lines: list[str] = []
    if missing:
        lines += [
            f"**Published, and not named in `{SECURITY}`:**",
            "",
            *(
                f"- {_link(p.ghsa)}, {p.severity}, published {p.day}: {p.summary}"
                for p in missing
            ),
            "",
            f"Each one is owed its line in `{SECURITY}`'s list of our advisories, "
            "in the group of what the looking was aimed at. digline.dev's security "
            "page carries a copy of the list, and its build is red until it names "
            "every advisory that file does.",
        ]
    if leading_nowhere:
        lines += [
            *([""] if lines else []),
            f"**Linked in `{SECURITY}` as ours, and not published:**",
            "",
            *(f"- {_link(ghsa)}" for ghsa in leading_nowhere),
            "",
            "A draft, one that was withdrawn, or an id written wrong.",
        ]
    ok = not lines
    if ok:
        lines.append(
            f"**`{SECURITY}` names every advisory this repository published.**"
        )
    lines += ["", f"Read on `{commit}`."]
    return {
        "ok": ok,
        "undecided": False,
        "title": f"{SCOPE}: {SECURITY} names them all"
        if ok
        else f"{SCOPE}: {SECURITY} and what is published differ",
        "body": "\n".join(lines) + "\n",
    }


def not_judged(commit: str, why: str) -> dict[str, Any]:
    """A run that read nothing it could judge, and says so."""
    return {
        "ok": False,
        "undecided": True,
        "title": f"{SCOPE}: not judged",
        "body": f"**Not judged:** {why}. Read on `{commit}`.\n",
    }


def decide(issues: Sequence[Mapping[str, Any]], done: Mapping[str, Any]) -> str:
    """What to do with the one issue, given the open ones and the report."""
    mine = next(
        (int(i["number"]) for i in issues if str(i["title"]).startswith(SCOPE)), None
    )
    if done["undecided"]:
        return "leave"
    if done["ok"]:
        return "nothing" if mine is None else f"close {mine}"
    return "create" if mine is None else f"edit {mine}"


def _report_command(args: argparse.Namespace) -> int:
    security = (Path(args.root) / SECURITY).read_text(encoding="utf-8")
    try:
        published = read_listing(Path(args.listed).read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        done = not_judged(
            args.commit, f"the listing could not be read ({type(exc).__name__}: {exc})"
        )
    else:
        done = report(published, security, commit=args.commit)
    Path(args.out).write_text(json.dumps(done, indent=2) + "\n", encoding="utf-8")
    print(done["title"])
    return 0


def _decide_command(args: argparse.Namespace) -> int:
    issues = json.loads(Path(args.issues).read_text(encoding="utf-8"))
    done = json.loads(Path(args.report).read_text(encoding="utf-8"))
    print(decide(issues, done))
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="published_advisories.py")
    commands = parser.add_subparsers(dest="command", required=True)
    made = commands.add_parser("report")
    made.add_argument("--listed", required=True)
    made.add_argument("--commit", required=True)
    made.add_argument("--root", default=".")
    made.add_argument("--out", required=True)
    decided = commands.add_parser("decide")
    decided.add_argument("--issues", required=True)
    decided.add_argument("--report", required=True)
    args = parser.parse_args(argv)
    return _report_command(args) if args.command == "report" else _decide_command(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
