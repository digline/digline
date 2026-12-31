"""One version number, and every place that claims to know it.

`pyproject.toml` is the number the release bumps. Everything else either reads
it or is a record of a version that has already shipped, and the difference
between the two is the whole of this file.

The failure it exists for is small and had already happened: `__version__` in
`digline/__init__.py` said `0.4.0` while `pyproject.toml` said `0.5.0`. Nothing
noticed, because a hand-written copy of a number is only wrong on the days
nobody reads it. That one is now derived from the installed distribution and
cannot drift at all — a claim that *cannot* go stale beats a claim that is
merely gated — and the rest are held here.

The gate has two halves:

- **`LIVE`** names the places that must say the current version, and pins each
  one to `pyproject.toml`. A release that bumps the version and forgets one of
  them fails here.
- **the sweep** reads every version literal in the documented files and demands
  it be either the current version or a registered record. Bump the version and
  every unregistered claim in the repository lights up at once, which is the
  half that keeps this file honest as the repository grows: a new page carrying
  a version number cannot pass without someone deciding which kind it is.

`RECORDED` is therefore an allowance for numbers that are *not* the current
one — "shipped in 0.2.0", a worked example, a third-party pin, or a plan that
names the release it is waiting for. Registering the current version there is
refused, because that would be exactly the way to silence a claim that had gone
stale; and it is what makes a forward reference read itself back, since the day
its version ships the entry becomes illegal and somebody has to say whether the
sentence is now history or now wrong.

The example READMEs are swept too, since the 0.6.0 audit. They had been outside
it, which was backwards: an example is the page most likely to carry a version,
because it is the one telling a reader what to install, and the class with the
worst record for going stale unnoticed. What the sweep found there on its first
run was five third-party pins, now registered — which is the point, since a
number nobody classified is a number nobody is watching.

Three trees are out of the sweep and stay out. `CHANGELOG.md` is dated history
in every line, and `docs/adr/` is immutable once a decision is accepted:
pinning either to the current release would be asking a record to change.
`tests/` is out because a test fixture names versions for a living — the floor
table in `test_plugin_floors.py` is nothing else — and sweeping them would
register more noise than it caught.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

#: Three components, not four: `127.0.0.1` is an address and `0.28.1` is a
#: version, and the lookarounds are what tells them apart.
#:
#: The trailing lookahead is `(?!\.?\d)` and not `(?![\d.])`, which was a hole:
#: a version that **ends a sentence** was defeated by its own full stop, so
#: "shipped in 0.5.0." was invisible to the sweep while "shipped in 0.5.0 ." was
#: not. Three lines were hiding behind it, found while writing the release
#: notes for 0.7.1. The rule it has to keep is only that a fourth component
#: disqualifies — `.1` after `127.0.0` — and a dot followed by a non-digit is
#: punctuation, not a component.
VERSION = re.compile(r"(?<![\d.])\d+\.\d+\.\d+(?!\.?\d)")


def current() -> str:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        version = tomllib.load(handle)["project"]["version"]
    assert isinstance(version, str)
    return version


#: Every file the sweep reads. Anything not here is unguarded, so a new page
#: that names a version belongs in this list rather than outside it.
def swept() -> list[Path]:
    files = [
        path
        for path in ROOT.glob("*.md")
        # Written history in every line; and the local file is not committed.
        if path.name not in {"CHANGELOG.md", "CLAUDE.local.md"}
    ]
    files += [ROOT / "docker" / "README.md", ROOT / "docker" / "Dockerfile"]
    files += sorted(p for p in (ROOT / "src").rglob("*.py"))
    # `packages/` too, since 0.7.1. It had been outside, and the gap was not
    # theoretical: `digline_mcp` hand-wrote the version it advertises to every
    # MCP client, and nothing here could see it — the same shape as the
    # `__version__` drift at the top of this file, in the one tree the sweep
    # did not read. Both are derived now, so this catches the next one instead
    # of the last one. READMEs included: a package README tells a reader what
    # to install, which is the class with the worst record for going stale.
    # `src` and not the whole tree, for the same reason the root `tests/` is
    # out: a test names versions for a living, and `test_perimeter.py` saying
    # "until 0.1.1 nothing enforced this" is a sentence about history, not a
    # claim that could go stale.
    files += sorted(p for p in (ROOT / "packages").glob("*/src/**/*.py"))
    files += sorted((ROOT / "packages").glob("*/README.md"))
    files += sorted(p for p in (ROOT / "docs").rglob("*.md") if "adr" not in p.parts)
    files += sorted((ROOT / ".claude").rglob("*.md"))
    files += sorted((ROOT / "plugins").rglob("*.md"))
    # The example READMEs. They were outside the sweep until the 0.6.0 audit,
    # which is backwards: an example is the page most likely to name a version,
    # because it is the one telling a reader what to install, and the class with
    # the worst record for going stale unnoticed.
    files += sorted((ROOT / "examples").glob("*/README.md"))
    return [path for path in files if path.is_file()]


#: file → literal → why it is a record and not a claim about this release.
#: A literal equal to the current version must never appear here; the test
#: below refuses it.
RECORDED: dict[str, dict[str, str]] = {
    "packages/digline-bedrock/src/digline_bedrock/client.py": {
        "1.44.19": (
            "botocore's version, not digline's: the one in the lock when what "
            "the client does with credentials and the region was measured "
            "(#1176)"
        ),
        "1.44.23": (
            "botocore's version, not digline's: the one in the lock when the "
            "region was measured opening the credentials file, and read "
            "without it (#1176)"
        ),
    },
    "docs/record-java.md": {
        "5.4.0": (
            "openai-java's version, not digline's: the one `recorders/java/pom.xml` "
            "named when the tests moved to openai-java 5 (#1203)"
        ),
        "4.119.0": (
            "openai-java's version, not digline's: the last 4.x the Java "
            "recorder's tests ran, told as history (#1203)"
        ),
        "4.12.0": (
            "OkHttp's version, not digline's: what openai-java 4.119.0 declares, "
            "read from its POM for #1203"
        ),
        "4.12.1": (
            "OkHttp's version, not digline's: what openai-java 5.4.0 declares, "
            "read from its POM for #1203"
        ),
        "1.2.0": (
            "in the proxy's section, what 1.2.0 does with a company proxy, "
            "measured on 2026-11-12, told as history; its *Arrives with "
            "digline 1.3.* mark went at the cut"
        ),
        "1.1.1": (
            "'installed digline 1.1.1 and digline-openai 0.7.0': what the "
            "install line put in place when it was run again, on 2026-11-10, "
            "told as history"
        ),
        "0.7.0": (
            "'installed digline 1.1.1 and digline-openai 0.7.0': what the "
            "install line put in place when it was run again, on 2026-11-10, "
            "told as history"
        ),
    },
    "docs/walkthroughs/an-agent.md": {
        "2.4.0": (
            "'anthropic 2.4.0': the Python SDK for Anthropic the story was run "
            "with, on 2026-11-09, not a digline version; written by hand, and no "
            "test holds it"
        ),
    },
    "src/digline/core/projection.py": {
        "0.25.0": (
            "'(Delta-pass over 0.25.0, F-n)': the pass over the 0.25.0 release that "
            "found what this file now does, told as history. Moving the number would "
            "say a later pass found it"
        ),
    },
    "src/digline/core/resolution.py": {
        "0.25.0": (
            "'(Delta-pass over 0.25.0, F-n)': the pass over the 0.25.0 release that "
            "found what this file now does, told as history. Moving the number would "
            "say a later pass found it"
        ),
    },
    # Moved from `cli/main.py` with the call it explains, when `digline run`'s
    # composition went to the host (ADR 0081 §6).
    "src/digline/host/launch.py": {
        "0.19.0": (
            "'how 0.19.0 came to build the whole feature and never connect it' — "
            "the release whose pinned control shipped unwired, told as the reason "
            "this call exists. History, not the current version"
        ),
    },
    "src/digline/cli/main.py": {
        "0.20.0": "'(0.20.0 delta-pass, F-1)' — the pass that found an "
        "abbreviated --allow-promote evading the hook, named as why view refuses "
        "abbreviations. History",
    },
    "src/digline/store/protocol.py": {
        "0.7.2": (
            "'the 0.7.2 rule' — the release that added `_inside`, named as the "
            "thing `PathRefusedError` gives a type to. History, not the current "
            "version"
        ),
    },
    "src/digline/run/driver.py": {
        "0.19.0": (
            "'0.19.0 shipped that way through every unit test' — the release that "
            "shipped the unwired pin set and the pass that caught it, told as the "
            "reason the check sits here. History, not the current version"
        ),
        "0.22.0": (
            "'(Delta-pass over 0.22.0, D-1)' — the pass that found an assertion "
            "could forge the driver's markers, named as why `unmarked` is called "
            "here. The pass dates the lesson; moving the number would claim a "
            "later pass audited its own output"
        ),
    },
    "src/digline/core/naming.py": {
        "0.22.0": (
            "'(Delta-pass over 0.22.0, D-1)' — the pass that found `misnamed` "
            "could be written by the assertion it distrusts, named as why "
            "`DRIVER_MARKERS` exists. History, not the current version"
        ),
    },
    "AGENTS.md": {
        "1.6.0": "'Before 1.6.0, that case counted as judged' — the release "
        "that gave a judged case one definition, told as when it changed. "
        "History",
        "0.21.0": "'a permission until 0.21.0' — the release that withdrew the "
        "agent's grant to run `migrate`, told as when it stopped. History",
        "0.4.0": "'the one case in 0.4.0' — the state of a shipped release",
    },
    "CLAUDE.md": {
        "0.32.1": (
            "'True in the CLI since 0.32.1': the release that shipped #609's "
            "command-line half of ADR 0043 §8, told as history. Moving the number "
            "would say a later release shipped it"
        ),
    },
    "docs/migrate.md": {
        "0.21.0": "'a person's decision from 0.21.0 on' — the release that "
        "made `migrate` one, because its step can change what a run says. "
        "History: moving it would date the change to a later release",
    },
    "docs/log.md": {
        "0.16.0": (
            "a worked transcript of the spread's 'Written by digline ...' line, "
            "which reports the releases that wrote the counted runs. Two "
            "different shipped numbers are the whole point of the line — one "
            "would not show that a range can span releases — and neither is a "
            "claim about what digline is at now. Moving them with each release "
            "would make the example say a store holds only current runs, which "
            "is the opposite of what it exists to show"
        ),
        "0.17.0": "the second number of that same transcript line",
        "0.27.0": (
            "the last release in which a projected reference ended `digline log` "
            "in a traceback and a range was printed over a flip nobody excluded "
            "(#402): history, told as 'through 0.27.0'"
        ),
    },
    "packages/digline-mcp/src/digline_mcp/server.py": {
        "1.10.0": "NEEDS_CORE, the core that first takes the two arguments "
        "`explain` passes: a floor, not a claim of the current release",
        "1.9.0": "the comment on NEEDS_CORE, which names the core that first "
        "takes `run_json(run=)`, what NEEDS_CORE read until 2026-12-17: "
        "history, not a claim of the current release",
        "1.7.0": "the comment on NEEDS_CORE, which names the core that first "
        "exports `count_refusal`, NEEDS_CORE from digline-mcp 0.12.0: history, "
        "not a claim of the current release",
        "1.5.0": "NEEDS_CORE, the oldest core the server reads, and the "
        "comments that name the delta-pass over 1.5.0 as what found F1 and F4: "
        "a floor and history, not a claim of the current release",
        "1.3.0": "the comment on NEEDS_CORE, which names the core that first "
        "carried `where`'s `idle_checks`, the name the alarm read until "
        "2026-12-03: history, not a claim of the current release",
        "1.4.0": "the comment on NEEDS_CORE: the release after which the "
        "core first carries `slow_import_notes`, the name the alarm reads "
        "(ADR 0071): history, not a claim of the current release",
    },
    "packages/digline-mcp/src/digline_mcp/errors.py": {
        "0.18.0": (
            "when the rules that moved began arriving inside a refusal's text, "
            "and which release's delta-pass found that they reached a client "
            "raw. Both are dates in a story about why this module sanitises. "
            "Moving them would say the escape arrived later than it did and "
            "that a pass audited its own output"
        ),
    },
    "src/digline/core/reconcile.py": {
        "0.17.0": (
            "the second delta-pass over 0.17.0 — which release's pass found "
            "what this file now does, told as history. There were two passes "
            "over that release and the word 'second' is load-bearing: the "
            "first, a day earlier, is the one that called the thinking split "
            "proven. Moving the number would claim a later pass audited its "
            "own output"
        ),
        "0.22.0": (
            "the delta-pass over 0.22.0 (D-1), which reopened the second 0.17.0 "
            "pass's ruling that a forged gap was harmless — which release's pass "
            "found what this file now does, told as history"
        ),
    },
    "src/digline/core/types.py": {
        "0.17.0": (
            "the second delta-pass over 0.17.0 — which release's pass found "
            "what this file now does, told as history. There were two passes "
            "over that release and the word 'second' is load-bearing: the "
            "first, a day earlier, is the one that called the thinking split "
            "proven. Moving the number would claim a later pass audited its "
            "own output"
        ),
    },
    "src/digline/host/layout.py": {
        "1.5.0": "'(The delta-pass over 1.5.0, F3)': the pass that found the "
        "repair, told as history",
    },
    "src/digline/wire/promotion.py": {
        "1.5.0": "'(The delta-pass over 1.5.0, F2)': the pass that found the "
        "repair, told as history",
    },
    "src/digline/host/measure.py": {
        "0.11.0": "'the delta-pass over 0.11.0 found it missing' — which "
        "release's delta-pass earned the refusal, told as history. The refusal "
        "is the code below it; the number dates the lesson and does not claim "
        "what digline is at now",
    },
    ".claude/skills/operating-digline/SKILL.md": {
        "0.21.0": "'a permission until 0.21.0', AGENTS.md's sentence in the "
        "skill: when the grant to run `migrate` was withdrawn. History",
        "0.4.0": "'the one case in 0.4.0', the same sentence as AGENTS.md's — "
        "the state of a shipped release. The skill holds AGENTS.md's rules, not "
        "its bytes: test_agents.py gates the rule list and the probe line, and "
        "this sentence is prose around them that nothing holds to AGENTS.md's",
    },
    "plugins/digline/skills/operating-digline/SKILL.md": {
        "0.21.0": "the plugin's byte-for-byte copy of the skill's "
        "'a permission until 0.21.0'. History",
        "0.4.0": "the plugin's copy of the skill above, byte for byte, gated by "
        "test_claude_plugin.py — the one link of the two that holds bytes",
    },
    "src/digline/run/suite.py": {
        "0.16.0": "'silent until 0.16.0' — when a wrapper that wraps no "
        "assertion began being named instead of taken for answered. History: "
        "it dates the change, not the current version",
    },
    "src/digline/wire/run.py": {
        "1.0.2": (
            "the delta-pass over 1.0.2, whose finding F-1 this file now "
            "answers, told as history. Moving the number would say a later "
            "pass found it"
        ),
        "0.19.0": (
            "the 0.19.0 delta-pass, which found what this file now does, told as "
            "history. Moving the number would claim a later pass audited its own "
            "output"
        ),
        "0.16.0": "'The instrument's own flags cross, since 0.16.0' — the "
        "release the MCP projection stopped being silent about a replay, a "
        "canary, a calibration case and a judged check",
    },
    "src/digline/core/text.py": {
        "0.10.1": (
            "'0.10.1 closed DEL and C1' — the release that covered the first "
            "class of control character, named as the boundary the "
            "never-language widening reaches past. History, not the current "
            "version"
        ),
        "0.15.0": "told as history: "
        "the delta-pass over 0.15.0 is the pass these fixes came out of, and "
        "the number says which pass it was. Moving it would claim the pass "
        "audited its own output",
    },
    "src/digline/wire/contract.py": {
        "1.0.3": (
            "'was born after 1.0.3' — the release before the record status "
            "document existed, in that document's record: history"
        ),
        "1.0.0": (
            "'1.0.0, which writes 5, is the first to carry it' — the release "
            "that first carried `unpriced`, in that key's record: history"
        ),
        "0.35.0": (
            "'added under 4 after 0.35.0, the release that wrote 4' — the one "
            "release that wrote `output_version` 4, named in version 5's "
            "record: history"
        ),
        "0.34.0": (
            "the one release that wrote `output_version` 3, named in version "
            "4's record as the release three of the folded keys shipped in: "
            "history"
        ),
        "0.33.0": (
            "the release whose numbers and `within_noise` changed meaning under "
            "`output_version: 2` without a bump (ADR 0050, #669), named in "
            "version 3's record and in the rule it extended: history"
        ),
        "0.17.0": (
            "the second delta-pass over 0.17.0 — which release's pass found "
            "what this file now does, told as history. There were two passes "
            "over that release and the word 'second' is load-bearing: the "
            "first, a day earlier, is the one that called the thinking split "
            "proven. Moving the number would claim a later pass audited its "
            "own output"
        ),
        "0.15.2": "the delta-pass over 0.15.2 — the pass that took the "
        "incomparable flip out of `counts`, told as history beside the entry "
        "above it. Moving the number would claim a later pass audited it",
        "0.15.1": "the delta-pass over 0.15.1 — which release's pass found "
        "the reading this file now prints, told as history. The pass dates "
        "the lesson; moving the number would claim a later pass audited it",
        "0.15.0": "told as history: "
        "the delta-pass over 0.15.0 is the pass these fixes came out of, and "
        "the number says which pass it was. Moving it would claim the pass "
        "audited its own output",
    },
    "src/digline/wire/text.py": {
        "0.15.0": "told as history: "
        "the delta-pass over 0.15.0 is the pass these fixes came out of, and "
        "the number says which pass it was. Moving it would claim the pass "
        "audited its own output",
    },
    "src/digline/report/explain.py": {
        "0.17.0": (
            "the second delta-pass over 0.17.0 — which release's pass found "
            "what this file now does, told as history. There were two passes "
            "over that release and the word 'second' is load-bearing: the "
            "first, a day earlier, is the one that called the thinking split "
            "proven. Moving the number would claim a later pass audited its "
            "own output"
        ),
        "0.15.1": "the delta-pass over 0.15.1 — which release's pass found "
        "the reading this file now prints, told as history. The pass dates "
        "the lesson; moving the number would claim a later pass audited it",
    },
    "src/digline/report/text.py": {
        "1.0.2": (
            "the delta-pass over 1.0.2, whose finding F-2 this file now "
            "answers, told as history. Moving the number would say a later "
            "pass found it"
        ),
        "0.17.0": (
            "the second delta-pass over 0.17.0 — which release's pass found "
            "what this file now does, told as history. There were two passes "
            "over that release and the word 'second' is load-bearing: the "
            "first, a day earlier, is the one that called the thinking split "
            "proven. Moving the number would claim a later pass audited its "
            "own output"
        ),
        "0.15.1": "the delta-pass over 0.15.1 — which release's pass found "
        "the reading this file now prints, told as history. The pass dates "
        "the lesson; moving the number would claim a later pass audited it",
    },
    "src/digline/wire/explain.py": {
        "0.15.1": "the delta-pass over 0.15.1 — which release's pass found "
        "the reading this file now prints, told as history. The pass dates "
        "the lesson; moving the number would claim a later pass audited it",
    },
    "docs/record-node.md": {
        "7.82.1": (
            "'measured with openai 7.82.1': the version of Node's openai SDK the "
            "CI job through-the-proxy runs, not a digline version, held equal to "
            "recorders/node/package.json by tests/test_record_node_page.py"
        ),
        "1.25.0": (
            "'@anthropic-ai/sdk 1.25.0': the version of Node's Anthropic SDK the "
            "CI job through-the-proxy runs, not a digline version, held equal to "
            "recorders/node/package.json by tests/test_record_node_page.py"
        ),
        "3.1197.0": (
            "'@aws-sdk/client-bedrock-runtime 3.1197.0': the version of Node's "
            "Bedrock client the CI job recorder-node runs, not a digline version, "
            "held equal to recorders/node/package.json by "
            "tests/test_record_node_page.py"
        ),
    },
    "docs/walkthroughs/java-quarkus-bedrock.md": {
        "1.2.0": (
            "the digline the walkthrough was run with on 2026-11-12, and the "
            "tag its recorder's files were taken from: what was run, told as "
            "history"
        ),
        "0.8.1": (
            "'digline-bedrock 0.8.1': what the install line put in place when it was "
            "run on 2026-11-12, told as history in the sentence that dates it"
        ),
        "0.9.1": (
            "'digline-anthropic 0.9.1': what the install line put in place when it "
            "was run on 2026-11-12, told as history in the sentence that dates it"
        ),
        "2.59.10": (
            "'the SDK 2.59.10': the AWS SDK for Java v2 the story was run with, on "
            "2026-12-09, not a digline version; written by hand, and no test "
            "holds it equal to recorders/java/pom.xml or to the pom of "
            "recorders/java/walkthrough/app"
        ),
        "4.0.1": (
            "'Quarkus 4.0.1': the Quarkus the story's application was built on, "
            "in the dated sentence and in the startup line Quarkus printed, on "
            "2026-12-09, not a digline version; written by hand, and no test "
            "holds it equal to the pom of recorders/java/walkthrough/app"
        ),
        "1.0.0": (
            "'triage 1.0.0-SNAPSHOT': the version of the story's own Quarkus "
            "application, in the startup line Quarkus printed, not a digline "
            "version"
        ),
    },
    "docs/walkthroughs/python-three-prompts.md": {
        "2.17.0": (
            "'anthropic 2.17.0': the Python SDK for Anthropic the story was run "
            "with, on 2026-12-07, not a digline version; written by hand, and no "
            "test holds it"
        ),
    },
    "docs/walkthroughs/node.md": {
        "22.24.0": (
            "'Node 22.24.0': the Node the story was run on, on 2026-12-21, not a "
            "digline version"
        ),
        "7.82.1": (
            "'openai 7.82.1': the version of Node's openai SDK the story was run "
            "with, not a digline version, held equal to "
            "recorders/node/package.json by tests/test_story_node.py"
        ),
        "1.25.0": (
            "'@anthropic-ai/sdk 1.25.0': the version of Node's Anthropic SDK the "
            "story was run with, not a digline version, held equal to "
            "recorders/node/package.json by tests/test_story_node.py"
        ),
        "3.1197.0": (
            "'@aws-sdk/client-bedrock-runtime 3.1197.0': the version of Node's "
            "Bedrock client the story was run with, not a digline version, held "
            "equal to recorders/node/package.json by tests/test_story_node.py"
        ),
    },
    "docs/walkthroughs/from-the-ide-over-mcp.md": {
        "1.2.0": (
            "the digline the walkthrough installed when it was run, told as "
            "history; its *Arrives with digline 1.3.* mark went at the cut"
        ),
        "0.9.1": (
            "'digline-mcp 0.9.1', 'digline-anthropic 0.9.1': what the install line "
            "put in place when it was run on 2026-11-12, told as history in the "
            "sentence that dates it"
        ),
        "2.3.0": "the mcp SDK the story's client was run with, not a digline one",
        "2.4.0": "the anthropic SDK the story was run with, not a digline one",
    },
    "RELEASING.md": {
        "1.11.0": (
            "the release before 1.12.0, told as history: its paragraph in the "
            "Status block, the delta-pass step's quotation, and the step on a "
            "proposal's numbers in the `--allow-run` walkthrough"
        ),
        "1.10.1": (
            "the release before 1.11.0, told as history: its paragraph in the "
            "Status block and the delta-pass step's quotation"
        ),
        "1.10.0": (
            "the release before 1.10.1, told as history: its paragraph in the "
            "Status block and the delta-pass step's quotation"
        ),
        "1.9.0": (
            "the release before 1.10.0, told as history: its paragraph in the "
            "Status block, the owed row's account of the core that refuses the "
            "two arguments `explain` passes, the delta-pass step's quotation, "
            "and the PyPI approval that outlasted the image's wait"
        ),
        "7.8.4": (
            "not a digline version: the ugrep the delta-pass check was read "
            "with on 2026-12-15"
        ),
        "1.8.0": (
            "the release before 1.9.0, told as history: its paragraph in the "
            "Status block, the owed row's account of the core that refuses "
            "`run_json(run=)`, the delta-pass step's quotation and its two "
            "measurements, the pass reported in a conversation, and the "
            "follow-up closed with a body"
        ),
        "1.7.1": (
            "the release before 1.8.0, told as history: its paragraph in the "
            "Status block, the walkthrough's note on why it was not owed for "
            "it, the cut that entered pytest-digline's comment lines, the "
            "release that pinned the fixed glibc and since which After the "
            "tag reads the scan's counts"
        ),
        "1.7.0": (
            "the release before 1.7.1, told as history: its paragraph in the "
            "Status block, the walkthrough of `--allow-run` added for its tag "
            "and run before it, and the label the promote form's button had "
            "until it, and the scan its tag dispatched, whose counts After the "
            "tag now asks for"
        ),
        "1.6.1": (
            "the release before 1.7.0, told as history: its paragraph in the "
            "Status block"
        ),
        "1.6.0": (
            "the release before 1.6.1, told as history: its paragraph in the "
            "Status block"
        ),
        "1.5.3": (
            "the release before 1.6.0, told as history: its paragraph in the "
            "Status block, and v1.6.0's paragraph comparing with it"
        ),
        "1.5.2": (
            "the release before 1.5.3, told as history: its paragraph in the "
            "Status block, and v1.5.3's paragraph comparing with it"
        ),
        "2.7.1": (
            "not a digline version: the slsa-verifier release that verified "
            "v1.5.2's, v1.5.3's and v1.6.0's provenance, in their paragraphs "
            "of the Status block: history"
        ),
        "1.20.0": (
            "not a digline version: digline-action's tag v1.20.0, cut for "
            "digline 1.6.1, in v1.6.1's paragraph of the Status block: history"
        ),
        "1.19.0": (
            "not a digline version: digline-action's tag v1.19.0, cut for "
            "digline 1.6.0, in v1.6.0's paragraph of the Status block: history"
        ),
        "1.18.0": (
            "not a digline version: digline-action's tag v1.18.0, cut for "
            "digline 1.5.3, in v1.5.3's paragraph of the Status block: history"
        ),
        "1.17.0": (
            "not a digline version: digline-action's tag v1.17.0, cut for "
            "digline 1.5.2, in v1.5.2's paragraph of the Status block: history"
        ),
        "1.5.1": (
            "the release before 1.5.2, told as history: its paragraph in the "
            "Status block, and the two lines that date the provenance job from "
            "the first workspace release after it"
        ),
        "0.11.1": (
            "digline-mcp's patch, tagged digline-mcp-v0.11.1 after digline "
            "1.5.1: its paragraph in the Status block and v1.5.1's, told as "
            "history"
        ),
        "1.16.0": (
            "not a digline version: digline-action's tag v1.16.0, cut for "
            "digline 1.5.1, in v1.5.1's paragraph of the Status block: history"
        ),
        "3.5.9": (
            "not a digline version: '3.5.9-1~deb13u1', the openssl the 1.5.1 "
            "image carries, in v1.5.1's paragraph of the Status block, read "
            "for Trivy's alerts: history"
        ),
        "3.5.10": (
            "not a digline version: '3.5.10-1~deb13u1', the openssl Trivy's "
            "alerts name as fixed, in v1.5.1's paragraph of the Status block: "
            "history"
        ),
        "1.5.0": (
            "the release before 1.5.1, told as history: its paragraph in the "
            "Status block, the floors raised after it in Owed at the cut, the "
            "correction of step 5's loop that names its reports, and the rows "
            "of Owed to the next version that name the delta-pass over it"
        ),
        "1.4.0": (
            "the release before 1.5.0, told as history: its paragraph in the "
            "Status block, with the tags, the index, the image, the examples "
            "and the action it moved, the walkthrough's step 13 from its tag "
            "on, and the rows of the owed tables that name what changed since "
            "it"
        ),
        "1.3.0": (
            "the release before 1.4.0, told as history: its paragraph in the "
            "Status block, with the tags, the index, the image, the examples "
            "and the action it moved, and the rows of *Owed to the next "
            "version* that name what changed since it"
        ),
        "1.2.0": (
            "the release before 1.3.0, told as history: its paragraph in the "
            "Status block, with the tags, the index, the image, the examples "
            "and the action it moved, and the named tags after it"
        ),
        "1.13.0": (
            "not a digline version: digline-action's tag v1.13.0, the one v1 "
            "moved to for digline 1.3.0, in v1.3.0's paragraph of the Status "
            "block: history"
        ),
        "1.14.0": (
            "not a digline version: digline-action's tag v1.14.0, cut for "
            "digline 1.4.0, in v1.4.0's paragraph of the Status block: history"
        ),
        "1.15.0": (
            "not a digline version: digline-action's tag v1.15.0, cut for "
            "digline 1.5.0, in v1.5.0's paragraph of the Status block: history"
        ),
        "1.5.7": (
            "not a digline version: '1.5.7+dfsg-1', the libzstd1 the 1.5.0 "
            "image carries, in v1.5.0's paragraph of the Status block, read "
            "for Trivy's alert 246: history"
        ),
        "1.1.1": (
            "the release before 1.2.0, told as history: its paragraph in the "
            "Status block and the named tags of its plugins, the floors and "
            "the rows of *Owed to the next version* written at its cut, and "
            "the section on a tag whose publish stops before PyPI, where it "
            "took 1.1.0's number"
        ),
        "0.9.1": (
            "digline-anthropic's release that left an MCP server's token out "
            "of the setup, named in digline-openai's row of *Owed to the next "
            "version* as the change that package owes too: history; and "
            "digline-mcp's newest on PyPI when its release row was written "
            "(P-1683), dated by that row"
        ),
        "0.10.0": (
            "not the core: digline-mcp's next number, decided 2026-11-14 "
            "(P-1683), in its release row, its row of floors owed at the cut "
            "and the Status block's line on what 1.3.0's cut carries"
        ),
        "1.1.0": (
            "the tag that never reached PyPI, told as history: the cut of 1.1.0 "
            "that rewrote the rows of *Owed to the next version* (P-1613 ter, "
            "P-1614), its release pull request (#970), the floors moved from it "
            "to 1.1.1, and its paragraph in the Status block, where publish run "
            "42639021156 stopped it before the gate"
        ),
        "1.0.3": (
            "the release before 1.1.1, told as history: its paragraph in the "
            "Status block, with the capture, the index, the image, the locks and "
            "the reports it moved, and the follow-up that read it"
        ),
        "1.0.2": (
            "the release before 1.0.3, told as history: its paragraph in the "
            "Status block, with the capture, the index, the image and the "
            "locks it moved, and what its follow-up read"
        ),
        "1.0.1": (
            "the release before 1.0.2, told as history: what its bump caught "
            "and corrected in step 2, its paragraph in the Status block, the "
            "return type that moved in it, the directory of its delta-pass's "
            "probes, and the report on it that numbered the holes"
        ),
        "1.0.0": (
            "the release the promise starts at, and the first whose plugins "
            "cap at `<2`: *Choosing the version*, step 5 and the plugins' caps "
            "say what holds 'from 1.0.0', and its paragraph in the Status block "
            "and the note on its delta-pass sentence record that release: "
            "history"
        ),
        "0.35.0": (
            "the release before 1.0.0, told as history: its release chain in "
            "the Status block, the cap `<0.36` it set, and the call that "
            "raises against it in the floor owed at the cut. And the floor of "
            "every example, `>=0.35.0`, which is not a claim about now but the "
            "oldest release that reads the baselines' schema 22 (step 5)"
        ),
        "0.6.3": (
            "not a digline version: digline-mcp's, the release PyPI served when "
            "v0.35.0 was cut, which its own cap excludes from that core, in "
            "v0.35.0's paragraph of the Status block: history"
        ),
        "0.13.6": (
            "not a digline version: the uv that relocked the examples for "
            "v0.35.0 and writes `revision = 5`, in v0.35.0's paragraph of the "
            "Status block: history"
        ),
        "0.13.7": (
            "not a digline version: the uv `[tool.uv] required-version` pins "
            "since 2026-11-09, which relocked the examples for "
            "digline-anthropic 0.9.0, in that tag's paragraph of the Status "
            "block: history"
        ),
        "3.10.3": (
            "not a digline version: the last nltk release inside "
            "GHSA-8mgp-746c-j5xp's range, which both locks held until #691"
        ),
        "3.10.4": (
            "not a digline version: the nltk release both locks moved to on "
            "2026-10-26 (#691), outside the advisory's range"
        ),
        "0.34.0": (
            "the release whose index-race status is recorded (the multi-arch "
            "race, the tag's commit, the wheel and sdist, the waits, the "
            "verified signature, the image read from the registry and the "
            "seven locks); the delta-pass over 0.34.0 that corrected the "
            "contract diff and found the dataclass properties; the core the "
            "owed digline-mcp floor's imports raise against, and the core whose "
            "tools answer with the keys `output_version` 4 renamed: history"
        ),
        "0.33.0": (
            "the release whose `within_noise` changed meaning under "
            "`output_version: 2` (#669); the core the owed floors' calls raise "
            "against, in the table of floors owed at the cut; the release whose "
            "home recapture moved the start page's count; the wheel whose "
            "publish time is recorded beside 0.32.1's; and the tag `79b38cc` "
            "the image job and the home check were measured on: history"
        ),
        "0.32.1": (
            "the release whose index-race status is recorded (the gate, the "
            "counts, the index waits, the check in a clean environment, the "
            "smoke build's wait, the image read from the registry, the "
            "delta-pass and the seven locks), beside digline-mcp 0.6.1's: "
            "history"
        ),
        "0.32.0": (
            "the release whose index-race status is recorded (the gate approved "
            "seven seconds in, the counts, the smoke build's wait, the tags on "
            "one digest and the image read from the registry afterwards), the "
            "three deviations noted while cutting it, the release that shipped "
            "without running the served plugins, and its delta-pass: history"
        ),
        "0.31.0": (
            "the release whose index-race status is recorded (the smoke build's "
            "181-second wait, the reviewer gate, the counts, the signatures, the "
            "installed versions, the tags on one digest, the capture and the "
            "seven locks), the floor pytest-digline 0.2.4 and digline-mcp 0.5.0 "
            "were owed to in their own entries and declared on PyPI, which the "
            "note on the plugins PyPI serves quotes: history"
        ),
        "0.9.0": (
            "the digline image `digline/digline-action@v1` still defaulted to "
            "on 2026-10-08, two bumps of its `main` later, in post-tag step 7: "
            "history"
        ),
        "0.30.0": (
            "the release whose index-race status is recorded (the gate approved "
            "before the site was green, the tag message, the counts, the index "
            "waits, the installed versions, the tags on one digest and the "
            "seven locks), and the release against which digline-mcp's and "
            "pytest-digline's import of `suite_notes` raises `ImportError` in "
            "the table of floors owed: history"
        ),
        "0.4.6": (
            "digline-mcp's version and the tag it was published by, in the "
            "index-race status of the two named tags after 0.30.0: history"
        ),
        "0.2.3": (
            "pytest-digline's version and the tag it was published by, in the "
            "index-race status of the two named tags after 0.30.0: history"
        ),
        "0.2.4": (
            "pytest-digline's version and the tag it was published by, in the "
            "index-race status of the named tag after 0.31.0: history"
        ),
        "0.4.5": (
            "digline-mcp's previous version, which PyPI's project endpoint "
            "still named as latest right after 0.4.6 was uploaded, in the "
            "index-race status: history"
        ),
        "0.29.0": (
            "the release whose index-race status is recorded (a TestPyPI job "
            "cancelled and re-run, the tag message, the counts, the installed "
            "versions, the tags on one digest and the seven locks), and the "
            "release whose floors digline-mcp and pytest-digline once owed: "
            "history"
        ),
        "0.2.2": (
            "pytest-digline's version in v0.29.0's tag message and in the "
            "files that tag published, in its index-race status: history"
        ),
        "0.4.4": (
            "digline-mcp's version and the tag it was published by, named in "
            "v0.29.0's index-race status as the one whose `src/` had moved: "
            "history"
        ),
        "0.28.0": (
            "the release whose index-race status is recorded (the first tag "
            "with the counts in the job summary, the tag message, the installed "
            "versions, the tags on one digest and the seven locks): history"
        ),
        "0.27.0": (
            "the release whose index-race status is recorded (the pair agreeing "
            "for every pin in both builds, the tag message, the installed "
            "versions, the tags pushed onto one digest and the seven locks), and "
            "the core whose `src/` had moved since its tag when "
            "digline-anthropic-v0.6.1 was cut: history, told as such since "
            "0.28.0 became the tree's version"
        ),
        "0.6.1": (
            "digline-bedrock's version, in the installed-packages line v0.27.0's "
            "Status paragraph quotes from both image builds: evidence of what "
            "the image held, told as history"
        ),
        "0.26.0": (
            "the release whose index-race status is recorded (the pair agreeing "
            "for every pin, the tag message checked before the tag, the installed "
            "versions and the seven locks), the release the approval order was "
            "ruled at, and the core version digline-bedrock-v0.6.0's run skipped "
            "as already on the index: history"
        ),
        "9.9.9": (
            "not a digline version: the version no package has, asked of PyPI's "
            "version endpoint as the control that must answer 404 beside the "
            "release that must answer 200"
        ),
        "0.25.3": (
            "the release whose index-race status is recorded: the capture's first "
            "divergence, the tag message checked before the tag, the installed "
            "versions and the seven locks; and the release whose public field "
            "missed by the diff of the `__all__`s is why the delta-pass reads "
            "dataclass fields. Facts about a release that shipped"
        ),
        "0.25.2": (
            "the release whose cut raised the open question on the version "
            "criterion, and whose index-race status is recorded: the first read "
            "of the signatures' wait answered, the pair agreeing for every pin, "
            "the installed versions and the seven locks. Facts about a release "
            "that shipped"
        ),
        "0.25.1": (
            "the release before the one whose cut raised the version question, "
            "the tag it was diffed against, and the release the index-race "
            "status, the 2026-10-01 delta-pass rules and their first pass are "
            "recorded for. Every one is a fact about a release that shipped"
        ),
        "0.2.1": (
            "pytest-digline's version that 1653ce6's type-only change rode, "
            "told as the moment the carried list emptied. It names a plugin "
            "release, not the core's"
        ),
        "0.25.0": (
            "the release whose index-race status is recorded: the pair agreeing for "
            "every pin, the smoke build's in-build wait waiting 15 seconds for the new"
            " serial, the signatures' wait not needed at 58.6 seconds, the installed "
            "versions, and classifier's lock needing a second pass. Every one is a "
            "fact about a release that shipped"
        ),
        "0.24.1": (
            "the release whose walkthrough read the promotion and its refusals "
            "off the page, because the store had no commit for `git diff` to "
            "read, and its index-race status (the pair agreeing "
            "again, the signatures' wait not needed, both builds' installed "
            "versions, the locks on the first pass). Every one is a fact about "
            "a release that shipped"
        ),
        "0.24.0": (
            "the release whose signatures' wait ran for the first time and "
            "never had to wait, its index-race status (the smoke's deadline "
            "passed during the approval, the pair, the locks), and the release "
            "at which the reviewer gate was ruled a person's click. Every one "
            "is a fact about a release that shipped"
        ),
        "0.23.0": (
            "the release whose signatures job took the JSON page's 404 behind "
            "`/simple/` for an absence, which is why the wait in "
            "`release_bundles.py` exists, and its index-race status (the waits, "
            "the in-build install, the signature verified from outside the run, "
            "the locks). Every one is a fact about a release that shipped"
        ),
        "0.22.0": (
            "the release whose bump (#204) is quoted as the image job the "
            "substitution kept green, the minor on the way to which step 5 was "
            "found unwritten and the early bump was ruled out, and its "
            "index-race status (the waits, the in-build install, the signature "
            "verified from outside the run). Every one is a fact about a release "
            "that shipped"
        ),
        "0.21.2": (
            "the release commit whose image job skipped, the release on the way "
            "to which the on-main job was confirmed, its index-race status (the "
            "waits and the in-build install), the nine reports re-rendered "
            "against it and the rebase that paid for step 5, and the checks run "
            "on it rather than recalled. Every one is a fact about a release "
            "that shipped"
        ),
        "0.21.1": (
            "the release whose walkthrough step 6 is dated by it (the address "
            "works once since 0.21.1) and whose Status paragraph quotes the "
            "capture's lines, the served and installed digline==0.21.1, and the "
            "lock that stayed at 0.21.0 while five took 0.21.1. Every one is a "
            "fact about a release that shipped"
        ),
        "0.21.0": (
            "the release whose records, measurements and follow-up are told here "
            "as history: ADR 0030's partial Shipped line as the worked case, "
            "digline-mcp 0.4.1 cut on the way to v0.21.0, the Status block's "
            "capture reading, the signatures re-run that erased the approval "
            "record, and the walkthrough's control for 0.21.0's K-1. It stopped "
            "being the tree's version when 0.21.1 moved it"
        ),
        "0.4.1": (
            "digline-mcp's version, not a digline one: the release cut on the way "
            "to v0.21.0 because its playbook text had moved under 0.4.0, quoted "
            "as the worked instance of the check that would have caught it"
        ),
        "0.20.1": (
            "the release v0.20.1 itself, quoted as evidence: the in-build index "
            "divergence it met, the `served digline==0.20.1` line and the "
            "`Collecting`/`Successfully installed` pair beside it, and the "
            "capture that was kept ready for exactly that release. It stopped "
            "being what digline is at now when schema 17 moved the tree to "
            "0.21.0, and every line is a fact about a release that shipped"
        ),
        "0.19.1": (
            "the release whose tag was measured: the index-race waits, the two "
            "architectures' builds, the three image tags resolving to one "
            "digest, and the hold after the go-ahead. Every one is an "
            "observation of what v0.19.1 did, so moving them would claim a "
            "later tag produced numbers nobody read. History, not the current "
            "version"
        ),
        "1.32.3": (
            "not a digline version: the hatchling that built "
            "`digline_anthropic-0.5.3` as PyPI serves it, read from the wheel's "
            "`Generator:` line on 2026-09-24 as the evidence that a rebuild at the "
            "same version is not the same bytes. A measurement, not a pin"
        ),
        "1.32.4": (
            "not a digline version: the hatchling that rebuilt the same wheel at "
            "`v0.19.1` on 2026-09-24, the other half of that evidence"
        ),
        "0.19.0": (
            "the release v0.19.0 itself, quoted as evidence: the "
            "`Collecting`/`Successfully installed` pair from the arm64 leg, the "
            "`served digline==0.19.0 (after 0s)` line that showed the race was "
            "absorbed rather than met, and the three stops of its own ritual, "
            "including the `## 0.19.0 — unreleased` heading on the commit nearly "
            "tagged. It stopped being what digline is at now when 0.19.1 was cut, "
            "and every line is a fact about a release that shipped"
        ),
        "0.18.0": (
            "the release v0.18.0 itself, quoted as evidence: the runner-level "
            "`waiting digline==0.18.0` lines from the index race and the nine "
            "dispatches they took, the `Collecting`/`Successfully installed` "
            "pair from each architecture's image build, and the three tags "
            "resolving to one digest. It stopped being what digline is at now "
            "on 2026-09-23, and every line is a fact about a release that "
            "shipped — a release whose evidence moved would be a release "
            "nobody looked at"
            "; and, since 2026-09-25, one of the four published versions "
            "measured in the examples' own venvs, quoted beside the rule "
            "never to run the browser walkthrough from inside an example — "
            "evidence, not a claim"
        ),
        "0.17.1": (
            "the release v0.17.1 itself, quoted throughout as evidence and "
            "history in every instance: the lock bump cut with #61 open, the "
            "241s runner-level wait with the eight `waiting digline==0.17.1` "
            "lines and the `served … (after 241s)` that closed it, the index "
            "that did not list it while `/simple/` already did, the "
            "`Collecting`/`Successfully installed` pair from the image build, "
            "the three image tags, and the dispatch count that stopped being "
            "`nine` by that version. It stopped being what digline is at now "
            "on 2026-09-22, and every one of those lines is a fact about a "
            "release that shipped — a release whose evidence moved would be a "
            "release nobody looked at"
        ),
        "0.17.0": (
            "the release v0.17.0 itself, quoted throughout as evidence: the "
            "pin that was still unreleased the day after, the tag that "
            "published two plugins and left their headings undated, the "
            "annotation used as the control that must fail, the served-index "
            "table with its timestamps, and the three image tags. History in "
            "every instance, and a release whose evidence moved would be a "
            "release nobody looked at"
        ),
        "0.1.6": "pytest-digline's version, named in v0.15.3's tag "
        "message — the worked example of the annotation naming every "
        "package its run published. A fact about a shipped release",
        "0.1.4": "digline-mcp's version, and the worked example in *Before "
        "the tag: the site* of a check that was honestly green and honestly "
        "too early — it ran, passed, and the changelog entry that broke the "
        "strict build was written after it. History: the release has shipped "
        "and the incident is what the paragraph is about, so the number is "
        "the evidence rather than a claim about what digline is at now",
        "0.4.3": "digline-mcp's version, which rode v0.26.0's tag: named in "
        "the tag message and counted in the Status block's v0.26.0 paragraph. "
        "It names a plugin release, not the core's",
        "0.5.4": "digline-anthropic's version, installed by v0.26.0's image "
        "builds and moved into three example locks by #383, told in the "
        "Status block's v0.26.0 paragraph. It names a plugin release",
        "0.5.3": "digline-anthropic's version, quoted in the Status block's "
        "v0.17.0 paragraph. It is the package the wait and pip disagreed "
        "about on attempt 1, so the number is the evidence: a paragraph that "
        "said 'a plugin' would not let the next reader check it",
        "0.5.2": "digline-openai's version, and the last digline-anthropic "
        "the index served while it disagreed with the wait — both quoted in "
        "the same paragraph, for the same reason",
        "0.5.1": "digline-bedrock's version, in the installed-packages line "
        "quoted from the build that proved the pair",
        "0.16.0": "the Status block's own paragraph, written from that tag's "
        "logs: the 571s wait behind the reviewer gate, the served/install pair "
        "per architecture, the CACHED layer that proved nothing. History, and "
        "a release whose evidence moved would be a release nobody looked at",
        "0.15.3": "the release this tree was at when ADR 0025 opened schema 14 "
        "and moved the version to 0.16.0: the site-queue paragraph, the "
        "delta-pass reading and the served-index evidence all date themselves "
        "to it. History, and moving the numbers would claim a release that has "
        "not happened said them",
        "0.15.2": "'until 0.15.2 this section did not exist' — the release "
        "in which the version-bump ritual was written down, told as history",
        "0.15.1": "seven sentences about the release that proved the "
        "same-question index fix on the release path — the stale lock its tag "
        "points at, the 1471s wait behind the reviewer gate, and the amd64 "
        "build that served and installed it in one RUN. Timings and all, like "
        "the 0.7.1 entries below. History",
        "0.15.0": "told as history: "
        "the delta-pass over 0.15.0 is the pass these fixes came out of, and "
        "the number says which pass it was. Moving it would claim the pass "
        "audited its own output",
        "25.0.1": "pip's version, not digline's: the pip in the image's base "
        "whose request headers the index wait copies (The index race, v0.15.0)",
        "26.2.1": "pip's version again, and deliberately a different one: the "
        "pip the divergence capture's 33 lines were *predicted* with, before "
        "the first build counted the same 33 on the image's own 25.0.1 (The "
        "diagnostic, built). The number says the prediction and the check were "
        "not made with one pip, which is the whole of why the check counted",
        "0.14.1": "three sentences told as history once 0.15.0 is the tree's "
        "version: 'Nothing is queued as of 0.14.1' — the site-batch state read "
        "on that release — and the two releases, v0.14.0 and v0.14.1, whose "
        "image wait passed on the runner while the build still could not "
        "resolve the pin. The numbers date the evidence",
        "0.12.0": "'the delta-pass over 0.12.0' — which release the worked "
        "example of a drafted advisory came from, told as history. The number "
        "dates the pass; without it the example cannot say when it happened. "
        "Also, in 'Choosing the version', the worked example of a minor: the "
        "release that moved SCHEMA_VERSION 10 -> 11 and required migrate",
        "0.1.0": "a worked example of the tag format, with invented numbers",
        "0.6.0": "'v0.6.0 was the tag that exercised it' — the release that "
        "first ran the new-package section, said as history rather than plan",
        "0.1.1": "the same worked example",
        "0.1.3": "the same worked example",
        "0.2.0": "'v0.2.0 was tagged after a check that ran ruff' — what happened",
        "0.3.0": "'skipping it is what v0.3.0 cost' — the same",
        "0.4.0": "'a v0.4.0 rebuild sent an hour after the release' — the same"
        "; and, since 2026-09-25, one of the four published versions "
        "measured in the examples' own venvs, quoted beside the rule "
        "never to run the browser walkthrough from inside an example — "
        "evidence, not a claim",
        "0.5.0": "'it has failed open once, on v0.5.0' — the release the "
        "reviewer gate did not hold on, which is why the approvals endpoint is "
        "worth reading rather than the run's green",
        "0.7.0": "'six of eight legs installed 0.7.0 and passed' — the run that "
        "showed why the index check needs exact pins",
        "0.8.1": "'It shipped as 0.8.1 the same day' — the release the "
        "delta-pass rule was earned on, told as what happened. The rule is the "
        "standing one; this number is the morning it came from",
        "0.7.1": "the release that added the pypi-side index check and taught "
        "this file the two expected reds — five sentences about what happened "
        "on that release morning, timings and all. History, and the reason the "
        "'After the tag' section exists",
        "0.7.2": "'Step 3 no longer exists, since 0.7.2' — the release that "
        "replaced the hand-kept publish roster with one derived from dist/. "
        "What the runbook no longer asks anyone to do, dated"
        "; and, since 2026-09-25, one of the four published versions "
        "measured in the examples' own venvs, quoted beside the rule "
        "never to run the browser walkthrough from inside an example — "
        "evidence, not a claim",
        "0.13.0": "the release the index race was measured on, told as history: "
        "its docker-publish was refused `digline==0.13.0` ~30s after the pypi "
        "job had verified that same pin from another runner. The numbers are "
        "the evidence the wait-and-verify was chosen from, and the example "
        "failure messages quote them",
        "0.11.0": "'0.11.0's classifier lock regen' — one of the five incidents "
        "in the index-race record, named so the class can be counted rather "
        "than argued about. History",
        "0.8.0": "three sentences about the release that earned the delta-pass "
        "section — the one whose new surface leaked a resolved model id, whose "
        "finish_raw and ToolsCalled came back clean, and whose follow-on run "
        "lost a propagation race on two legs. History, timings and all, like "
        "the 0.7.1 entries above",
        "0.12.1": "'0.12.1's is the worked example' — the release whose drafted "
        "advisory shows the session posting a GHSA draft, told as history beside "
        "the 0.12.0 entry that dates the pass it came from. Also one of the "
        "three patch examples in 'Choosing the version': it added `escape` to "
        "digline.report and removed nothing"
        "; and, since 2026-09-25, one of the four published versions "
        "measured in the examples' own venvs, quoted beside the rule "
        "never to run the browser walkthrough from inside an example — "
        "evidence, not a claim",
        "0.10.1": "a patch example in 'Choosing the version': the release that "
        "added `visible` to digline.report and removed nothing. History",
        "0.10.2": (
            "not a digline version: digline-anthropic's version, published on "
            "its own tag after v1.4.0, in that tag's paragraph of the Status "
            "block: history"
        ),
        "0.13.2": "'the two-step form this file carried until 0.13.2' — the "
        "release on which the site check was found passing having built "
        "nothing, and replaced by make preview. History",
        "0.13.3": "a patch example in 'Choosing the version': the release that "
        "added `CheckKind` to digline.core and removed nothing. History since "
        "the 0.14.0 bump",
        "0.14.0": "two incidents in 'The index race': the image build whose "
        "in-build `pip` lost the race with the runner-side wait already green, "
        "which is what added the in-build consumers. History, dated like the "
        "section's other incidents",
        "0.19.2": "the index-race status for v0.19.2 — what its runner and in-build "
        "waits printed, the three image tags resolving to one digest, and the "
        "lock that moved from v0.19.1 to v0.19.2. Measurements of that tag, and "
        "moving them would claim a later tag produced numbers nobody read",
        "0.20.0": "the index-race status for v0.20.0 — its runner and in-build "
        "waits, the three image tags on one digest, and the six locks read back "
        "on the first try. Measurements of that tag, like 0.19.2's beside them",
        "0.6.2": (
            "digline-mcp's version shipped on v0.33.0's tag without a tag of its "
            "own, named among the releases that went out without the check of "
            "the core against the served plugins: history; and pytest-digline's "
            "version on its own tag after v1.4.0, in that tag's paragraph of the "
            "Status block: history"
        ),
        "0.3.1": (
            "pytest-digline's version shipped on v0.33.0's tag without a tag of "
            "its own, named beside digline-mcp 0.6.2 for the same reason: history"
        ),
    },
    "docs/explain.md": {
        "1.7.0": "'before 1.7.0, where a `0` said *none*' — the release that "
        "stopped writing a per-case tolerance of 0, told as history",
        "0.15.0": "told as history: "
        "the delta-pass over 0.15.0 is the pass these fixes came out of, and "
        "the number says which pass it was. Moving it would claim the pass "
        "audited its own output",
        "0.14.0": "'a reference written before 0.14.0' — the release the "
        "`judged` key first reached a document, which is what decides whether "
        "a shape line has a reference to set beside. History",
    },
    # `src/digline/wire/run.py` held "Found in the 0.14.0 delta-pass" while the
    # gap that pass found was open. ADR 0011 §5's 2026-09-19 amendment closed it,
    # the docstring now states the ruling instead of the history, and the
    # allowance goes with the sentence it allowed — which is this gate working:
    # a registered literal that disappears is a file whose story moved.
    "README.md": {
        "0.5.0": "'since 0.5.0 the suite may be written as data' — when the "
        "declarative format landed. The Status line above it is the live claim "
        "and is pinned in LIVE",
        "1.0.0": "'From 1.0.0 a minor release does not break a public Python "
        "signature' — the release the promise starts at, told as history. The "
        "Status line's own number is the live claim and is pinned in LIVE",
    },
    "ROADMAP.md": {
        "0.1.0": "digline-mcp's own debut version, not a digline one — the "
        "line says the two shipped on the same tag",
        "0.2.0": "'shipped in 0.2.0' — when a decision landed",
        "0.3.0": "'extended in 0.3.0' — the same",
        "0.5.0": "'shipped in 0.5.0', 'real from 0.5.0', and the image's tag "
        "row — what landed in that release",
        "0.6.0": "'what 0.6.0 shipped: digline.wire and OUTPUT_VERSION', and "
        "'an MCP server shipped in 0.6.0' — two lines about what landed then",
        "0.7.0": "'0.7.0 closed the last gap underneath it' — which release "
        "made Track B's exit gate hold, and 'Shipped in 0.7.0' on the item "
        "below it. Both name the release the work landed in; 0.7.1 is a "
        "security patch and closed neither",
        "0.8.0": "three lines about what 0.8.0 landed — the plugin contract "
        "widening on Track A, the observed identity on Track B, and the offline "
        "half of Track D's trajectory item. 0.8.1 is a security patch and "
        "landed none of them",
        "0.9.0": "'shipped in 0.9.0, and its own 0.1.0' — the release "
        "pytest-digline arrived in, history from the moment 0.10.0 shipped",
        "0.1.3": "digline-mcp's own version, not a digline one — the release "
        "that moved its surface from six tools to eight",
        "0.11.0": "'shipped in 0.11.0' — the release the resumed run landed in",
        "0.12.0": "'since 0.12.0' — the release ToolCalledWith and the recorded "
        "trajectory landed in, on Track D's trajectory item",
        "0.13.0": "'shipped in 0.13.0' — the release log and the register landed in",
    },
    "docs/rejudge.md": {
        "1.7.0": "'From 1.7.0, `--run latest` is the newest run that measured "
        "the suite' and a note 'from 1.7.0' — the release each changed in, "
        "told as history",
        "1.7.1": "'in 1.7.0 and 1.7.1 the re-judge judged them' — the two "
        "releases that accepted a partial measurement, told as history",
        "0.10.0": "'Until 0.10.0 the only way to find out was to pay the "
        "target' — the release `rejudge` arrived in, said as history on its own "
        "page",
    },
    "docs/diff.md": {
        "1.7.0": "'A partial measurement is read, from 1.7.0' — the release "
        "that first read one, told as history",
    },
    "docs/metrics.md": {
        "1.7.0": '\'From 1.7.0, `timing="decision"` reads a timing the target '
        "reports' — the release that first read it, told as history",
    },
    "docs/mcp.md": {
        "1.7.0": "'A partial measurement, from 1.7.0' — the release the "
        "`cases` and `samples` arguments first measured one, told as history",
        "1.2.0": (
            "'installed digline-mcp 0.9.1 beside digline 1.2.0': what the "
            "install line put in place when it was run, told as history"
        ),
        "0.13.7": (
            "'with uv 0.13.7': the uv the lines were run with on 2026-11-12, not a "
            "digline version"
        ),
        "2.1.322": (
            "'Claude Code 2.1.322': the Claude Code the lines were run with on "
            "2026-11-12, not a digline version"
        ),
        "0.9.1": (
            "'digline-mcp 0.9.1', 'digline-anthropic 0.9.1': what the install line "
            "put in place when it was run on 2026-11-12, told as history in the "
            "sentence that dates it"
        ),
        "0.8.1": (
            "'digline-bedrock 0.8.1': what the install line put in place when it was "
            "run on 2026-11-12, told as history in the sentence that dates it"
        ),
        "0.16.0": "'Since 0.16.0 the run document marks…' — the release the "
        "instrument's own flags began crossing, told as history on the page "
        "that also records, dated, what it used to promise instead",
    },
    "docs/guide.md": {
        "1.7.0": "'Since 1.7.0', 'written by 1.7.0 or later' and 'before "
        "1.7.0' — the release that first compared an aggregate on the cases "
        "both runs judged, and the runs it reads that way: history",
        "1.6.0": "'Before 1.6.0, `compare` counted them in its first "
        "sentence': the release that first named the checks that improved, "
        "told as history",
        "1.5.0": "'Before 1.5.0, how it went was not said at all': the "
        "release that first said it, told as history",
        "0.15.3": "'has since `0.15.3` closed GHSA-8c38-f965-cgww' — the release "
        "that closed the fifth advisory, told as history in chapter 6 where a "
        "hand-computed median meets the same denominator",
    },
    "docs/api.md": {
        "1.11.0": "'From 1.11.0' twice — the release `not_applicable` arrived "
        "in, and the one from which a comparison holds what stopped applying, "
        "told as history",
        "1.7.0": "'From 1.7.0' three times and 'Noted 2026-12-09, from 1.7.0' "
        "twice — a partial measurement, two deltas compared on the cases both "
        "runs judged, and the notes saying what 1.7.0 built: the release each "
        "changed in, told as history",
        "1.6.0": "'Before 1.6.0' four times — the judge's instruction, the "
        "reason of a check failed in every sample, the definition of a judged "
        "case, and a delta over a moved count: the release each changed in, "
        "told as history",
        "0.34.0": "'Measured on digline 0.34.0', 'including 0.34.0' and the keys "
        "added under version 3 that 'shipped under it in 0.34.0' — the release "
        "a measurement was made on, the last release before a repair, and the "
        "one release that wrote version 3: history",
        "1.0.0": "'the `anthropic` SDK has not since 1.0.0' — not a digline "
        "version: the SDK release whose `Messages.create` first has no "
        "`temperature`. It left this table while digline was 1.0.0 itself, and "
        "is registered again at 1.0.1",
        "0.33.0": "'In 0.33.0, under `output_version: 2`' — the release whose "
        "numbers and `within_noise` changed meaning without a bump (#669), "
        "told as history in the record of version 3",
        "0.28.0": "'one way, `key_of`, since 0.28.0' — the release the store "
        "began answering a run's key one way (ADR 0040), told as history",
        "0.16.0": "'Since 0.16.0 the run does carry it' — the release the "
        "judge's own spending began reaching a document, told as history in "
        "the judging-cost paragraph",
        "0.14.0": "'since 0.14.0 digline reads it in three more places' — the "
        "release KIND stopped being unread, in the Custom assertions section. "
        "History: it dates a change of behaviour, not the current version",
        "0.6.0": "'These moved in 0.6.0.' — the release that promoted "
        "`load_suite` and its neighbours out of `digline.cli` into "
        "`digline.host`, said as history. Hidden from the sweep until the "
        "trailing-period hole in VERSION was closed",
    },
    "CONTRIBUTING.md": {
        "0.33.0": (
            "the release that changed three numbers and `within_noise` under "
            "`output_version: 2` while nothing went red (#669): the case the "
            "question about meaning exists for, told as history"
        ),
    },
    "SECURITY.md": {
        "1.11.0": (
            "'It ran on 1.11.0 before its tag' and 'over 1.11.0, fixed in "
            "1.11.0' — the release whose delta-pass found the writes that "
            "followed a link, and that corrected them: history"
        ),
        "0.21.0": (
            "'the delta-pass over 0.21.0' — the release whose pass found the "
            "launch key left usable in the browser's history: history"
        ),
        "0.21.1": (
            "'fixed in 0.21.1' — the release that spent the launch key on its "
            "first hand-over: history"
        ),
        "1.1.0": (
            "'some of them present since 1.1.0' — the release from which the "
            "writes the delta-pass over 1.11.0 found had followed a link: a "
            "record of how far back they go, not a claim about the current one"
        ),
        "1.10.1": (
            "'It ran on 1.10.1 before its tag' — the patch whose delta-pass "
            "read what had been added since 1.10.0, told as history"
        ),
        "1.10.0": (
            "'It ran on 1.10.0 before its tag' — the release whose delta-pass "
            "found nothing that crosses the perimeter, told as history"
        ),
        "1.9.0": (
            "'It ran on 1.9.0 before its tag' — the release whose delta-pass "
            "found three errors and nothing that crosses the perimeter, told "
            "as history"
        ),
        "1.8.0": (
            "'And it ran on 1.8.0 before its tag' — the release whose "
            "delta-pass ran on 2026-12-14, told as history"
        ),
        "1.6.0": (
            "'It ran on 1.6.0 after its tag' — the release whose delta-pass ran "
            "on 2026-12-07 and found nothing that crosses the perimeter, told "
            "as history"
        ),
        "1.5.3": (
            "'what the core changed since 1.5.3' — the release the 1.6.0 "
            "delta-pass diffed against, told as history"
        ),
        "0.11.0": (
            "the digline-bedrock release that builds its client on first use, "
            "which the delta-pass over 1.8.0 found: a record of which release "
            "corrected it"
        ),
        "0.11.1": (
            "the digline-mcp release that fixed GHSA-333p-3wrq-vcc9: a record "
            "of which release fixed it"
        ),
        "1.5.0": (
            "the release whose delta-pass found GHSA-333p-3wrq-vcc9, fixed in "
            "digline-mcp 0.11.1: a record of which pass found it, not a claim "
            "about the current release"
        ),
        "1.2.0": (
            "the release that fixed the three advisories the delta-pass over "
            "1.1.1 found: a record of which release fixed them, not a claim "
            "about the current one"
        ),
        "0.9.1": (
            "digline-anthropic's release that fixes its half of "
            "GHSA-v7r8-xg2j-wjx4: a record of which release fixed it, not a "
            "claim about the current one"
        ),
        "1.1.1": (
            "'and on 1.1.1, after its tag' — the release whose delta-pass ran "
            "on 2026-11-10 and found the three advisories 1.2.0 fixes, told as "
            "history"
        ),
        "1.0.0": (
            "'on every minor release since, and on 1.0.0' — the release whose "
            "delta-pass ran on 2026-10-29, told as history. A patch does not "
            "move the sentence"
        ),
        "3.10.3": (
            "not a digline version: the last nltk release inside "
            "GHSA-8mgp-746c-j5xp's range, which both locks held until #691"
        ),
        "3.10.4": (
            "not a digline version: the nltk release both locks moved to on "
            "2026-10-26 (#691), outside the advisory's range"
        ),
        "0.29.0": (
            "the core release digline-mcp 0.4.5 requires, named in "
            "GHSA-x6w8-q92m-23h3's declared defect as half of what fixes it: "
            "a record of which release fixed it, not a claim about the current "
            "one"
        ),
        "0.4.4": (
            "digline-mcp's last release with GHSA-x6w8-q92m-23h3, the end of the "
            "range in *Defects in a released package, declared*, and the one "
            "that still passes the message against digline 0.29.0: history"
        ),
        "0.4.5": (
            "digline-mcp's release that fixes GHSA-x6w8-q92m-23h3, named in its "
            "declared defect as what takes it out: a record of which release "
            "fixed it, not a claim about the current one"
        ),
        "0.28.0": (
            "the release the delta-pass that found GHSA-x6w8-q92m-23h3 ran over, "
            "and the one that widened its class: history, in *Defects in a "
            "released package, declared*"
        ),
        "0.6.0": (
            "digline-bedrock's release that shipped an AWS account into verdict "
            "reasons, and the release the delta-pass that found it was run over: "
            "history, declared in *Defects in a released package*. Also digline "
            "0.6.0, the floor of digline-mcp 0.1.0 and so the first release "
            "GHSA-x6w8-q92m-23h3 covers (#445): the start of a range, not a "
            "claim about the current release"
        ),
        "0.1.0": (
            "digline-mcp's first release, from which a refusal type a suite "
            "raises reaches the agent (GHSA-x6w8-q92m-23h3, #445): the start of "
            "the measured range, history"
        ),
        "0.23.0": (
            "the last release measured on which an ImportError with a row in it "
            "does not cross, and the end of the unmeasured gap in "
            "GHSA-x6w8-q92m-23h3 (#445): history"
        ),
        "0.24.0": (
            "the first release on which an ImportError with a row in it crosses "
            "to the MCP agent, the one that carries 27bc37e (#445): history"
        ),
        "0.6.1": (
            "digline-bedrock's release that scrubs it: the fix the declaration "
            "names, a record of which release repairs it rather than a claim "
            "about the current one"
        ),
        "0.19.0": (
            "the 0.19.0 delta-pass, named as the pass that found the bidirectional-"
            "control gap: which pass found it, told as history, and not a claim "
            "about the current release"
        ),
        "0.10.1": "'0.10.1 closed DEL and the C1 block' — which release covered "
        "which class of control character, in the entry recording that "
        "bidirectional controls were never in that scope. It dates the "
        "boundary of a shipped fix, and moving it would claim a later release "
        "drew a line it did not draw",
        "0.15.0": (
            "'Since 0.15.0 digline-mcp renders through digline.wire' — the "
            "release that gave that surface its second reader, named as the "
            "thing the old severity argument did not follow. History, not the "
            "current version"
        ),
        "0.5.0": "'From 0.5.0 the declarative suite format refuses an api_key "
        "key by name' — when the refusal landed",
        "2.2.0": "not a digline version: the mcp release the stdio session was "
        "measured on, in the declaration of the PyJWT advisories on 2026-09-30. "
        "A measurement, not a pin",
        "0.7.2": "'was fixed in 0.7.2' — the symlink escape, named so the "
        "scope paragraph says which side of the line it fell on and when. A "
        "fact about a shipped release, not a claim about this one",
        "0.12.0": "the release whose new surface the delta-pass read when it "
        "found the fourth advisory — a fact about a shipped release",
        "0.12.1": "the release that fixed the fourth advisory. Same sentence, "
        "other end of it",
        "0.15.1": "where the denominator article — the fifth advisory — was "
        "first named as an incomparability. A fact about a shipped release",
        "0.15.3": "the release that closed the fifth advisory. Same sentence, "
        "other end of it",
        "0.7.1": "the release the first three published advisories were cut against, "
        "and the one whose four fixes the adversarial pass went back over. The "
        "advisory policy has to name a version or it is describing nothing",
        "0.8.0": "the release whose new surface the delta-pass read, in the "
        "worked example of why that rule exists",
        "0.8.1": "what went out before the announcements because that pass "
        "found something. Same sentence, other end of it",
        "0.19.2": "'the standing-code pass of 2026-09-23, fixed in 0.19.2' — "
        "the release that closed the three advisories that pass found. A fact "
        "about a shipped release, not a claim about this one",
    },
    "examples/prompt-first/README.md": {
        "0.34.0": "'with digline 0.34.0, the release this example installed that "
        "day' — the release a dated measurement of the judge's line was made "
        "on, named with what it printed: history",
        "0.6.1": "not a digline version: the digline-anthropic that first read "
        "the geography and errored a case over one with no rate; history",
        "0.7.0": "not a digline version: the last digline-anthropic that could "
        'not price `"not_available"`; history',
        "0.8.0": "not a digline version: the digline-anthropic that prices "
        '`"not_available"` at the standard rate. A floor for the sentence, '
        "so it cannot go stale; the example's cap decides what a reader installs",
    },
    "examples/external-app/README.md": {
        "0.1.2": "'Needs digline 0.1.2 (HttpTarget)' — the release the feature "
        "arrived in. A floor, so it cannot go stale; the cap in the example's "
        "pyproject.toml is what decides what a reader installs",
    },
    "examples/langchain/README.md": {
        "1.3.18": "the langchain version the example was run against, not a "
        "digline one. Held to the floor in the example's own pyproject.toml, "
        "langchain>=1.3.18, by tests/test_examples.py, which is where a "
        "third-party version belongs; the lock is read by neither",
        "1.6.1": "the langchain-core version the example was run against, "
        "beside langchain's, not a digline one. Written by hand: no test "
        "holds it, since tests/test_examples.py reads the langchain floor "
        "alone. Registered again at 1.7.0, as the note that stood here while "
        "digline was 1.6.1 asked",
    },
    "examples/langgraph/README.md": {
        "1.2.11": "the langgraph version the example was run against, not a "
        "digline one. Pinned to the example's own pyproject.toml by "
        "tests/test_examples.py, which is where a third-party version belongs — "
        "and named three times on purpose: once as what it was tested against, "
        "once because what a raising tool does was measured on *that* version "
        "and not assumed, and once in the floor the weekly run watches",
        # "1.4.0", langchain beside it, left this table at the bump of
        # digline to 1.4.0 (ADR 0067): a record may not name the current
        # version, and the sweep accepts it as that. It is still langchain's.
        "1.4.0": "'langchain 1.4.0': the langchain the example was tested "
        "against, not a digline version",
    },
    "examples/llamaindex/README.md": {
        "0.14.24": "the llama-index-core version the example was run against, "
        "not a digline one. Pinned to the example's own pyproject.toml by "
        "tests/test_examples.py, which is where a third-party version belongs",
    },
    "examples/langchain4j/README.md": {
        "1.11.0": "'under a `digline>=1.11.0,<2` pin' — the example's floor, the "
        "oldest digline that reads the baseline beside it: schema 27's first. It "
        "moves with the baseline's schema and not with a release",
        "0.21.0": "the release `expect_config` arrived in, named where the "
        "README says the line is now owed. A fact about one release",
        "0.3.0": "'Needs digline 0.3.0 (config_path on HttpTarget)' — the same "
        "kind of floor",
        "0.19.1": "the release that shipped tools_path, tool_calls_path and "
        "usage_path, named in the section admitting no example exercised any "
        "of them until this one did. History, and the sentence needs the "
        "number: 'they shipped and nobody had run them' is a claim about one "
        "release, so it cannot go stale",
    },
    "docker/README.md": {
        "0.4.0": "a deliberate example of building an image for a release "
        "that exists — it named 0.3.1 until that turned out never to have "
        "shipped, which is the same class of claim this file gates",
        "0.28.1": "an httpx pin in an example Dockerfile, not a digline version",
        "2.2.3": "a pandas pin in the same example",
    },
    "docker/Dockerfile": {
        "0.9.0": "digline-openai's version, pinned to its own pyproject by "
        "tests/test_docker.py",
        "0.11.1": "digline-anthropic's version, pinned to its own pyproject by "
        "tests/test_docker.py",
        "0.12.0": "digline-bedrock's version, pinned to its own pyproject by "
        "tests/test_docker.py",
        "25.0.1": "the pip the python:3.12-slim base bundled on a dated day, "
        "not a digline version",
        "26.2.2": "the pip the image upgrades to, held to an exact version by "
        "tests/test_docker.py and kept by image-scan.yml, not a digline version",
        "1.7.0": "the release whose published image the setuid and setgid "
        "programs were read in, on 2026-12-11: history",
    },
    "src/digline/store/migrate.py": {
        "0.5.0": "'digline-anthropic 0.5.0 or earlier' — the plugin releases "
        'that recorded a call nobody named as a tool named "None", which is '
        "the residue the 12 -> 13 step names and leaves alone. History",
    },
    "src/digline/report/pages.py": {
        "0.4.0": "'0.4.0 rendering compare_page' — the state of a shipped release",
    },
    # Two comments ADR 0009 asked for: each names the release in which the
    # boundary bug it describes was written, which is the whole point of the
    # sentence. Neither is a claim about what digline is at now.
    "src/digline/core/aggregate.py": {
        "0.6.0": "'the rounding arrived here in 0.6.0 as a crash fix' — where "
        "the ruling ADR 0009 wrote down had been made without being written",
    },
    "src/digline/core/diff.py": {
        "0.6.0": "'the unrounded subtraction was written here in 0.6.0' — the "
        "second site of the same defect, and why the record names call sites",
    },
    # The two comments the 0.7.2 security fixes left behind, in the same shape
    # as the pair above: each names the release in which the hole it describes
    # was closed, which is the whole point of the sentence.
    "src/digline/store/file_store.py": {
        "0.7.2": "'until 0.7.2 nothing did' — a checked name proved a segment "
        "safe and never where it led. The release that closed it, said as "
        "history beside the code that closes it",
        "0.13.0": "four sites reading '(0.13.0 delta-pass)' — the pass over "
        "0.13.0 that found the register reader tracebacking on `Infinity` and "
        "nesting, coercing a wrong-typed field, forgiving a BOM as a tear, and "
        "splitting lines at NEL. Each names the pass beside the refusal that "
        "closes it. History from the moment 0.13.1 shipped",
    },
    # The rest of the 0.13.0 delta-pass, in the same shape: the pass named
    # where each finding is closed, history from the moment 0.13.1 shipped.
    "src/digline/cli/output.py": {
        "0.15.0": "told as history: "
        "the delta-pass over 0.15.0 is the pass these fixes came out of, and "
        "the number says which pass it was. Moving it would claim the pass "
        "audited its own output",
        "0.13.0": "'Until the 0.13.0 delta-pass this docstring said' and "
        "'(from the 0.13.0 delta-pass)' — the pass that found `emit()` "
        "trusting `json.dumps` to escape DEL and C1, named where the standing "
        "rule and the escaping now live",
    },
    "src/digline/host/refusals.py": {
        "0.19.2": "'0.19.2 added two, SuiteMismatchError ... and DocumentRefusedError' "
        "— the release whose refusals the view's tuple never learned, told as "
        "why the classification exists. History",
    },
    "docs/view.md": {
        "0.21.0": "'In 0.21.0, a process that read that file could promote' — "
        "the release whose reusable launch key was K-1, told as why the "
        "address now works once. History",
        "0.20.0": "'On 0.20.0, --a started the same server' — the release whose "
        "view accepted abbreviated options, told as why the flag is now spelled "
        "in full. History",
        "1.6.31": "not a digline version: the uPlot release vendored in the "
        "package, in the table of what the server serves. A test holds it to "
        "the vendored file's header",
    },
    "src/digline/report/sheet.py": {
        "1.6.31": "not a digline version: the uPlot release whose stylesheet "
        "the sheet absorbs. A test holds it to the vendored script's header",
    },
    "src/digline/cli/view.py": {
        "0.21.1": "'(0.21.1 delta-pass, D-1)' — the pass that found the "
        "secrets in Launch's repr. Moving it would say a later pass found it",
        "0.13.0": "'(0.13.0 delta-pass)' — the start-up line the standing "
        "rule's guard caught on its first run, now through `say()`",
        "0.19.2": "'0.19.2 added two refusals this list never learned' — the "
        "release that introduced friction 59, named as the reason the tuple is "
        "derived. History",
        "0.20.0": "'(0.20.0 delta-pass, F-2)' — the pass that found the fallback "
        "page writing controls raw, named as why it uses report.escape. History",
    },
    "src/digline/core/assertions.py": {
        "0.16.0": "'Until 0.16.0 this exception was raised inside the try that "
        "catches the judge' — the release that split the render from the judge "
        "call, told as history beside the site that was contaminated",
        "0.13.0": "'(0.13.0 delta-pass)' — the pass that found one undecodable "
        "call erroring `ToolCalledWith` beside a match, named where unreadable "
        "calls are now stepped over",
    },
    "src/digline/targets/http.py": {
        "0.7.2": "'Unguarded until 0.7.2' — the `InvalidURL` that escaped "
        "`preflight`'s handler and reached stderr quoting the credential. "
        "Same shape: the release the handler arrived in",
        "0.17.0": (
            "which release's second delta-pass recorded F-1 — a token count "
            "that may be a JSON boolean — and graded it LOW because nothing "
            "reachable could deliver one. `usage_path` is the path that could, "
            "so the comment names the pass that parked the question in order to "
            "say why this reader closes it. History, not a claim about now: "
            "moving it would attribute the finding to a release that did not "
            "make it"
        ),
    },
    # Same shape again, from the other side: the release whose diagnosis the
    # fold was throwing away, named where the fold now keeps it.
    "src/digline/core/sampling.py": {
        "0.8.0": "'since 0.8.0 a mute judge says which ending the provider "
        "declared' — the release the sentence arrived in, said beside the code "
        "that stopped replacing it. History, not a claim about now",
    },
    "src/digline/report/shape.py": {
        "0.15.0": "'(0.15.0 delta-pass §3)' — which pass found the compensation "
        "to be one-sided, told as history beside the rule that is now symmetric. "
        "Moving the number would claim a later pass found it",
    },
    "src/digline/host/listing.py": {
        "0.25.2": "the delta-pass over 0.25.2 is the pass the projected "
        "list's file-name rule came out of (F-1), and the number says which "
        "pass it was",
    },
    "src/digline/core/run.py": {
        "1.8.0": "`case_latency`'s docstring: a run 1.8.0 wrote can hold a "
        "negative target time, which that release read. Names the release that "
        "wrote such a file, and moving it would say a later one did",
        "0.25.2": "the delta-pass over 0.25.2 is the pass `is_run_key` came "
        "out of (F-1), and the number says which pass it was",
        "0.25.0": (
            "'(Delta-pass over 0.25.0, F-n)': the pass over the 0.25.0 release that "
            "found what this file now does, told as history. Moving the number would "
            "say a later pass found it"
        ),
        "0.21.0": "'(0.21.0 delta-pass, S-1)' — the pass that found a bare "
        "ValueError reaching the MCP as an opaque error. Moving it would say a "
        "later pass found it",
        "0.19.0": (
            "the 0.19.0 delta-pass, which found what this file now does, told as "
            "history. Moving the number would claim a later pass audited its own "
            "output"
        ),
        "0.16.0": "two sentences of history in one file: the schema-15 comment "
        "says the field was mistaken for shipped in 0.16.0, and CallTotals' "
        "finite guard says when a non-finite bill began reaching a run-level "
        "total. Both date a lesson and neither claims what digline is at now",
        "0.15.0": "told as history: "
        "the delta-pass over 0.15.0 is the pass these fixes came out of, and "
        "the number says which pass it was. Moving it would claim the pass "
        "audited its own output",
        "0.8.0": "'A run digline 0.8.0 wrote from a compatible endpoint' — the "
        "one release whose redacted documents this refusal actually rejects, "
        "named in the message's own comment so the next reader knows which "
        "files are meant. History from the moment 0.8.1 shipped",
        "0.10.0": "'\"0.10.0\" -> (0, 10, 0)' and the pair beside it — the two "
        "releases between which a string comparison of versions silently "
        "inverts, named in `release_tuple`'s docstring because naming them is "
        "what makes the rule checkable. History from the moment 0.10.1 shipped",
        "0.9.0": '\'"0.10.0" < "0.9.0" is true lexically\' — `release_tuple`\'s '
        "docstring, where the pair is the argument: the two releases between "
        "which a string comparison of versions silently inverts. Naming them "
        "is what makes the rule checkable, and the pair is history the moment "
        "0.10.0 ships (ADR 0014 §4)",
        "7.4.0": "'7.4.0rc1, 7.4.0.post1 and 7.4.0 all read as (7, 4, 0)' — not "
        "a digline version at all. An illustration of what the parser ignores, "
        "chosen far from any real release so nobody reads it as a claim",
        "0.8.1": "'is withheld from 0.8.1' — the release the withholding began "
        "in, which is what tells a reader which stored documents the refusal "
        "above is about. The same sentence as the entry beside it, from the "
        "other end: one names the release that leaked, one the release that "
        "stopped",
        "0.10.1": "'(0.10.1, from the release delta-pass)' — the release in "
        "which an unchecked `kind` stopped reaching `restore_output`, said "
        "beside the refusal that replaced it. History from the moment 0.11.0 "
        "shipped",
        "0.12.1": "four sites — 'Corrected in 0.12.1', '(0.12.1)' twice and "
        "'(0.12.1, from the release delta-pass)' — the release in which `[]` "
        "stopped collapsing into *not reported*, a corrupt trajectory began to "
        "be refused by name, and a perimeter field stopped crossing inside a "
        "comparison. Each named beside the code that closes it. History from "
        "the moment 0.13.0 shipped",
    },
    # The other three sites the 0.10.0 delta-pass left a mark on, in the shape
    # the 0.7.2 pair above established: the release is named beside the code
    # that closes the finding, so a reader knows which stored documents and
    # which terminals the sentence is about.
    "src/digline/report/render.py": {
        "1.0.2": (
            "the delta-pass over 1.0.2, whose finding F-2 this file now "
            "answers, told as history. Moving the number would say a later "
            "pass found it"
        ),
        "0.17.0": (
            "the second delta-pass over 0.17.0 — which release's pass found "
            "what this file now does, told as history. There were two passes "
            "over that release and the word 'second' is load-bearing: the "
            "first, a day earlier, is the one that called the thinking split "
            "proven. Moving the number would claim a later pass audited its "
            "own output"
        ),
        "0.15.1": "the delta-pass over 0.15.1 — which release's pass found "
        "the reading this file now prints, told as history. The pass dates "
        "the lesson; moving the number would claim a later pass audited it",
        "0.10.1": "'(0.10.1, from the release delta-pass)' — the release the "
        "control-character sanitiser arrived in, named beside it so the next "
        "reader does not reinvent it one layer down",
        "0.12.1": "'(0.12.1, from the release delta-pass)' — the release in "
        "which `emit()` stopped putting a control character on a terminal, "
        "named beside the escaping that closed it",
    },
    # The 0.12.1 delta-pass, in the same shape: the release named where each
    # finding is closed, history from the moment 0.13.0 shipped.
    "src/digline/core/compare.py": {
        "0.25.0": (
            "'(Delta-pass over 0.25.0, F-n)': the pass over the 0.25.0 release that "
            "found what this file now does, told as history. Moving the number would "
            "say a later pass found it"
        ),
        "0.19.0": (
            "the 0.19.0 delta-pass, which found what this file now does, told as "
            "history. Moving the number would claim a later pass audited its own "
            "output"
        ),
        "0.17.0": (
            "the second delta-pass over 0.17.0 — which release's pass found "
            "what this file now does, told as history. There were two passes "
            "over that release and the word 'second' is load-bearing: the "
            "first, a day earlier, is the one that called the thinking split "
            "proven. Moving the number would claim a later pass audited its "
            "own output"
        ),
        "0.15.2": "the delta-pass over 0.15.2 — the pass that found rule 3 "
        "exempting a flip in both directions when the argument holds in only "
        "one. It dates the lesson; moving it would claim a later pass "
        "audited it",
        "0.15.1": "the delta-pass over 0.15.1 — which release's pass found "
        "the reading this file now prints, told as history. The pass dates "
        "the lesson; moving the number would claim a later pass audited it",
        "0.12.1": "'the 0.12.1 delta-pass' — the release in which "
        "`config_deltas` began redacting both sides, so a perimeter field no "
        "longer walks out of the delta (ADR 0005 §2)",
    },
    "src/digline/report/log.py": {
        "0.12.1": "'the door 0.12.1 closed in `config_deltas`' — the reading "
        "across runs saying which closed door it keeps closed by construction",
    },
    "src/digline/run/replay.py": {
        "0.12.1": "'(0.12.1, from the release delta-pass)' — the release in "
        "which a replay of an honest zero-call run stopped being refused",
    },
    "packages/digline-anthropic/src/digline_anthropic/client.py": {
        "1.5.0": "not a digline version: the `anthropic` SDK the workspace "
        "pinned on 2026-09-20, when `_thinking`'s note on the SDK floor was "
        "written (c948bf9f)",
        "2.3.0": "not a digline version: the `anthropic` the lock pins, read on "
        "2026-11-03, whose `usage.inference_geo` is `Optional[str]` and names no "
        'value, so `"not_available"` stands on an observation and not on the SDK',
        "0.40.0": "not a digline version: the oldest `anthropic` this package "
        "admits, whose `Usage` has two fields and no `output_tokens_details`. "
        "Installed and read on 2026-09-20, so the old-SDK branch of `_thinking` "
        "is a measurement and not a hypothesis (ADR 0026 §1)",
        "1.0.0": "not a digline version: the `anthropic` SDK release whose "
        "`Messages.create` first has no `temperature`. It left this table "
        "while digline was 1.0.0 itself, and is registered again at 1.0.1",
        "2.0.0": "not a digline version: the first `anthropic` SDK release that "
        "sends API version 2026-10-21, which refuses `temperature` with a 400",
    },
    "docs/declarative.md": {
        "1.6.0": "'Before 1.6.0, a judge with nothing to go by wrote its "
        "reasons in one language' — the release that added the language "
        "line, told as history",
        "1.0.0": "'since 1.0.0' — not a digline version: the `anthropic` SDK "
        "release whose `Messages.create` first has no `temperature`. It left "
        "this table while digline was 1.0.0 itself, and is registered again "
        "at 1.0.1",
    },
    "packages/pytest-digline/src/pytest_digline/plugin.py": {
        "0.25.1": "the delta-pass over 0.25.1 is the pass the refusal "
        "translation came out of, and the number says which pass it was",
        "0.15.2": "the digline release that stopped counting an incomparable "
        "delta, named twice in `_failing`: once as the release that opened "
        "the drift, once as the release the headline clause arrives in. Both "
        "are statements about a shipped version, not about this one",
        "0.15.0": "told as history: "
        "the delta-pass over 0.15.0 is the pass these fixes came out of, and "
        "the number says which pass it was. Moving it would claim the pass "
        "audited its own output",
        "0.10.1": "'(0.10.1)' at three sites — the release in which the "
        "plugin's own terminal output began going through the shared "
        "sanitiser. One finding, three paths out of a document and into a "
        "terminal, each named where it is closed",
        "8.0.0": "not a digline version: the pytest whose "
        "`Config.cwd_relative_nodeid` took a `str` and joined the whole of it "
        "to the rootdir, the first of the three contracts that method has had. "
        "They are why this plugin computes its prefix itself rather than "
        "calling it, so the numbers are what the sentence says, not a detail",
        "9.1.1": "not a digline version: the pytest whose "
        "`Config.cwd_relative_nodeid` took a `str` split on `::`, the second of "
        "the three contracts that make this plugin compute its prefix itself",
        "9.2.0": "not a digline version: the pytest whose "
        "`Config.cwd_relative_nodeid` takes a `NodeId`, with no deprecation, "
        "the third of the three contracts that make this plugin compute its "
        "prefix itself",
    },
}


#: Where the *current* version is written by hand. Each one is pinned, so a
#: release that bumps `pyproject.toml` and stops there fails here by name
#: rather than somewhere downstream.
LIVE: dict[str, str] = {
    "README.md": r"^## Status\s*\n+`([^`]+)`",
    "docker/Dockerfile": r"^ARG DIGLINE_VERSION=(\S+)$",
    "docker/README.md": r"^\| `([\d.]+)` \| that version of digline",
    # The Claude Code plugin: its version, and the tag the marketplace installs
    # it from. Pinned rather than following `main`, which would ship the skill
    # ahead of the release that justifies it — a playbook promising something
    # no released digline can do yet. It does not keep the skill level with the
    # reader's installed digline, which the reader's project pins on its own.
    "plugins/digline/.claude-plugin/plugin.json": r'^\s*"version": "([^"]+)"',
    ".claude-plugin/marketplace.json": r'^\s*"ref": "v([^"]+)"',
    # The release the playbook's rules describe, which rule 6 tells an agent to
    # compare with the digline that actually ran. One more number every release
    # moves by hand, and worth it: without a named release, "differs from the
    # release these rules describe" compares against nothing. A derived number
    # would need machinery a Markdown file loaded into a model cannot carry.
    # The plugin's copy of the skill is held byte for byte by
    # test_claude_plugin.py, so it is not listed a second time.
    "AGENTS.md": r"the release these rules describe \(\*\*([^*]+)\*\*\)",
    ".claude/skills/operating-digline/SKILL.md": (
        r"the release these rules describe \(\*\*([^*]+)\*\*\)"
    ),
}


def test_the_live_claims_say_what_pyproject_says() -> None:
    version = current()
    for name, pattern in LIVE.items():
        text = (ROOT / name).read_text(encoding="utf-8")
        found = re.search(pattern, text, re.M)
        assert found is not None, (
            f"{name} no longer has the line this gate reads (pattern "
            f"{pattern!r}). If it moved, move the pattern with it rather than "
            "deleting the entry: the number in that line is written by hand."
        )
        assert found.group(1) == version, (
            f"{name} says {found.group(1)} and pyproject.toml says {version}. "
            "The release bumps pyproject; this one is written by hand and has "
            "fallen behind."
        )


def test_the_minor_tag_follows_the_release() -> None:
    """The image's tag table also promises a `<major>.<minor>` tag, and that
    one is a different shape from the rest — it went stale unnoticed, reading
    `0.4` after 0.5.0 had shipped."""
    version = current()
    minor = ".".join(version.split(".")[:2])
    text = (ROOT / "docker" / "README.md").read_text(encoding="utf-8")
    found = re.search(r"^\| `([\d.]+)` \| the newest patch on that minor", text, re.M)
    assert found is not None, "docker/README.md has no minor-tag row"
    assert found.group(1) == minor, (
        f"docker/README.md documents the minor tag `{found.group(1)}` while "
        f"this workspace is at {version}, whose minor tag is `{minor}`"
    )


def test_no_version_literal_is_left_unaccounted_for() -> None:
    """The sweep. Every number is the current one or a registered record."""
    version = current()
    unaccounted: list[str] = []
    for path in swept():
        name = path.relative_to(ROOT).as_posix()
        allowed = RECORDED.get(name, {})
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            for literal in VERSION.findall(line):
                if literal == version or literal in allowed:
                    continue
                unaccounted.append(f"{name}:{line_number}: {literal} — {line.strip()}")

    assert not unaccounted, (
        "these version literals are neither the current release "
        f"({version}) nor registered records:\n  "
        + "\n  ".join(unaccounted)
        + "\n\nEach one is a decision. If the line claims what digline is at "
        "*now*, update it — and add it to LIVE so the next release cannot "
        "forget it. If it records a version that has already shipped, or is "
        "not a digline version at all, add it to RECORDED with the reason. If "
        "the number adds nothing to the sentence, the best fix is to take it "
        "out: a claim that cannot go stale beats a gated one."
    )


def test_a_record_may_not_be_the_current_version() -> None:
    """Otherwise the allowance becomes the way to hide a claim that has gone
    stale: register today's number as "history" and the sweep stops looking."""
    version = current()
    guilty = [
        f"{name}: {why}"
        for name, entries in RECORDED.items()
        for literal, why in entries.items()
        if literal == version
    ]
    assert not guilty, (
        f"RECORDED registers {version}, which is the current release:\n  "
        + "\n  ".join(guilty)
        + "\nA record is a version this release has left behind. If one of "
        "these was a forward reference — a plan naming the release it waits "
        "for — that release is now here, so the sentence is either history or "
        "wrong: read it and say which. Otherwise move the entry to LIVE, or "
        "drop it and let the sweep accept the current version."
    )


