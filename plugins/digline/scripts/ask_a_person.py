"""Read a PreToolUse payload and ask a person before a person's decision:
`digline promote`, `digline register`, `digline view --allow-promote`,
`digline view --allow-record`, `digline record import` with `--good` or
`--bad`, `digline record revise`, or `digline record on`.

Started by `ask-a-person`, which has already decided that the project is a
digline project. Standard library only: it runs in the project's `.venv`, but
must not import the digline installed there, whose version is not the
plugin's to choose.

What is matched is the *command*, never a string: the line is split where the
shell would split it, and each simple command is read from its first word. So
`grep -r "digline register " notes/` is a grep and `git commit -m 'register
…'` is a commit, whatever their arguments say.

**One subcommand is read past its first word, and the principle does not
move.** Bare `digline view` is a reading tool and is not asked about — a hook
that interrupts reading is a hook people learn to dismiss without reading, and
it spends that credibility where there is no decision behind it.
`digline view --allow-promote` is not a smaller thing than `digline promote`
but a larger one: the same decision, taken once and made ambient for every run
in the store for as long as the server is up. So the reach changes from *the
first word* to *the first word and, for one subcommand, its flags*, and what is
matched is still a word of the parsed simple command — `grep -r "digline view
--allow-promote" notes/` is still a grep. (ADR 0032 §3) `--allow-record` is
read the same way: it serves the page's writes of the recorder's switch and
of an imported case, the decisions `record on` and an import with `--good`
or `--bad` make, left standing for as long as the server is up (ADR 0061 §4).

**`record` is read past its first word too, for the same reason.** Bare
`digline record import` lists and writes nothing; with `--good` or `--bad` it
writes a person's yes or no, under their name, into the suite's cases (ADR
0059 §1). `digline record revise` writes a person's verdict after review,
under her name, beside the one she gave blind (ADR 0067 §2), by its action
alone. `digline record on` decides what of an application's calls is kept
(ADR 0058 §10). `off`, `status`, `compare` and the listing read, and are not
asked about. The action is found as a word of the parsed command, never as a
string, and an extra word that happens to be `on` asks once too often rather
than once too few.

**What is read, stated as the construction, because a list goes stale.** A
simple command is digline when its first word — after any `NAME=value`
assignments — is `digline` (by any path), or when `uvx`, `uv run` or `uv tool
run` runs it (after their own options, and recognised by these same rules, so
`uv run python -m digline.cli …` is digline), or when `python -m` names one of
`MODULES`. Nothing else is read.

So every other program placed in front of digline passes without asking: a
wrapper (`env`, `time`, `nohup`, `exec`, `sudo`, `command`, each measured
silent with this release), a command handed over as a string (`bash -c`, `sh
-c`, `xargs`, `eval`, `ssh`), a variable, or an alias. Those are examples of
the rule above, not a list of it. That is "a preference, not a wall" being
true: the wall is the reviewed diff under `.digline/<tenant>/`, and the
default `digline view` that does not promote (ADR 0032 §1, §8).
"""

from __future__ import annotations

import json
import re
import shlex
import sys
from collections.abc import Iterator
from typing import NamedTuple

REASONS = {
    "promote": (
        "digline promote makes a run the approved reference, committed under "
        ".digline/<tenant>/baselines/"
    ),
    "register": (
        "digline register records what a person decided about a comparison, "
        "committed under .digline/<tenant>/register/"
    ),
    "view --allow-promote": (
        "digline view --allow-promote serves a page that makes any run the "
        "approved reference, committed under .digline/<tenant>/baselines/ — "
        "the promote decision taken once and left standing for every run in "
        "the store, for as long as the server is up"
    ),
    "view --allow-record": (
        "digline view --allow-record serves the page's writes: the recorder "
        "switched on or off, and a recorded case imported with a person's yes "
        "or no — the decisions digline record on and an import with --good or "
        "--bad make, left standing for as long as the server is up"
    ),
    "view --allow-run": (
        "digline view --allow-run serves a page that launches a partial "
        "measurement of the suite, a few cases at the samples chosen, which "
        "calls the target and the judge and spends money up to the --max-cost "
        "it was started with, run after run, for as long as the server is up. "
        "The same page writes the numbers of suite.proposed.toml's checks"
    ),
    "record import": (
        "digline record import with --good or --bad writes a person's yes or no "
        "about a recorded answer, under the name given to --by, into the "
        "suite's cases"
    ),
    "record revise": (
        "digline record revise writes a person's verdict after she read the "
        "judge's disagreements, under the name given to --by, beside the one "
        "she gave blind in the suite's cases"
    ),
    "record on": (
        "digline record on switches the recorder on for a tenant, which decides "
        "what of an application's calls is kept under "
        ".digline/<tenant>/recordings/"
    ),
}


class Rule(NamedTuple):
    """When a subcommand is a decision: `action`, the word after it, where it
    has one; `flags`, any one of which makes it a decision, or none where the
    action alone does; and the `REASONS` key it is asked under."""

    action: str | None
    flags: tuple[str, ...]
    key: str


#: The subcommands decided by more than their name. `view` reads the store and
#: is not asked about; `--allow-promote` turns it into a surface that writes
#: the committed reference (ADR 0032 §3), and `--allow-record` into one that
#: writes the recorder's switch and the suite's cases (ADR 0061 §4), and
#: `--allow-run` into one that spends money, launching partial measurements
#: (ADR 0081 §1): the first gesture that spends which the hook watches,
#: for ADR 0032's reason, a second road to an act the command line asks
#: about. `record
#: import` lists until `--good`
#: or `--bad` names an answer, and `record revise` and `record on` are each a
#: decision by its action alone (ADR 0059 §1, ADR 0067 §2, ADR 0058 §10).
FLAGGED: dict[str, tuple[Rule, ...]] = {
    "view": (
        Rule(None, ("--allow-promote",), "view --allow-promote"),
        Rule(None, ("--allow-record",), "view --allow-record"),
        Rule(None, ("--allow-run",), "view --allow-run"),
    ),
    "record": (
        Rule("import", ("--good", "--bad"), "record import"),
        Rule("revise", (), "record revise"),
        Rule("on", (), "record on"),
    ),
}

