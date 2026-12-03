"""Two steps of `story.sh` that a person does by hand on the page.

    python walk.py adopt suite.toml           # write what the proposal leaves
    python walk.py pick listing.txt first     # the four turns marked first
    python walk.py pick listing.txt order     # the order-42 turn

`adopt` writes the three lines the page's diff shows: where the suite runs,
the rubric and the judge. `pick` prints the `--good` and `--bad` options of
the page's imports, read from the listing `digline record import` prints.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

#: The proposal's line and the adopted one, in the page's diff.
ADOPTED = (
    (
        r"^# environment = WRITE:.*$",
        'environment = "dev"',
    ),
    (
        r'^(\s*)rubric = "WRITE:.*$',
        r'\1rubric = "Is the category right for the ticket?"',
    ),
    (
        r'^(\s*)judge = "provider/model".*$',
        r'\1judge = "bedrock/us.anthropic.claude-haiku-4-5-20251001-v1:0"',
    ),
)


def adopt(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    for pattern, replacement in ADOPTED:
        text, count = re.subn(pattern, replacement, text, count=1, flags=re.M)
        if count != 1:
            raise SystemExit(f"walk: no line matches {pattern!r} in {path}")
    path.write_text(text, encoding="utf-8")


#: An answer's line in the listing: its id first.
ANSWER = re.compile(r"^  (cap-[0-9a-f]+-[0-9a-f]+) · ")


def listed(text: str) -> list[tuple[str, str, str]]:
    """Each listed answer as (group line, id, input line), in order."""
    found: list[tuple[str, str, str]] = []
    group = ""
    lines = text.splitlines()
    for at, line in enumerate(lines):
        if line.startswith("group "):
            group = line
        answer = ANSWER.match(line)
        if answer is not None:
            found.append((group, answer.group(1), lines[at + 1]))
    return found


def pick(path: Path, which: str) -> str:
    """The first import marks the four turns, the shoes the one no; the
    second marks the turn on order 42."""
    marks: list[str] = []
    for group, case, asked in listed(path.read_text(encoding="utf-8")):
        if which == "order":
            if "order 42" in asked:
                marks.append(f"--good {case}")
        elif "an episode" in group and "order 42" not in asked:
            verdict = "--bad" if "money back for the shoes" in asked else "--good"
            marks.append(f"{verdict} {case}")
    return " ".join(marks)


def main() -> None:
    if sys.argv[1] == "adopt":
        adopt(Path(sys.argv[2]))
    else:
        print(pick(Path(sys.argv[2]), sys.argv[3]))


if __name__ == "__main__":
    main()