def test_every_recorded_file_is_swept_and_every_literal_is_still_there() -> None:
    """An allowance for a line that no longer exists is an allowance nobody
    can see is dead — and the next version literal added to that file inherits
    it."""
    swept_names = {path.relative_to(ROOT).as_posix() for path in swept()}
    stale: list[str] = []
    for name, entries in RECORDED.items():
        if name not in swept_names:
            stale.append(f"{name} is registered but not swept")
            continue
        found = set(VERSION.findall((ROOT / name).read_text(encoding="utf-8")))
        stale += [
            f"{name} no longer contains {literal} ({why})"
            for literal, why in entries.items()
            if literal not in found
        ]
    assert not stale, "RECORDED has entries nothing matches:\n  " + "\n  ".join(stale)


# --------------------------------------------------------------------------- #
# What the release said it published
# --------------------------------------------------------------------------- #

#: `## 0.17.0 — 2026-09-20`, and `## digline-anthropic 0.5.3 — 2026-09-20`.
#: The em dash is the changelog's. What follows it is read whole rather than
#: matched against a date: `unreleased` is the only other thing written there,
#: and a heading that says something a third way should be looked at, not
#: silently treated as one of the two.
HEADING = r"^##[ \t]+{name}{version}[ \t]+—[ \t]+(\S+)"

