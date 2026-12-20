# pytest-digline

The digline comparison, as rows in pytest's own report.

```sh
pip install pytest-digline
pytest --digline-suite eval/suite.py
```

```
digline: comparing 1 suite(s) against the committed baseline

eval/suite.py::alpha::contains          .
eval/suite.py::alpha::llm_rubric        F
eval/suite.py::beta::contains           .
eval/suite.py::gamma                    s

=================================== FAILURES ===================================
digline: alpha · llm_rubric
  Went from passing to failing (0.910000 → 0.640000).
  reason: signed=True, concise=False

==================================== digline ===================================
eval/suite.py: 1 check got worse compared with the reference. Every case could
be judged. 1 case is suspended. The suite's checks are unchanged from the
reference.
```

One row per **check** — one assertion on one case — because that is digline's
unit of verdict. `-k` and `--last-failed` select them like any other test.

## What it does, and what it costs

By default it **compares and never runs**: it reads the latest stored run of
each suite, holds it against the baseline committed in your repository, and
makes no network call at all. Producing a run stays a separate act —
`digline run`, the official image, the GitHub Action.

`--digline-run` runs each suite first. That calls your provider and spends
money, so it is a flag on the command line where the cost is visible, it prints
the planned call count before the first call, and it **refuses under
`--collect-only`**: a command whose job is to list test names must never be able
to spend a hundred model calls.

## The five states

| digline | pytest |
|---|---|
| fine | passed |
| got worse | **FAILED** |
| could not be judged | **ERROR** — an error is neither green nor a regression |
| suspended | **SKIPPED**, with the reason the suite declared |
| does not apply to the case | **SKIPPED**, with the verdict's own reason |

The suspension is the one digline state an exit code cannot express: it never
fails, so it disappears into `0`. pytest has had a state for *a decision rather
than an outcome* since it was written, and this is it.

**A session digline did not say green does not end green.** When a suite's
comparison would make `digline compare` exit `1` or `2` and the session would
otherwise end `0`, it ends `1`, and the summary says why, one line per suite:
`eval/suite.py: digline exits 2, so this session does not end green.` That
covers what fails no row: a pinned file that drifted, and a run that judged
nothing because every case it measures is suspended, or because no check
applied to any. There is no flag. A
status that is already not `0` is left as it is. pytest's own summary line at
the bottom can stay green, because it counts the rows' outcomes and not the
exit status: read the exit code, and the digline line above it says why.

**What a pytest run does not carry**, the difference between digline's `1`
and `2`, is set out once, on [the pytest page](https://digline.dev/product/pytest/#what-a-pytest-run-does-not-carry).
A job that needs `1` versus `2` runs `digline compare`, which is one command
away.

What it does carry is a **refusal**. When digline declines the request
— no baseline, a document it refuses, a comparison across tenants or across
the projection — the session stops as pytest's usage error, exit `4`, and the
message names the refusal, as `digline compare` names it and exits `64`. So
does a file that cannot be read or written, and a `sys.exit()` from a target
under `--digline-run`. Anything else nobody anticipated prints its traceback
and exits `3`, where the command line exits `70`, with digline's sentence in
place of pytest's `INTERNALERROR`.

## Naming a suite

Nothing is discovered by convention: a suite is a file that *executes*, and a
file found by convention is a file that runs by accident. Name it, either way:

```sh
pytest --digline-suite eval/suite.py --digline-suite eval/billing.toml
```

```ini
# pyproject.toml
[tool.pytest.ini_options]
digline_suites = ["eval/suite.py"]
```

The command line replaces the ini list rather than adding to it, so narrowing a
run to one suite is expressible. `--digline-root` names the root
holding `.digline/`. Without it the root is pytest's rootdir, unless a
`digline.toml` at the repository's top declares roots: then the plugin
chooses as the CLI does, by the same climb from where pytest was started and
the same rules, and `--digline-root` given wins and says so. Several roots,
with pytest started inside none, stop the session with exit 4, each root
named ([where digline lives in a repository](https://digline.dev/product/repository/)).

Select rows with `-k`; a node id passed as an argument is not supported.

## What it will not do

**It does not promote.** There is no flag, no fixture and no marker that makes
a run the new baseline — not refused, *absent*, and a test in this package
sweeps the sources to keep it that way. A baseline is an approved reference;
the approval is a person's, and a green pytest run is the single most likely
place for a promotion to happen by accident.

**It has no thresholds of its own.** Every bar it reports against was declared
in your suite and frozen in the baseline somebody promoted and committed.

**It depends on digline and pytest, and nothing else.**

Turn it off for one run with `-p no:digline`. With no suite named it collects
nothing, prints nothing and adds no header.

The reasoning is [ADR 0013](https://digline.dev/product/adr/0013-the-pytest-plugin/).