# The shell's own operators, plus a newline: each ends one simple command.
OPERATORS = "();<>|&\n"
ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# The options of `uv run` and `uvx` that take their value as the next word.
# Without these, `uv run --project . digline promote` would read `.` as the
# command.
UV_VALUED = {
    "--project",
    "--directory",
    "--with",
    "--python",
    "-p",
    "--package",
    "--from",
}
# Every module `python -m` runs digline's command line through — and only
# those: `digline` itself has no `__main__` and refuses. Held to the package by
# `tests/test_claude_plugin.py`, which finds every module with a `__main__.py`
# or a `__main__` guard under `src/digline/` and requires this to be exactly
# that set; the hook may not import digline, so it cannot ask at run time.
MODULES = {"digline.cli", "digline.cli.__main__", "digline.cli.main"}


def simple_commands(line: str) -> Iterator[list[str]]:
    # `punctuation_chars` makes shlex hand back `&&`, `|`, `;` as words of
    # their own, which is what lets the line be cut where the shell cuts it.
    lexer = shlex.shlex(line, posix=True, punctuation_chars=OPERATORS)
    lexer.whitespace = " \t\r"  # the newline is an operator here, not a space
    lexer.whitespace_split = True
    words: list[str] = []
    for word in lexer:
        if word and all(c in OPERATORS for c in word):
            if words:
                yield words
            words = []
        else:
            words.append(word)
    if words:
        yield words


def after_digline(words: list[str]) -> list[str] | None:
    """The arguments digline would receive, or None if this is not digline."""
    while words and ASSIGNMENT.match(words[0]):
        words = words[1:]
    if not words:
        return None
    name = words[0].rsplit("/", 1)[-1]
    if name == "digline":
        return words[1:]
    # `uvx`, and its long form `uv tool run`, and `uv run`: each runs the
    # command that follows its own options. That command is recognised by this
    # same function rather than required to be the word `digline` — so `uv run
    # python -m digline.cli …` is digline too. A wrapper that demanded one
    # spelling of what it wraps was the defect in both directions. (ADR 0032
    # §4c, §8)
    if name == "uvx":
        rest = words[1:]
    elif name == "uv" and words[1:2] == ["run"]:
        rest = words[2:]
    elif name == "uv" and words[1:3] == ["tool", "run"]:
        rest = words[3:]
    else:
        rest = None
    if rest is not None:
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in UV_VALUED else rest[1:]
        return after_digline(rest) if rest else None
    if name.startswith("python") and words[1:2] == ["-m"] and words[2:3]:
        return words[3:] if words[2] in MODULES else None
    return None


def subcommand(arguments: list[str]) -> tuple[str, list[str]] | None:
    """The subcommand and what follows it, with digline's own flags stepped
    over first. The rest is returned rather than dropped because one
    subcommand is decided by a flag of its own."""
    while arguments and arguments[0].startswith("-"):
        arguments = arguments[2:] if arguments[0] == "--root" else arguments[1:]
    return (arguments[0], arguments[1:]) if arguments else None


def _given(flag: str, words: list[str]) -> bool:
    """`flag` as a whole word, or with its value after `=`, which argparse
    takes as the same option."""
    return any(word == flag or word.startswith(f"{flag}=") for word in words)


def key_for(arguments: list[str]) -> str | None:
    """The `REASONS` key this invocation deserves, or None.

    A subcommand in `FLAGGED` is watched only where one of its rules holds:
    its action is a word of the command, and one of its flags is present, as a
    whole word or with `=`. That is complete only because the CLI accepts no
    other spelling: `view` and `record` refuse abbreviated options, and
    `tests/test_claude_plugin.py` holds every flag in `FLAGGED` to that.

    **This used to say a prefix match "would only ever widen this past what the
    CLI does", and it was false for the life of 0.20.0.** argparse accepts every
    unambiguous *prefix* of an option, so `digline view --a` started the
    promoting server while this matched nothing and stayed silent (0.20.0
    delta-pass, F-1). The sentence reasoned about suffixes (`--allow-promote=`)
    and was never run against the CLI; it is kept here because a confident
    docstring is why nobody looked.
    """
    found = subcommand(arguments)
    if found is None:
        return None
    name, rest = found
    rules = FLAGGED.get(name)
    if rules is None:
        return name
    for rule in rules:
        if rule.action is not None and rule.action not in rest:
            continue
        if not rule.flags or any(_given(flag, rest) for flag in rule.flags):
            return rule.key
    return None


def watched(command: str) -> str | None:
    try:
        commands = list(simple_commands(command))
    except ValueError:  # unbalanced quotes: the shell would refuse it too
        return None
    for words in commands:
        arguments = after_digline(words)
        if arguments is not None and (name := key_for(arguments)) in REASONS:
            return name
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        command = payload["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 0
    if not isinstance(command, str) or (name := watched(command)) is None:
        return 0
    reason = (
        f"{REASONS[name]}. That decision is a person's: approve this only if "
        "you made it. (A preference, not a wall - the wall is the reviewed diff.)"
    )
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }
    print(json.dumps(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