#: Packages allowed to sit at `— unreleased` while the core's own heading is
#: dated, each with the reason. Empty, and it should stay that way most of the
#: time: the state it allows is real but narrow — a plugin bumped between two
#: core releases, waiting for a named tag of its own. Registering one is a
#: sentence somebody writes and somebody reads, which is the point. What it
#: must not become is the way to make this red go away: the red it exists for
#: is `v0.17.0` publishing two plugins and leaving both declared unreleased.
#:
#: *1.1.0, by Alessandro Prandini's ruling of 2026-11-09 (P-1613 bis).* The
#: five plugins keep their `— unreleased` headings across the core's tag:
#: each is released on its own tag after digline 1.1.1's (RELEASING.md,
#: *Owed at the cut*). Their versions did not move in the core's release
#: pull request, so the gate below finds each one's dated heading at the
#: version it reads and would pass without these lines: they say the
#: intent, and each plugin's release pull request deletes its own.
#: *Moved to 1.1.1 on 2026-11-09:* v1.1.0 is tagged and never reached PyPI.
_OWN_TAG_AFTER_1_1_1 = "released on its own tag after digline 1.1.1's"
#:
#: *1.3.0, by Alessandro Prandini's decision of 2026-11-16 (P-1694).* The
#: four plugins whose headings say `— unreleased`, digline-anthropic 0.10.0,
#: digline-bedrock 0.9.0, digline-mcp 0.10.0 and digline-openai 0.8.0, keep
#: them across the core's tag: the release pull request of 1.3.0 moves no
#: plugin's version, so `tools/tag_names.py "digline 1.3.0"` names one
#: package, and each is released on its own tag after the core's
#: (RELEASING.md, *Owed to the next version* and *Owed at the cut*).
#: digline-bedrock after digline-anthropic's too, because it depends on it.
#: Each plugin's release pull request deletes its own line.
_OWN_TAG_AFTER_1_3_0 = "released on its own tag after digline 1.3.0's"
#:
#: *1.5.0, by Alessandro Prandini's brief of 2026-12-04 (P-1771).* The five
#: plugins whose headings say `— unreleased` keep them across the core's
#: tag: the release pull request of 1.5.0 moves no plugin's version and
#: raises no floor, so `tools/tag_names.py "digline 1.5.0"` names one
#: package, and each is released in a pull request of its own after the
#: core's, with its floor at `digline>=1.5.0,<2` once the index serves it
#: (RELEASING.md, *Owed to the next version* and *Owed at the cut*).
#: digline-bedrock after digline-anthropic's too, because it depends on it.
#: Each plugin's release pull request deletes its own line.
_OWN_TAG_AFTER_1_5_0 = "released on its own tag after digline 1.5.0's"
#:
#: *1.11.0, as `RELEASING.md`'s *Owed to the next version* rows of P-1973 and
#: P-1976 say.* digline-mcp and pytest-digline keep `— unreleased` across the
#: core's tag: the release pull request of 1.11.0 moves no plugin's version,
#: and each is released in a pull request of its own once the index serves
#: digline 1.11.0, pytest-digline with its floor raised to it.
#: Each plugin's release pull request deletes its own line.
_OWN_TAG_AFTER_1_11_0 = "released on its own tag after digline 1.11.0's"
UNRELEASED_ON_PURPOSE: dict[str, str] = {}


