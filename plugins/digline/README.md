# digline for Claude Code

digline tells you what happened to your model's output. What it deliberately
does not encode is how to behave about it: whether a red run is a regression or
a wobble, which run deserves to become the reference, when to stop re-running
and start reading. That judgement is written down, in
[`AGENTS.md`](../../AGENTS.md) and in the `operating-digline` skill. Until this
plugin it reached nobody outside this repository.

This plugin is how it reaches you. It ships:

- **the `operating-digline` skill** — the judgement layer, loaded when the
  agent is about to run a suite, read a comparison, or decide which run should
  become the baseline;
- **the `proposing-a-suite` skill** — digline's method for proposing a first
  suite to a person who has none: read what was recorded and reviewed, choose
  the checks, write the suite with a case it fails on, run it once, and hand
  it over as a proposal, never marking, promoting or importing
  ([`docs/proposing-a-suite.md`](../../docs/proposing-a-suite.md));
- **the digline MCP server**, started on your project — it measures, reads and
  explains, and **cannot promote a baseline, because approval is a person's
  commit**. `promote` is not disabled there; it is absent, and there is no tool
  that could do it ([`docs/mcp.md`](../../docs/mcp.md));
- **a hook that asks you before `digline promote`, `digline register`,
  `digline view --allow-promote`, `digline view --allow-record`,
  `digline view --allow-run`, `digline record import` with `--good` or
  `--bad`, and `digline record on`** — see below for what it is and what it is
  not.

## Install: two lines plus one dependency

The server imports your suite and the provider packages it declares, so it has
to run in your project's environment. That dependency is yours to add; the
plugin cannot add it for you:

```sh
uv add --dev digline-mcp          # or pip install digline-mcp into the project's .venv
```

Then, from a terminal (or the same two as `/plugin marketplace add` and
`/plugin install` inside Claude Code):

```sh
claude plugin marketplace add digline/digline
claude plugin install digline@digline --scope project
```

**Without `--scope`, `claude plugin install` installs at user scope**, and
then the plugin starts in every repository you open, including ones that have
nothing to do with digline. The hook stays silent where there is no
`.digline/` at the project root, but it still sees every shell command there.

`--scope project` records the plugin in `.claude/settings.json`, which you
commit: the plugin belongs to the repository that uses digline, like
everything else digline keeps.

The marketplace installs the plugin from the tag of the digline release it
describes, never from `main`, so the skill never describes an unreleased
digline. It describes *that* release, which need not be the one your project
runs. The plugin itself contains no digline: what runs is decided by the
launcher below for the MCP tools, and by the agent's shell for everything else.

## What the launcher needs

The server is started from `<project>/.venv/bin/digline-mcp` and from nowhere
else. Not from `PATH` and not from an activated environment, which can belong
to another project at another version. Not through `uv run` either, which in a
repository without the dependency writes a `uv.lock` and creates a `.venv`
before failing. The plugin starts with every session, so it must write nothing.

Without it, the server does not start, and Claude Code's MCP log carries one
line saying what to add. With it and no runs yet, the tools answer and say
there is nothing to read: `compare` says to run the suite first.

This means **a virtual environment at `.venv` in the project root**, which is
what `uv` and `python -m venv .venv` make. An environment elsewhere, such as
Poetry's default, is not found. The scripts are POSIX `sh`, so Windows is not
supported.

**The tenant, if you give one.** The plugin's configuration has one optional
value, `tenant`, which Claude Code asks for when the plugin is enabled and
`/config` lets you change. Given, the launcher starts the server with
`--tenant <tenant>`, so `where` and `record_status` read that tenant without
being told it on every call; it verifies and never overrides, so a suite that
declares another tenant is refused. Left empty, the server starts without one,
as before. It reaches the launcher as `DIGLINE_PLUGIN_TENANT`, set in
`.mcp.json` from `${user_config.tenant}`; a Claude Code that does not fill that
in leaves the placeholder, which the launcher reads as no tenant.

## What the agent's own commands run

The launcher binds the server and nothing else. When the agent runs `digline`
in its shell, which is how it runs a suite, promotes or reads a report, the
command resolves through that shell's `PATH`. Claude Code builds that shell
from your login profile and from the environment that was active when you
started it, not from the project's `.venv`. So a bare `digline` there is
whichever install comes first on that `PATH`, possibly another project's at
another version. `uv run digline` and `.venv/bin/digline` are the project's.

So one session can hold three versions: the skill's, the project's (the MCP
tools) and the one on `PATH` (the agent's shell). None of them is named when
they differ, and because the agent's shell can change between one command and
the next, the answer holds for one execution, not for a session.

## The hook is a preference, not a wall

When a shell command runs `digline promote` or `digline register`, the hook
stops and asks you. It does the same for `digline view --allow-promote`,
`digline view --allow-record` and `digline view --allow-run`, which serves a
page that launches runs and spends money up to the server's `--max-cost`, an
import that writes a yes or no (`digline record import` with `--good` or
`--bad`, under your `--by`), and `digline record on`, which decides what of an
application's calls is kept; the listing, `record off`, `record status` and
`record compare` only read and are not asked about. It reads the command from
its first word, so a `grep` or a commit message that mentions one is not asked
about. It only speaks
in a project with `.digline/` at its root and a `.venv` to run in. Both commit a person's judgement. `promote` makes a run the
approved reference, and `register` records what somebody decided about a
comparison, so an agent recording one is taking the same decision from you.
The hook **asks**, and never refuses outright, because you may tell the agent
to go ahead, and then the prompt is where you approve.

It guarantees nothing. You, or anybody who can edit your settings, can disable
the plugin. The hook reads digline where it is the command, or where `uvx`,
`uv run`, `uv tool run` or `python -m` runs it, and nothing else. Any other
program in front of it goes through without a prompt: a wrapper such as `env`,
`time`, `nohup` or `sudo`, a command handed over as a string (`bash -c`,
`xargs`, `eval`), a variable, or an alias.
It only makes the honest path the easy one. **The wall is the reviewed diff
under `.digline/<tenant>/`**: baselines and the register are committed, so they
reach a reviewer as changes nobody can make silently. That is where approval
lives, with or without this plugin.

The skill says the same from the other side: never promote or register on your
own initiative, assemble the evidence, recommend, and let the human run the
command or tell you to.