def heading_of(changelog: str, name: str | None, version: str) -> str | None:
    """What follows the em dash on that heading, or None if there is no such
    heading. `name` is None for the core, whose headings carry no name."""
    pattern = HEADING.format(
        name=f"{re.escape(name)}[ \t]+" if name else "", version=re.escape(version)
    )
    found = re.search(pattern, changelog, re.M)
    return found.group(1) if found else None


def still_unreleased(
    changelog: str,
    version: str,
    packages: list[tuple[str, str]],
    allowed: dict[str, str] | None = None,
) -> list[str]:
    """The packages a dated release left declared unreleased, named.

    Empty while the core's heading is `unreleased` — a branch ahead of its tag
    publishes nothing, so nothing it carries can be late. Empty, too, once
    every heading is dated. The one case it speaks for is a dated core beside
    a package that is not.
    """
    allowed = allowed or {}
    core = heading_of(changelog, None, version)
    if core is None or core == "unreleased":
        return []
    return [
        f"{name} {package_version} — {found or 'no heading at all'}"
        for name, package_version in packages
        if name not in allowed
        and (found := heading_of(changelog, name, package_version)) != core
        and (found is None or found == "unreleased")
    ]


def _workspace_packages() -> list[tuple[str, str]]:
    """Every (distribution name, version) that `packages/` declares."""
    found: list[tuple[str, str]] = []
    for path in sorted((ROOT / "packages").glob("*/pyproject.toml")):
        with path.open("rb") as handle:
            project = tomllib.load(handle)["project"]
        found.append((str(project["name"]), str(project["version"])))
    return found


def test_a_dated_release_leaves_no_package_declared_unreleased() -> None:
    """What `v0.17.0` did, and nothing here caught: `publish.yml` builds the
    whole workspace and uploads everything the index lacks, so that tag
    released digline-anthropic 0.5.3 and digline-openai 0.5.2 beside the core —
    and both headings still read `— unreleased` on `main` afterwards.

    It is more than tidiness now. `tools/image_pins.py` reads those headings to
    decide whether a pin the index does not serve is *expected*. A stale
    `unreleased` cannot open that window by itself — the gate asks the index
    first, and a version it serves ends the question — but if that version ever
    stopped being served, a real absence would read as an expected one and the
    image would quietly build against the release before it. This closes it
    where it starts: offline, in the release pull request.

    The core's own heading is the condition. Dated means this tree sits on a
    release and everything that release carried is out; `unreleased` means the
    branch is ahead of its tag, which is where `unreleased` is the right word.
    """
    version = current()
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    core = heading_of(changelog, None, version)
    assert core is not None, (
        f"CHANGELOG.md has no `## {version} — …` heading, and pyproject.toml "
        f"says this workspace is at {version}. *Before the tag: the changelog* "
        "writes it, on the commit the tag will point at."
    )

    undated = still_unreleased(
        changelog, version, _workspace_packages(), UNRELEASED_ON_PURPOSE
    )
    assert not undated, (
        f"CHANGELOG.md dates the core at `## {version} — {core}`, so this tree "
        "is on a release — and these are still declared unreleased, or have no "
        "heading at all:\n  "
        + "\n  ".join(undated)
        + "\n\nA workspace tag publishes every package the index lacks, not "
        "only the core, so each of these went to PyPI with it. Date the "
        "heading as the core's is dated, and say which tag published it: a "
        "reader looking for a named tag of its own will not find one. If a "
        "package is genuinely waiting for a tag of its own, register it in "
        "UNRELEASED_ON_PURPOSE with that reason."
    )


#: The two states of one changelog, written out rather than generated, because
#: what is under test is a shape somebody types by hand.
_PACKAGES = [("digline-anthropic", "0.5.3"), ("digline-openai", "0.5.2")]
_BEFORE_THE_TAG = (
    "## 0.17.0 — unreleased\n\n"
    "## digline-anthropic 0.5.3 — unreleased\n\n"
    "## digline-openai 0.5.2 — unreleased\n"
)
_AFTER_THE_TAG = _BEFORE_THE_TAG.replace("unreleased", "2026-09-20")


def test_a_branch_ahead_of_its_tag_may_declare_everything_unreleased() -> None:
    """The state every branch is in between releases, and the one this must
    not touch: the core says `unreleased`, so nothing it carries is out yet."""
    assert still_unreleased(_BEFORE_THE_TAG, "0.17.0", _PACKAGES) == []


def test_a_release_with_every_heading_dated_passes() -> None:
    assert still_unreleased(_AFTER_THE_TAG, "0.17.0", _PACKAGES) == []


def test_a_dated_core_beside_an_undated_package_is_refused_by_name() -> None:
    """The v0.17.0 state exactly. The name is the point: a failure that said
    "a package" would leave the reader to diff the file."""
    changelog = _AFTER_THE_TAG.replace(
        "## digline-openai 0.5.2 — 2026-09-20",
        "## digline-openai 0.5.2 — unreleased",
    )
    late = still_unreleased(changelog, "0.17.0", _PACKAGES)
    assert late == ["digline-openai 0.5.2 — unreleased"]


def test_a_package_with_no_heading_at_all_is_refused_too() -> None:
    """Deleting the heading is the other way to leave a release undeclared,
    and it reads as silence rather than as a claim."""
    changelog = _AFTER_THE_TAG.replace("## digline-openai 0.5.2 — 2026-09-20\n", "")
    assert still_unreleased(changelog, "0.17.0", _PACKAGES) == [
        "digline-openai 0.5.2 — no heading at all"
    ]


def test_a_registered_package_is_allowed_to_wait_for_its_own_tag() -> None:
    """The narrow real case: a plugin bumped between two core releases, whose
    named tag has not happened yet. It passes only once somebody has written
    down why."""
    changelog = _AFTER_THE_TAG.replace(
        "## digline-openai 0.5.2 — 2026-09-20",
        "## digline-openai 0.5.2 — unreleased",
    )
    assert (
        still_unreleased(
            changelog,
            "0.17.0",
            _PACKAGES,
            {"digline-openai": "bumped after the tag; waits for its own"},
        )
        == []
    )


def test_a_heading_the_release_dated_later_is_not_read_as_unreleased() -> None:
    """A package released on its own tag, days after the core's, is dated
    differently and is not late. Only the word `unreleased` and an absent
    heading are."""
    changelog = _AFTER_THE_TAG.replace(
        "## digline-openai 0.5.2 — 2026-09-20",
        "## digline-openai 0.5.2 — 2026-09-24",
    )
    assert still_unreleased(changelog, "0.17.0", _PACKAGES) == []


# --------------------------------------------------------------------------- #
# What the number is for
# --------------------------------------------------------------------------- #


def test_dunder_version_is_the_installed_version() -> None:
    """Derived, not written: this is the copy that was already false."""
    from importlib.metadata import version as installed

    import digline

    assert digline.__version__ == installed("digline")


def test_the_cli_prints_the_version_and_exits_zero() -> None:
    """Through the real entry point, because `action="version"` exits inside
    argparse and a test that called `build_parser()` alone would not see the
    exit code the shell does."""
    import digline

    done = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "digline.cli", "--version"],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == f"digline {digline.__version__}"


@pytest.mark.parametrize("flag", ["--version", "-h"])
def test_the_top_level_flags_need_no_subcommand(flag: str) -> None:
    """`digline --version` with no command after it: the flag sits on the top
    parser, above `required=True` on the subcommands."""
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "digline.cli", flag],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    assert done.returncode == 0, done.stderr
